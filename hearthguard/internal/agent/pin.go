package agent

import (
	"crypto/pbkdf2"
	"crypto/sha256"
	"crypto/subtle"
	"log"
	"time"

	"github.com/Woitzi/hearthguard/internal/i18n"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// PIN (added by FamilyTux): a second parent at the child's PC can give more time without the
// main PC. The main app sends only a salted hash; it is kept in the root-only state file, and
// the PIN is checked here, never in the child's window.

const (
	pinGrant = 15 * time.Minute
	// pinWait: how long the session stays open after the time is up, so that somebody can
	// still type the PIN. The account is locked during that time already.
	pinWait   = 2 * time.Minute
	pinFree   = 3 // wrong attempts without a pause
	pinRounds = 2_000_000
	pinUses   = 10 // how many extensions are remembered for the main app
)

// pinPause: after the third, fourth … wrong attempt.
var pinPause = []time.Duration{time.Minute, 5 * time.Minute, 15 * time.Minute, time.Hour}

// PinState is part of State.
type PinState struct {
	Hash  *protocol.PinHash `json:"hash,omitempty"`
	Bonus map[string]int    `json:"bonus,omitempty"` // day → extra seconds given by PIN
	Until time.Time         `json:"until,omitzero"`  // the time window does not apply until then
	Used  []time.Time       `json:"used,omitempty"`
	Wrong int               `json:"wrong,omitempty"` // attempts since the last correct one
	Next  time.Time         `json:"next,omitzero"`   // no attempt before
}

// setPin takes over the hash from the main app; nil removes the PIN. Time already given stays.
func (a *Agent) setPin(h *protocol.PinHash) {
	if h != nil && (len(h.Salt) < 8 || len(h.Hash) != sha256.Size || h.Rounds < 1 || h.Rounds > pinRounds) {
		log.Printf("PIN refused: invalid hash")
		h = nil
	}
	p := &a.st.Pin
	if old := p.Hash; old == nil || h == nil || string(old.Hash) != string(h.Hash) {
		p.Wrong, p.Next = 0, time.Time{} // a new PIN starts afresh
	}
	p.Hash = h
}

// usePin checks the PIN and extends the time. The result is an error code for the window.
func (a *Agent) usePin(pin string, local time.Time) string {
	p, today := &a.st.Pin, protocol.Day(local)
	switch {
	case p.Hash == nil:
		return "no pin"
	case local.Before(p.Next):
		return "pin wait"
	case a.st.BlockedDay == today:
		return "locked" // "Lock now" is a decision of its own, only the main app lifts it
	}
	key, err := pbkdf2.Key(sha256.New, pin, p.Hash.Salt, p.Hash.Rounds, sha256.Size)
	if err != nil || subtle.ConstantTimeCompare(key, p.Hash.Hash) != 1 {
		if p.Wrong++; p.Wrong >= pinFree {
			p.Next = local.Add(pinPause[min(p.Wrong-pinFree, len(pinPause)-1)])
		}
		log.Printf("Wrong PIN, attempt %d", p.Wrong)
		return "pin"
	}
	target := a.remaining(local) + int(pinGrant/time.Second)
	if left := a.st.Rules.LimitSeconds + a.bonus(today) - a.used(today); left < target {
		if p.Bonus == nil {
			p.Bonus = map[string]int{}
		}
		p.Bonus[today] += target - left
	}
	if w := protocol.WindowRemaining(a.st.Rules.From, a.st.Rules.Until, local); w >= 0 && w < target {
		p.Until = local.Add(time.Duration(target) * time.Second)
	}
	p.Wrong, p.Next = 0, time.Time{}
	p.Used = append(p.Used, local.UTC().Truncate(time.Second))
	p.Used = p.Used[max(0, len(p.Used)-pinUses):]
	if ask := a.todaysAsk(local); ask != nil && ask.Answer == "" {
		answered := *ask
		answered.Answer = "yes"
		a.st.Ask = &answered
	}
	log.Printf("Extended by PIN")
	a.notify(i18n.T("You get more time"), i18n.T("15 more minutes, confirmed by PIN."))
	return ""
}

// bonus: extra seconds from the main app and by PIN.
func (a *Agent) bonus(day string) int { return a.st.Bonus[day] + a.st.Pin.Bonus[day] }

// waitForPin: the time is up, but the PIN may still be typed. False = log out now.
func (a *Agent) waitForPin(local time.Time) bool {
	if a.st.Pin.Hash == nil || a.st.BlockedDay == protocol.Day(local) {
		return false
	}
	if a.logoutAt.IsZero() {
		if !a.hadTime {
			return false // logged in without any time left, there is nothing to extend
		}
		a.logoutAt = local.Add(pinWait)
		a.notify(i18n.T("Time is up"), i18n.T("You will be logged out in 2 minutes. Your parents can extend the time with the PIN."))
	}
	return local.Before(a.logoutAt)
}
