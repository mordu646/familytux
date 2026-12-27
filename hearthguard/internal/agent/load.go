package agent

import (
	"bufio"
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/Woitzi/hearthguard/internal/protocol"
)

// loadMeter measures the load when the main app asks for it. The CPU value is the
// average since the last measurement (while the load panel is open, the app asks every
// few seconds).
type loadMeter struct {
	mu              sync.Mutex
	root            string // "" = real system (tests: folder with proc/ and sys/)
	idle, total     uint64
	at              time.Time // time of idle/total
	nvidia, checked bool
}

func (m *loadMeter) path(p string) string { return filepath.Join(m.root, p) }

func (m *loadMeter) read() *protocol.Load {
	m.mu.Lock()
	defer m.mu.Unlock()
	l := &protocol.Load{CPU: -1, GPU: -1}
	if m.root == "" && time.Since(m.at) > 10*time.Second {
		// first measurement or none for a long time (panel was closed): compare briefly,
		// otherwise the result would be the average since the last query
		m.idle, m.total, _ = cpuTimes(m.path("/proc/stat"))
		time.Sleep(250 * time.Millisecond)
	}
	if idle, total, ok := cpuTimes(m.path("/proc/stat")); ok {
		if m.total > 0 && total > m.total {
			busy := float64((total-m.total)-(idle-m.idle)) / float64(total-m.total)
			l.CPU = min(max(busy*100, 0), 100)
		}
		m.idle, m.total, m.at = idle, total, time.Now()
	}
	l.MemTotal, l.MemUsed = memInfo(m.path("/proc/meminfo"))
	m.gpu(l)
	return l
}

// cpuTimes: sum of all ticks and of the idle ticks from /proc/stat.
func cpuTimes(path string) (idle, total uint64, ok bool) {
	f, err := os.Open(path)
	if err != nil {
		return 0, 0, false
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	if !sc.Scan() {
		return 0, 0, false
	}
	fields := strings.Fields(sc.Text())
	if len(fields) < 5 || fields[0] != "cpu" {
		return 0, 0, false
	}
	for i, v := range fields[1:min(len(fields), 9)] { // user … steal
		n, _ := strconv.ParseUint(v, 10, 64)
		total += n
		if i == 3 || i == 4 { // idle, iowait
			idle += n
		}
	}
	return idle, total, true
}

// memInfo: total and used memory (used = total − available).
func memInfo(path string) (total, used uint64) {
	b, err := os.ReadFile(path)
	if err != nil {
		return 0, 0
	}
	var avail uint64
	for line := range strings.Lines(string(b)) {
		f := strings.Fields(line)
		if len(f) < 2 {
			continue
		}
		n, _ := strconv.ParseUint(f[1], 10, 64)
		switch f[0] {
		case "MemTotal:":
			total = n * 1024
		case "MemAvailable:":
			avail = n * 1024
		}
	}
	if avail > total {
		return total, 0
	}
	return total, total - avail
}

// gpu: AMD (amdgpu) via sysfs, NVIDIA via nvidia-smi; with several, the card with the
// most video memory counts (the real graphics card, not the integrated one). Intel offers
// no simple load value – then -1.
func (m *loadMeter) gpu(l *protocol.Load) {
	cards, _ := filepath.Glob(m.path("/sys/class/drm/card[0-9]*/device/gpu_busy_percent"))
	for _, busyFile := range cards {
		dir := filepath.Dir(busyFile)
		total := readUint(filepath.Join(dir, "mem_info_vram_total"))
		if total < l.VRAMTotal {
			continue // the largest card counts (dedicated card instead of integrated graphics)
		}
		l.GPU = float64(min(readUint(busyFile), 100))
		l.VRAMTotal, l.VRAMUsed = total, readUint(filepath.Join(dir, "mem_info_vram_used"))
	}
	if m.root != "" {
		return
	}
	if !m.checked {
		_, err := os.Stat("/proc/driver/nvidia")
		_, err2 := exec.LookPath("nvidia-smi")
		m.nvidia, m.checked = err == nil && err2 == nil, true
	}
	if !m.nvidia {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total",
		"--format=csv,noheader,nounits").Output()
	if err != nil {
		return
	}
	first, _, _ := strings.Cut(string(out), "\n")
	f := strings.Split(first, ",")
	if len(f) != 3 {
		return
	}
	num := func(s string) uint64 { n, _ := strconv.ParseUint(strings.TrimSpace(s), 10, 64); return n }
	if total := num(f[2]) << 20; total > l.VRAMTotal { // MiB; NVIDIA card next to integrated graphics
		l.GPU, l.VRAMUsed, l.VRAMTotal = float64(min(num(f[0]), 100)), num(f[1])<<20, total
	}
}

func readUint(path string) uint64 {
	b, err := os.ReadFile(path)
	if err != nil {
		return 0
	}
	n, _ := strconv.ParseUint(strings.TrimSpace(string(b)), 10, 64)
	return n
}
