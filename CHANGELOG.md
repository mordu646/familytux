# Changelog

What changed for users, newest version first.

## 0.23.9 – 2027-01-02

- Direct way: devices find each other faster from phone hotspots where the port number that a device learned is of no use. They now try many ports after about a minute and a half instead of four minutes, and right away the next time in the same mobile network.
- Direct way: the overview and the window “On the go” show which attempt is running and for how long the devices have been looking for each other.
- Direct way: as soon as the tunnel is up, the PC shows as online.
- Direct way: one click copies the log of all attempts, from this device and from every PC that can be reached. It contains no addresses and no keys.
- Direct way: some DNS providers kept an old port number after a device came home. It is now overwritten.

## 0.23.8 – 2027-01-02

- Direct way: some home routers give an answer another port number when the other side knocked first, so the devices kept missing each other. Every attempt now uses new ports, and the two sides take turns in who starts.
- Direct way: if the port number that a device learned does not lead to a connection, the devices try many of them without being asked.

## 0.23.7 – 2027-01-02

- Direct way: it now also works when one of the two devices is in a network that changes the port number, as many mobile networks do. The devices tell each other the number through your DNS provider, or try many until two of them meet.
- Direct way: the window says when a network blocks the tunnel, when both networks change the port number, and while the devices are still looking for each other.

## 0.23.6 – 2027-01-02

- Direct way: the check mark next to a PC only shows when it really answers. Before, it stayed for up to five minutes after the connection was gone.
- Direct way: after a change of network the devices notice sooner and find each other faster.
- Direct way: when a mobile network changes the port number and IPv6 is missing on one side, FamilyTux says that the direct way does not work from there. Where both sides have IPv6, it is now tried first.
- An update of FamilyTux also brings the tunnel up to date, on this device and on every paired PC, without a password and without setting it up again.

## 0.23.5 – 2027-01-02

- The window "On the go" updates by itself and says what each PC is waiting for: out of reach, being set up, or a name that is missing. "Check now" also tries again right away.

## 0.23.4 – 2027-01-02

- Direct way: IPv64.net and STRATO are new among the DNS providers. spDYN takes an update token for each name.
- Paste what the provider gives you to copy, including a line for a FritzBox or a curl command. FamilyTux recognizes the provider and fills in key, user and ending.
- If a DNS provider does not answer, the devices try less and less often instead of every minute.

## 0.23.3 – 2027-01-02

- Direct way: at DDNSS.de, dynv6 and DuckDNS you can paste the whole update URL. FamilyTux picks out the key and the ending of the name.

## 0.23.2 – 2027-01-02

- Direct way: the short name of a device is enough, FamilyTux adds the ending of the DNS provider and shows the full name.

## 0.23.1 – 2027-01-02

- DDNSS.de is a DNS provider to choose for the direct way.
- FamilyTux recognizes the errors of DNS providers that wrap their answer in a web page, and says so when a provider takes no more changes for the day.

## 0.23.0 – 2027-01-02

- New: "On the go …", the button with the shield in the toolbar. You reach your PCs when you or they are in another network, through an encrypted tunnel (WireGuard). FamilyTux sets up this device and every paired PC by itself, and you can turn it off everywhere with one click.
- You choose the way and can switch at any time: through a small Linux server of your own, or directly from device to device with a DNS provider of your choice. At deSEC, FamilyTux creates the names by itself. The direct way does not work in every network, and the window says so.
- Only FamilyTux goes through the tunnel, and only from your device to the PCs. At home it keeps using the home network.
- The window shows every device in the tunnel and checks whether the way works right now. The PC that is looked after says that it can be reached from elsewhere.

## 0.22.1 – 2026-12-29

- Changed: the passphrase for the key needs at least six characters instead of ten, and the window recommends three or four random words. The passwords for backups stay at ten.

## 0.22.0 – 2026-12-29

- New: "Protect the key …" gives the key to your PCs a passphrase, kept in the keyring if you like. Everything in the background keeps working.
- New: "SSH with a key only", a switch in the overview of each PC. It turns off logging in over the network with a password. FamilyTux checks before and after that it can still get in, and unpairing takes the setting back.
- Fixed: pairing did not notice when the SSH service of a PC with a recent OpenSSH uses a port other than 22.

## 0.21.0 – 2026-12-29

- New: FamilyTux backs up itself. PCs, rules, settings, the log, cloud access and the key to your PCs go into one file, always encrypted with a password. The button is in the toolbar on the left, below import and export.
- New: on a new PC, "Bring back from a backup …" carries on without pairing the other PCs again. What was there before is kept in a folder of its own.

## 0.20.0 – 2026-12-29

- New: if nobody is logged in on the other PC, or its screen is locked, the window with the screen waits and starts by itself afterwards.
- New: send your clipboard to the other PC or get the one from there, at the press of a button: text, links, pictures and copied files. Adults are asked first, and what a password manager marks as secret is left alone.
- New: send and get whole folders.
- New: "Another backup …" restores from a file or from any of your places, such as OneDrive, not just from the one this PC uses.

## 0.19.0 – 2026-12-29

- New: a log of calls for help, requests, files, more time, calls and anything noticed, for all PCs or a single one. It can be saved as a table. The files themselves are not kept, and entries are dropped after a year.
- The "Time" tab is called "Rules" now, because websites, programs and the PIN are there, too.

## 0.18.1 – 2026-12-29

**Fixed**

- "Back up now" and "Restore …" stayed at "Starting …" forever, and "Cancel" did nothing. This affected every version so far. Both work now, and cancelling works at any time, even while the other PC does not answer.
- If a chosen folder no longer exists, FamilyTux names it, also on PCs that do not run in English.

## 0.18.0 – 2026-12-29

Install this version on your own PC only. The other PC is updated by itself.

**New**

- FamilyTux tells you when something stands out on a child's PC: a blocked site or program three times a day, a wrong PIN three times, a VPN, Tor, or protection turned off. The child's window says what is reported. It never reads texts or keys.
- Keywords: a website with such a word in its name stays closed, and you are told. Only the name is checked. Single sites can be allowed anyway.
- "I need help" on the other PC sends you a message, even without words and never with a picture of the screen.
- The other PC can send you a file, or ask you for one, each with a short message. It waits until you open FamilyTux.

## 0.17.0 – 2026-12-28

Install this version on your own PC only.

**New**

- Backups of personal folders: in the Backup tab, click an account and tick what matters, such as documents and pictures. Folders open like a tree, so you can leave out single ones. What is added to a ticked folder later is included by itself.
- System folders moved to "Advanced". Folders you already chose stay chosen.
- Restoring can bring back only what is missing, such as deleted files, and leave everything else as it is.
- The README says exactly which part of FamilyTux comes from Kleeblatt, Hearthguard and Tuxync, and what is new.

## 0.16.0 – 2026-12-28

Install this version on your own PC only. It brings the small program and the screen time service to the others by itself.

**New**

- Websites: in the Time tab, under "Websites and programs", you choose whether all sites are open, all except those on your list, or only those on your list. It applies in every browser, but only in the child's account.
- Programs: switch off individual programs, or let new ones open only after you allow them. What is switched off disappears from the child's app menu and closes if it is started anyway.
- If something is not open, the other PC says so in a friendly message and names who to ask. You see which blocked site or program was tried and can allow it with one click. FamilyTux does not see which other sites are visited, and the child's window says all of this openly.
- This only exists for children under 18. From 18 on nothing is blocked.
- The guide says honestly how the lists can be bypassed.

## 0.15.0 – 2026-12-28

Install this version on your own PC only. It brings the small program to the others by itself.

**New**

- You choose who uses a PC (a child, parents, grandparents, partner, a friend, someone else) and what you are called there. The other PC then says "Call Dad" or "Call Grandson", and your name also appears when you call or take control. PCs that are already paired keep "Call parents" until you change it in the Overview or the Time tab.
- PCs of adults have no Time tab and no texts about children. A no always counts there.
- Adults can call you from their PC, even without screen time set up.
- Files: drag them into the window with the screen of the other PC, or use the button. They land in the Downloads of whoever is logged in there. With "Get a file" you fetch one from their home folder. The other PC shows a notice each time, and adults are asked before you can look through their files.

## 0.14.0 – 2026-12-28

Install this version on your own PC only. It brings the small program to the others by itself.

**New**

- You choose at setup who uses the other PC, and that decides whether taking control and video calls can be refused there: under 12 cannot refuse, 12 to 17 can say no twice a day and the third time it goes ahead, from 18 a no is a no. You can change the tier later on your own PC, in the Time tab or with the new button in the screen-view window.
- A video call now appears full screen and cannot be missed. The parents are seen and heard right away (depending on the tier), while the child's own camera and microphone only turn on after a big "Accept". They turn off again when the call ends.
- The looked-after PC explains in plain words which rule applies, matching the chosen tier.
- Searching for updates, installing them and cleaning up no longer block each other. Click the next action while one is running: it is queued, shown as "Then: …", and starts by itself when the PC is free.
- The guide now has pictures for every step and says openly what has been tried on which system. There is a short form for reports about other systems.

## 0.13.0 – 2026-12-28

Install this version on your own PC only.

**Fixed**

- Video calls had neither picture nor sound with real cameras, and FamilyTux stopped responding after a while. The camera is now found, and camera, microphone and speakers run outside the window: whatever a device does, the window keeps working. If one way to the camera fails, FamilyTux tries the next.
- Flatpak packages from Fedora's own source stayed in the list of updates although they were installed. This is a bug in Flatpak that FamilyTux now works around.
- 15 more minutes are 15 minutes, even if the child has already gone over the time.

**Clearer**

- The Time tab has a button to unpair the PC completely, next to the one that only removes screen time.
- When nobody is logged in, the screen view says why: GNOME does not share the login screen or the lock screen.
- Unpairing also deletes the copy of the invitation that GNOME Software keeps.

## 0.12.0 – 2026-12-28

Install this version on your own PC only. It takes care of the others.

**New**

- PCs that are looked after get a small program of their own: time left, pairing and calls, nothing else. Installation files for a new PC only contain this program.
- FamilyTux brings this program to paired Fedora PCs and updates it there by itself. PCs that still have the whole FamilyTux are switched over, pairing, times and PIN stay.
- Unpairing cleans up: screen time, program, account, key and SSH settings. Afterwards you see what was removed and what stayed. The child's account is only deleted if you tick that.
- The guide has commands to clean up by hand.

## 0.11.0 – 2026-12-28

Install this version on both PCs.

**New**

- Control another PC while you view its screen: one click takes over mouse and keyboard. The other PC shows a notice the whole time and can stop it at once.
- Video calls between your PC and the others, in both directions. It rings, and camera and microphone only turn on when somebody accepts. Picture and sound travel straight between the two PCs over SSH.

**Fixed**

- Updates for Flatpak apps were not found on a normal Fedora Workstation, because FamilyTux may not ask Fedora's own Flatpak source without administrator rights. It now asks with them, and one source that fails no longer hides the others. The Updates tab says which one failed and why.

**Clearer**

- The terminal of another PC starts with a line that says which PC you are on.

## 0.10.0 – 2026-12-28

The first test on real PCs brought these changes. Install this version on both PCs.

**New**

- A PC that is looked after no longer shows the whole app, only a small bright window with explanations. The child's window has answers to simple questions, too.
- After setting up screen time, FamilyTux asks which programs and games the child should get from another account, for example Prism Launcher or Steam. Sign-ins only come along if you turn that on.
- A guide for beginners, in English and German.

**Fixed**

- A locked-down child account did not see any programs in GNOME. This needs the new screen time service, which FamilyTux now installs by itself on PCs paired since 0.9.0.
- Viewing the screen broke off on large screens. If it still fails, the window now says why.
- Updates for Flatpak apps that a user installed only for themselves are found and installed.
- The child's questions, your answers and changed times arrive at once instead of after up to a minute.
- When the time is up, logging out no longer waits for programs that hang.
- "−15 min" stops at zero.
- GNOME no longer warns about FamilyTux's remote session when somebody restarts the PC.

**Clearer**

- Setting up screen time says that it is about the child's account. The invitation explains the name and the group.

## 0.9.0 – 2026-12-28

- A PIN gives 15 more minutes right at the child's PC, even while your device is off. You set it in the Time tab. When the time is up, there are two more minutes to type it.
- Pairing creates an account of its own for FamilyTux on the other PC. It has no password, does not show up at login and spares you the password prompts. PCs paired before keep their account until you pair them again.
- Removing such a PC unpairs it: account, key and screen time go away there, too.
- The window opens wide enough for all tabs and grows by itself when needed. "Backup" was cut off before.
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
