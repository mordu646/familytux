package agent_test

import (
	"bytes"
	"context"
	"fmt"
	"net"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/agent"
	"github.com/Woitzi/hearthguard/internal/agent/agenttest"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// TestPeersWithoutParent: two PCs of one child sync over real UDP – without the parent
// PC. Foreign keys and foreign devices do not count.
func TestPeersWithoutParent(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	day := "2026-03-10"
	pa, _ := agenttest.NewAgent(t, "pc-a", "", clk)
	pb, sysB := agenttest.NewAgent(t, "pc-b", "", clk)
	sysB.Do(func(s *agenttest.Sys) { s.Active = false })

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	// two "PCs" on 127.0.0.1 and 127.0.0.2 with the same port (as in the home network)
	connA, err := agent.ListenPeers("127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	port := connA.LocalAddr().(*net.UDPAddr).Port
	connB, err := agent.ListenPeers(fmt.Sprintf("127.0.0.2:%d", port))
	if err != nil {
		t.Skip("second loopback address not usable:", err)
	}
	go pa.ServePeers(ctx, connA)
	go pb.ServePeers(ctx, connB)

	key := bytes.Repeat([]byte{7}, 32)
	rules := protocol.ChildRules{LimitSeconds: 1800}
	setup := func(a *agent.Agent, other, host string) {
		a.Handle(want(clk, protocol.Desired{Rules: rules, GroupKey: key,
			Peers:     map[string]map[string]int{other: {}},
			PeerHosts: map[string][]string{other: {"root@" + host}}}))
	}
	setup(pa, "pc-b", "127.0.0.2")
	setup(pb, "pc-a", "127.0.0.1")

	waitRemaining := func(want int) {
		t.Helper()
		for range 200 {
			if pb.RemainingNow() == want {
				return
			}
			time.Sleep(10 * time.Millisecond)
		}
		t.Fatalf("left on pc-b %d, want %d", pb.RemainingNow(), want)
	}

	// played 20 minutes on pc-a → pc-b learns about it directly
	clk.Add(20 * time.Minute)
	pa.Tick()
	pa.SendPeers(connA, port, false)
	waitRemaining(600)

	// forged (wrong key) and foreign device: do not count; then a valid report as a
	// marker (local UDP arrives in order)
	send := func(k []byte, dev string, sec int) {
		pkt, err := protocol.SealReport(k, protocol.PeerReport{DeviceID: dev, Totals: map[string]int{day: sec}})
		if err != nil {
			t.Fatal(err)
		}
		connA.WriteToUDP(pkt, &net.UDPAddr{IP: net.IPv4(127, 0, 0, 2), Port: port})
	}
	send(bytes.Repeat([]byte{8}, 32), "pc-a", 1790)
	send(key, "pc-x", 1790)
	send(key, "pc-a", 1300)
	waitRemaining(500)
	send(key, "pc-a", 100) // old total: the highest one stays
	tomorrow, _ := protocol.SealReport(key, protocol.PeerReport{DeviceID: "pc-a", Totals: map[string]int{"2026-03-11": 1800}})
	connA.WriteToUDP(tomorrow, &net.UDPAddr{IP: net.IPv4(127, 0, 0, 2), Port: port}) // future day: does not count
	send(key, "pc-a", 1310)
	waitRemaining(490)

	// the child switches to pc-b: once the time left is used up it is logged out there
	sysB.Do(func(s *agenttest.Sys) { s.Active = true })
	clk.Add(10 * time.Minute)
	pb.Tick()
	if sysB.Get().Logouts == 0 {
		t.Fatal("pc-b did not count the time from pc-a")
	}

	// removed by the main PC: key forgotten, nothing is accepted any more
	pb.Handle(protocol.Request{Seq: time.Now().UnixMilli() + 1, Release: true})
	send(key, "pc-a", 1500)
	time.Sleep(50 * time.Millisecond)
	if pkt, hosts := pb.ReportForTest(port); pkt != nil || hosts != nil {
		t.Fatal("removed device keeps sending")
	}
}

// TestLockdownKillsUserFlatpaks: when locked down, self-installed Flatpaks are closed and
// the child is told; without lockdown they are not.
func TestLockdownKillsUserFlatpaks(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	a, sys := agenttest.NewAgent(t, "pc", "", clk)
	a.Cfg.Lockdown = true
	a.Handle(want(clk, protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 3600}}))
	sys.Do(func(s *agenttest.Sys) { s.Flatpaks = map[int]string{4711: "com.example.Game"} })
	a.CheckFlatpaksForTest()
	var killed []int
	sys.Do(func(s *agenttest.Sys) { killed = s.Killed })
	if len(killed) != 1 || killed[0] != 4711 {
		t.Fatalf("closed: %v", killed)
	}
	for i := 0; ; i++ { // notices run in the background
		if notes := sys.Get().Notes; len(notes) > 0 && notes[len(notes)-1] == "Program not allowed" {
			break
		} else if i == 100 {
			t.Fatalf("child not told: %v", notes)
		}
		time.Sleep(10 * time.Millisecond)
	}
	a.Handle(protocol.Request{Seq: time.Now().UnixMilli() + 1, Release: true})
	sys.Do(func(s *agenttest.Sys) {
		if s.Lockdown {
			t.Error("lockdown rule not deleted on removal")
		}
	})
	again := want(clk, protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 3600}})
	again.Seq = time.Now().UnixMilli() + 2 // after the release
	a.Handle(again)
	sys.Do(func(s *agenttest.Sys) {
		if !s.Lockdown {
			t.Error("lockdown rule not back after adding the device again")
		}
	})
}
