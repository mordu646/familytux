package agent

import (
	"context"
	"encoding/json"
	"fmt"
	"hash/fnv"
	"slices"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Waiting (added by FamilyTux): whoever wants to know at once when something changes sends the
// last Rev along and gets the answer only when it differs or the time is up.

// revision: identifies everything except the counters and clocks, which change all the time.
func (a *Agent) revision() string {
	var logout int64
	if !a.logoutAt.IsZero() {
		logout = a.logoutAt.Unix()
	}
	// What the parents should hear about at once: a keyword, or the third try.
	var noticed []string
	var trouble string
	if a.Limits != nil {
		var list []protocol.Blocked
		list, trouble = a.Limits.Report()
		for _, b := range list {
			if b.Tries >= 3 || b.Word != "" && b.Tries > 0 {
				noticed = append(noticed, b.Kind+b.Name)
			}
		}
		slices.Sort(noticed)
	}
	b, _ := json.Marshal([]any{a.st.Configured, a.st.Rules, a.st.Bonus, a.st.BlockedDay, a.st.Pin, a.st.Filter, a.st.Ask,
		a.st.Locked, a.st.ShutdownAt, a.active, a.childAdm, a.off(), logout, a.call, a.st.Watch, a.detours, noticed, trouble})
	h := fnv.New64a()
	h.Write(b)
	return fmt.Sprintf("%016x", h.Sum64())
}

// announce wakes those who wait if something has changed. Call it with a.mu held.
func (a *Agent) announce() {
	rev := a.revision()
	if rev == a.rev && a.changed != nil {
		return
	}
	if a.changed != nil {
		close(a.changed)
	}
	a.rev, a.changed = rev, make(chan struct{})
}

// waitFor returns when the state is no longer rev, after the given seconds, or with ctx.
func (a *Agent) waitFor(ctx context.Context, rev string, seconds int) {
	if seconds <= 0 || rev == "" {
		return
	}
	end := time.NewTimer(time.Duration(min(seconds, protocol.MaxWait)) * time.Second)
	defer end.Stop()
	for {
		a.mu.Lock()
		a.announce()
		now, changed := a.rev, a.changed
		a.mu.Unlock()
		if now != rev {
			return
		}
		select {
		case <-changed:
		case <-end.C:
			return
		case <-ctx.Done():
			return
		}
	}
}

// pause: how long until the next check. Shorter than the interval when the time runs out
// before, so that the session ends when it was announced.
func (a *Agent) pause() time.Duration {
	a.mu.Lock()
	defer a.mu.Unlock()
	d := a.Interval
	if !a.active || !a.restricted() {
		return d
	}
	local := a.clock(a.Now())
	if !a.logoutAt.IsZero() {
		d = min(d, a.logoutAt.Sub(local))
	} else if rem := a.remaining(local); rem > 0 {
		d = min(d, time.Duration(rem)*time.Second)
	}
	return max(d, time.Second)
}
