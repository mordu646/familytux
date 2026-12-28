package agent

import (
	"context"
	"errors"
	"fmt"
	"log"
	"os"
	"os/exec"
	"os/user"
	"slices"
	"strconv"
	"strings"
	"time"
)

// System wraps everything that touches the operating system (replaceable in tests and in
// dry runs).
type System interface {
	SessionActive(uid uint32) bool
	// RunningGame returns AppID and process ID; hint = process ID from last time.
	RunningGame(uid uint32, hint int) (string, int)
	Notify(u *user.User, title, body string)
	Logout(username string) error
	SetLocked(username string, locked bool) error
	Poweroff() error
	// BootClock: ID of the current boot and time since startup (including suspend) –
	// independent of the PC clock, which can be changed.
	BootClock() (bootID string, uptime time.Duration)
	// KillUserFlatpaks closes uid's programs from self-created Flatpak installations and
	// returns their app IDs.
	KillUserFlatpaks(uid uint32) []string
	// SetLockdown creates the polkit rule for the managed account (on) or removes it.
	SetLockdown(user string, on bool) error
	// IsAdmin: is the account an administrator? (Those are never locked.)
	IsAdmin(u *user.User) bool
	// Uninstall starts the removal in a few seconds (the answer to the main app has to
	// get out first).
	Uninstall() error
}

// LinuxSystem uses systemd/logind commands that are the same on practically all
// distributions.
type LinuxSystem struct {
	// DryRun: only log, never log out, lock or shut down.
	DryRun bool
}

// RunCommand runs a system program (at most one minute); the error contains its output.
func RunCommand(name string, args ...string) error {
	ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
	defer cancel()
	out, err := exec.CommandContext(ctx, name, args...).CombinedOutput()
	if err != nil {
		return fmt.Errorf("%s %s: %v: %s", name, strings.Join(args, " "), err, strings.TrimSpace(string(out)))
	}
	return nil
}

// SessionActive: the account has a session in the foreground (logind state "active").
// Fast path: read logind's state file – exactly what the public systemd function
// sd_uid_get_state() does, but without starting a program every 15 seconds. If the line
// is missing (format changed), we ask loginctl.
func (LinuxSystem) SessionActive(uid uint32) bool {
	id := strconv.FormatUint(uint64(uid), 10)
	b, err := os.ReadFile("/run/systemd/users/" + id)
	if errors.Is(err, os.ErrNotExist) {
		return false // not logged in
	}
	if err == nil {
		for line := range strings.Lines(string(b)) {
			if v, ok := strings.CutPrefix(strings.TrimSpace(line), "STATE="); ok {
				return v == "active"
			}
		}
	}
	out, err := exec.Command("loginctl", "show-user", id, "--property=State", "--value").Output()
	return err == nil && strings.TrimSpace(string(out)) == "active"
}

func (LinuxSystem) RunningGame(uid uint32, hint int) (string, int) {
	return RunningSteamGame("/proc", uid, hint)
}

// Notify shows a desktop notification in the child's session. If the agent runs as root,
// notify-send is started as the child with its session bus.
func (LinuxSystem) Notify(u *user.User, title, body string) {
	args := []string{"-a", "Hearthguard", "-u", "critical", title, body}
	var cmd *exec.Cmd
	if strconv.Itoa(os.Getuid()) == u.Uid {
		cmd = exec.Command("notify-send", args...)
	} else {
		cmd = exec.Command("runuser", append([]string{"-u", u.Username, "--", "env",
			"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/" + u.Uid + "/bus", "notify-send"}, args...)...)
	}
	if out, err := cmd.CombinedOutput(); err != nil {
		log.Printf("Notification failed: %v %s", err, strings.TrimSpace(string(out)))
	}
}

func (s LinuxSystem) Logout(username string) error {
	if s.DryRun {
		log.Printf("[dry run] would log out %s", username)
		return nil
	}
	sessions := sessionsOf(username)
	err := RunCommand("loginctl", "terminate-user", username)
	// A program that ignores the request may delay the end by up to two minutes. Nothing is
	// killed if only a new session is left, one that a parent has allowed since.
	time.AfterFunc(logoutGrace, func() {
		if slices.ContainsFunc(sessionsOf(username), func(id string) bool { return slices.Contains(sessions, id) }) {
			log.Printf("%s is still logged in, closing all programs", username)
			if err := RunCommand("loginctl", "kill-user", "--signal=SIGKILL", username); err != nil {
				log.Print(err)
			}
		}
	})
	return err
}

// logoutGrace: how long the programs of a session have to finish.
const logoutGrace = 8 * time.Second

func sessionsOf(username string) []string {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "loginctl", "show-user", username, "--property=Sessions", "--value").Output()
	if err != nil {
		return nil // not logged in (any more)
	}
	return strings.Fields(string(out))
}

// SetLocked locks the account through its expiry date. That makes automatic login (Gaming
// Mode) fail as well – otherwise the child would be logged in again immediately.
func (s LinuxSystem) SetLocked(username string, locked bool) error {
	if s.DryRun {
		log.Printf("[dry run] would %[2]s account %[1]s", username, map[bool]string{true: "lock", false: "unlock"}[locked])
		return nil
	}
	if !locked {
		return unlockAccount("", username, RunCommand)
	}
	return RunCommand("usermod", "--expiredate", "1", username) // 2 Jan 1970 = expired
}

func (LinuxSystem) BootClock() (string, time.Duration) {
	id, err1 := os.ReadFile("/proc/sys/kernel/random/boot_id")
	up, err2 := os.ReadFile("/proc/uptime") // "seconds.hundredths idle", includes suspend
	if err1 != nil || err2 != nil {
		return "", 0
	}
	first, _, _ := strings.Cut(string(up), " ")
	sec, err := strconv.ParseFloat(first, 64)
	if err != nil {
		return "", 0
	}
	return strings.TrimSpace(string(id)), time.Duration(sec * float64(time.Second))
}

func (s LinuxSystem) Poweroff() error {
	if s.DryRun {
		log.Printf("[dry run] would shut down the PC")
		return nil
	}
	return RunCommand("systemctl", "poweroff")
}

// IsAdmin checks whether the account is an administrator (group wheel/sudo/admin). A
// managed account with admin rights could simply switch Hearthguard off.
func IsAdmin(u *user.User) bool {
	if u.Uid == "0" {
		return true
	}
	gids, err := u.GroupIds()
	if err != nil {
		return false
	}
	for _, gid := range gids {
		if g, err := user.LookupGroupId(gid); err == nil && slices.Contains(adminGroups, g.Name) {
			return true
		}
	}
	return false
}

func (LinuxSystem) IsAdmin(u *user.User) bool { return IsAdmin(u) }

func (l LinuxSystem) KillUserFlatpaks(uid uint32) []string {
	return KillUserFlatpaks("/proc", uid, l.DryRun)
}

// Uninstall runs as its own systemd unit: it stops the service the agent lives in and
// would otherwise be stopped along with it.
func (l LinuxSystem) Uninstall() error {
	if l.DryRun {
		log.Printf("[dry run] would uninstall Hearthguard")
		return nil
	}
	if RunCommand("systemctl", "is-active", "--quiet", "hearthguard-uninstall.timer", "hearthguard-uninstall.service") == nil {
		return nil // already running
	}
	return RunCommand("systemd-run", "--collect", "--unit=hearthguard-uninstall", "--on-active=3s",
		"--timer-property=AccuracySec=100ms", BinPath, "uninstall")
}

func (l LinuxSystem) SetLockdown(user string, on bool) error {
	if l.DryRun {
		return nil
	}
	return writeLockdown("", user, on)
}
