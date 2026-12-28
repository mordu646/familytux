package agent_test

import (
	"path/filepath"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/agent"
	"github.com/Woitzi/hearthguard/internal/agent/agenttest"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

func TestCall(t *testing.T) {
	a, _ := newAgent(t, agenttest.NewClock(at("2026-03-10", "15:00")), filepath.Join(t.TempDir(), "state.json"))
	rev := a.Handle(protocol.Request{}).Rev
	if st := a.HandleSession(agent.SessionRequest{Call: "start"}); st.Call == nil || st.Call.Answer != "" {
		t.Fatalf("not calling: %+v", st) // also without time rules
	}
	st := a.Handle(protocol.Request{DeviceID: "dev"})
	if st.Call == nil || st.Rev == rev {
		t.Fatalf("call did not arrive: %+v", st)
	}
	// a second click does not start a new one
	if again := a.HandleSession(agent.SessionRequest{Call: "start"}); !again.Call.At.Equal(st.Call.At) {
		t.Fatal("called twice")
	}
	a.Handle(protocol.Request{DeviceID: "dev", AnswerCall: &protocol.AskAnswer{At: st.Call.At.Add(time.Second), Granted: true}})
	if a.Handle(protocol.Request{}).Call == nil {
		t.Fatal("answered a different call")
	}
	if st := a.Handle(protocol.Request{DeviceID: "dev", AnswerCall: &protocol.AskAnswer{At: st.Call.At, Granted: true}}); st.Call != nil {
		t.Fatal("still open")
	}
	if st := a.HandleSession(agent.SessionRequest{}); st.Call == nil || st.Call.Answer != "yes" {
		t.Fatalf("child does not see the answer: %+v", st)
	}
	if st := a.HandleSession(agent.SessionRequest{Call: "stop"}); st.Call != nil {
		t.Fatal("still there after hanging up")
	}
}
