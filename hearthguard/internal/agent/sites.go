package agent

import (
	"bufio"
	"bytes"
	"context"
	"crypto/tls"
	"encoding/hex"
	"errors"
	"fmt"
	"html"
	"io"
	"log"
	"net"
	"net/http"
	"net/netip"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/Woitzi/hearthguard/internal/i18n"
	"github.com/Woitzi/hearthguard/internal/protocol"
)

// Websites (added by FamilyTux): the kernel hands the web connections of the managed account –
// and only of this account – to the agent. It reads the name of the site that every browser
// sends in the clear at the beginning, and passes the connection on or closes it. Nothing is
// decrypted, no certificate is installed, and only what was refused is noted.

const (
	nftTable  = "familytux"
	sniffTime = 3 * time.Second // whoever says nothing by then waits for the server to begin
	sniffMax  = 64 << 10
)

// noDetour: names that would hide from the agent which site is meant (encrypted name lookup
// and encrypted hello). Browsers do without them if they cannot be reached.
var noDetour = []string{"cloudflare-ech.com", "cloudflare-dns.com", "one.one.one.one", "dns.google", "dns.quad9.net",
	"doh.opendns.com", "dns.nextdns.io", "dns.adguard-dns.com", "doh.cleanbrowsing.org", "dns0.eu"}

// browserNeeds: what browsers call by themselves, also when only listed sites are allowed.
var browserNeeds = []string{"detectportal.firefox.com", "mozilla.net", "services.mozilla.com", "safebrowsing.googleapis.com",
	"update.googleapis.com", "clientservices.googleapis.com", "optimizationguide-pa.googleapis.com"}

// matchHost: is host the listed domain or below it?
func matchHost(host string, list []string) bool {
	return slices.ContainsFunc(list, func(d string) bool { return host == d || strings.HasSuffix(host, "."+d) })
}

func cleanHost(h string) string {
	if name, _, err := net.SplitHostPort(h); err == nil {
		h = name
	}
	return strings.ToLower(strings.TrimSuffix(strings.Trim(h, "[]"), "."))
}

// siteAllowed decides about a connection. host may be empty (no name sent); browser is only
// asked when it matters, because finding out takes a moment.
func siteAllowed(f protocol.FilterList, host string, dst netip.Addr, browser func() bool) bool {
	if !f.On() {
		return true
	}
	if matchHost(host, noDetour) || wordIn(f, host) != "" {
		return false
	}
	if f.Mode == "" {
		return true
	}
	if f.Mode == protocol.FilterBlock {
		return !matchHost(host, f.List)
	}
	if ip, err := netip.ParseAddr(host); host == "" || err == nil {
		if err == nil {
			dst = ip
		}
		if dst.IsPrivate() || dst.IsLoopback() || dst.IsLinkLocalUnicast() {
			return true // the router or a printer at home
		}
		host = ""
	}
	return host != "" && (matchHost(host, f.List) || matchHost(host, browserNeeds)) || !browser()
}

// wordIn returns the word because of which the site is not open. What a parent has allowed by
// name stays open.
func wordIn(f protocol.FilterList, host string) string {
	if len(f.Words) == 0 || matchHost(host, f.Except) || f.Mode == protocol.FilterAllow && matchHost(host, f.List) {
		return ""
	}
	if i := slices.IndexFunc(f.Words, func(w string) bool { return w != "" && strings.Contains(host, w) }); i >= 0 {
		return f.Words[i]
	}
	return ""
}

var errSeen = errors.New("seen")

// readOnly plays a connection to the TLS code that only listens.
type readOnly struct {
	net.Conn
	r io.Reader
}

func (c readOnly) Read(p []byte) (int, error)       { return c.r.Read(p) }
func (c readOnly) Write([]byte) (int, error)        { return 0, io.ErrClosedPipe }
func (c readOnly) SetDeadline(time.Time) error      { return nil }
func (c readOnly) SetReadDeadline(time.Time) error  { return nil }
func (c readOnly) SetWriteDeadline(time.Time) error { return nil }

// sniff reads the beginning of a connection and returns the name of the site ("" = none),
// whether it was plain HTTP, and everything read so far.
func sniff(r io.Reader) (host string, plain bool, read []byte) {
	var buf bytes.Buffer
	tee := io.TeeReader(io.LimitReader(r, sniffMax), &buf)
	first := make([]byte, 1)
	if _, err := io.ReadFull(tee, first); err != nil {
		return "", false, buf.Bytes()
	}
	rest := io.MultiReader(bytes.NewReader(first), tee)
	if first[0] == 0x16 { // TLS handshake
		tls.Server(readOnly{r: rest}, &tls.Config{GetConfigForClient: func(h *tls.ClientHelloInfo) (*tls.Config, error) {
			host = cleanHost(h.ServerName)
			return nil, errSeen
		}}).Handshake()
		return host, false, buf.Bytes()
	}
	if first[0] >= 'A' && first[0] <= 'Z' {
		if req, err := http.ReadRequest(bufio.NewReader(rest)); err == nil {
			return cleanHost(req.Host), true, buf.Bytes()
		}
	}
	return "", false, buf.Bytes()
}

// originalDst: where the connection was going before the kernel handed it over.
func originalDst(c *net.TCPConn) (netip.AddrPort, error) {
	raw, err := c.SyscallConn()
	if err != nil {
		return netip.AddrPort{}, err
	}
	const soOriginalDst = 80 // the same number for IPv4 and IPv6
	var dst netip.AddrPort
	six := c.LocalAddr().(*net.TCPAddr).IP.To4() == nil
	if e := raw.Control(func(fd uintptr) {
		if six {
			var m *syscall.IPv6MTUInfo // begins with the address, big enough
			if m, err = syscall.GetsockoptIPv6MTUInfo(int(fd), syscall.IPPROTO_IPV6, soOriginalDst); err == nil {
				p := m.Addr.Port
				dst = netip.AddrPortFrom(netip.AddrFrom16(m.Addr.Addr), p<<8|p>>8)
			}
			return
		}
		var m *syscall.IPv6Mreq // 16 bytes, exactly a sockaddr_in
		if m, err = syscall.GetsockoptIPv6Mreq(int(fd), syscall.IPPROTO_IP, soOriginalDst); err == nil {
			b := m.Multiaddr
			dst = netip.AddrPortFrom(netip.AddrFrom4([4]byte(b[4:8])), uint16(b[2])<<8|uint16(b[3]))
		}
	}); e != nil {
		return dst, e
	}
	return dst, err
}

// sites is the relay for the web connections.
type sites struct {
	uid     uint32
	blocked func(host, word string, quiet bool) // a refused site
	by      func() string                       // what the parent is called

	mu    sync.Mutex
	rules protocol.FilterList
	open  map[net.Conn]string // running connections with the name of the site
	seen  time.Time           // when a browser last got through
	ports [2]int
	stop  context.CancelFunc
	lns   []net.Listener
}

// set applies new rules. What is no longer allowed ends right away.
func (s *sites) set(f protocol.FilterList) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.rules = protocol.FilterList{Mode: f.Mode, List: slices.Clone(f.List), Words: slices.Clone(f.Words), Except: slices.Clone(f.Except)}
	if !f.On() {
		s.close()
		return nftRemove()
	}
	if s.lns == nil {
		if err := s.listen(); err != nil {
			return err
		}
	}
	for c, host := range s.open {
		if !siteAllowed(s.rules, host, netip.Addr{}, func() bool { return host != "" }) {
			c.Close()
		}
	}
	return s.redirect()
}

// redirect (again) writes the kernel's rules, e.g. after another program has cleared them.
func (s *sites) redirect() error {
	cmd := exec.Command("nft", "-f", "-")
	cmd.Stdin = strings.NewReader(nftRules(s.uid, s.ports))
	if out, err := cmd.CombinedOutput(); err != nil {
		return fmt.Errorf("nft: %v: %s", err, strings.TrimSpace(string(out)))
	}
	return nil
}

func nftRules(uid uint32, ports [2]int) string {
	return fmt.Sprintf(`table inet %[1]s
delete table inet %[1]s
table inet %[1]s {
	chain web {
		type nat hook output priority -100; policy accept;
		meta skuid %[2]d ip daddr != 127.0.0.0/8 tcp dport { 80, 443 } redirect to :%[3]d
		meta skuid %[2]d ip6 daddr != ::1 tcp dport { 80, 443 } redirect to :%[4]d
	}
	chain detour {
		type filter hook output priority 0; policy accept;
		meta skuid %[2]d udp dport { 443, 853 } reject
		meta skuid %[2]d tcp dport 853 reject
	}
}
`, nftTable, uid, ports[0], ports[1])
}

func nftRemove() error {
	if _, err := exec.LookPath("nft"); err != nil {
		return nil // then there is nothing to remove either
	}
	cmd := exec.Command("nft", "-f", "-")
	cmd.Stdin = strings.NewReader(fmt.Sprintf("table inet %[1]s\ndelete table inet %[1]s\n", nftTable))
	if out, err := cmd.CombinedOutput(); err != nil {
		return fmt.Errorf("nft: %v: %s", err, strings.TrimSpace(string(out)))
	}
	return nil
}

func (s *sites) listen() error {
	ctx, stop := context.WithCancel(context.Background())
	for i, addr := range []string{"127.0.0.1:0", "[::1]:0"} {
		ln, err := net.Listen("tcp", addr)
		if err != nil {
			if i == 1 { // a PC without IPv6
				s.ports[1] = s.ports[0]
				break
			}
			stop()
			return err
		}
		s.ports[i] = ln.Addr().(*net.TCPAddr).Port
		s.lns = append(s.lns, ln)
		go func() {
			for {
				c, err := ln.Accept()
				if err != nil {
					if ctx.Err() != nil || errors.Is(err, net.ErrClosed) {
						return
					}
					time.Sleep(100 * time.Millisecond) // e.g. too many open files
					continue
				}
				go s.serve(ctx, c.(*net.TCPConn))
			}
		}()
	}
	s.stop, s.open = stop, map[net.Conn]string{}
	return nil
}

func (s *sites) close() {
	if s.stop != nil {
		s.stop()
	}
	for _, ln := range s.lns {
		ln.Close()
	}
	s.lns, s.stop = nil, nil // running connections may go on
}

func (s *sites) serve(ctx context.Context, c *net.TCPConn) {
	defer c.Close()
	dst, err := originalDst(c)
	if err == nil && (dst == c.LocalAddr().(*net.TCPAddr).AddrPort() || dst.Addr().IsLoopback()) {
		return // somebody called the relay directly
	}
	lost := err != nil // then only the name says where it was going
	c.SetReadDeadline(time.Now().Add(sniffTime))
	host, plain, begin := sniff(c)
	c.SetReadDeadline(time.Time{})
	s.mu.Lock()
	rules, last := s.rules, s.seen
	s.mu.Unlock()
	isBrowser := sync.OnceValue(func() bool {
		return browserCalls("/proc", s.uid, c.RemoteAddr().(*net.TCPAddr).Port)
	})
	if lost && host == "" {
		return
	}
	if !siteAllowed(rules, host, dst.Addr(), isBrowser) {
		if host == "" {
			host = dst.Addr().String()
		}
		if !matchHost(host, noDetour) {
			// A page that is allowed often loads something from elsewhere. That is noted for
			// the parents, but the child has not called it and gets no message.
			s.blocked(host, wordIn(rules, host), rules.Mode == protocol.FilterAllow && time.Since(last) < 4*time.Second)
		}
		if plain {
			c.Write(blockedPage(host, s.by()))
			c.CloseWrite()
			io.Copy(io.Discard, io.LimitReader(c, sniffMax))
			return
		}
		c.SetLinger(0) // ends with a reset, so that the browser does not wait
		return
	}
	if rules.Mode == protocol.FilterAllow && matchHost(host, rules.List) {
		s.mu.Lock()
		s.seen = time.Now()
		s.mu.Unlock()
	}
	d := net.Dialer{Timeout: 15 * time.Second}
	port := map[bool]uint16{true: 80, false: 443}[plain]
	var up net.Conn
	if !lost {
		port = dst.Port()
		up, err = d.DialContext(ctx, "tcp", dst.String())
	}
	if err != nil && host != "" {
		// The browser thinks it is connected and does not try the other addresses any more.
		up, err = d.DialContext(ctx, "tcp", net.JoinHostPort(host, strconv.Itoa(int(port))))
	}
	if err != nil {
		c.SetLinger(0)
		return
	}
	defer up.Close()
	s.mu.Lock()
	if s.open != nil {
		s.open[c] = host
	}
	s.mu.Unlock()
	defer func() { s.mu.Lock(); delete(s.open, c); s.mu.Unlock() }()
	if _, err := up.Write(begin); err != nil {
		return
	}
	done := make(chan struct{})
	go func() {
		io.Copy(up, c)
		up.(*net.TCPConn).CloseWrite()
		close(done)
	}()
	io.Copy(c, up)
	c.CloseWrite()
	select {
	case <-done:
	case <-time.After(time.Minute): // the server has finished, nothing more to say
	}
}

// blockedPage answers a plain HTTP request. With HTTPS the browser shows its own error page,
// only a certificate of our own could change that, and that would break its protection.
func blockedPage(host, by string) []byte {
	body := `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>FamilyTux</title>
<style>body{font:18px/1.5 sans-serif;max-width:32em;margin:15vh auto;padding:0 1em;text-align:center;color:#2e3436}h1{font-size:1.5em}</style>
<h1>` + html.EscapeString(i18n.T("This page is not open for you")) + `</h1><p>` + html.EscapeString(blockedText(host, by)) + `</p>`
	return fmt.Appendf(nil, "HTTP/1.1 403 Forbidden\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: %d\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n%s", len(body), body)
}

// browsers by the name of their program. Only they are held to a list of allowed sites:
// games, updates and other programs need addresses that nobody could list.
var browsers = regexp.MustCompile(`(?i)^(firefox|firefox-bin|firefox-esr|librewolf|waterfox|floorp|zen|zen-bin|mullvadbrowser|tor-browser|palemoon|seamonkey|` +
	`chrome|google-chrome.*|chromium|chromium-browser|ungoogled-chromium|brave|brave-browser|vivaldi|vivaldi-bin|opera|msedge|microsoft-edge.*|yandex_browser|thorium|helium|` +
	`epiphany|webkitnetworkprocess|falkon|konqueror|qutebrowser|angelfish|midori|ladybird|requestserver|servo|dillo|netsurf.*|links|lynx|w3m)$`)

// browserCalls: does the local connection from this port belong to a browser of uid? If the
// program cannot be found, the answer is yes, to be on the safe side.
func browserCalls(proc string, uid uint32, port int) bool {
	inode := socketInode(proc, uid, port)
	if inode == "" {
		return true
	}
	link := "socket:[" + inode + "]"
	entries, _ := os.ReadDir(proc)
	for _, e := range entries {
		if _, err := strconv.Atoi(e.Name()); err != nil || !ownedBy(proc, e.Name(), uid) {
			continue
		}
		dir := filepath.Join(proc, e.Name(), "fd")
		fds, _ := os.ReadDir(dir)
		for _, fd := range fds {
			if l, _ := os.Readlink(filepath.Join(dir, fd.Name())); l == link {
				return browsers.MatchString(programName(proc, e.Name()))
			}
		}
	}
	return true
}

// programName: file name of the running program, also after an update has replaced it.
func programName(proc, pid string) string {
	exe, err := os.Readlink(filepath.Join(proc, pid, "exe"))
	if err != nil {
		return ""
	}
	return filepath.Base(strings.TrimSuffix(exe, " (deleted)"))
}

// socketInode looks up a connection by its local port in /proc/net/tcp and tcp6.
func socketInode(proc string, uid uint32, port int) string {
	want, id := strings.ToUpper(hex.EncodeToString([]byte{byte(port >> 8), byte(port)})), strconv.FormatUint(uint64(uid), 10)
	for _, name := range []string{"tcp", "tcp6"} {
		b, err := os.ReadFile(filepath.Join(proc, "net", name))
		if err != nil {
			continue
		}
		for line := range strings.Lines(string(b)) {
			f := strings.Fields(line)
			if len(f) > 9 && strings.HasSuffix(f[1], ":"+want) && f[7] == id && f[9] != "0" {
				return f[9]
			}
		}
	}
	return ""
}

func logErr(what string, err error) {
	if err != nil {
		log.Printf("%s: %v", what, err)
	}
}

// check puts the kernel's rules back if they are gone.
func (s *sites) check() error {
	if exec.Command("nft", "list", "table", "inet", nftTable).Run() == nil {
		return nil
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.redirect()
}
