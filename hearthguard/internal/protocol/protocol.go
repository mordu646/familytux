// Package protocol contains the messages between the main app and the agent (managed PC)
// and the time rule that both sides calculate in the same way.
package protocol

import (
	"crypto/rand"
	"encoding/base64"
	"maps"
	"time"
)

// ChildRules: permanent rules of a child (apply every day).
type ChildRules struct {
	LimitSeconds int `json:"limit_seconds"`
	// From/Until: allowed time window "HH:MM", empty = all day.
	From  string `json:"from,omitempty"`
	Until string `json:"until,omitempty"`
	// Office: no time rules, and usage times are not recorded at all.
	Office bool `json:"office,omitempty"`
}

// Request is sent by the main app to the agent over SSH (JSON on stdin). Empty = only
// query the state.
type Request struct {
	// Seq: consecutive command number of the household (0 = query only). The agent
	// discards commands with a lower number than the last one applied – if an older
	// command arrives late, it does not overwrite anything newer.
	Seq int64 `json:"seq,omitempty"`
	// DeviceID: target device. If a different device answers at the address (e.g. swapped
	// IP addresses), it refuses instead of applying someone else's rules.
	DeviceID string `json:"device_id,omitempty"`
	// Desired: complete desired state. All values are totals, not increments – the same
	// request twice does no harm.
	Desired *Desired `json:"desired,omitempty"`
	// Release: the device is being removed from the main app – forget the rules,
	// unlock the account.
	Release bool `json:"release,omitempty"`
	// Uninstall: like Release, then the agent removes itself and the SSH access from the
	// managed PC (only with DeviceID). Agents before 0.6.0 ignore this –
	// Status.Uninstalling confirms it.
	Uninstall bool `json:"uninstall,omitempty"`
	// Load: include the load (only while the panel is expanded – measuring wakes up
	// e.g. an NVIDIA card in a laptop).
	Load bool `json:"load,omitempty"`
	// EmergencyOff: true = lift all restrictions until further notice, false = restore
	// them, nil = leave it as it is (only with DeviceID).
	EmergencyOff *bool `json:"emergency_off,omitempty"`
	// AnswerAsk: answer to Status.Ask (only with DeviceID). Extra time is sent as a bonus
	// in Desired.
	AnswerAsk *AskAnswer `json:"answer_ask,omitempty"`
	// AnswerCall: answer to Status.Call (only with DeviceID, added by FamilyTux).
	AnswerCall *AskAnswer `json:"answer_call,omitempty"`
	// Apps: include the programs of the child's app menu (added by FamilyTux).
	Apps bool `json:"apps,omitempty"`
	// Wait: hold the answer back until something else than Rev applies, at most this many
	// seconds (added by FamilyTux). So a question arrives at once, without asking all the time.
	Wait int    `json:"wait,omitempty"`
	Rev  string `json:"rev,omitempty"`
}

// MaxWait: longest Request.Wait in seconds.
const MaxWait = 55

// Ask: the child asks for more time (added by FamilyTux).
type Ask struct {
	At      time.Time `json:"at"` // also identifies the question
	Minutes int       `json:"minutes"`
	Answer  string    `json:"answer,omitempty"` // "yes", "no", empty = open
}

// Call: the child rings at the main PC (added by FamilyTux).
type Call struct {
	At     time.Time `json:"at"`               // also identifies the call
	Answer string    `json:"answer,omitempty"` // "yes", "no", empty = ringing
}

type AskAnswer struct {
	At      time.Time `json:"at"`
	Granted bool      `json:"granted"`
}

// FilterList: websites or programs (added by FamilyTux). FilterBlock: everything is open except the
// list, FilterAllow: only the list is open, "" = no limits.
type FilterList struct {
	Mode string   `json:"mode,omitempty"`
	List []string `json:"list,omitempty"` // domains, or IDs from the app menu
	// Words (only for websites): a site with one of them in its name is not open, whatever the
	// mode is, unless it is in Except.
	Words  []string `json:"words,omitempty"`
	Except []string `json:"except,omitempty"`
}

// On: something may be refused.
func (f FilterList) On() bool { return f.Mode != "" || len(f.Words) > 0 }

const (
	FilterBlock = "block"
	FilterAllow = "allow"
)

// Filter: what is not open for the child (added by FamilyTux).
type Filter struct {
	Sites FilterList `json:"sites,omitzero"`
	Apps  FilterList `json:"apps,omitzero"`
	// By: what the parent is called at the child's PC, "" = "your parents".
	By string `json:"by,omitempty"`
}

// App from the child's app menu.
type App struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

// Blocked: a website or program that was refused since the start of the agent.
type Blocked struct {
	Kind  string    `json:"kind"` // "site" or "app"
	Name  string    `json:"name"`
	Count int       `json:"count"`
	Last  time.Time `json:"last"`
	// Tries: like Count, but what a browser repeats by itself within a short time counts once, and
	// what a page has loaded from elsewhere does not count at all.
	Tries int `json:"tries,omitempty"`
	// Word: because of this word in the name.
	Word string `json:"word,omitempty"`
}

// Detour: a VPN or Tor on the managed PC (added by FamilyTux), only looked for with Desired.Watch.
type Detour struct {
	Kind string    `json:"kind"` // "vpn" or "tor"
	Name string    `json:"name"`
	At   time.Time `json:"at"` // since when
}

// PinHash: PBKDF2-SHA256 of the PIN that extends the time at the child's PC (added by FamilyTux).
type PinHash struct {
	Salt   []byte `json:"salt"`
	Hash   []byte `json:"hash"`
	Rounds int    `json:"rounds"`
}

type Desired struct {
	// ParentTime: the main PC's clock – the agent sets its own clock by it.
	ParentTime time.Time  `json:"parent_time"`
	TimeZone   string     `json:"time_zone"` // time zone of the household (IANA name)
	Rules      ChildRules `json:"rules"`
	// Bonus: extra time per day (YYYY-MM-DD → seconds, total for the day).
	Bonus map[string]int `json:"bonus"`
	// Pin: nil = no PIN.
	Pin *PinHash `json:"pin,omitempty"`
	// Filter: websites and programs, nil = no limits.
	Filter *Filter `json:"filter,omitempty"`
	// Watch: report a VPN or Tor (added by FamilyTux). The child's window says so.
	Watch bool `json:"watch,omitempty"`
	// BlockedDay: locked on this day ("Lock now"), otherwise "".
	BlockedDay string `json:"blocked_day"`
	// ShutdownAt: scheduled shutdown, nil = none. One that is already done
	// (Status.ShutdownDone) is not repeated.
	ShutdownAt *time.Time `json:"shutdown_at"`
	// Peers: today's totals of the child's other devices (device ID → day → seconds).
	// The highest total ever reported per device and day counts.
	Peers map[string]map[string]int `json:"peers"`
	// Own: last known totals of this device itself (day → seconds). If the managed PC has
	// lost its state, it continues counting from there instead of from 0.
	Own map[string]int `json:"own"`
	// GroupKey: the child's key for the direct sync between its PCs (see PeerReport);
	// PeerHosts: addresses of the other devices (the main app's SSH target and the IPs
	// the device reported itself).
	GroupKey  []byte              `json:"group_key,omitempty"`
	PeerHosts map[string][]string `json:"peer_hosts,omitempty"`
}

// Status is the agent's answer to every request.
type Status struct {
	// Error: request refused (nothing else is filled in then).
	Error string `json:"error,omitempty"`
	// Stale: command discarded because a newer one has already been applied (not an error
	// – the newer one contains all changes up to then).
	Stale bool `json:"stale,omitempty"`
	// Uninstalling: the agent is about to remove itself.
	Uninstalling bool `json:"uninstalling,omitempty"`
	// Rev changes with everything the main app wants to know at once (see Request.Wait).
	Rev      string `json:"rev,omitempty"`
	DeviceID string `json:"device_id"`
	Hostname string `json:"hostname"`
	Version  string `json:"version"`
	// PeerError: the direct sync with the child's other PCs is failing.
	PeerError string `json:"peer_error,omitempty"`
	// PeerSince: since when the sync has been running; PeerSeen: when the last valid
	// report arrived from each device (the main app's clock).
	PeerSince time.Time            `json:"peer_since,omitzero"`
	PeerSeen  map[string]time.Time `json:"peer_seen,omitempty"`
	// Addrs: own IPv4 addresses in the home network (for the others to sync with).
	Addrs []string `json:"addrs,omitempty"`
	// Load: current load of the PC (nil = unknown).
	Load *Load `json:"load,omitempty"`
	// Ask: the child asks for more time and waits for an answer.
	Ask *Ask `json:"ask,omitempty"`
	// Call: the child is ringing right now.
	Call *Call `json:"call,omitempty"`
	// PinSet: a PIN has arrived. PinBonus: extra seconds per day given by PIN, on top of
	// Desired.Bonus; PinUntil: the time window does not apply until then; PinUsed: the last
	// extensions; PinWrong: wrong attempts since.
	PinSet   bool           `json:"pin_set,omitempty"`
	PinBonus map[string]int `json:"pin_bonus,omitempty"`
	PinUntil time.Time      `json:"pin_until,omitzero"`
	PinUsed  []time.Time    `json:"pin_used,omitempty"`
	PinWrong int            `json:"pin_wrong,omitempty"`
	// Apps: answer to Request.Apps. Blocked: what was refused, the latest first. FilterError:
	// the limits for websites do not work on this PC.
	Apps        []App     `json:"apps,omitempty"`
	Blocked     []Blocked `json:"blocked,omitempty"`
	FilterError string    `json:"filter_error,omitempty"`
	Detours     []Detour  `json:"detours,omitempty"`
	// EmergencyOff: nothing is restricted right now.
	EmergencyOff bool     `json:"emergency_off,omitempty"`
	Info         *SysInfo `json:"info,omitempty"`
	// ChildIsAdmin: the account has admin rights – then no rules apply to it.
	ChildIsAdmin bool   `json:"child_is_admin"`
	Active       bool   `json:"active"`                // child is logged in right now
	GameAppID    string `json:"game_app_id,omitempty"` // running right now
	Locked       bool   `json:"locked"`
	// Totals: own totals per day (last KeepDays days).
	Totals map[string]int `json:"totals"`
	// GamesToday: today's play time per Steam AppID on this device.
	GamesToday   map[string]int `json:"games_today,omitempty"`
	ShutdownAt   *time.Time     `json:"shutdown_at,omitempty"`
	ShutdownDone *time.Time     `json:"shutdown_done,omitempty"`
}

// SysInfo: overview of the PC.
type SysInfo struct {
	OS            string `json:"os,omitempty"`
	DiskFree      uint64 `json:"disk_free,omitempty"` // bytes on the system drive
	DiskTotal     uint64 `json:"disk_total,omitempty"`
	UptimeSeconds int64  `json:"uptime_seconds,omitempty"`
	RebootNeeded  bool   `json:"reboot_needed,omitempty"` // an update waits for a restart
}

// KeepDays: how long daily values are kept (agent and main app).
const KeepDays = 31

// Day: day identifier "YYYY-MM-DD" (t in the household's time zone).
func Day(t time.Time) string { return t.Format(time.DateOnly) }

// PruneDays deletes daily values older than KeepDays.
func PruneDays[V any](m map[string]V, now time.Time) {
	cut := Day(now.AddDate(0, 0, -KeepDays))
	maps.DeleteFunc(m, func(day string, _ V) bool { return day < cut })
}

// NewID: random identifier (n bytes, URL-safe encoding).
func NewID(n int) string {
	b := make([]byte, n)
	rand.Read(b) // never returns an error according to the docs
	return base64.RawURLEncoding.EncodeToString(b)
}

// Remaining is THE time rule: allowed time left for today in seconds. bonus and blocked
// apply to today, used = used today (all of the child's devices). now must be in the
// household's time zone. Agent and main app both calculate with it – so they always
// show the same.
func Remaining(r ChildRules, bonus int, blocked bool, used int, now time.Time) int {
	if r.Office {
		return 24 * 60 * 60 // no time rules
	}
	if blocked {
		return 0
	}
	rem := max(r.LimitSeconds+bonus-used, 0)
	if w := WindowRemaining(r.From, r.Until, now); w >= 0 {
		rem = min(rem, w)
	}
	return rem
}

// ParseHM reads "HH:MM" as minutes since midnight.
func ParseHM(s string) (int, bool) {
	t, err := time.Parse("15:04", s)
	if err != nil {
		return 0, false
	}
	return t.Hour()*60 + t.Minute(), true
}

// WindowRemaining: seconds until the end of the allowed window; 0 = currently outside it.
// -1 = no window set. A window across midnight (From > Until) is supported.
func WindowRemaining(fromHM, untilHM string, now time.Time) int {
	from, ok1 := ParseHM(fromHM)
	until, ok2 := ParseHM(untilHM)
	if !ok1 || !ok2 || from == until {
		return -1
	}
	sec := now.Hour()*3600 + now.Minute()*60 + now.Second()
	f, u := from*60, until*60
	if f < u {
		if sec < f || sec >= u {
			return 0
		}
		return u - sec
	}
	// across midnight, e.g. 18:00–02:00
	if sec >= f {
		return 86400 - sec + u
	}
	if sec < u {
		return u - sec
	}
	return 0
}

// Load: load of a managed PC. Percentages 0–100, -1 = not measurable (e.g. graphics card
// without a suitable interface); memory in bytes.
type Load struct {
	CPU       float64 `json:"cpu"`
	MemUsed   uint64  `json:"mem_used"`
	MemTotal  uint64  `json:"mem_total"`
	GPU       float64 `json:"gpu"`
	VRAMUsed  uint64  `json:"vram_used,omitempty"`
	VRAMTotal uint64  `json:"vram_total,omitempty"`
}
