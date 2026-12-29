package agent

import (
	"net"
	"net/http"
	"net/netip"
	"os"
	"os/exec"
	"strings"
	"testing"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

// TestRedirect sends real connections of another account through the kernel. It needs root and
// addresses for the test, e.g. HG_REDIRECT="10.99.0.1 fd99::1" on a dummy interface.
func TestRedirect(t *testing.T) {
	addrs := strings.Fields(os.Getenv("HG_REDIRECT"))
	if len(addrs) == 0 {
		t.Skip("HG_REDIRECT is not set")
	}
	s := &sites{uid: 65534, by: func() string { return "" }, blocked: func(string, string, bool) {}}
	if err := s.set(protocol.FilterList{Mode: protocol.FilterBlock, List: []string{"bad.test"}}); err != nil {
		t.Fatal(err)
	}
	defer func() {
		if err := s.set(protocol.FilterList{}); err != nil {
			t.Error(err)
		}
	}()
	for _, addr := range addrs {
		ln, err := net.Listen("tcp", netip.AddrPortFrom(netip.MustParseAddr(addr), 80).String())
		if err != nil {
			t.Fatal(err)
		}
		defer ln.Close()
		go http.Serve(ln, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("reached " + r.Host)) }))
		for host, want := range map[string]string{"good.test": "reached good.test", "www.bad.test": "FamilyTux"} {
			out, err := exec.Command("setpriv", "--reuid=65534", "--clear-groups", "curl", "-s", "-g", "--noproxy", "*", "-m", "10", "--resolve", host+":80:"+addr, "http://"+host+"/").CombinedOutput()
			if err != nil || !strings.Contains(string(out), want) {
				t.Errorf("%s %s: %v %q", addr, host, err, out)
			}
		}
	}
}
