package agent

import (
	"errors"
	"io"
	"os"
	"os/user"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

func TestSetupThenUninstall(t *testing.T) {
	root := t.TempDir()
	me, _ := user.Current()
	put := func(p, s string) {
		t.Helper()
		f := filepath.Join(root, p)
		if err := os.MkdirAll(filepath.Dir(f), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(f, []byte(s), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	var calls []string
	run := func(n string, a ...string) error { calls = append(calls, n+" "+strings.Join(a, " ")); return nil }
	foreign := "ssh-ed25519 BBBBforeign papa\n"
	put("/root/.ssh/authorized_keys", foreign)
	put("/etc/grub.d/01_users", "user.cfg")
	put("/boot/grub2/x", "")
	on := true
	if err := Setup(SetupOptions{SudoUser: "boss", User: me.Username, Key: "ssh-ed25519 AAAA", Root: root, Run: run, Lockdown: &on,
		GrubHash: "grub.pbkdf2.sha512.10000.AB.CD"}); err != nil {
		t.Fatal(err)
	}
	if err := writeLockdown(root, me.Username, true); err != nil {
		t.Fatal(err)
	}
	put("/var/lib/hearthguard/state.json", "{}")

	calls = nil
	if err := Uninstall(root, run, io.Discard); err != nil {
		t.Fatal(err)
	}
	for _, p := range []string{BinPath, "/etc/hearthguard", unitPath, sshdDropIn, polkitRule, stateDir, grubUserCfg} {
		if _, err := os.Stat(filepath.Join(root, p)); !os.IsNotExist(err) {
			t.Errorf("%s is still there", p)
		}
	}
	if b, _ := os.ReadFile(filepath.Join(root, "/root/.ssh/authorized_keys")); string(b) != foreign {
		t.Errorf("foreign key changed: %q", b)
	}
	stop := slices.Index(calls, "systemctl stop hearthguard-agent.service")
	unlock := slices.Index(calls, "usermod --expiredate  "+me.Username)
	if stop < 0 || unlock < stop {
		t.Errorf("stop the service first, then unlock the account: %v", calls)
	}
	// a second time is harmless
	if err := Uninstall(root, run, io.Discard); err != nil {
		t.Errorf("second run: %v", err)
	}
}

func TestUninstallStopsWhenUnlockFails(t *testing.T) {
	root := t.TempDir()
	me, _ := user.Current()
	if err := Setup(SetupOptions{SudoUser: "boss", User: me.Username, Key: "ssh-ed25519 AAAA", Root: root}); err != nil {
		t.Fatal(err)
	}
	run := func(n string, _ ...string) error {
		if n == "usermod" {
			return errors.New("passwd locked")
		}
		return nil
	}
	if Uninstall(root, run, io.Discard) == nil {
		t.Fatal("error not reported")
	}
	for _, p := range []string{BinPath, ConfigPath, unitPath, sshdDropIn} {
		if _, err := os.Stat(filepath.Join(root, p)); err != nil {
			t.Errorf("%s is missing for the second attempt", p)
		}
	}
	// set up again after all: the stuck uninstall is forgotten
	state := filepath.Join(root, stateDir, "state.json")
	os.MkdirAll(filepath.Dir(state), 0o755)
	os.WriteFile(state, []byte(`{"removing":true}`), 0o600)
	if err := Setup(SetupOptions{SudoUser: "boss", User: me.Username, Key: "ssh-ed25519 AAAA", Root: root}); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(state); !os.IsNotExist(err) {
		t.Error("uninstall would be continued after a new setup")
	}
}

func TestUninstallKeepsForeignGrubConfig(t *testing.T) {
	root := t.TempDir()
	file := filepath.Join(root, grubUserCfg)
	os.MkdirAll(filepath.Dir(file), 0o755)
	os.WriteFile(file, []byte("GRUB2_PASSWORD=x\nset timeout=5\n"), 0o600)
	if removeGrubPassword(root) == nil {
		t.Error("own entries not reported")
	}
	if _, err := os.Stat(file); err != nil {
		t.Error("foreign user.cfg deleted")
	}
}

// Damaged settings or a deleted managed account must not block the removal (usermod always
// fails there).
func TestUninstallWithoutAccount(t *testing.T) {
	for name, cfg := range map[string]string{"damaged": "{", "account gone": `{"user":"no-such-account-hg"}`} {
		root := t.TempDir()
		for _, p := range []string{ConfigPath, BinPath, unitPath} {
			f := filepath.Join(root, p)
			os.MkdirAll(filepath.Dir(f), 0o755)
			os.WriteFile(f, []byte(cfg), 0o600)
		}
		run := func(n string, _ ...string) error {
			if n == "usermod" {
				return errors.New("account does not exist")
			}
			return nil
		}
		if err := Uninstall(root, run, io.Discard); err != nil {
			t.Errorf("%s: %v", name, err)
		}
		if _, err := os.Stat(filepath.Join(root, BinPath)); !os.IsNotExist(err) {
			t.Errorf("%s: not removed", name)
		}
	}
}
