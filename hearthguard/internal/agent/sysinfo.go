package agent

import (
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

// sysInfo: overview of the PC. Only quick reads, no package manager is started.
func sysInfo(root string, uptime time.Duration) *protocol.SysInfo {
	path := func(p string) string { return filepath.Join(root, p) }
	info := &protocol.SysInfo{UptimeSeconds: int64(uptime / time.Second)}
	b, _ := os.ReadFile(path("/etc/os-release"))
	for line := range strings.Lines(string(b)) {
		if v, ok := strings.CutPrefix(strings.TrimSpace(line), "PRETTY_NAME="); ok {
			info.OS = strings.Trim(v, `"'`)
		}
	}
	// /var: on atomic systems / is a read-only image that is always full
	var fs syscall.Statfs_t
	if syscall.Statfs(path("/var"), &fs) == nil {
		info.DiskFree, info.DiskTotal = fs.Bavail*uint64(fs.Bsize), fs.Blocks*uint64(fs.Bsize)
	}
	// an update is installed and waits for a restart (Fedora Atomic/Bazzite, Debian/Ubuntu)
	for _, p := range []string{"/run/ostree/staged-deployment", "/run/reboot-required"} {
		if _, err := os.Stat(path(p)); err == nil {
			info.RebootNeeded = true
		}
	}
	return info
}
