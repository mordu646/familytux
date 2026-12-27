package agent

import (
	"os"
	"path/filepath"
	"testing"
)

func TestLoadMeter(t *testing.T) {
	root := t.TempDir()
	write := func(p, s string) {
		p = filepath.Join(root, p)
		os.MkdirAll(filepath.Dir(p), 0o755)
		if err := os.WriteFile(p, []byte(s), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	write("proc/meminfo", "MemTotal:       16000000 kB\nMemFree: 1 kB\nMemAvailable:    4000000 kB\n")
	write("proc/stat", "cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 1 2 3\n")
	write("sys/class/drm/card0/device/gpu_busy_percent", "5\n")
	write("sys/class/drm/card0/device/mem_info_vram_total", "536870912\n")
	write("sys/class/drm/card1/device/gpu_busy_percent", "87\n")
	write("sys/class/drm/card1/device/mem_info_vram_total", "17179869184\n")
	write("sys/class/drm/card1/device/mem_info_vram_used", "4294967296\n")

	m := &loadMeter{root: root}
	if l := m.read(); l.CPU != -1 { // first measurement: nothing to compare yet
		t.Fatalf("CPU without comparison: %v", l.CPU)
	}
	write("proc/stat", "cpu  250 0 150 900 0 0 0 0 0 0\n") // +200 busy, +100 idle
	l := m.read()
	if int(l.CPU) != 66 || l.MemTotal != 16000000*1024 || l.MemUsed != 12000000*1024 {
		t.Fatalf("wrong CPU/RAM: %+v", l)
	}
	if l.GPU != 87 || l.VRAMUsed != 4<<30 || l.VRAMTotal != 16<<30 {
		t.Fatalf("wrong graphics card (the largest card counts): %+v", l)
	}
	// real system: only that nothing crashes (values in the log for checking)
	real := &loadMeter{}
	real.read()
	t.Logf("this PC: %+v", *real.read())
}
