package agent

import (
	"net/netip"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

func TestFindDetours(t *testing.T) {
	sys, proc := t.TempDir(), t.TempDir()
	put := func(path, text string) {
		p := filepath.Join(sys, "class/net", path)
		os.MkdirAll(filepath.Dir(p), 0o755)
		os.WriteFile(p, []byte(text), 0o644)
	}
	put("wlp2s0/uevent", "DEVTYPE=wlan\nINTERFACE=wlp2s0\n")
	put("wg0/uevent", "DEVTYPE=wireguard\nINTERFACE=wg0\n")
	put("familytux/uevent", "DEVTYPE=wireguard\nINTERFACE=familytux\n") // how the parents reach this PC
	put("tun0/tun_flags", "0x1001\n")
	put("vnet3/tun_flags", "0x5002\n") // a virtual machine
	os.MkdirAll(filepath.Join(proc, "77"), 0o755)
	os.WriteFile(filepath.Join(proc, "77/status"), []byte("Name:\ttor\nUid:\t1001\t1001\t1001\t1001\n"), 0o644)
	os.Symlink("/home/x/tor-browser/Browser/TorBrowser/Tor/tor", filepath.Join(proc, "77/exe"))
	found := findDetours(sys, proc, 1001)
	names := ""
	for _, d := range found {
		names += d.Kind + ":" + d.Name + " "
	}
	if names != "vpn:tun0 vpn:wg0 tor:Tor " {
		t.Fatal(names)
	}
	if found := findDetours(sys, proc, 1002); len(found) != 2 {
		t.Fatal("Tor of somebody else", found)
	}
}

func TestWords(t *testing.T) {
	f := protocol.FilterList{Words: []string{"porn", "xxx"}, Except: []string{"kein-porn.de"}}
	out := netip.MustParseAddr("93.184.216.34")
	for host, want := range map[string]bool{"www.pornseite.example": false, "a.xxx": false, "wikipedia.org": true, "hilfe.kein-porn.de": true, "": true, "cloudflare-ech.com": false} {
		if got := siteAllowed(f, host, out, func() bool { return true }); got != want {
			t.Errorf("%q: %v", host, got)
		}
	}
	f.Mode, f.List = protocol.FilterAllow, []string{"xxx.example"}
	if !siteAllowed(f, "xxx.example", out, func() bool { return true }) || siteAllowed(f, "b.xxx", out, func() bool { return false }) {
		t.Error("list of allowed sites")
	}
}

func TestTries(t *testing.T) {
	l := &limits{told: map[string]time.Time{}}
	for range 5 {
		l.refused("site", "a.xxx", "xxx", false) // the browser tries again by itself
	}
	l.refused("site", "b.de", "", true)
	got, _ := l.Report()
	if len(got) != 2 || got[1].Tries != 1 || got[1].Count != 5 || got[1].Word != "xxx" || got[0].Tries != 0 {
		t.Fatalf("%+v", got)
	}
	l.blocked[1].Last = l.blocked[1].Last.Add(-time.Minute)
	l.refused("site", "a.xxx", "xxx", false)
	if got, _ := l.Report(); got[0].Tries != 2 {
		t.Fatalf("%+v", got)
	}
}

func TestTriesWakeTheParents(t *testing.T) {
	l := &limits{told: map[string]time.Time{}}
	a := &Agent{Limits: l}
	before := a.revision()
	try := func(name, word string, tries int) string {
		l.blocked = []protocol.Blocked{{Kind: "site", Name: name, Word: word, Tries: tries}}
		return a.revision()
	}
	if try("a.de", "", 2) != before || try("a.de", "", 3) == before || try("a.xxx", "xxx", 1) == before {
		t.Error("revision")
	}
}
