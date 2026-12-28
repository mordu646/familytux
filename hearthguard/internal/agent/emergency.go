package agent

import (
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"slices"

	"github.com/Woitzi/hearthguard/internal/fsutil"
	"github.com/Woitzi/hearthguard/internal/i18n"
)

// OffPath: as long as this file exists, the emergency off is active and the agent restricts
// nothing. A separate file, so that it also works when the agent hangs or its state is
// damaged, and survives restarts.
const OffPath = stateDir + "/emergency-off"

// EmergencyOff lifts (on = true) or restores all restrictions, at the PC itself and as root.
// It does not need the agent: it unlocks the account and removes the polkit rule on its own
// and then restarts the service, even if that hangs.
func EmergencyOff(root string, on bool, run func(string, ...string) error, out io.Writer) error {
	path := func(p string) string { return filepath.Join(root, p) }
	if !on {
		if err := setFlag(path(OffPath), false); err != nil {
			return err
		}
		// may have been disabled by an emergency off without a marker
		if err := run("systemctl", "enable", "hearthguard-agent.service"); err != nil {
			return err
		}
		if err := run("systemctl", "restart", "--no-block", "hearthguard-agent.service"); err != nil {
			return err
		}
		fmt.Fprintln(out, i18n.T("Hearthguard is switched on again – the rules apply."))
		return nil
	}
	// Every step is tried, whatever happens to the others.
	marker := setFlag(path(OffPath), true)
	errs := []error{marker}
	errs = append(errs, writeLockdown(root, "", false))
	if root == "" {
		errs = append(errs, nftRemove()) // the programs are open again when the agent has restarted
	}
	var cfg Config
	if err := fsutil.ReadJSON(path(ConfigPath), &cfg); err != nil {
		errs = append(errs, err)
	} else {
		errs = append(errs, unlockAccount(root, cfg.User, run))
	}
	if marker != nil {
		// Without the marker (disk full or read-only) a restarted agent would lock again:
		// keep it off, also after a reboot.
		errs = append(errs, run("systemctl", "stop", "--no-block", "hearthguard-agent.service"),
			run("systemctl", "disable", "hearthguard-agent.service"))
	} else {
		errs = append(errs, run("systemctl", "try-restart", "--no-block", "hearthguard-agent.service"))
	}
	if err := errors.Join(errs...); err != nil {
		return err
	}
	fmt.Fprintln(out, i18n.T("EMERGENCY OFF: Hearthguard restricts nothing on this PC any more.\nSwitch it on again: sudo hearthguard-agent emergency-on"))
	return nil
}

// setFlag creates or deletes an empty marker file.
func setFlag(path string, on bool) error {
	if !on {
		if err := os.Remove(path); !errors.Is(err, os.ErrNotExist) {
			return err
		}
		return nil
	}
	if _, err := os.Stat(path); err == nil {
		return nil
	}
	return fsutil.WriteFile(path, nil, 0o600)
}

// off: is the emergency off active?
func (a *Agent) off() bool {
	_, err := os.Stat(a.OffPath)
	return err == nil
}

// restricted: do restrictions apply to the account at all? Never before the main app has set
// up the device, never during an emergency off and never for an administrator.
func (a *Agent) restricted() bool { return a.st.Configured && !a.childAdm && !a.off() }

// hasAdmin: is there an administrator other than user who can log in at this PC? sudoUser
// has just proven it by running setup with sudo (also covers accounts from a directory
// service, which are not in /etc).
func hasAdmin(root, user, sudoUser string) bool {
	if sudoUser != "" && sudoUser != "root" && sudoUser != user {
		return true
	}
	names := []string{"root"}
	for _, g := range adminGroups {
		names = append(names, groupMembers(root, g)...)
	}
	return slices.ContainsFunc(names, func(n string) bool { return n != user && canLogin(root, n) })
}

// unlockAccount lifts Hearthguard's lock (expiry day 1). Any other expiry date was set by
// somebody else, e.g. for a temporary employee, and stays.
func unlockAccount(root, name string, run func(string, ...string) error) error {
	if day, ok := colonField(root, name, 7, "/etc/shadow"); ok && day != "1" {
		return nil
	}
	return run("usermod", "--expiredate", "", name)
}
