package agent

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/Woitzi/hearthguard/internal/fsutil"
	"github.com/Woitzi/hearthguard/internal/i18n"
)

// Lockdown (stage 2): what a normal account may still do under Linux is blocked for the
// managed account – installing, system services, clock, firewall, programs with admin
// rights (pkexec) and so on. Everyday things stay allowed: Wi-Fi, shutting down, USB
// sticks, sound, power profiles.

const (
	// 00-: polkit evaluates rules sorted by file name and the first decision counts –
	// so no other rule comes before it.
	polkitRule  = "/etc/polkit-1/rules.d/00-hearthguard.rules"
	grubUserCfg = "/boot/grub2/user.cfg"
)

// polkitAllowed: actions that stay normal for the child – exact names, or with "*" at
// the end the beginning of a name. Exact rather than generous: e.g. "filesystem-mount"
// (USB stick) must not also allow "filesystem-mount-system" (internal disks, boot
// partition).
var polkitAllowed = []string{
	// shut down, restart, suspend – but NOT "set-reboot-to-…" (restart straight into
	// the BIOS or an older system version)
	"org.freedesktop.login1.power-off*", "org.freedesktop.login1.reboot*",
	"org.freedesktop.login1.suspend*", "org.freedesktop.login1.hibernate*",
	"org.freedesktop.login1.inhibit-*",
	// Wi-Fi: on/off, connect, own connections (not: changing system-wide ones – that
	// could be used e.g. to change the firewall zone)
	"org.freedesktop.NetworkManager.network-control",
	"org.freedesktop.NetworkManager.enable-disable-*",
	"org.freedesktop.NetworkManager.wifi.*",
	"org.freedesktop.NetworkManager.settings.modify.own",
	"org.freedesktop.NetworkManager.checkpoint-rollback",
	// USB sticks (only at the own seat, no internal drives)
	"org.freedesktop.udisks2.filesystem-mount",
	"org.freedesktop.udisks2.eject-media",
	"org.freedesktop.udisks2.power-off-drive",
	// power, sound, fingerprint, accessories
	"org.freedesktop.upower.*", "org.freedesktop.UPower.PowerProfiles.*",
	"net.hadess.PowerProfiles.*", "org.kde.powerdevil.backlighthelper.*",
	"org.freedesktop.RealtimeKit1.*",
	"net.reactivated.fprint.*",
	"org.freedesktop.bolt.*", "org.freedesktop.color-manager.*",
	"org.freedesktop.ModemManager1.*",
	"org.a11y.brlapi.*", "org.debian.pcsc-lite.*",
	// GNOME reads its own parental controls at login. Without an answer the shell hides
	// EVERY program of the account – only reading, changing them stays with an admin.
	"com.endlessm.ParentalControls.AppFilter.ReadOwn",
	"com.endlessm.ParentalControls.SessionLimits.ReadOwn",
	"com.endlessm.ParentalControls.AccountInfo.ReadOwn", "com.endlessm.ParentalControls.AccountInfo.ReadAny",
	"org.freedesktop.Malcontent.WebFilter.ReadOwn",
	// screen: brightness, rotation
	"org.gnome.mutter.backlight-helper", "org.gnome.settings-daemon.plugins.power.backlight-helper",
	"net.hadess.SensorProxy.claim-sensor",
}

var safeUser = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_.-]*\$?$`)

// polkitAdmin: actions where an admin may enter their password in the child's session (they
// ask for it on a normal system, too). Everything else is refused silently: background
// queries of the desktop must not open password dialogs.
var polkitAdmin = []string{
	"org.freedesktop.policykit.exec",
	"org.freedesktop.Flatpak.app-*", "org.freedesktop.Flatpak.runtime-install",
	"org.freedesktop.Flatpak.runtime-uninstall", "org.freedesktop.Flatpak.install-bundle",
	"org.freedesktop.Flatpak.configure*",
	"org.freedesktop.packagekit.package-install*", "org.freedesktop.packagekit.package-remove",
	"org.projectatomic.rpmostree1.*",
	"org.freedesktop.systemd1.manage-*", "org.freedesktop.systemd1.reload-daemon",
	"org.freedesktop.timedate1.set-*", "org.freedesktop.locale1.set-*", "org.freedesktop.hostname1.set-*",
	"org.freedesktop.accounts.user-administration", "org.freedesktop.accounts.set-login-option",
	"org.freedesktop.NetworkManager.settings.modify.system",
	"org.freedesktop.udisks2.filesystem-mount-system",
	"org.fedoraproject.FirewallD1.all", "org.fedoraproject.FirewallD1.config",
	"org.kde.kcontrol.*",
}

// PolkitRules: rule file for the managed account.
func PolkitRules(user string) (string, error) {
	if !safeUser.MatchString(user) {
		return "", fmt.Errorf(i18n.T("invalid account name %q"), user)
	}
	// JSON is valid JavaScript – safely quoted
	name, _ := json.Marshal(user)
	list, _ := json.MarshalIndent(polkitAllowed, "  ", "  ")
	admin, _ := json.MarshalIndent(polkitAdmin, "  ", "  ")
	return fmt.Sprintf(`// Hearthguard: the managed account may only do everyday things (Wi-Fi, shutting
// down, USB sticks, sound, power). Installing, system services, clock, firewall and
// admin programs need the password of an administrator, so an admin can always work on
// this PC. Everything else is refused.
// Created by the Hearthguard agent (locked down + set up), deleted on removal.
polkit.addRule(function(action, subject) {
  if (subject.user != %s) {
    return polkit.Result.NOT_HANDLED;
  }
  function matches(list) {
    return list.some(function(a) {
      return a.charAt(a.length - 1) == "*" ? action.id.indexOf(a.slice(0, -1)) == 0 : action.id == a;
    });
  }
  if (matches(%s)) {
    return polkit.Result.NOT_HANDLED;
  }
  if (matches(%s)) {
    return polkit.Result.AUTH_ADMIN;
  }
  return polkit.Result.NO;
});
`, name, list, admin), nil
}

// adminGroups: groups that give admin rights on Fedora/Debian/Arch.
var adminGroups = []string{"wheel", "sudo", "admin"}

// colonField: field n of the entry name in files such as passwd, group, shadow (fields
// separated by ":"; the first file containing the entry counts).
func colonField(root, name string, n int, files ...string) (string, bool) {
	for _, f := range files {
		b, err := os.ReadFile(filepath.Join(root, f))
		if err != nil {
			continue
		}
		for line := range strings.Lines(string(b)) {
			parts := strings.Split(strings.TrimRight(line, "\n"), ":")
			if len(parts) > n && parts[0] == name {
				return parts[n], true
			}
		}
	}
	return "", false
}

// groupMembers: members of a group in /etc/group (the only place gpasswd changes).
func groupMembers(root, group string) []string {
	if m, _ := colonField(root, group, 3, "/etc/group"); m != "" {
		return strings.Split(m, ",")
	}
	return nil
}

// canLogin: does the account really exist, and can someone log in with it (login shell,
// not locked, has a password)? A deleted or locked account in the group list must not
// count as "another admin".
func canLogin(root, name string) bool {
	shell, ok := colonField(root, name, 6, "/etc/passwd", "/usr/lib/passwd")
	if !ok || strings.HasSuffix(shell, "nologin") || strings.HasSuffix(shell, "/false") {
		return false
	}
	if pw, ok := colonField(root, name, 1, "/etc/shadow"); ok && (pw == "" || pw[0] == '!' || pw[0] == '*') {
		return false
	}
	if day, _ := colonField(root, name, 7, "/etc/shadow"); day != "" { // expired
		if n, err := strconv.ParseInt(day, 10, 64); err != nil || n <= time.Now().Unix()/86400 {
			return false
		}
	}
	return true
}

// RemoveAdmin takes the admin groups away from the managed account – but only if another
// usable account is still an admin afterwards (otherwise you lock yourself out).
func RemoveAdmin(root, user string, run func(string, ...string) error) (removed []string, err error) {
	// Another account must be in one of THE groups the child is removed from – a group
	// that gives no rights here does not count.
	var others bool
	var mine []string
	for _, g := range adminGroups {
		m := groupMembers(root, g)
		if slices.Contains(m, user) {
			mine = append(mine, g)
			others = others || slices.ContainsFunc(m, func(x string) bool { return x != user && x != "root" && canLogin(root, x) })
		}
	}
	if len(mine) == 0 {
		return nil, nil
	}
	if !others {
		return nil, errors.New(i18n.T("no other usable admin account – please create your own parent account with admin rights first"))
	}
	for _, g := range mine {
		if err := run("gpasswd", "-d", user, g); err != nil {
			return removed, err
		}
		removed = append(removed, g)
	}
	return removed, nil
}

// grubHash: a password hash in the format of grub2-mkpasswd-pbkdf2.
var grubHash = regexp.MustCompile(`^grub\.pbkdf2\.sha512\.[0-9]+\.[0-9A-F]+\.[0-9A-F]+$`)

// ReadGrubHash finds the first GRUB hash in r – even in the middle of a line, so the
// output of grub2-mkpasswd-pbkdf2 ("PBKDF2 hash of your password is grub.pbkdf2…")
// works directly.
func ReadGrubHash(r io.Reader) (string, error) {
	sc := bufio.NewScanner(io.LimitReader(r, 8<<10))
	for sc.Scan() {
		for _, w := range strings.Fields(sc.Text()) {
			if grubHash.MatchString(w) {
				return w, nil
			}
		}
	}
	return "", errors.New(i18n.T("no GRUB password hash found"))
}

// grubSupportsUserCfg: does the boot loader evaluate /boot/grub2/user.cfg? (Fedora and
// Fedora Atomic/Bazzite: yes; Debian/Ubuntu use something else.)
func grubSupportsUserCfg(root string) bool {
	for _, p := range []string{"/usr/lib/bootupd/grub2-static/configs.d/01_users.cfg", "/etc/grub.d/01_users"} {
		if b, err := os.ReadFile(filepath.Join(root, p)); err == nil && bytes.Contains(b, []byte("user.cfg")) {
			return true
		}
	}
	return false
}

// SetGrubPassword writes the hash to where grub2-setpassword puts it: starting stays
// possible without a password, editing entries does not.
func SetGrubPassword(root, hash string) error {
	if !grubHash.MatchString(hash) {
		return errors.New(i18n.T("invalid GRUB password hash"))
	}
	if !grubSupportsUserCfg(root) {
		return errors.New(i18n.T("this boot loader does not read /boot/grub2/user.cfg – please set the GRUB password by hand"))
	}
	return fsutil.WriteFile(filepath.Join(root, grubUserCfg), []byte("GRUB2_PASSWORD="+hash+"\n"), 0o600)
}

// systemInstalls: paths of system-wide Flatpak installations (only root can install
// there) – the default plus additional ones from installations.d.
func systemInstalls(root string) []string {
	paths := []string{"/var/lib/flatpak/", "/usr/"}
	files, _ := filepath.Glob(filepath.Join(root, "/etc/flatpak/installations.d/*.conf"))
	for _, f := range files {
		b, err := os.ReadFile(f)
		if err != nil {
			continue
		}
		for line := range strings.Lines(string(b)) {
			if v, ok := strings.CutPrefix(strings.TrimSpace(line), "Path="); ok && strings.HasPrefix(v, "/") {
				paths = append(paths, strings.TrimSuffix(v, "/")+"/")
			}
		}
	}
	return paths
}

// userFlatpak: does a Flatpak process (program OR runtime) come from an installation the
// child created (flatpak --user, possible without admin – that is, anything outside the
// system-wide installations)?
func userFlatpak(info []byte, system []string) (app string, user bool) {
	var paths []string // program and runtime (both can be self-installed)
	for line := range strings.Lines(string(info)) {
		line = strings.TrimSpace(line)
		if v, ok := strings.CutPrefix(line, "name="); ok && app == "" {
			app = v
		}
		for _, key := range []string{"app-path=", "runtime-path="} {
			if v, ok := strings.CutPrefix(line, key); ok && v != "" {
				paths = append(paths, v)
			}
		}
	}
	trusted := func(p string) bool {
		return slices.ContainsFunc(system, func(s string) bool { return strings.HasPrefix(p, s) })
	}
	return app, slices.ContainsFunc(paths, func(p string) bool { return !trusted(p) })
}

// realFlatpakInfo: real Flatpaks mount .flatpak-info from the runtime folder (tmpfs). If
// it is on FUSE (built by the child), merely opening it could hang forever – then do
// not touch it at all. mountinfo is generated by the kernel itself, reading it never
// hangs.
func realFlatpakInfo(procRoot, pid string) bool {
	b, err := os.ReadFile(filepath.Join(procRoot, pid, "mountinfo"))
	if err != nil {
		return false
	}
	// No FUSE at all in the process's file tree (not below it either, such as a root with
	// the file mounted on top) – real Flatpaks do not use any there.
	ok := false
	for line := range strings.Lines(string(b)) {
		f := strings.Fields(line)
		sep := slices.Index(f, "-")
		if len(f) < 5 || sep < 0 || sep+1 >= len(f) || strings.HasPrefix(f[sep+1], "fuse") {
			return false
		}
		ok = ok || f[4] == "/.flatpak-info"
	}
	return ok
}

// readWithTimeout reads .flatpak-info with a time limit: if it hangs despite all
// precautions, the scan continues with the other processes.
func readWithTimeout(path string) ([]byte, error) {
	type result struct {
		b   []byte
		err error
	}
	ch := make(chan result, 1)
	go func() { b, err := readFlatpakInfo(path); ch <- result{b, err} }()
	t := time.NewTimer(2 * time.Second)
	defer t.Stop()
	select {
	case r := <-ch:
		return r.b, r.err
	case <-t.C:
		return nil, errors.New("timeout")
	}
}

// readFlatpakInfo reads the file carefully: it is in the file tree of one of the child's
// processes, so the child could plant a symlink, a pipe or huge amounts of data. Only
// real files, no symlinks, at most 64 KB, nothing that hangs on opening.
func readFlatpakInfo(path string) ([]byte, error) {
	f, err := os.OpenFile(path, os.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK|syscall.O_NOCTTY|syscall.O_CLOEXEC, 0)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	fi, err := f.Stat()
	if err != nil {
		return nil, err
	}
	if !fi.Mode().IsRegular() {
		return nil, errors.New(".flatpak-info is not a regular file")
	}
	return io.ReadAll(io.LimitReader(f, 64<<10))
}

// ownedBy: does the process run as uid? From /proc/PID/status (real and effective UID)
// – the owner of the /proc/PID folder becomes root for "non-dumpable" processes and is
// therefore no use.
func ownedBy(procRoot, pid string, uid uint32) bool {
	b, err := os.ReadFile(filepath.Join(procRoot, pid, "status"))
	if err != nil {
		return false
	}
	for line := range strings.Lines(string(b)) {
		if v, ok := strings.CutPrefix(line, "Uid:"); ok {
			f := strings.Fields(v)
			want := strconv.FormatUint(uint64(uid), 10)
			return len(f) >= 2 && (f[0] == want || f[1] == want)
		}
	}
	return false
}

// nsVerdict: result per process namespace (all processes of a Flatpak sandbox share it)
// – so .flatpak-info is read only once per sandbox. hung remembers namespaces whose
// file has hung before.
type nsVerdict struct {
	app  string
	user bool
}

var (
	hungMu sync.Mutex
	hungNS = map[string]bool{}
)

// userFlatpaks: running processes of uid from user Flatpaks (PID → app). Processes in
// the system's namespace (almost all) are never Flatpaks and are skipped without reading
// anything else.
func userFlatpaks(procRoot string, uid uint32) map[int]string {
	entries, err := os.ReadDir(procRoot)
	if err != nil {
		return nil
	}
	ns := func(pid string) string { l, _ := os.Readlink(filepath.Join(procRoot, pid, "ns/mnt")); return l }
	hostNS := ns("1")
	system := systemInstalls("")
	seen := map[string]*nsVerdict{}
	out := map[int]string{}
	hungMu.Lock()
	defer hungMu.Unlock()
	for _, e := range entries {
		pid, err := strconv.Atoi(e.Name())
		if err != nil {
			continue
		}
		n := ns(e.Name())
		if n == "" || n == hostNS || !ownedBy(procRoot, e.Name(), uid) {
			continue
		}
		if hungNS[n] {
			seen[n] = nil // still running: keep remembering it
			continue
		}
		v, ok := seen[n]
		if !ok {
			seen[n] = nil
			if !realFlatpakInfo(procRoot, e.Name()) {
				continue
			}
			info, err := readWithTimeout(filepath.Join(procRoot, e.Name(), "root", ".flatpak-info"))
			if err != nil {
				if err.Error() == "timeout" {
					hungNS[n] = true
					log.Printf("Process %d: .flatpak-info hangs – skipping this sandbox", pid)
				}
				continue
			}
			app, user := userFlatpak(info, system)
			v = &nsVerdict{app, user}
			seen[n] = v
		}
		if v != nil && v.user {
			out[pid] = v.app
		}
	}
	for n := range hungNS { // forget sandboxes that have ended
		if _, ok := seen[n]; !ok {
			delete(hungNS, n)
		}
	}
	return out
}

// KillUserFlatpaks closes uid's user Flatpaks and returns their app IDs. Every process is
// killed through a process handle (pidfd) opened before the last owner check – so a
// process ID that has been reassigned in the meantime never hits someone else's process.
func KillUserFlatpaks(procRoot string, uid uint32, dryRun bool) []string {
	var apps []string
	for pid, app := range userFlatpaks(procRoot, uid) {
		p, err := os.FindProcess(pid) // Linux: holds a pidfd
		if err != nil {
			continue
		}
		if ownedBy(procRoot, strconv.Itoa(pid), uid) { // belongs to the child (still)
			if dryRun {
				log.Printf("DRY RUN: would close %s (process %d)", app, pid)
			} else if err := p.Kill(); err != nil {
				log.Printf("closing %s: %v", app, err)
				p.Release()
				continue
			}
			if !slices.Contains(apps, app) {
				apps = append(apps, app)
			}
		}
		p.Release()
	}
	return apps
}

// writeLockdown writes the polkit rule (only if it changes) or removes it.
func writeLockdown(root, user string, on bool) error {
	path := filepath.Join(root, polkitRule)
	if !on {
		if err := os.Remove(path); err != nil && !errors.Is(err, os.ErrNotExist) {
			return err
		}
		return nil
	}
	rules, err := PolkitRules(user)
	if err != nil {
		return err
	}
	if old, err := os.ReadFile(path); err == nil && string(old) == rules {
		return nil
	}
	return fsutil.WriteFile(path, []byte(rules), 0o644)
}
