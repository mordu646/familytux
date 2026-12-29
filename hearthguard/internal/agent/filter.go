package agent

import (
	"errors"
	"log"
	"os"
	"os/user"
	"path/filepath"
	"reflect"
	"slices"
	"strconv"
	"sync"
	"time"

	"github.com/Woitzi/hearthguard/internal/fsutil"
	"github.com/Woitzi/hearthguard/internal/i18n"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Websites and programs that are not open for the managed account (added by FamilyTux).
// sites.go looks after the websites, apps.go after the programs.

// Limiter applies the lists. None of its methods may take long: the agent holds its lock.
type Limiter interface {
	// Set: what applies right now. notify shows a message to the child.
	Set(f protocol.Filter, active bool, notify func(title, body string))
	Report() ([]protocol.Blocked, string)
	Apps() []protocol.App
}

// applyFilter passes on what applies, an emergency off or a removal lifts everything.
func (a *Agent) applyFilter() {
	if a.Limits == nil {
		return
	}
	var f protocol.Filter
	if a.st.Filter != nil && a.restricted() {
		f = *a.st.Filter
	}
	a.Limits.Set(f, a.active, a.notify)
}

const (
	appEvery     = 2 * time.Second
	menuEvery    = time.Minute      // new programs, and whether the kernel still has the rules
	sameAgain    = 10 * time.Minute // tell the child about the same thing at the earliest
	messageEvery = 20 * time.Second
	keepBlocked  = 60
	sameTry      = 20 * time.Second // a browser repeats a refused connection by itself
)

// limits is the real Limiter.
type limits struct {
	uid        uint32
	home, keep string // keep: GNOME's list from before
	sites      *sites
	wake       chan struct{}

	mu      sync.Mutex
	f       protocol.Filter
	active  bool
	notify  func(title, body string)
	err     string
	blocked []protocol.Blocked
	told    map[string]time.Time
	last    time.Time
}

// NewLimits starts the work in the background. Nil if the account does not exist.
func NewLimits(name, stateDir string) Limiter {
	u, err := user.Lookup(name)
	if err != nil {
		return nil
	}
	uid, _ := strconv.ParseUint(u.Uid, 10, 32)
	l := &limits{uid: uint32(uid), home: u.HomeDir, keep: filepath.Join(stateDir, "app-filter.json"), wake: make(chan struct{}, 1), told: map[string]time.Time{}}
	l.sites = &sites{uid: l.uid, by: func() string { l.mu.Lock(); defer l.mu.Unlock(); return l.f.By },
		blocked: func(host, word string, quiet bool) { l.refused("site", host, word, quiet) }}
	go l.run()
	return l
}

func (l *limits) Set(f protocol.Filter, active bool, notify func(title, body string)) {
	l.mu.Lock()
	changed := !reflect.DeepEqual(f, l.f) || active != l.active || l.notify == nil
	l.f, l.active, l.notify = f, active, notify
	l.mu.Unlock()
	if changed {
		select {
		case l.wake <- struct{}{}:
		default:
		}
	}
}

func (l *limits) Report() ([]protocol.Blocked, string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	return slices.Clone(l.blocked), l.err
}

func (l *limits) Apps() []protocol.App {
	apps := []protocol.App{}
	for _, a := range listApps("", l.home, i18n.Lang()) {
		if len(apps) < 400 {
			apps = append(apps, protocol.App{ID: a.id, Name: a.name})
		}
	}
	return apps
}

// refused notes something for the parents and tells the child, but not all the time.
func (l *limits) refused(kind, name, word string, quiet bool) {
	now := time.Now()
	l.mu.Lock()
	defer l.mu.Unlock()
	b := protocol.Blocked{Kind: kind, Name: name}
	if i := slices.IndexFunc(l.blocked, func(b protocol.Blocked) bool { return b.Kind == kind && b.Name == name }); i >= 0 {
		b = l.blocked[i]
		l.blocked = slices.Delete(l.blocked, i, i+1)
	}
	b.Count++
	b.Word = word
	if !quiet && now.Sub(b.Last) >= sameTry {
		b.Tries++
	}
	b.Last = now.Truncate(time.Second)
	l.blocked = slices.Insert(l.blocked, 0, b)
	l.blocked = l.blocked[:min(len(l.blocked), keepBlocked)]
	if quiet || l.notify == nil || now.Sub(l.told[kind+name]) < sameAgain && kind == "site" || now.Sub(l.last) < messageEvery && kind == "site" || now.Sub(l.told[kind+name]) < 5*time.Second {
		return
	}
	if len(l.told) > 1000 {
		clear(l.told)
	}
	l.told[kind+name], l.last = now, now
	go l.notify(i18n.T("Not open for you"), blockedText(name, l.f.By))
}

// run does everything that may take a while.
func (l *limits) run() {
	var done protocol.Filter
	var closed []app // programs that are not open
	var shell *appFilter
	asked := map[int]bool{}
	var checked time.Time
	first := true
	for {
		l.mu.Lock()
		f, active := l.f, l.active
		ready := l.notify != nil
		l.mu.Unlock()
		wait := menuEvery
		if ready {
			fresh := time.Since(checked) >= menuEvery
			if first || !reflect.DeepEqual(f.Sites, done.Sites) || l.failed() {
				l.report(l.sites.set(f.Sites))
			} else if fresh && f.Sites.On() {
				l.report(l.sites.check())
			}
			if first || fresh || !reflect.DeepEqual(f.Apps, done.Apps) {
				closed = blockedApps(f.Apps, listApps("", l.home, i18n.Lang()))
				if want := shellFilter(closed); f.Apps.Mode == "" {
					logErr("Parental controls of GNOME", l.restoreShell())
					shell = nil
				} else if shell == nil || !reflect.DeepEqual(*shell, want) {
					if err := l.setShell(want); err != nil {
						log.Printf("Parental controls of GNOME: %v", err) // e.g. not installed – the agent closes the programs itself
					}
					shell = &want
				}
				checked = time.Now()
			}
			done, first = f, false
			if len(closed) > 0 && active {
				wait = appEvery
				for _, name := range closeApps("/proc", l.uid, closed, asked) {
					l.refused("app", name, "", false)
				}
			}
		}
		select {
		case <-l.wake:
		case <-time.After(wait):
		}
	}
}

func (l *limits) failed() bool { l.mu.Lock(); defer l.mu.Unlock(); return l.err != "" }

func (l *limits) report(err error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	text := ""
	if err != nil {
		text = err.Error()
	}
	if text != l.err && text != "" {
		log.Printf("Websites: %s", text)
	}
	l.err = text
}

// setShell keeps the list that somebody made in GNOME before and adds ours.
func (l *limits) setShell(f appFilter) error {
	var before appFilter
	if err := fsutil.ReadJSON(l.keep, &before); errors.Is(err, os.ErrNotExist) {
		if before, err = readShellFilter(l.uid); err != nil {
			return err
		}
		if err := fsutil.WriteJSON(l.keep, before); err != nil {
			return err
		}
	} else if err != nil {
		return err
	}
	if before.Allow {
		// A list of allowed programs already hides all others, only ours are taken out of it.
		f = appFilter{Allow: true, List: slices.DeleteFunc(slices.Clone(before.List), func(s string) bool { return slices.Contains(f.List, s) })}
	} else {
		f.List = append(slices.Clone(f.List), before.List...)
		slices.Sort(f.List)
		f.List = slices.Compact(f.List)
	}
	return writeShellFilter(l.uid, f)
}

func (l *limits) restoreShell() error {
	var before appFilter
	if err := fsutil.ReadJSON(l.keep, &before); err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return nil // never changed
		}
		return err
	}
	if err := writeShellFilter(l.uid, before); err != nil {
		return err
	}
	return os.Remove(l.keep)
}

// liftLimits is part of Uninstall: the agent does not run any more.
func liftLimits(name string) error {
	err := nftRemove()
	if u, e := user.Lookup(name); e == nil {
		uid, _ := strconv.ParseUint(u.Uid, 10, 32)
		err = errors.Join(err, (&limits{uid: uint32(uid), keep: filepath.Join(stateDir, "app-filter.json")}).restoreShell())
	}
	return err
}
