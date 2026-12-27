package agent

import (
	"bytes"
	"context"
	"fmt"
	"log"
	"net"
	"slices"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Direct sync between a child's PCs: every agent regularly sends its own totals to the
// child's other devices (to the known addresses and as a broadcast in the home network)
// and takes over theirs – so the total time is right even when the main PC is off.

// PeerAddr: sender of a device's last valid report. Sent protects against a recorded old
// report from elsewhere redirecting the address.
type PeerAddr struct {
	Addr string    `json:"addr"` // IP:Port
	Sent time.Time `json:"sent"`
	At   time.Time `json:"at"` // received (own clock)
}

// peerSeen: when the last valid report arrived from each device.
func (a *Agent) peerSeen() map[string]time.Time {
	if len(a.st.PeerHeard) == 0 {
		return nil
	}
	m := map[string]time.Time{}
	for dev, p := range a.st.PeerHeard {
		m[dev] = p.At
	}
	return m
}

// localAddrs: own IPv4 addresses in the home network (without loopback).
func localAddrs() []string {
	addrs, _ := net.InterfaceAddrs()
	var out []string
	for _, ad := range addrs {
		if ipn, ok := ad.(*net.IPNet); ok && ipn.IP.To4() != nil && ipn.IP.IsPrivate() {
			out = append(out, ipn.IP.String())
		}
	}
	return out
}

// ListenPeers opens the UDP port for syncing (broadcast allowed).
func ListenPeers(addr string) (*net.UDPConn, error) {
	lc := net.ListenConfig{Control: func(_, _ string, c syscall.RawConn) error {
		var serr error
		err := c.Control(func(fd uintptr) {
			serr = syscall.SetsockoptInt(int(fd), syscall.SOL_SOCKET, syscall.SO_BROADCAST, 1)
		})
		if err != nil {
			return err
		}
		return serr
	}}
	pc, err := lc.ListenPacket(context.Background(), "udp4", addr)
	if err != nil {
		return nil, err
	}
	return pc.(*net.UDPConn), nil
}

// ServePeers accepts reports from the other devices until ctx ends.
func (a *Agent) ServePeers(ctx context.Context, conn *net.UDPConn) {
	go func() { <-ctx.Done(); conn.Close() }()
	buf := make([]byte, protocol.MaxPeerPacket+1)
	for {
		n, from, err := conn.ReadFromUDP(buf)
		if err != nil {
			if ctx.Err() != nil {
				return
			}
			log.Printf("Receiving sync: %v", err)
			time.Sleep(time.Second)
			continue
		}
		a.takeReport(buf[:n], from)
	}
}

// takeReport takes over a valid report. Only what is signed with the child's key and
// comes from one of its devices is accepted. Checking happens without the lock –
// garbage from the network does not hold up the agent.
func (a *Agent) takeReport(pkt []byte, from *net.UDPAddr) bool {
	a.mu.Lock()
	key := a.st.GroupKey
	a.mu.Unlock()
	r, err := protocol.OpenReport(key, pkt)
	if err != nil || len(r.Totals) > 3 {
		return false // another child, another program, forged or nonsense
	}
	a.mu.Lock()
	defer a.mu.Unlock()
	days, ok := a.st.Peers[r.DeviceID]
	if !ok || r.DeviceID == a.Cfg.DeviceID || !bytes.Equal(key, a.st.GroupKey) {
		return false // not (or no longer) a device of this child
	}
	// Only today and yesterday by our own clock: a PC whose clock is ahead cannot bring
	// in times for future days.
	local := a.clock(a.Now())
	for _, d := range []string{protocol.Day(local), protocol.Day(local.AddDate(0, 0, -1))} {
		if sec, ok := r.Totals[d]; ok {
			days[d] = max(days[d], min(max(sec, 0), 86400))
		}
	}
	protocol.PruneDays(days, local)
	sent := r.Sent
	if limit := local.Add(5 * time.Minute); sent.After(limit) {
		sent = limit // do not trust the other PC's clock blindly
	}
	if last := a.st.PeerHeard[r.DeviceID]; from != nil && sent.After(last.Sent) {
		a.st.PeerHeard[r.DeviceID] = PeerAddr{from.String(), sent, local} // current address (DHCP)
	}
	return true
}

// report: own report (today and yesterday) and targets – nil as long as the device does
// not belong to a child with other devices. port: for addresses from the main app
// (addresses heard from come with their own port).
func (a *Agent) report(port int) ([]byte, []string) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if len(a.st.GroupKey) == 0 || len(a.st.Peers) == 0 {
		return nil, nil
	}
	local := a.clock(a.Now())
	totals := map[string]int{}
	for _, t := range []time.Time{local, local.AddDate(0, 0, -1)} {
		if sec, ok := a.st.Totals[protocol.Day(t)]; ok {
			totals[protocol.Day(t)] = sec
		}
	}
	pkt, err := protocol.SealReport(a.st.GroupKey, protocol.PeerReport{DeviceID: a.Cfg.DeviceID, Totals: totals, Sent: local})
	if err != nil {
		log.Printf("Sync: %v", err)
		return nil, nil
	}
	// to the address last heard from and to the main app's – after an address change
	// at least one of them is right
	var hosts []string
	for dev := range a.st.Peers {
		targets := []string{a.st.PeerHeard[dev].Addr}
		for _, h := range a.st.PeerHosts[dev] {
			targets = append(targets, peerTarget(h, port))
		}
		for _, h := range targets {
			if h != "" && !slices.Contains(hosts, h) {
				hosts = append(hosts, h)
			}
		}
	}
	return pkt, hosts
}

// peerTarget: the host from the main app's SSH target ("ssh://account@host:2222",
// "account@host", "[fe80::1]" …), plus the sync port.
func peerTarget(sshDest string, port int) string {
	h := strings.TrimPrefix(sshDest, "ssh://")
	h = h[strings.LastIndex(h, "@")+1:]
	if host, _, err := net.SplitHostPort(h); err == nil {
		h = host
	}
	h = strings.Trim(h, "[]")
	if h == "" {
		return ""
	}
	return net.JoinHostPort(h, strconv.Itoa(port))
}

// SendPeers sends the own report to all known devices and (with broadcast) to everyone in
// the home network.
func (a *Agent) SendPeers(conn *net.UDPConn, port int, broadcast bool) {
	pkt, hosts := a.report(port)
	if pkt == nil {
		return
	}
	if broadcast {
		hosts = append(hosts, net.JoinHostPort("255.255.255.255", strconv.Itoa(port)))
	}
	for _, hp := range hosts {
		h, p, err := net.SplitHostPort(hp)
		if err != nil {
			continue
		}
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		addrs, err := net.DefaultResolver.LookupNetIP(ctx, "ip4", h)
		cancel()
		if err != nil || len(addrs) == 0 {
			continue // cannot be resolved right now – the broadcast may reach it
		}
		pn, _ := strconv.Atoi(p)
		conn.WriteToUDP(pkt, &net.UDPAddr{IP: addrs[0].AsSlice(), Port: pn})
	}
}

// RunPeers opens the port (retrying at every interval on errors – e.g. if one of the
// child's programs had taken it at startup), accepts reports and sends its own at every
// interval until ctx ends.
func (a *Agent) RunPeers(ctx context.Context, port int, every time.Duration) {
	t := time.NewTicker(every)
	defer t.Stop()
	var conn *net.UDPConn
	for {
		if conn == nil {
			c, err := ListenPeers(fmt.Sprintf(":%d", port))
			a.mu.Lock()
			if a.peerErr = ""; err != nil {
				a.peerErr = err.Error()
			}
			a.mu.Unlock()
			if err == nil {
				conn = c
				go a.ServePeers(ctx, conn)
			}
		}
		if conn != nil {
			a.SendPeers(conn, port, true)
		}
		select {
		case <-ctx.Done():
			return
		case <-t.C:
		}
	}
}

// ReportForTest: report and targets (for tests only).
func (a *Agent) ReportForTest(port int) ([]byte, []string) { return a.report(port) }
