package agent_test

import (
	"context"
	"encoding/json"
	"net"
	"path/filepath"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/agent"
	"github.com/Woitzi/hearthguard/internal/agent/agenttest"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// A question reaches the waiting main app at once, and the answer the waiting child.
func TestWait(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	dir := t.TempDir()
	a, _ := newAgent(t, clk, filepath.Join(dir, "state.json"))
	ln, err := agent.Listen(filepath.Join(dir, "agent.sock"))
	if err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go a.Serve(ctx, ln)
	ask := func(req protocol.Request) protocol.Status {
		conn, err := net.Dial("unix", ln.Addr().String())
		if err != nil {
			t.Error(err)
			return protocol.Status{}
		}
		defer conn.Close()
		json.NewEncoder(conn).Encode(req)
		var st protocol.Status
		json.NewDecoder(conn).Decode(&st)
		return st
	}
	rules := want(clk, protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 3600}})
	rev := ask(rules).Rev
	if again := ask(protocol.Request{}).Rev; rev == "" || again != rev {
		t.Fatalf("nothing has changed: %q %q", rev, again)
	}
	clk.Add(5 * time.Second)
	a.Tick()
	if ask(protocol.Request{}).Rev != rev {
		t.Fatal("counted time alone must not wake anybody")
	}
	begin, answer := time.Now(), make(chan protocol.Status)
	go func() { answer <- ask(protocol.Request{Wait: 30, Rev: rev}) }()
	select {
	case <-answer:
		t.Fatal("answered although nothing has changed")
	case <-time.After(200 * time.Millisecond):
	}
	a.HandleSession(agent.SessionRequest{Ask: 15})
	if st := <-answer; st.Ask == nil || st.Rev == rev || time.Since(begin) > 5*time.Second {
		t.Fatalf("question: %+v after %v", st, time.Since(begin))
	}
	if st := ask(protocol.Request{Wait: 1, Rev: ask(protocol.Request{}).Rev}); st.DeviceID == "" {
		t.Fatal("no answer after the waiting time")
	}
}

// The session ends when it was announced, not up to one interval later.
func TestLogoutOnTime(t *testing.T) {
	a, sys := newAgent(t, agenttest.NewClock(at("2026-03-10", "15:00")), filepath.Join(t.TempDir(), "state.json"))
	clk := sys.Clk
	a.Now = func() time.Time { return clk.Now() }
	a.Handle(want(clk, protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 1}}))
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan struct{})
	defer func() { // Run may still be saving into the test's directory
		cancel()
		<-done
	}()
	go func() {
		for ctx.Err() == nil {
			time.Sleep(20 * time.Millisecond)
			clk.Add(20 * time.Millisecond)
		}
	}()
	go func() {
		a.Run(ctx) // checks every 15 seconds otherwise
		close(done)
	}()
	for begin := time.Now(); sys.SessionActive(0); time.Sleep(20 * time.Millisecond) {
		if time.Since(begin) > 6*time.Second {
			t.Fatal("not logged out in time")
		}
	}
}
