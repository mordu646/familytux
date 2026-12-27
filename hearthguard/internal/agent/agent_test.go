package agent_test

import (
	"bytes"
	"context"
	"encoding/json"
	"os"
	"os/user"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/agent"
	"github.com/Woitzi/hearthguard/internal/agent/agenttest"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

func at(day, hm string) time.Time {
	t, _ := time.ParseInLocation("2006-01-02 15:04", day+" "+hm, time.Local)
	return t
}

func newAgent(t *testing.T, clk *agenttest.Clock, state string) (*agent.Agent, *agenttest.Sys) {
	return agenttest.NewAgent(t, "dev", state, clk)
}

// want: desired state with the parent time now.
func want(clk *agenttest.Clock, d protocol.Desired) protocol.Request {
	d.ParentTime = clk.Now()
	return protocol.Request{Seq: clk.Now().UnixMilli(), Desired: &d}
}

// Parent PC off: rules keep applying – bedtime, new day, expired shutdown.
func TestOfflineAndClock(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	state := filepath.Join(t.TempDir(), "state.json")
	a, sys := newAgent(t, clk, state)
	off := at("2026-03-10", "19:00")
	a.Handle(want(clk, protocol.Desired{ShutdownAt: &off,
		Rules: protocol.ChildRules{LimitSeconds: 3600, From: "08:00", Until: "20:00"}}))

	clk.Add(30 * time.Minute)
	a.Tick()
	if r := a.RemainingNow(); r != 1800 {
		t.Fatalf("left %d, want 1800", r)
	}
	// the child sets the PC clock one day ahead – no effect within the same boot
	a.Now = func() time.Time { return clk.Now().Add(24 * time.Hour) }
	clk.Add(time.Minute)
	a.Tick()
	if r := a.RemainingNow(); r != 1740 {
		t.Fatalf("clock set ahead: left %d, want 1740", r)
	}
	a.Now = clk.Now
	sys.Do(func(s *agenttest.Sys) { s.Active = false })

	// PC off overnight, restart the next morning (new boot)
	clk.Set(at("2026-03-11", "06:30"))
	a2, sys2 := newAgent(t, clk, state)
	sys2.Do(func(s *agenttest.Sys) { s.Boot = "boot2" })
	a2.Tick()
	if g := sys2.Get(); !g.Locked || g.Poweroffs != 0 {
		t.Fatalf("06:30: locked %v, shut down %d (yesterday's 19:00 shutdown must expire)", g.Locked, g.Poweroffs)
	}
	clk.Set(at("2026-03-11", "08:30"))
	a2.Tick()
	if g := sys2.Get(); g.Locked || a2.RemainingNow() != 3600 {
		t.Fatalf("08:30: locked %v, left %d (new day → full limit)", g.Locked, a2.RemainingNow())
	}
	clk.Set(at("2026-03-11", "20:01"))
	a2.Tick()
	if !sys2.Get().Locked {
		t.Fatal("20:01: bedtime does not apply")
	}
}

func TestPeersAndStaleRequests(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	a, sys := newAgent(t, clk, "")
	sys.Do(func(s *agenttest.Sys) { s.Active = false }) // does not count here
	day := "2026-03-10"
	rules := protocol.ChildRules{LimitSeconds: 3600}
	a.Handle(want(clk, protocol.Desired{Rules: rules, Peers: map[string]map[string]int{"b": {day: 1200}}}))
	old := want(clk, protocol.Desired{Rules: rules, BlockedDay: day}) // "lock" …
	clk.Add(time.Second)
	a.Handle(want(clk, protocol.Desired{Rules: rules, Peers: map[string]map[string]int{"b": {day: 600}, "dev": {day: 9999}}}))
	if r := a.RemainingNow(); r != 2400 {
		t.Fatalf("left %d – an old peer total or the own entry was counted", r)
	}
	a.Handle(old) // … arrives late, after a newer command
	if sys.Get().Locked {
		t.Fatal("outdated command applied")
	}
	late := want(clk, protocol.Desired{Rules: rules, BlockedDay: day})
	late.Seq += 10 // was already on its way, arrives after the release
	if st := a.Handle(protocol.Request{Seq: late.Seq + 1, Release: true}); st.Stale {
		t.Fatal("release discarded")
	}
	if st := a.Handle(late); !st.Stale || sys.Get().Locked {
		t.Fatal("a command from before the release set up the device again")
	}
}

func TestSaveOnlyOncePerMinuteForCounters(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	state := filepath.Join(t.TempDir(), "s.json")
	a, _ := newAgent(t, clk, state)
	a.Handle(want(clk, protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 3600}}))
	fi, _ := os.Stat(state)
	for range 3 { // only counters change
		clk.Add(15 * time.Second)
		a.Tick()
	}
	if fi2, _ := os.Stat(state); !fi2.ModTime().Equal(fi.ModTime()) {
		t.Fatal("pure counter change written immediately")
	}
	clk.Add(time.Minute)
	a.Tick()
	if fi2, _ := os.Stat(state); fi2.ModTime().Equal(fi.ModTime()) {
		t.Fatal("not written after one minute")
	}
}

func TestSocket(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	a, sys := newAgent(t, clk, filepath.Join(t.TempDir(), "s.json"))
	sock := filepath.Join(t.TempDir(), "run", "agent.sock")
	ln, err := agent.Listen(sock)
	if err != nil {
		t.Fatal(err)
	}
	if fi, _ := os.Stat(sock); fi.Mode().Perm() != 0o600 {
		t.Fatalf("socket permissions %v", fi.Mode().Perm())
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go a.Serve(ctx, ln)

	var out bytes.Buffer
	if err := agent.Forward(strings.NewReader(""), &out, sock); err != nil {
		t.Fatal(err)
	}
	var st protocol.Status
	if err := json.Unmarshal(out.Bytes(), &st); err != nil || st.DeviceID != "dev" || st.Locked {
		t.Fatalf("state: %+v %v", st, err)
	}
	day := "2026-03-10"
	out.Reset()
	agent.Forward(strings.NewReader(`{"desired":{"parent_time":"2026-03-10T15:00:00+01:00","rules":{"limit_seconds":600},"blocked_day":"`+day+`"}}`), &out, sock)
	if !sys.Get().Locked {
		t.Fatal("lock not set immediately via the socket")
	}
	out.Reset()
	// unknown fields (newer main app) are ignored, broken JSON is not
	agent.Forward(strings.NewReader(`{"new_in_a_later_version":1}`), &out, sock)
	st = protocol.Status{}
	if json.Unmarshal(out.Bytes(), &st); st.Error != "" || st.DeviceID != "dev" {
		t.Fatalf("unknown field not ignored: %s", out.String())
	}
	out.Reset()
	agent.Forward(strings.NewReader(`{"desired":`), &out, sock)
	st = protocol.Status{}
	if json.Unmarshal(out.Bytes(), &st); !strings.Contains(st.Error, "invalid command") {
		t.Fatalf("broken command accepted: %s", out.String())
	}
	if err := agent.Forward(strings.NewReader(strings.Repeat(" ", 70<<10)), &out, sock); err == nil {
		t.Fatal("oversized command accepted")
	}
}

func TestSetup(t *testing.T) {
	me, _ := user.Current()
	root := t.TempDir()
	key := "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGVsdGVybi1zY2hsdWVzc2VsLXRlc3QtMTIzNDU2Nzg5 parent@pc"
	ak := filepath.Join(root, "root", ".ssh", "authorized_keys")
	os.MkdirAll(filepath.Dir(ak), 0o700)
	os.WriteFile(ak, []byte("ssh-ed25519 AAAAotherKey admin\n"+key+"\n"), 0o600)
	var ran []string
	o := agent.SetupOptions{SudoUser: "boss", User: me.Username, Key: key, Root: root,
		Run: func(n string, a ...string) error { ran = append(ran, n+" "+strings.Join(a, " ")); return nil }}
	if err := agent.Setup(o); err != nil {
		t.Fatal(err)
	}
	var cfg agent.Config
	b, _ := os.ReadFile(filepath.Join(root, agent.ConfigPath))
	json.Unmarshal(b, &cfg)
	if err := agent.Setup(o); err != nil { // set up twice
		t.Fatal(err)
	}
	var cfg2 agent.Config
	b, _ = os.ReadFile(filepath.Join(root, agent.ConfigPath))
	json.Unmarshal(b, &cfg2)
	if cfg.DeviceID == "" || cfg.DeviceID != cfg2.DeviceID || cfg2.User != me.Username {
		t.Fatalf("device ID: %q → %q", cfg.DeviceID, cfg2.DeviceID)
	}
	// switch accounts: unlock the old one, new device ID
	cfg2.User = "old-account"
	b, _ = json.Marshal(cfg2)
	os.WriteFile(filepath.Join(root, agent.ConfigPath), b, 0o600)
	ran = nil
	agent.Setup(o)
	var cfg3 agent.Config
	b, _ = os.ReadFile(filepath.Join(root, agent.ConfigPath))
	json.Unmarshal(b, &cfg3)
	if cfg3.DeviceID == cfg2.DeviceID || !strings.Contains(strings.Join(ran, "\n"), "usermod --expiredate  old-account") {
		t.Fatalf("account change: ID %q, commands %v", cfg3.DeviceID, ran)
	}
	keys, _ := os.ReadFile(ak)
	want := `command="/usr/local/bin/hearthguard-agent ssh",restrict ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGVsdGVybi1zY2hsdWVzc2VsLXRlc3QtMTIzNDU2Nzg5 hearthguard-parent`
	if got := string(keys); got != "ssh-ed25519 AAAAotherKey admin\n"+want+"\n" {
		t.Fatalf("authorized_keys:\n%s", got)
	}
	if b, _ := os.ReadFile(filepath.Join(root, "/etc/ssh/sshd_config.d/00-hearthguard.conf")); !strings.Contains(string(b), "forced-commands-only") {
		t.Fatal("sshd setting missing")
	}
	if b, _ := os.ReadFile(filepath.Join(root, "/etc/systemd/system/hearthguard-agent.service")); !strings.Contains(string(b), "RuntimeDirectory=hearthguard") {
		t.Fatal("service file missing")
	}
	if !strings.Contains(strings.Join(ran, "\n"), "sshd -t") {
		t.Fatalf("sshd check missing: %v", ran)
	}
	for _, bad := range []string{"", "ssh-ed25519", "ssh-dss AAAA", `ssh-ed25519 AAAA" x`, "ssh-ed25519 AAAA\nssh-rsa BBBB", "ssh-ed25519 !!!"} {
		o.Key = bad
		if err := agent.Setup(o); err == nil {
			t.Errorf("key %q accepted", bad)
		}
	}
}

func TestUninstallResumesAfterReboot(t *testing.T) {
	clk := agenttest.NewClock(time.Now())
	state := filepath.Join(t.TempDir(), "state.json")
	a, first := agenttest.NewAgent(t, "device-a", state, clk)
	if st := a.Handle(protocol.Request{Seq: 1, DeviceID: "device-a", Uninstall: true}); !st.Uninstalling {
		t.Fatal("not confirmed")
	}
	first.Do(func(s *agenttest.Sys) { s.Removed = false }) // first attempt failed
	if st := a.Handle(protocol.Request{Seq: 2, DeviceID: "device-a", Uninstall: true}); !st.Uninstalling || !first.Get().Removed {
		t.Error("repeating does not start the uninstall again")
	}
	b, sys := agenttest.NewAgent(t, "device-a", state, clk) // the PC was off in between
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	b.Run(ctx)
	sys.Do(func(s *agenttest.Sys) {
		if !s.Removed {
			t.Error("uninstall not continued after a restart")
		}
	})
}
