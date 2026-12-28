package agent

import (
	"crypto/tls"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

func TestSiteAllowed(t *testing.T) {
	block := protocol.FilterList{Mode: protocol.FilterBlock, List: []string{"tiktok.com"}}
	allow := protocol.FilterList{Mode: protocol.FilterAllow, List: []string{"zdf.de"}}
	out, home := netip.MustParseAddr("93.184.216.34"), netip.MustParseAddr("192.168.1.1")
	cases := []struct {
		f       protocol.FilterList
		host    string
		dst     netip.Addr
		browser bool
		want    bool
	}{
		{protocol.FilterList{}, "tiktok.com", out, true, true},
		{block, "tiktok.com", out, true, false},
		{block, "www.tiktok.com", out, false, false}, // other programs, too
		{block, "nottiktok.com", out, true, true},
		{block, "", out, true, true},
		{block, "cloudflare-ech.com", out, true, false},
		{allow, "www.zdf.de", out, true, true},
		{allow, "example.org", out, true, false},
		{allow, "example.org", out, false, true}, // a game
		{allow, "", out, true, false},
		{allow, "", home, true, true},
		{allow, "192.168.1.1", home, true, true},
		{allow, "93.184.216.34", out, true, false},
		{allow, "detectportal.firefox.com", out, true, true},
	}
	for _, c := range cases {
		if got := siteAllowed(c.f, c.host, c.dst, func() bool { return c.browser }); got != c.want {
			t.Errorf("%s %q browser=%v: %v", c.f.Mode, c.host, c.browser, got)
		}
	}
}

func TestSniff(t *testing.T) {
	read := func(write func(net.Conn)) (string, bool, []byte) {
		a, b := net.Pipe()
		defer a.Close()
		go write(b)
		a.SetReadDeadline(time.Now().Add(time.Second))
		return sniff(a)
	}
	host, plain, begin := read(func(c net.Conn) { tls.Client(c, &tls.Config{ServerName: "www.Example.org"}).Handshake() })
	if host != "www.example.org" || plain || len(begin) < 100 || begin[0] != 0x16 {
		t.Fatalf("%q %v %d", host, plain, len(begin))
	}
	req := "GET / HTTP/1.1\r\nHost: Example.org:80\r\n\r\n"
	if host, plain, begin = read(func(c net.Conn) { c.Write([]byte(req)) }); host != "example.org" || !plain || string(begin) != req {
		t.Fatalf("%q %v %q", host, plain, begin)
	}
	if host, _, begin = read(func(c net.Conn) { c.Write([]byte("\x00\x01binary")) }); host != "" || len(begin) == 0 {
		t.Fatalf("%q %q", host, begin)
	}
	if host, _, begin = read(func(net.Conn) {}); host != "" || len(begin) != 0 { // says nothing
		t.Fatalf("%q %q", host, begin)
	}
}

func write(t *testing.T, path, text string) {
	t.Helper()
	os.MkdirAll(filepath.Dir(path), 0o755)
	if err := os.WriteFile(path, []byte(text), 0o644); err != nil {
		t.Fatal(err)
	}
}

func TestListAndBlockApps(t *testing.T) {
	root := t.TempDir()
	sys, own := filepath.Join(root, "usr/share/applications"), filepath.Join(root, "home/kim/.local/share/applications")
	entry := func(name, exec, more string) string {
		return "[Desktop Entry]\nType=Application\nName=" + name + "\nName[de]=" + name + " de\nExec=" + exec + "\n" + more + "\n[Desktop Action new]\nName=Other\nExec=other\n"
	}
	write(t, filepath.Join(sys, "steam.desktop"), entry("Steam", "/usr/bin/steam %U", ""))
	write(t, filepath.Join(sys, "game.desktop"), entry("Game", "env A=b /usr/bin/python3 /opt/game.py", ""))
	write(t, filepath.Join(sys, "writer.desktop"), entry("Writer", "/usr/bin/office --writer", ""))
	write(t, filepath.Join(sys, "calc.desktop"), entry("Calc", "/usr/bin/office --calc", ""))
	write(t, filepath.Join(sys, "hidden.desktop"), entry("Hidden", "/usr/bin/h", "NoDisplay=true"))
	write(t, filepath.Join(sys, "bid.mordulab.FamilyTux.desktop"), entry("FamilyTux", "familytux", ""))
	write(t, filepath.Join(root, "var/lib/flatpak/exports/share/applications/org.x.Y.desktop"), entry("Y", "/usr/bin/flatpak run org.x.Y", "X-Flatpak=org.x.Y"))
	write(t, filepath.Join(own, "steam.desktop"), "[Desktop Entry]\nHidden=true\n") // the child tries to hide it
	os.MkdirAll(filepath.Join(root, "var/lib/flatpak/app/org.x.Y"), 0o755)
	os.Symlink("x86_64/stable", filepath.Join(root, "var/lib/flatpak/app/org.x.Y/current"))

	apps := listApps(root, "/home/kim", "de")
	var ids []string
	for _, a := range apps {
		ids = append(ids, a.id+"="+a.name+"="+a.exe)
	}
	want := []string{"calc=Calc de=/usr/bin/office", "game=Game de=", "steam=Steam de=/usr/bin/steam", "writer=Writer de=/usr/bin/office", "org.x.Y=Y de="}
	if !slices.Equal(ids, want) {
		t.Fatalf("%q", ids)
	}
	pick := func(mode string, list ...string) (names []string) {
		for _, a := range blockedApps(protocol.FilterList{Mode: mode, List: list}, apps) {
			names = append(names, a.id)
			if a.id == "calc" && a.exe != "" {
				t.Error("closing calc would close writer as well")
			}
		}
		return names
	}
	if got := pick("", "steam"); got != nil {
		t.Errorf("%q", got)
	}
	if got := pick("block", "calc", "steam"); !slices.Equal(got, []string{"calc", "steam"}) {
		t.Errorf("%q", got)
	}
	if got := pick("allow", "writer"); !slices.Equal(got, []string{"calc", "game", "steam", "org.x.Y"}) {
		t.Errorf("%q", got)
	}
	if f := shellFilter(blockedApps(protocol.FilterList{Mode: "block", List: []string{"steam", "org.x.Y"}}, apps)); !slices.Equal(f.List, []string{"/usr/bin/steam", "app/org.x.Y/x86_64/stable"}) {
		t.Errorf("%q", f.List)
	}
}

func TestRunningOf(t *testing.T) {
	proc := t.TempDir()
	add := func(pid, uid, cgroup, exe, cmd string) {
		write(t, filepath.Join(proc, pid, "status"), "Name:\tx\nUid:\t"+uid+"\t"+uid+"\t"+uid+"\t"+uid+"\n")
		write(t, filepath.Join(proc, pid, "cgroup"), "0::/user.slice/user-1001.slice/user@1001.service/app.slice/"+cgroup+"\n")
		write(t, filepath.Join(proc, pid, "cmdline"), strings.ReplaceAll(cmd, " ", "\x00"))
		os.Symlink(exe, filepath.Join(proc, pid, "exe"))
	}
	add("10", "1001", "app-gnome-prism\\x2dlauncher-4711.scope", "/usr/lib/jvm/java", "java x")
	add("11", "1001", "app-flatpak-org.x.Y-99.scope", "/usr/bin/bwrap", "bwrap")
	add("12", "1001", "vte-spawn-1.scope", "/usr/bin/steam (deleted)", "steam")
	add("13", "1000", "vte-spawn-1.scope", "/usr/bin/steam", "steam") // somebody else
	add("14", "1001", "vte-spawn-1.scope", "/usr/bin/python3.15", "python3 /opt/tool")
	add("15", "1001", "vte-spawn-1.scope", "/usr/bin/cat", "cat /opt/tool")
	add("16", "1001", "app-org.gnome.Software@autostart.service", "/usr/bin/gnome-software", "gnome-software --gapplication-service")
	add("17", "1001", "app-org.kde.kate-0123abcd.scope", "/usr/bin/kate", "kate")
	got := runningOf(proc, 1001, []app{{id: "prism-launcher", name: "Prism"}, {id: "org.x.Y", flatpak: "org.x.Y"}, {id: "steam", exe: "/usr/bin/steam", path: "/usr/bin/steam"},
		{id: "tool", exe: "/opt/tool", path: "/opt/tool"}, {id: "org.gnome.Software", exe: "/usr/bin/gnome-software"}, {id: "org.kde.kate"}})
	var pids []int
	for pid := range got {
		pids = append(pids, pid)
	}
	slices.Sort(pids)
	if !slices.Equal(pids, []int{10, 11, 12, 14, 17}) {
		t.Fatalf("%v", pids)
	}
}

func TestNftRules(t *testing.T) {
	r := nftRules(1001, [2]int{4000, 5000})
	for _, w := range []string{"meta skuid 1001 ip daddr != 127.0.0.0/8 tcp dport { 80, 443 } redirect to :4000", "redirect to :5000", "udp dport { 443, 853 } reject"} {
		if !strings.Contains(r, w) {
			t.Errorf("%q is missing", w)
		}
	}
}

type fakeLimits struct{ f protocol.Filter }

func (l *fakeLimits) Set(f protocol.Filter, _ bool, _ func(string, string)) { l.f = f }
func (l *fakeLimits) Report() ([]protocol.Blocked, string) {
	return []protocol.Blocked{{Name: "x"}}, ""
}
func (l *fakeLimits) Apps() []protocol.App { return []protocol.App{{ID: "steam"}} }

// SetFakeLimits for the tests from outside.
func SetFakeLimits(a *Agent) func() protocol.Filter {
	l := &fakeLimits{}
	a.Limits = l
	return func() protocol.Filter { return l.f }
}
