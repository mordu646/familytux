// Package agenttest: test clock and a fake operating system for agent tests.
package agenttest

import (
	"path/filepath"
	"testing"

	"github.com/Woitzi/hearthguard/internal/agent"
	"os/user"
	"sync"
	"time"
)

type Clock struct {
	mu sync.Mutex
	t  time.Time
}

func NewClock(t time.Time) *Clock    { return &Clock{t: t} }
func (c *Clock) Now() time.Time      { c.mu.Lock(); defer c.mu.Unlock(); return c.t }
func (c *Clock) Add(d time.Duration) { c.mu.Lock(); c.t = c.t.Add(d); c.mu.Unlock() }
func (c *Clock) Set(t time.Time)     { c.mu.Lock(); c.t = t; c.mu.Unlock() }

// Sys plays the managed PC. The uptime follows the test clock.
type Sys struct {
	mu        sync.Mutex
	Clk       *Clock
	BootAt    time.Time
	Boot      string
	Active    bool
	Game      string
	Logouts   int
	Poweroffs int
	Locked    bool
	Notes     []string
	Flatpaks  map[int]string // running user Flatpaks
	Killed    []int
	Lockdown  bool // polkit rule active (SetLockdown)
	Removed   bool // uninstall started
	Admin     bool // the account is an administrator
}

func NewSys(clk *Clock) *Sys {
	return &Sys{Clk: clk, BootAt: clk.Now(), Boot: "boot1", Active: true}
}

func (f *Sys) SessionActive(uint32) bool { f.mu.Lock(); defer f.mu.Unlock(); return f.Active }
func (f *Sys) RunningGame(uint32, int) (string, int) {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.Game, 0
}
func (f *Sys) Notify(_ *user.User, title, _ string) {
	f.mu.Lock()
	f.Notes = append(f.Notes, title)
	f.mu.Unlock()
}
func (f *Sys) Logout(string) error {
	f.mu.Lock()
	f.Logouts++
	f.Active = false
	f.mu.Unlock()
	return nil
}
func (f *Sys) SetLocked(_ string, l bool) error { f.mu.Lock(); f.Locked = l; f.mu.Unlock(); return nil }
func (f *Sys) BootClock() (string, time.Duration) {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.Boot, f.Clk.Now().Sub(f.BootAt)
}
func (f *Sys) Poweroff() error { f.mu.Lock(); f.Poweroffs++; f.mu.Unlock(); return nil }
func (f *Sys) KillUserFlatpaks(uint32) []string {
	f.mu.Lock()
	defer f.mu.Unlock()
	var apps []string
	for pid, app := range f.Flatpaks {
		f.Killed = append(f.Killed, pid)
		apps = append(apps, app)
	}
	clear(f.Flatpaks)
	return apps
}
func (f *Sys) SetLockdown(_ string, on bool) error {
	f.mu.Lock()
	f.Lockdown = on
	f.mu.Unlock()
	return nil
}

func (f *Sys) IsAdmin(*user.User) bool { f.mu.Lock(); defer f.mu.Unlock(); return f.Admin }

func (f *Sys) Uninstall() error { f.mu.Lock(); f.Removed = true; f.mu.Unlock(); return nil }

// Do changes the state under the lock (e.g. the child logs in).
func (f *Sys) Do(fn func(s *Sys)) { f.mu.Lock(); fn(f); f.mu.Unlock() }

// Snapshot: state of the fake for checking.
type Snapshot struct {
	Active, Locked     bool
	Removed            bool
	Logouts, Poweroffs int
	Notes              []string
}

// Get reads under the lock.
func (f *Sys) Get() Snapshot {
	f.mu.Lock()
	defer f.mu.Unlock()
	return Snapshot{Active: f.Active, Removed: f.Removed, Logouts: f.Logouts, Poweroffs: f.Poweroffs, Locked: f.Locked, Notes: append([]string(nil), f.Notes...)}
}

// NewAgent: agent for the current account with the fake and the test clock (state "" =
// new state file in the test folder).
func NewAgent(t testing.TB, id, state string, clk *Clock) (*agent.Agent, *Sys) {
	t.Helper()
	me, err := user.Current()
	if err != nil {
		t.Fatal(err)
	}
	if state == "" {
		state = filepath.Join(t.TempDir(), "state.json")
	}
	sys := NewSys(clk)
	a := &agent.Agent{Cfg: agent.Config{DeviceID: id, User: me.Username},
		StatePath: state, Sys: sys, Interval: time.Hour, Now: clk.Now}
	if err := a.Init(); err != nil {
		t.Fatal(err)
	}
	return a, sys
}
