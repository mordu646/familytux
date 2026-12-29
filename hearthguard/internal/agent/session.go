package agent

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net"
	"os"
	"path/filepath"
	"time"

	"github.com/Woitzi/hearthguard/internal/i18n"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Session path (added by FamilyTux): a second Unix socket that belongs to the managed
// account. Through it the child can see the time left and ask for more – nothing else.
// The only way to more time without the main PC is the PIN (pin.go). Rules, locks and the control socket stay out of reach: whoever asks still needs a parent
// to say yes.

// SessionSocket is outside of /run/hearthguard, which only root may enter.
const SessionSocket = "/run/hearthguard-session/agent.sock"

const (
	maxSessionRequest = 1 << 10
	sessionConns      = 8                // at the same time; more have to wait
	askAgain          = 10 * time.Minute // at the earliest after the last question
)

// SessionStatus is what the child gets to see.
type SessionStatus struct {
	Error string `json:"error,omitempty"`
	Rev   string `json:"rev,omitempty"` // see wait.go
	// Rules: time rules apply right now (false = emergency off, office, not set up).
	Rules     bool   `json:"rules"`
	Remaining int    `json:"remaining"` // seconds
	Used      int    `json:"used"`
	Allowed   int    `json:"allowed"`
	From      string `json:"from,omitempty"`
	Until     string `json:"until,omitempty"`
	// Ask: today's last question; AskFrom: when the next one is possible.
	Ask     *protocol.Ask `json:"ask,omitempty"`
	AskFrom *time.Time    `json:"ask_from,omitempty"`
	// Pin: a PIN can extend the time; PinFrom: after wrong attempts, when to try again.
	Pin     bool       `json:"pin,omitempty"`
	PinFrom *time.Time `json:"pin_from,omitempty"`
	// Logout: the time is up, the session ends then unless the PIN is typed.
	Logout *time.Time `json:"logout,omitempty"`
	// Limits: some websites or programs are not open.
	Limits bool `json:"limits,omitempty"`
	// Watch: repeated attempts, a VPN and Tor are reported to the parents.
	Watch bool `json:"watch,omitempty"`
	// Call: the child's own call and the answer to it.
	Call *protocol.Call `json:"call,omitempty"`
}

// SessionRequest: minutes the child asks for (0 = only show the state).
type SessionRequest struct {
	Ask int `json:"ask"`
	// Pin typed by a parent: 15 more minutes if it is right.
	Pin string `json:"pin,omitempty"`
	// Call: "start" rings at the main PC, "stop" gives up.
	Call string `json:"call,omitempty"`
	// Wait, Rev: like in protocol.Request.
	Wait int    `json:"wait,omitempty"`
	Rev  string `json:"rev,omitempty"`
}

// ListenSession opens the socket for the managed account. The folder belongs to root, so
// the child cannot put a socket of its own there.
func (a *Agent) ListenSession(path string) (net.Listener, error) {
	dir := filepath.Dir(path)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, err
	}
	if err := os.Chmod(dir, 0o755); err != nil { // whatever the umask says
		return nil, err
	}
	if err := os.Remove(path); err != nil && !errors.Is(err, os.ErrNotExist) {
		return nil, err
	}
	ln, err := net.Listen("unix", path)
	if err != nil {
		return nil, err
	}
	err = os.Chmod(path, 0o600)
	if err == nil && os.Geteuid() == 0 {
		err = os.Chown(path, int(a.uid), -1)
	}
	if err != nil {
		ln.Close()
		return nil, err
	}
	return ln, nil
}

// ServeSession answers the child until ctx ends.
func (a *Agent) ServeSession(ctx context.Context, ln net.Listener) {
	go func() { <-ctx.Done(); ln.Close() }()
	free := make(chan struct{}, sessionConns)
	for {
		free <- struct{}{}
		conn, err := ln.Accept()
		if err != nil {
			if ctx.Err() == nil {
				log.Printf("Session socket: %v", err)
			}
			return
		}
		go func() {
			defer func() { conn.Close(); <-free }()
			conn.SetDeadline(time.Now().Add(connTimeout))
			var req SessionRequest
			if err := json.NewDecoder(io.LimitReader(conn, maxSessionRequest)).Decode(&req); err != nil {
				json.NewEncoder(conn).Encode(SessionStatus{Error: i18n.T("invalid command: ") + err.Error()})
				return
			}
			if req.Wait > 0 {
				a.waitFor(ctx, req.Rev, req.Wait)
				conn.SetDeadline(time.Now().Add(connTimeout))
			}
			json.NewEncoder(conn).Encode(a.HandleSession(req))
		}()
	}
}

// HandleSession notes a question and answers with the time left.
func (a *Agent) HandleSession(req SessionRequest) (st SessionStatus) {
	a.mu.Lock()
	defer a.mu.Unlock()
	now := a.Now()
	a.measure(now)
	local := a.clock(now)
	today := protocol.Day(local)
	st = SessionStatus{Rules: a.restricted() && !a.st.Rules.Office}
	if req.Call != "" {
		a.sessionCall(req.Call, now)
	}
	st.Call = a.currentCall(now)
	if f := a.st.Filter; f != nil && a.restricted() {
		st.Limits = f.Sites.On() || f.Apps.Mode != ""
	}
	st.Watch = a.st.Watch && a.restricted()
	defer func() { a.announce(); st.Rev = a.rev }()
	if !st.Rules {
		return st
	}
	if req.Ask != 0 {
		switch last := a.todaysAsk(local); {
		case req.Ask < 5 || req.Ask > 120:
			st.Error = "minutes"
		case last != nil && (last.Answer == "" || local.Before(last.At.Add(askAgain))):
			st.Error = "too soon"
		default:
			a.st.Ask = &protocol.Ask{At: local.UTC().Truncate(time.Second), Minutes: req.Ask}
			log.Printf("%s asks for %d more minutes", a.Cfg.User, req.Ask)
		}
	}
	if req.Pin != "" {
		if st.Error = a.usePin(req.Pin, local); st.Error == "" {
			a.enforce(now) // unlocks at once
		}
	}
	if p := &a.st.Pin; p.Hash != nil {
		st.Pin = true
		if next := p.Next; local.Before(next) {
			st.PinFrom = &next
		}
	}
	if at := a.logoutAt; !at.IsZero() {
		st.Logout = &at
	}
	st.Remaining, st.Used = a.remaining(local), a.used(today)
	st.Allowed = max(a.st.Rules.LimitSeconds+a.bonus(today), 0)
	st.From, st.Until = a.st.Rules.From, a.st.Rules.Until
	if ask := a.todaysAsk(local); ask != nil {
		copied, from := *ask, ask.At.Add(askAgain)
		st.Ask, st.AskFrom = &copied, &from
	}
	a.save(false)
	return st
}

// todaysAsk: the last question, unless it is from another day.
func (a *Agent) todaysAsk(local time.Time) *protocol.Ask {
	if a.st.Ask == nil || protocol.Day(a.st.Ask.At.In(a.loc)) != protocol.Day(local) {
		return nil
	}
	return a.st.Ask
}

// openAsk: a question still waiting for an answer, for the main app.
func (a *Agent) openAsk(now time.Time) *protocol.Ask {
	if ask := a.todaysAsk(a.clock(now)); ask != nil && ask.Answer == "" && a.restricted() {
		copied := *ask
		return &copied
	}
	return nil
}

// answerAsk: the parent has decided. Extra time itself arrives as a bonus.
func (a *Agent) answerAsk(ans *protocol.AskAnswer) {
	ask := a.st.Ask
	if ask == nil || ask.Answer != "" || !ask.At.Equal(ans.At) {
		return // answered already, perhaps by another parent
	}
	next := *ask
	if next.Answer = "no"; ans.Granted {
		next.Answer = "yes"
	}
	a.st.Ask = &next
	if ans.Granted {
		a.notify(i18n.T("You get more time"), i18n.T("Your parents said yes."))
	} else {
		a.notify(i18n.T("Not this time"), i18n.T("Your parents said no to more time."))
	}
}

// removeSession is part of Uninstall.
func removeSession(path func(string) string) error {
	return os.RemoveAll(filepath.Dir(path(SessionSocket)))
}
