# Changelog

What changed for users, newest version first.

## 0.9.0 – 2026-12-28

- A PIN gives 15 more minutes right at the child's PC, even while your device is off. You set it in the Time tab. When the time is up, there are two more minutes to type it.
- Pairing creates an account of its own for FamilyTux on the other PC. It has no password, does not show up at login and spares you the password prompts. PCs paired before keep their account until you pair them again.
- Removing such a PC unpairs it: account, key and screen time go away there, too.
- The window opens wide enough for all tabs and grows by itself when needed. "Backup" was cut off before.
- Lockdown really refuses to start if nobody else could log in as administrator.
- `uninstall.sh` also removes the files that `install.sh` has copied for invitations since 0.8.0.

## 0.8.0 – 2026-12-28

- Invite a PC: FamilyTux makes an install file that belongs to you. After installing it on the other PC, both show the same number and you confirm it, as with Bluetooth.
- An invitation is valid for seven days and only once, contains no secret and can be withdrawn.
- Pairing also works on PCs where FamilyTux was installed with `install.sh`. A helper script was missing there.
- `uninstall.sh` also removes the screen time service that `install.sh` built.

## 0.7.0 – 2026-12-27

- Set up a child's PC in one go: after pairing, FamilyTux offers to create an account for the child and to limit the screen time.

## 0.6.0 – 2026-12-27

- View the screen of another PC at the press of a button.
- GNOME shows an orange sign there as long as you watch, and a click on it stops the viewing.

## 0.5.1 – 2026-12-27

- Children now ask for 15 instead of 30 more minutes.

## 0.5.0 – 2026-12-27

- Children see how much time is left on their PC and can ask for 30 more minutes with a button.
- The answer is one click, right from the notification.

## 0.4.0 – 2026-12-27

- Screen time for children: a daily limit, allowed times, bonus time, lock now, shut down by timer and an emergency off.
- Counting is done by the Hearthguard service by Woitzi.

## 0.3.0 – 2026-12-27

- PCs can be paired with a short code: one shows it, you type it on the other.
- No terminal needed.
- A new button updates all PCs at once.

## 0.2.5 – 2026-12-27

- The header bar shows which PC is open.
- In narrow windows the tabs move to the bottom.

## 0.2.4 – 2026-12-27

- The window grows when a larger toolbar needs more room.
- On small screens, arrows lead to the remaining buttons.

## 0.2.3 – 2026-12-27

- If a PC is switched off, its updates can be scheduled.
- They start once the PC is back.
- A Fedora PC without internet is no longer shown as up to date.

## 0.2.2 – 2026-12-27

- The toolbar is larger, and its size can be set to small, medium or large.
- A new button creates groups and assigns PCs to them.
- Running tasks can continue in the background.

## 0.2.1 – 2026-12-27

- The RPM now brings everything the app needs to start.
- The store says why it is empty when a PC is offline.

## 0.2.0 – 2026-12-27

- The software page now shows the PC's store with icons, categories and search.
- The menus became a toolbar on the left.

## 0.1.0 – 2026-12-27

- First version: overview with groups, updates, software, restart and backups for Fedora, Debian and Ubuntu, one by one or on several PCs at once.
