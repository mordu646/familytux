package agent

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSteamAppID(t *testing.T) {
	cases := map[string]string{
		"reaper\x00SteamLaunch\x00AppId=570\x00--\x00/x/game\x00": "570",
		"reaper\x00SteamLaunch\x00AppId=0\x00--\x00":              "",
		"reaper\x00--\x00SteamLaunch\x00AppId=570\x00":            "", // after -- does not count
		"game\x00AppId=570\x00":                                   "", // without SteamLaunch
		"reaper\x00SteamLaunch\x00AppId=abc\x00":                  "",
		"":                                                        "",
	}
	for in, want := range cases {
		if got := steamAppID([]byte(in)); got != want {
			t.Errorf("%q: got %q, want %q", strings.ReplaceAll(in, "\x00", " "), got, want)
		}
	}
}

func TestRunningSteamGame(t *testing.T) {
	root := t.TempDir()
	write := func(pid, cmd string) {
		os.MkdirAll(filepath.Join(root, pid), 0o755)
		os.WriteFile(filepath.Join(root, pid, "cmdline"), []byte(cmd), 0o644)
		os.WriteFile(filepath.Join(root, pid, "status"), fmt.Appendf(nil, "Uid:\t%d\t%d\t%d\t%d\n", os.Getuid(), os.Getuid(), os.Getuid(), os.Getuid()), 0o644)
	}
	write("100", "bash\x00")
	write("self", "reaper\x00SteamLaunch\x00AppId=999\x00") // not a process folder
	write("200", "reaper\x00SteamLaunch\x00AppId=1091500\x00--\x00x\x00")
	uid := uint32(os.Getuid())
	if got, pid := RunningSteamGame(root, uid, 0); got != "1091500" || pid != 200 {
		t.Fatalf("got %q/%d", got, pid)
	}
	if got, _ := RunningSteamGame(root, uid+1, 0); got != "" {
		t.Fatalf("other user: got %q", got)
	}
	// remembered process still running → found directly; ended → full search
	if got, pid := RunningSteamGame(root, uid, 200); got != "1091500" || pid != 200 {
		t.Fatalf("with hint: %q/%d", got, pid)
	}
	if got, pid := RunningSteamGame(root, uid, 999); got != "1091500" || pid != 200 {
		t.Fatalf("outdated hint: %q/%d", got, pid)
	}
}
