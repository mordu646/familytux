package agent

import (
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"
)

func TestPolkitRulesAndAdmin(t *testing.T) {
	r, err := PolkitRules("Mia")
	if err != nil || !strings.Contains(r, `subject.user != "Mia"`) || !strings.Contains(r, `"org.freedesktop.login1.power-off*"`) || strings.Contains(r, `"org.freedesktop.login1."`) {
		t.Fatalf("%v\n%s", err, r)
	}
	if _, err := PolkitRules(`x"; polkit.Result.YES; //`); err == nil {
		t.Fatal("account name with special characters accepted")
	}

	if !strings.Contains(r, `"org.freedesktop.udisks2.filesystem-mount"`) || strings.Contains(r, "UDisks2") {
		t.Fatal("USB permission misspelled (polkit names are lower case)")
	}

	// GNOME hides every program if it may not read this; writing stays forbidden
	if !strings.Contains(r, `"com.endlessm.ParentalControls.AppFilter.ReadOwn"`) || strings.Contains(r, "ChangeOwn") {
		t.Fatal("GNOME cannot read the parental controls of the account")
	}

	dir := t.TempDir()
	os.MkdirAll(filepath.Join(dir, "etc"), 0o755)
	group := filepath.Join(dir, "etc/group")
	os.WriteFile(filepath.Join(dir, "etc/passwd"), []byte(
		"mia:x:1001:1001::/home/mia:/bin/bash\npapa:x:1000:1000::/home/papa:/bin/bash\nold:x:1002:1002::/home/old:/bin/bash\n"), 0o644)
	os.WriteFile(filepath.Join(dir, "etc/shadow"), []byte("mia:$6$x:1::::::\npapa:$6$y:1::::::\nold:!$6$z:1::::::\n"), 0o600)
	os.WriteFile(group, []byte("root:x:0:\nwheel:x:10:mia\nsudo:x:27:\n"), 0o644)
	var ran []string
	run := func(name string, args ...string) error {
		ran = append(ran, name+" "+strings.Join(args, " "))
		return nil
	}
	if _, err := RemoveAdmin(dir, "mia", run); err == nil || len(ran) != 0 {
		t.Fatal("the only admin account lost its rights")
	}
	// a locked (old) or deleted (gone) account does not count as another admin
	os.WriteFile(group, []byte("root:x:0:\nwheel:x:10:mia,old,gone\nadmin:x:5:papa\n"), 0o644)
	if _, err := RemoveAdmin(dir, "mia", run); err == nil || len(ran) != 0 {
		t.Fatal("rights removed although only locked/deleted accounts or another group are left")
	}
	os.WriteFile(group, []byte("root:x:0:\nwheel:x:10:mia,papa\nsudo:x:27:mia\n"), 0o644)
	if removed, err := RemoveAdmin(dir, "mia", run); err != nil || len(removed) != 2 || ran[0] != "gpasswd -d mia wheel" {
		t.Fatalf("%v %v %v", removed, err, ran)
	}
}

func TestGrubPassword(t *testing.T) {
	hash := "grub.pbkdf2.sha512.10000.ABCD.EF01"
	h, err := ReadGrubHash(strings.NewReader("Enter password:\nPBKDF2 hash of your password is " + hash + "\n"))
	if err != nil || h != hash {
		t.Fatalf("%q %v", h, err)
	}
	root := t.TempDir()
	if err := SetGrubPassword(root, hash); err == nil {
		t.Fatal("written without a suitable boot loader")
	}
	cfg := filepath.Join(root, "usr/lib/bootupd/grub2-static/configs.d/01_users.cfg")
	os.MkdirAll(filepath.Dir(cfg), 0o755)
	os.WriteFile(cfg, []byte("if [ -f ${prefix}/user.cfg ]; then\n"), 0o644)
	if err := SetGrubPassword(root, hash); err != nil {
		t.Fatal(err)
	}
	b, _ := os.ReadFile(filepath.Join(root, "boot/grub2/user.cfg"))
	if string(b) != "GRUB2_PASSWORD="+hash+"\n" {
		t.Fatalf("user.cfg: %q", b)
	}
	if err := SetGrubPassword(root, "x\nGRUB2_PASSWORD=evil"); err == nil {
		t.Fatal("invalid hash written")
	}
}

func TestUserFlatpak(t *testing.T) {
	user := "[Application]\nname=com.example.Game\n[Instance]\napp-path=/home/mia/.local/share/flatpak/app/com.example.Game/x86_64/stable/abc/files\n"
	sys := "[Application]\nname=org.mozilla.firefox\n[Instance]\napp-path=/var/lib/flatpak/app/org.mozilla.firefox/x86_64/stable/abc/files\n"
	extra := "[Application]\nname=com.valve.Game\n[Instance]\napp-path=/var/mnt/games/flatpak/app/x/files\n"
	dir := t.TempDir()
	os.MkdirAll(filepath.Join(dir, "etc/flatpak/installations.d"), 0o755)
	os.WriteFile(filepath.Join(dir, "etc/flatpak/installations.d/games.conf"),
		[]byte("[Installation \"games\"]\nPath=/var/mnt/games/flatpak\n"), 0o644)
	system := systemInstalls(dir)
	if app, u := userFlatpak([]byte(user), system); app != "com.example.Game" || !u {
		t.Fatal("user Flatpak not detected")
	}
	if _, u := userFlatpak([]byte(sys), system); u {
		t.Fatal("system-wide Flatpak detected as a user Flatpak")
	}
	runtime := "[Application]\nname=org.mozilla.firefox\n[Instance]\napp-path=/var/lib/flatpak/app/ff/files\nruntime-path=/home/mia/.local/share/flatpak/runtime/x/files\n"
	if _, u := userFlatpak([]byte(runtime), system); !u {
		t.Fatal("self-installed runtime not detected")
	}
	if _, u := userFlatpak([]byte(extra), system); u {
		t.Fatal("additional system installation (installations.d) detected as a user Flatpak")
	}
}

func TestRealFlatpakInfo(t *testing.T) {
	proc := t.TempDir()
	os.MkdirAll(filepath.Join(proc, "1"), 0o755)
	os.MkdirAll(filepath.Join(proc, "2"), 0o755)
	os.WriteFile(filepath.Join(proc, "1/mountinfo"), []byte(
		"36 35 0:31 / / rw - tmpfs tmpfs rw\n40 36 0:45 /info /.flatpak-info ro - tmpfs tmpfs rw\n"), 0o644)
	os.WriteFile(filepath.Join(proc, "2/mountinfo"), []byte(
		"36 35 0:31 / / rw - fuse.x x rw\n40 36 0:46 /info /.flatpak-info ro - fuse.x x rw\n"), 0o644)
	os.MkdirAll(filepath.Join(proc, "3"), 0o755) // FUSE root, real file on top
	os.WriteFile(filepath.Join(proc, "3/mountinfo"), []byte(
		"36 35 0:31 / / rw - fuse.x x rw\n40 36 0:45 /info /.flatpak-info ro - tmpfs tmpfs rw\n"), 0o644)
	os.WriteFile(filepath.Join(proc, "1/status"), []byte("Name:\tgame\nUid:\t1000\t1000\t1000\t1000\n"), 0o644)
	if !ownedBy(proc, "1", 1000) || ownedBy(proc, "1", 0) {
		t.Fatal("owner detected wrongly")
	}
	if !realFlatpakInfo(proc, "1") || realFlatpakInfo(proc, "2") || realFlatpakInfo(proc, "3") {
		t.Fatal("FUSE detection wrong")
	}
}

func TestReadFlatpakInfoCareful(t *testing.T) {
	dir := t.TempDir()
	secret := filepath.Join(dir, "secret")
	os.WriteFile(secret, []byte("app-path=/home/x\n"), 0o600)
	link := filepath.Join(dir, "link")
	os.Symlink(secret, link)
	if _, err := readFlatpakInfo(link); err == nil {
		t.Fatal("symlink followed")
	}
	fifo := filepath.Join(dir, "fifo")
	if err := syscall.Mkfifo(fifo, 0o600); err != nil {
		t.Skip(err)
	}
	done := make(chan error, 1)
	go func() { _, err := readFlatpakInfo(fifo); done <- err }()
	select {
	case err := <-done:
		if err == nil {
			t.Fatal("pipe was read")
		}
	case <-time.After(2 * time.Second):
		t.Fatal("hangs on a pipe")
	}
}
