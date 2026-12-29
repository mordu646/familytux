package agent_test

import (
	"path/filepath"
	"testing"

	"github.com/Woitzi/hearthguard/internal/agent"
	"github.com/Woitzi/hearthguard/internal/agent/agenttest"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

func TestFilterFollowsTheRules(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	a, sys := newAgent(t, clk, filepath.Join(t.TempDir(), "state.json"))
	now := agent.SetFakeLimits(a)
	d := protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 600}, Filter: &protocol.Filter{Sites: protocol.FilterList{Mode: "block", List: []string{"a.de"}}}}
	st := a.Handle(want(clk, d))
	if now().Sites.Mode != "block" || len(st.Blocked) != 1 || st.Apps != nil || !a.HandleSession(agent.SessionRequest{}).Limits {
		t.Fatalf("%+v %+v", now(), st)
	}
	if st := a.Handle(protocol.Request{Apps: true}); len(st.Apps) != 1 {
		t.Fatal("no programs")
	}
	sys.Admin = true // an administrator is never limited
	a.Tick()
	if now().Sites.Mode != "" {
		t.Fatal("limits for an administrator")
	}
	sys.Admin = false
	a.Tick()
	if now().Sites.Mode != "block" {
		t.Fatal("limits do not come back")
	}
	a.Handle(protocol.Request{Release: true})
	if now().Sites.Mode != "" {
		t.Fatal("limits stay after the removal")
	}
}

func TestWatchOnlyWhenWanted(t *testing.T) {
	clk := agenttest.NewClock(at("2026-03-10", "15:00"))
	a, sys := newAgent(t, clk, filepath.Join(t.TempDir(), "state.json"))
	a.Detours = func(uint32) []protocol.Detour { return []protocol.Detour{{Kind: "vpn", Name: "tun0"}} }
	d := protocol.Desired{Rules: protocol.ChildRules{LimitSeconds: 600}}
	a.Handle(want(clk, d))
	sys.Active = true
	a.Tick()
	if st := a.Handle(protocol.Request{}); st.Detours != nil || a.HandleSession(agent.SessionRequest{}).Watch {
		t.Fatalf("%+v", st.Detours)
	}
	d.Watch = true
	a.Handle(want(clk, d))
	a.Tick()
	if st := a.Handle(protocol.Request{}); len(st.Detours) != 1 || st.Detours[0].At.IsZero() || !a.HandleSession(agent.SessionRequest{}).Watch {
		t.Fatalf("%+v", st.Detours)
	}
}
