package agent_test

import (
	"crypto/pbkdf2"
	"crypto/sha256"
	"path/filepath"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/agent"
	"github.com/Woitzi/hearthguard/internal/agent/agenttest"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

func pinHash(pin string) *protocol.PinHash {
	salt := []byte("0123456789abcdef")
	key, _ := pbkdf2.Key(sha256.New, pin, salt, 1000, sha256.Size)
	return &protocol.PinHash{Salt: salt, Hash: key, Rounds: 1000}
}

func TestPinExtendsLimit(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	state := filepath.Join(t.TempDir(), "state.json")
	a, sys := newAgent(t, clk, state)
	d := protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 600}, Pin: pinHash("4711")}
	if !a.Handle(want(clk, d)).PinSet {
		t.Fatal("PIN has not arrived")
	}
	clk.Add(10 * time.Minute)
	a.Tick()
	if s := sys.Get(); s.Logouts != 0 || !s.Locked {
		t.Fatalf("time is up: locked, but still waiting for the PIN: %+v", s)
	}
	if st := a.HandleSession(agent.SessionRequest{}); st.Logout == nil || !st.Pin {
		t.Fatalf("%+v", st)
	}
	clk.Add(time.Minute)
	st := a.HandleSession(agent.SessionRequest{Pin: "4711"})
	if st.Error != "" || st.Remaining != 900 || st.Logout != nil || sys.Get().Locked {
		t.Fatalf("PIN: %+v %+v", st, sys.Get())
	}
	// the main app's next message does not take it away, a restart neither
	a, sys = newAgent(t, clk, state)
	got := a.Handle(want(clk, d))
	if a.RemainingNow() != 900 || got.PinBonus["2026-03-10"] != 960 || len(got.PinUsed) != 1 {
		t.Fatalf("%d %+v", a.RemainingNow(), got)
	}
	clk.Add(15 * time.Minute)
	a.Tick()
	clk.Add(2 * time.Minute)
	a.Tick()
	if sys.Get().Logouts != 1 {
		t.Fatal("not logged out after the wait")
	}
	// logging in again does not start a new wait
	sys.Do(func(s *agenttest.Sys) { s.Active = true })
	a.Tick()
	if sys.Get().Logouts != 2 {
		t.Fatal("a new session must not get time")
	}
}

func TestPinExtendsWindow(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "19:58"))
	a, sys := newAgent(t, clk, "")
	a.Handle(want(clk, protocol.Desired{Pin: pinHash("4711"),
		Rules: protocol.ChildRules{LimitSeconds: 7200, From: "08:00", Until: "20:00"}}))
	if st := a.HandleSession(agent.SessionRequest{Pin: "4711"}); st.Remaining != 17*60 {
		t.Fatalf("%+v", st)
	}
	clk.Add(10 * time.Minute)
	a.Tick()
	if a.RemainingNow() != 7*60 || sys.Get().Locked {
		t.Fatal("window not extended")
	}
	clk.Add(7 * time.Minute)
	a.Tick()
	if a.RemainingNow() != 0 || !sys.Get().Locked {
		t.Fatal("extension has no end")
	}
}

func TestPinWrong(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	a, _ := newAgent(t, clk, "")
	rules := protocol.ChildRules{LimitSeconds: 3600}
	a.Handle(want(clk, protocol.Desired{Rules: rules}))
	if st := a.HandleSession(agent.SessionRequest{Pin: "0000"}); st.Error != "no pin" || st.Pin {
		t.Fatalf("%+v", st)
	}
	clk.Add(time.Second)
	a.Handle(want(clk, protocol.Desired{Rules: rules, Pin: pinHash("4711")}))
	for range 3 {
		if st := a.HandleSession(agent.SessionRequest{Pin: "0000"}); st.Error != "pin" || st.Remaining > 3600 {
			t.Fatalf("%+v", st)
		}
	}
	if st := a.HandleSession(agent.SessionRequest{Pin: "4711"}); st.Error != "pin wait" || st.PinFrom == nil {
		t.Fatalf("no pause after three wrong ones: %+v", st)
	}
	clk.Add(61 * time.Second)
	if st := a.HandleSession(agent.SessionRequest{Pin: "4711"}); st.Error != "" || st.Remaining <= 3600 {
		t.Fatalf("%+v", st)
	}
	// "Lock now" stays, and without a PIN nothing works
	a.Handle(want(clk, protocol.Desired{Rules: rules, Pin: pinHash("4711"), BlockedDay: "2026-03-10"}))
	if st := a.HandleSession(agent.SessionRequest{Pin: "4711"}); st.Error != "locked" || st.Remaining != 0 {
		t.Fatalf("%+v", st)
	}
}
