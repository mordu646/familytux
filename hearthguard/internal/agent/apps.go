package agent

import (
	"cmp"
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"syscall"

	"github.com/Woitzi/hearthguard/internal/i18n"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Programs (added by FamilyTux): GNOME hides what is blocked (its own parental controls, if they
// are installed), and whatever starts anyway is closed by the agent.

// app is a program from the app menu.
type app struct {
	id, name string
	exe      string // what it runs, with all links resolved; "" if that says nothing
	path     string // the same as written in the menu
	flatpak  string
	ref      string // app/ID/arch/branch
}

// alwaysOpen: never blocked, or the child could not ask any more.
var alwaysOpen = []string{"bid.mordulab.FamilyTux", "bid.mordulab.FamilyTux.Betreut", "bid.mordulab.FamilyTux.Kind", "hearthguard-emergency-off"}

// helpers run many different programs. Closing them by their name would hit the wrong one.
var helpers = regexp.MustCompile(`^(env|sh|bash|dash|zsh|fish|python[0-9.]*|perl[0-9.]*|ruby|node|java|gjs|gjs-console|flatpak|snap|bwrap|xdg-open|gio|gtk-launch|gapplication|pkexec|sudo|wine.*|mono|electron[0-9]*|dbus-launch|dbus-send|true|false)$`)

func appFolders(root, home string) []string {
	p := func(s string) string { return filepath.Join(root, s) }
	// The first one with an ID wins. In the menu the account's own folder comes first, but then
	// the child could hide a program from here.
	return []string{p("/var/lib/flatpak/exports/share/applications"), p("/usr/local/share/applications"), p("/usr/share/applications"), p("/var/lib/snapd/desktop/applications"),
		filepath.Join(root, home, ".local/share/flatpak/exports/share/applications"), filepath.Join(root, home, ".local/share/applications")}
}

// listApps reads the app menu of the account.
func listApps(root, home, lang string) []app {
	found := map[string]*app{}
	for _, dir := range appFolders(root, home) {
		files, _ := filepath.Glob(filepath.Join(dir, "*.desktop"))
		sub, _ := filepath.Glob(filepath.Join(dir, "*", "*.desktop"))
		for _, f := range append(files, sub...) {
			rel, _ := filepath.Rel(dir, f)
			id := strings.TrimSuffix(strings.ReplaceAll(rel, "/", "-"), ".desktop")
			if _, ok := found[id]; !ok {
				found[id] = readApp(root, f, id, lang)
			}
		}
	}
	var apps []app
	for _, a := range found {
		if a != nil && !slices.Contains(alwaysOpen, a.id) {
			apps = append(apps, *a)
		}
	}
	slices.SortFunc(apps, func(a, b app) int {
		return cmp.Or(cmp.Compare(strings.ToLower(a.name), strings.ToLower(b.name)), cmp.Compare(a.id, b.id))
	})
	return apps
}

func readApp(root, file, id, lang string) *app {
	if fi, err := os.Stat(file); err != nil || !fi.Mode().IsRegular() || fi.Size() > 1<<20 {
		return nil // the child's own folder may hold anything
	}
	b, err := os.ReadFile(file)
	if err != nil {
		return nil
	}
	v := map[string]string{}
	in := false
	for line := range strings.Lines(string(b)) {
		line = strings.TrimSpace(line)
		if strings.HasPrefix(line, "[") {
			in = line == "[Desktop Entry]"
		} else if k, val, ok := strings.Cut(line, "="); ok && in {
			v[strings.TrimSpace(k)] = strings.TrimSpace(val)
		}
	}
	name := cmp.Or(v["Name["+lang+"]"], v["Name"])
	if v["Type"] != "Application" || v["NoDisplay"] == "true" || v["Hidden"] == "true" || name == "" || v["Exec"] == "" && v["DBusActivatable"] != "true" {
		return nil
	}
	if o := v["OnlyShowIn"]; o != "" && !strings.Contains(o, "GNOME") && !strings.Contains(o, "KDE") {
		return nil
	}
	a := &app{id: id, name: name, flatpak: v["X-Flatpak"]}
	if a.flatpak != "" {
		for _, inst := range []string{"/var/lib/flatpak"} {
			// current → arch/branch
			if l, err := os.Readlink(filepath.Join(root, inst, "app", a.flatpak, "current")); err == nil {
				a.ref = "app/" + a.flatpak + "/" + l
			}
		}
		return a
	}
	for _, w := range strings.Fields(v["Exec"]) {
		w = strings.Trim(w, `"'`)
		if w == "env" || strings.HasSuffix(w, "/env") || strings.Contains(w, "=") {
			continue // env NAME=value program
		}
		if a.path = w; !strings.HasPrefix(w, "/") {
			for _, dir := range []string{"/usr/local/bin", "/usr/bin", "/usr/games", "/usr/sbin"} {
				if _, err := os.Stat(filepath.Join(root, dir, w)); err == nil {
					a.path = filepath.Join(dir, w)
					break
				}
			}
		}
		break
	}
	a.exe = a.path
	if root == "" {
		if e, err := filepath.EvalSymlinks(a.path); err == nil {
			a.exe = e
		}
	}
	if helpers.MatchString(filepath.Base(a.exe)) || !strings.HasPrefix(a.exe, "/") {
		a.exe = ""
	}
	return a
}

// blockedApps: which of the programs are not open for the child.
func blockedApps(f protocol.FilterList, apps []app) []app {
	if f.Mode == "" {
		return nil
	}
	open := func(a app) bool { return slices.Contains(f.List, a.id) == (f.Mode == protocol.FilterAllow) }
	shared := map[string]bool{} // what an open program runs, too
	for _, a := range apps {
		if open(a) && a.exe != "" {
			shared[a.exe] = true
		}
	}
	blocked := slices.DeleteFunc(slices.Clone(apps), open)
	for i := range blocked {
		if shared[blocked[i].exe] {
			blocked[i].exe = ""
		}
	}
	return blocked
}

// startedAs: under which IDs of the app menu the desktop has started a process. GNOME and KDE
// give every program a group of its own named after it.
func startedAs(cgroup string) []string {
	var ids []string
	for _, part := range strings.Split(cgroup, "/") {
		part = strings.TrimSpace(part)
		base, ok := strings.CutPrefix(part, "app-")
		if !ok {
			continue
		}
		base = strings.TrimSuffix(strings.TrimSuffix(base, ".scope"), ".service")
		base, _, _ = strings.Cut(base, "@")
		if i := strings.LastIndex(base, "-"); i > 0 { // process ID or a random number
			if tail := base[i+1:]; strings.Trim(tail, "0123456789abcdef") == "" {
				base = base[:i]
			}
		}
		id := unescapeUnit(base)
		ids = append(ids, id)
		if _, rest, ok := strings.Cut(base, "-"); ok { // app-gnome-ID, app-flatpak-ID
			ids = append(ids, unescapeUnit(rest))
		}
	}
	return ids
}

// unescapeUnit undoes systemd's way to write special characters (\x2d is "-").
func unescapeUnit(s string) string {
	var b strings.Builder
	for i := 0; i < len(s); i++ {
		if s[i] == '\\' && i+3 < len(s) && s[i+1] == 'x' {
			if n, err := strconv.ParseUint(s[i+2:i+4], 16, 8); err == nil {
				b.WriteByte(byte(n))
				i += 3
				continue
			}
		}
		b.WriteByte(s[i])
	}
	return b.String()
}

// runningOf looks for processes of uid that belong to one of the programs.
func runningOf(proc string, uid uint32, apps []app) map[int]app {
	found := map[int]app{}
	if len(apps) == 0 {
		return found
	}
	byID, byExe := map[string]app{}, map[string]app{}
	for _, a := range apps {
		byID[a.id] = a
		if a.flatpak != "" {
			byID[a.flatpak] = a
		}
		if a.exe != "" {
			byExe[a.exe], byExe[a.path] = a, a
		}
	}
	entries, _ := os.ReadDir(proc)
	for _, e := range entries {
		pid, err := strconv.Atoi(e.Name())
		if err != nil || !ownedBy(proc, e.Name(), uid) {
			continue
		}
		dir := filepath.Join(proc, e.Name())
		cmd, _ := os.ReadFile(filepath.Join(dir, "cmdline"))
		if strings.Contains(string(cmd), "\x00--gapplication-service") {
			continue // waits in the background since login, without a window
		}
		cg, _ := os.ReadFile(filepath.Join(dir, "cgroup"))
		hit := false
		for _, id := range startedAs(string(cg)) {
			if a, ok := byID[id]; ok {
				found[pid], hit = a, true
				break
			}
		}
		if hit {
			continue
		}
		exe, _ := os.Readlink(filepath.Join(dir, "exe"))
		exe = strings.TrimSuffix(exe, " (deleted)")
		if a, ok := byExe[exe]; ok {
			found[pid] = a
			continue
		}
		if helpers.MatchString(filepath.Base(exe)) { // a script: the program is its first argument
			for i, arg := range strings.SplitN(string(cmd), "\x00", 5) {
				if i == 0 || i > 3 || !strings.HasPrefix(arg, "/") {
					continue
				}
				if real, err := filepath.EvalSymlinks(arg); err == nil {
					arg = real // Fedora: /usr/local/sbin is a link to bin
				}
				if a, ok := byExe[arg]; ok {
					found[pid] = a
					break
				}
			}
		}
	}
	return found
}

// closeApps ends blocked programs and returns their names. hard: those that were asked before.
func closeApps(proc string, uid uint32, apps []app, asked map[int]bool) (names []string) {
	running := runningOf(proc, uid, apps)
	maps.DeleteFunc(asked, func(pid int, _ bool) bool { _, ok := running[pid]; return !ok })
	for pid, a := range running {
		sig := syscall.SIGTERM
		if asked[pid] {
			sig = syscall.SIGKILL
		}
		asked[pid] = true
		if syscall.Kill(pid, sig) == nil && !slices.Contains(names, a.name) {
			names = append(names, a.name)
		}
	}
	return names
}

// --- GNOME's parental controls ---

const accounts = "org.freedesktop.Accounts"

// appFilter is GNOME's list: paths and Flatpaks, Allow = only these.
type appFilter struct {
	Allow bool     `json:"allow"`
	List  []string `json:"list"`
}

func shellFilter(apps []app) appFilter {
	f := appFilter{List: []string{}}
	for _, a := range apps {
		if a.ref != "" {
			f.List = append(f.List, a.ref)
		} else if a.exe != "" {
			f.List = append(f.List, a.path)
			if a.exe != a.path {
				f.List = append(f.List, a.exe)
			}
		}
	}
	slices.Sort(f.List)
	f.List = slices.Compact(f.List)
	return f
}

func readShellFilter(uid uint32) (appFilter, error) {
	var f appFilter
	out, err := exec.Command("busctl", "--json=short", "get-property", accounts, fmt.Sprintf("/org/freedesktop/Accounts/User%d", uid),
		"com.endlessm.ParentalControls.AppFilter", "AppFilter").Output()
	if err != nil {
		return f, err
	}
	var v struct {
		Data []json.RawMessage `json:"data"`
	}
	if err := json.Unmarshal(out, &v); err != nil || len(v.Data) != 2 {
		return f, fmt.Errorf("unexpected answer %q", out)
	}
	return f, cmp.Or(json.Unmarshal(v.Data[0], &f.Allow), json.Unmarshal(v.Data[1], &f.List))
}

func writeShellFilter(uid uint32, f appFilter) error {
	args := []string{"call", accounts, fmt.Sprintf("/org/freedesktop/Accounts/User%d", uid), "org.freedesktop.DBus.Properties", "Set", "ssv",
		"com.endlessm.ParentalControls.AppFilter", "AppFilter", "(bas)", strconv.FormatBool(f.Allow), strconv.Itoa(len(f.List))}
	return RunCommand("busctl", append(args, f.List...)...)
}

func blockedText(what, by string) string {
	if by == "" {
		return fmt.Sprintf(i18n.T("“%s” is not open for you. Ask your parents if you need it."), what)
	}
	return fmt.Sprintf(i18n.T("“%s” is not open for you. Ask %s if you need it."), what, by)
}
