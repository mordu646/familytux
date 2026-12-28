package agent

import (
	"log"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Calling (added by FamilyTux): the child rings at the main PC. The agent only passes on that
// somebody is calling and what the answer is. Picture and sound never come here.

// callRings: how long a call rings when nobody answers.
const callRings = 60 * time.Second

// currentCall: the child's call, unless it rang out. An answered one stays visible just as long.
func (a *Agent) currentCall(now time.Time) *protocol.Call {
	if c := a.call; c != nil && now.Sub(c.At).Abs() < callRings {
		copied := *c
		return &copied
	}
	return nil
}

// sessionCall: the child starts a call or gives up.
func (a *Agent) sessionCall(what string, now time.Time) {
	switch c := a.currentCall(now); {
	case what == "start" && (c == nil || c.Answer != ""):
		a.call = &protocol.Call{At: now.UTC().Truncate(time.Millisecond)}
		log.Printf("%s is calling", a.Cfg.User)
	case what == "stop":
		a.call = nil
	}
}

// openCall: a call still waiting for an answer, for the main app.
func (a *Agent) openCall(now time.Time) *protocol.Call {
	if c := a.currentCall(now); c != nil && c.Answer == "" {
		return c
	}
	return nil
}

func (a *Agent) answerCall(ans *protocol.AskAnswer, now time.Time) {
	c := a.openCall(now)
	if c == nil || !c.At.Equal(ans.At) {
		return // gave up, or answered already
	}
	if c.Answer = "no"; ans.Granted {
		c.Answer = "yes"
	}
	a.call = c
}
