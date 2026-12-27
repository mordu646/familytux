package agent_test

import (
	"context"
	"encoding/json"
	"net"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/agent"
	"github.com/Woitzi/hearthguard/internal/agent/agenttest"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

func TestSessionAsk(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	state := filepath.Join(t.TempDir(), "state.json")
	a, _ := newAgent(t, clk, state)
	if st := a.HandleSession(agent.SessionRequest{Ask: 30}); st.Rules || st.Ask != nil {
		t.Fatalf("not set up yet: %+v", st)
	}
	a.Handle(want(clk, protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 3600}}))
	st := a.HandleSession(agent.SessionRequest{Ask: 30})
	if !st.Rules || st.Remaining != 3600 || st.Allowed != 3600 || st.Ask == nil || st.Ask.Minutes != 30 {
		t.Fatalf("ask: %+v", st)
	}
	if a.RemainingNow() != 3600 {
		t.Fatal("asking alone must not give time")
	}
	if st := a.HandleSession(agent.SessionRequest{Ask: 60}); st.Error == "" || st.Ask.Minutes != 30 {
		t.Fatalf("second question while one is open: %+v", st)
	}
	// survives a restart and reaches the main app
	a, _ = newAgent(t, clk, state)
	ask := a.Handle(protocol.Request{DeviceID: "dev"}).Ask
	if ask == nil || ask.Minutes != 30 {
		t.Fatalf("main app sees %+v", ask)
	}
	// an answer to a different question does nothing
	a.Handle(protocol.Request{DeviceID: "dev", AnswerAsk: &protocol.AskAnswer{At: ask.At.Add(time.Second), Granted: true}})
	if a.Handle(protocol.Request{}).Ask == nil {
		t.Fatal("answered by the wrong answer")
	}
	req := want(clk, protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 3600}, Bonus: map[string]int{"2026-03-10": 1800}})
	req.DeviceID, req.AnswerAsk = "dev", &protocol.AskAnswer{At: ask.At, Granted: true}
	if st := a.Handle(req); st.Ask != nil {
		t.Fatalf("still open: %+v", st.Ask)
	}
	if st := a.HandleSession(agent.SessionRequest{}); st.Ask.Answer != "yes" || st.Remaining != 5400 {
		t.Fatalf("after yes: %+v", st)
	}
	if st := a.HandleSession(agent.SessionRequest{Ask: 30}); st.Error == "" {
		t.Fatal("asked again at once")
	}
	clk.Add(11 * time.Minute)
	for _, m := range []int{-30, 4, 121} {
		if st := a.HandleSession(agent.SessionRequest{Ask: m}); st.Error == "" {
			t.Fatalf("%d minutes accepted", m)
		}
	}
	if st := a.HandleSession(agent.SessionRequest{Ask: 30}); st.Error != "" || st.Ask.Answer != "" {
		t.Fatalf("later: %+v", st)
	}
	clk.Set(at("2026-03-11", "10:00"))
	if a.Handle(protocol.Request{}).Ask != nil || a.HandleSession(agent.SessionRequest{}).Ask != nil {
		t.Fatal("yesterday's question is still there")
	}
}

func TestSessionSocket(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	a, _ := newAgent(t, clk, "")
	path := filepath.Join(t.TempDir(), "s", "agent.sock")
	ln, err := a.ListenSession(path)
	if err != nil {
		t.Fatal(err)
	}
	ctx, stop := context.WithCancel(context.Background())
	defer stop()
	go a.ServeSession(ctx, ln)
	if fi, err := os.Stat(path); err != nil || fi.Mode().Perm() != 0o600 {
		t.Fatalf("socket: %v %v", fi, err)
	}
	for range 10 { // more than may be open at once, one after the other
		conn, err := net.Dial("unix", path)
		if err != nil {
			t.Fatal(err)
		}
		// fields of the control socket mean nothing here
		conn.Write([]byte(`{"emergency_off":true,"device_id":"dev","release":true}` + "\n"))
		var st agent.SessionStatus
		if err := json.NewDecoder(conn).Decode(&st); err != nil || st.Error != "" {
			t.Fatal(st, err)
		}
		conn.Close()
	}
	if a.Handle(protocol.Request{}).EmergencyOff {
		t.Fatal("the child switched on the emergency off")
	}
}
