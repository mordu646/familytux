package agent

import (
	"bytes"
	"os"
	"path/filepath"
	"strconv"
)

var steamLaunch = []byte("\x00SteamLaunch\x00AppId=")

// RunningSteamGame looks for a Steam game of user uid under procRoot (normally "/proc").
// Steam starts every game through its helper process "reaper" with the arguments
// "SteamLaunch AppId=<number>" – that is how we recognize the game, also with Proton.
// hint is the process ID from the last find: if it is still running, the search through
// all processes is skipped. Returns AppID and process ID (or "", 0).
func RunningSteamGame(procRoot string, uid uint32, hint int) (string, int) {
	if hint > 0 {
		if id := gameOf(procRoot, strconv.Itoa(hint), uid); id != "" {
			return id, hint
		}
	}
	entries, err := os.ReadDir(procRoot)
	if err != nil {
		return "", 0
	}
	for _, e := range entries {
		pid, err := strconv.Atoi(e.Name())
		if err != nil {
			continue // not a process ID
		}
		if id := gameOf(procRoot, e.Name(), uid); id != "" {
			return id, pid
		}
	}
	return "", 0
}

// gameOf checks a process: does it belong to uid and is it a Steam game launch?
func gameOf(procRoot, pid string, uid uint32) string {
	if !ownedBy(procRoot, pid, uid) { // also: process already ended
		return ""
	}
	cmd, err := os.ReadFile(filepath.Join(procRoot, pid, "cmdline"))
	if err != nil {
		return ""
	}
	return steamAppID(cmd)
}

// steamAppID reads the AppID from a /proc cmdline (arguments separated by \0). Only
// before the "--" separator – after it come the arguments of the game itself.
func steamAppID(cmdline []byte) string {
	if end := bytes.Index(cmdline, []byte("\x00--\x00")); end >= 0 {
		cmdline = cmdline[:end+1]
	}
	i := bytes.Index(cmdline, steamLaunch)
	if i < 0 {
		return ""
	}
	id, _, _ := bytes.Cut(cmdline[i+len(steamLaunch):], []byte{0})
	if n, err := strconv.ParseUint(string(id), 10, 32); err != nil || n == 0 {
		return ""
	}
	return string(id)
}
