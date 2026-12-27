package agent_test

import (
	"io"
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

func rules(clk *agenttest.Clock, r protocol.ChildRules) *protocol.Desired {
	return &protocol.Desired{ParentTime: clk.Now(), Rules: r}
}

// Emergency off: everything is lifted at once, stays lifted after syncs and restarts, and
// only "on" brings the rules back.
func TestEmergencyOff(t *testing.T) {
	clk := agenttest.NewClock(time.Now())
	state := filepath.Join(t.TempDir(), "state.json")
	a, sys := agenttest.NewAgent(t, "dev", state, clk)
	a.Cfg.Lockdown = true
	lockdown := func() (on bool) { sys.Do(func(s *agenttest.Sys) { on = s.Lockdown }); return }
	none := protocol.ChildRules{}
	a.Handle(protocol.Request{Seq: 1, DeviceID: "dev", Desired: rules(clk, none)})
	if !sys.Get().Locked || !lockdown() {
		t.Fatal("limit 0 does not lock")
	}
	on, off := true, false
	// an old command number must not matter
	if st := a.Handle(protocol.Request{DeviceID: "dev", EmergencyOff: &on}); !st.EmergencyOff || st.Locked || sys.Get().Locked || lockdown() {
		t.Fatalf("emergency off has no effect: %+v", st)
	}
	sys.Do(func(s *agenttest.Sys) { s.Active, s.Logouts = true, 0 })
	clk.Add(time.Hour) // does not use up time
	a.Handle(protocol.Request{Seq: 2, DeviceID: "dev", Desired: rules(clk, none)})
	a.Tick()
	if n := a.Handle(protocol.Request{}).Totals[protocol.Day(clk.Now())]; n != 0 {
		t.Errorf("counted %d s during the emergency off", n)
	}
	if s := sys.Get(); s.Locked || s.Logouts != 0 || s.Poweroffs != 0 {
		t.Fatalf("a sync ended the emergency off: %+v", s)
	}
	b, sys2 := agenttest.NewAgent(t, "dev", state, clk)
	b.Tick()
	if sys2.Get().Locked {
		t.Fatal("a restart ended the emergency off")
	}
	if st := b.Handle(protocol.Request{DeviceID: "dev", EmergencyOff: &off}); st.EmergencyOff || !sys2.Get().Locked {
		t.Fatalf("not switched on again: %+v", st)
	}
	// at the PC itself: the file alone is enough, the agent notices on its next check
	os.WriteFile(b.OffPath, nil, 0o600)
	b.Tick()
	if sys2.Get().Locked {
		t.Fatal("local emergency off ignored")
	}
}

// An administrator is never locked or logged out, also if they become one later.
func TestAdminIsNeverLocked(t *testing.T) {
	clk := agenttest.NewClock(time.Now())
	a, sys := agenttest.NewAgent(t, "dev", "", clk)
	a.Cfg.Lockdown = true
	a.Handle(protocol.Request{Seq: 1, DeviceID: "dev", Desired: rules(clk, protocol.ChildRules{})})
	if !sys.Get().Locked {
		t.Fatal("not locked")
	}
	sys.Do(func(s *agenttest.Sys) { s.Admin, s.Active, s.Logouts = true, true, 0 })
	a.Tick()
	var lockdown bool
	sys.Do(func(s *agenttest.Sys) { lockdown = s.Lockdown })
	if s := sys.Get(); s.Locked || s.Logouts != 0 || lockdown {
		t.Fatalf("admin restricted: %+v", s)
	}
}

// Office: never locked, and no usage times – also none from before.
func TestOffice(t *testing.T) {
	clk := agenttest.NewClock(time.Now())
	a, sys := agenttest.NewAgent(t, "dev", "", clk)
	clk.Add(time.Hour)
	a.Tick()
	a.Handle(protocol.Request{Seq: 1, DeviceID: "dev", Desired: rules(clk, protocol.ChildRules{Office: true})})
	sys.Do(func(s *agenttest.Sys) { s.Game = "570" })
	clk.Add(time.Hour)
	a.Tick()
	st := a.Handle(protocol.Request{})
	if len(st.Totals) != 0 || len(st.GamesToday) != 0 || st.GameAppID != "" || sys.Get().Locked {
		t.Fatalf("%+v", st)
	}
	a.Handle(protocol.Request{Seq: 2, DeviceID: "dev", Release: true}) // removed: still nothing
	clk.Add(time.Hour)
	a.Tick()
	if st := a.Handle(protocol.Request{}); len(st.Totals) != 0 {
		t.Errorf("recorded after removal: %+v", st.Totals)
	}
	if st.Info == nil || st.Info.DiskTotal == 0 {
		t.Errorf("no overview: %+v", st.Info)
	}
}

// Without the agent: emergency off at the PC does every step, even if one fails.
func TestEmergencyOffWithoutAgent(t *testing.T) {
	root := t.TempDir()
	write := func(p, s string) {
		os.MkdirAll(filepath.Dir(filepath.Join(root, p)), 0o755)
		os.WriteFile(filepath.Join(root, p), []byte(s), 0o644)
	}
	write(agent.ConfigPath, `{"user":"mia"}`)
	rule := "/etc/polkit-1/rules.d/00-hearthguard.rules"
	write(rule, "x")
	var cmds []string
	run := func(n string, args ...string) error { cmds = append(cmds, n+" "+strings.Join(args, " ")); return nil }
	if err := agent.EmergencyOff(root, true, run, io.Discard); err != nil {
		t.Fatal(err)
	}
	_, e1 := os.Stat(filepath.Join(root, agent.OffPath))
	_, e2 := os.Stat(filepath.Join(root, rule))
	if e1 != nil || !os.IsNotExist(e2) || len(cmds) != 2 || cmds[0] != "usermod --expiredate  mia" {
		t.Fatalf("%v %v %q", e1, e2, cmds)
	}
	if err := agent.EmergencyOff(root, false, run, io.Discard); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Join(root, agent.OffPath)); !os.IsNotExist(err) {
		t.Fatal("still off")
	}
}

// Setup changes nothing if afterwards no admin could log in at the PC.
func TestSetupNeedsAdmin(t *testing.T) {
	me, _ := user.Current()
	root := t.TempDir()
	o := agent.SetupOptions{User: me.Username, Key: "ssh-ed25519 AAAA", Root: root}
	os.MkdirAll(filepath.Join(root, "etc"), 0o755)
	write := func(f, s string) { os.WriteFile(filepath.Join(root, "etc", f), []byte(s), 0o644) }
	write("passwd", "root:x:0:0::/root:/bin/bash\npapa:x:1000:1000::/home/papa:/bin/bash\n")
	write("group", "wheel:x:10:"+me.Username+",papa\n")
	write("shadow", "root:!:1::::::\npapa:!$6$x:1::::::\n") // both locked
	for _, sudo := range []string{"", "root", me.Username} {
		o.SudoUser = sudo
		if err := agent.Setup(o); err == nil {
			t.Fatalf("set up without a usable admin (sudo by %q)", sudo)
		}
	}
	if _, err := os.Stat(filepath.Join(root, agent.BinPath)); err == nil {
		t.Fatal("changed something anyway")
	}
	write("shadow", "root:!:1::::::\npapa:$6$x:1:::::1:\n") // expired
	if agent.Setup(o) == nil {
		t.Fatal("expired admin accepted")
	}
	write("shadow", "root:!:1::::::\npapa:$6$x:1::::::\n")
	o.SudoUser = ""
	if err := agent.Setup(o); err != nil {
		t.Fatal(err)
	}
}

// Pressing the emergency off cancels a planned shutdown; one ordered afterwards works.
func TestEmergencyOffAndShutdown(t *testing.T) {
	clk := agenttest.NewClock(time.Now())
	a, sys := agenttest.NewAgent(t, "dev", "", clk)
	d := rules(clk, protocol.ChildRules{LimitSeconds: 3600})
	soon := clk.Now().Add(5 * time.Minute)
	d.ShutdownAt = &soon
	a.Handle(protocol.Request{Seq: 1, DeviceID: "dev", Desired: d})
	on := true
	a.Handle(protocol.Request{DeviceID: "dev", EmergencyOff: &on})
	clk.Add(6 * time.Minute)
	a.Tick()
	if sys.Get().Poweroffs != 0 {
		t.Fatal("planned shutdown not cancelled")
	}
	later := clk.Now().Add(5 * time.Minute)
	d = rules(clk, protocol.ChildRules{LimitSeconds: 3600})
	d.ShutdownAt = &later
	a.Handle(protocol.Request{Seq: 2, DeviceID: "dev", Desired: d})
	bootAt := sys.BootAt
	a, sys = agenttest.NewAgent(t, "dev", a.StatePath, clk) // the agent restarts in between
	sys.Do(func(s *agenttest.Sys) { s.BootAt = bootAt })    // same boot, the uptime goes on
	clk.Add(5 * time.Minute)
	a.Tick()
	if sys.Get().Poweroffs != 1 {
		t.Fatal("new shutdown ignored")
	}
}

// A damaged state file locks at home as a precaution, but nobody in an office.
func TestDamagedState(t *testing.T) {
	for _, office := range []bool{true, false} {
		clk := agenttest.NewClock(time.Now())
		state := filepath.Join(t.TempDir(), "state.json")
		a, _ := agenttest.NewAgent(t, "dev", state, clk)
		a.Handle(protocol.Request{Seq: 1, DeviceID: "dev", Desired: rules(clk, protocol.ChildRules{Office: office, LimitSeconds: 3600})})
		os.WriteFile(state, []byte("{broken"), 0o600)
		b, sys := agenttest.NewAgent(t, "dev", state, clk)
		b.Tick()
		if sys.Get().Locked == office {
			t.Errorf("office %v: locked %v", office, sys.Get().Locked)
		}
	}
}

// Marker cannot be written: stop the agent for good, otherwise it would lock again. An
// expiry date set by somebody else stays.
func TestEmergencyOffWithoutMarker(t *testing.T) {
	root := t.TempDir()
	os.MkdirAll(filepath.Join(root, "etc/hearthguard"), 0o755)
	os.MkdirAll(filepath.Join(root, "var"), 0o755)
	os.WriteFile(filepath.Join(root, "var/lib"), nil, 0o644) // a file in the way
	os.WriteFile(filepath.Join(root, agent.ConfigPath), []byte(`{"user":"mia"}`), 0o644)
	os.WriteFile(filepath.Join(root, "etc/shadow"), []byte("mia:$6$x:1:0:99999:7::20819:\n"), 0o644)
	var cmds []string
	run := func(n string, args ...string) error { cmds = append(cmds, n+" "+strings.Join(args, " ")); return nil }
	if err := agent.EmergencyOff(root, true, run, io.Discard); err == nil {
		t.Fatal("error hidden")
	}
	all := strings.Join(cmds, "\n")
	if !strings.Contains(all, "systemctl stop") || strings.Contains(all, "restart") || strings.Contains(all, "usermod") {
		t.Fatalf("%q", cmds)
	}
	os.WriteFile(filepath.Join(root, "etc/shadow"), []byte("mia:$6$x:1:0:99999:7::1:\n"), 0o644)
	cmds = nil
	agent.EmergencyOff(root, true, run, io.Discard)
	if len(cmds) == 0 || cmds[0] != "usermod --expiredate  mia" {
		t.Fatalf("own lock not lifted: %q", cmds)
	}
}
