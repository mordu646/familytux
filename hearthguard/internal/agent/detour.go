package agent

import (
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Detours (added by FamilyTux): a VPN or Tor carries web connections past the lists of sites.go.
// They are not blocked, because some families need a VPN. The parents only learn that there is
// one, and the child's window says so. What goes through it stays unknown.

const keepDetours = 20

// ownTunnel is how the parents' own PC reaches this one from elsewhere. Only its traffic goes
// through it, nothing the child opens, and only root can create or rename such a device.
const ownTunnel = "familytux"

// lookForDetours notes what has appeared since the last look. Call it with a.mu held.
func (a *Agent) lookForDetours(now time.Time) {
	if a.Detours == nil || !a.st.Watch || !a.restricted() {
		a.detours = nil
		return
	}
	if !a.active {
		return // somebody else may use the PC, that is none of our business
	}
	var list []protocol.Detour
	for _, d := range a.Detours(a.uid) {
		d.At = a.clock(now).UTC().Truncate(time.Second)
		if i := slices.IndexFunc(a.detours, func(o protocol.Detour) bool { return o.Kind == d.Kind && o.Name == d.Name }); i >= 0 {
			d.At = a.detours[i].At
		}
		if len(list) < keepDetours {
			list = append(list, d)
		}
	}
	a.detours = list
}

// FindDetours looks at the network of this PC and at the programs of uid.
func FindDetours(uid uint32) []protocol.Detour { return findDetours("/sys", "/proc", uid) }

func findDetours(sys, proc string, uid uint32) (found []protocol.Detour) {
	nets, _ := os.ReadDir(filepath.Join(sys, "class/net"))
	for _, n := range nets {
		if n.Name() == ownTunnel {
			continue
		}
		dir := filepath.Join(sys, "class/net", n.Name())
		uevent, _ := os.ReadFile(filepath.Join(dir, "uevent"))
		flags, _ := os.ReadFile(filepath.Join(dir, "tun_flags"))
		tun, err := strconv.ParseUint(strings.TrimSpace(string(flags)), 0, 32)
		// 1 = a tunnel for addresses, 2 = a network card of a virtual machine
		if slices.Contains(strings.Fields(string(uevent)), "DEVTYPE=wireguard") || err == nil && tun&3 == 1 {
			found = append(found, protocol.Detour{Kind: "vpn", Name: n.Name()})
		}
	}
	entries, _ := os.ReadDir(proc)
	for _, e := range entries {
		if _, err := strconv.Atoi(e.Name()); err != nil || !ownedBy(proc, e.Name(), uid) {
			continue
		}
		if programName(proc, e.Name()) == "tor" {
			return append(found, protocol.Detour{Kind: "tor", Name: "Tor"})
		}
	}
	return found
}
