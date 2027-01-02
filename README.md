<p align="center"><img src="data/bid.mordulab.FamilyTux.svg" width="112" alt="FamilyTux icon"></p>

# FamilyTux

**FamilyTux** manages the children's screen time and looks after the whole family's Linux PCs, all from one place. It is a GTK4/Libadwaita app for GNOME that works over plain SSH.

FamilyTux itself needs no service on the other PCs. Only if you set up screen time, the [Hearthguard](https://github.com/Woitzi/hearthguard) service is added there.

🇩🇪 [Deutsche Version](README.de.md) · 🧭 [Getting started, step by step](docs/guide.md) · 📖 [Wiki](https://wiki.mordulab.bid)

[![Written in: Python + Go](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/python-go-en.svg)](https://github.com/mordu646/familytux)
[![License: GPL-3.0](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/gpl-3.0-only-en.svg)](LICENSE)
[![Buy Me a Coffee: mordu](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/buy-me-a-coffee.svg)](https://buymeacoffee.com/mordu)

![All PCs at a glance](docs/screenshots/overview.png)

> **Good to know:** Try FamilyTux on a PC you can do without first.
> Whoever has your SSH key and password controls the PCs. Please read [Security](#security).

## Install

> **First time here?** The [getting started guide](docs/guide.md) takes you through everything step by step, with pictures and without any previous knowledge.

For Fedora 45, only on **your** PC:

```bash
sudo dnf copr enable mordu/familytux
sudo dnf install familytux
```

Then open **FamilyTux** from your app menu. New versions arrive with your normal updates, and FamilyTux keeps the other PCs up to date itself. The package is on [COPR](https://copr.fedorainfracloud.org/coprs/mordu/familytux/), Fedora's place for extra packages.

**From source**, for other systems with GTK 4 and Libadwaita 1.8 or newer. On Fedora:

```bash
sudo dnf install git golang python3-gobject python3-cairo gobject-introspection gtk4 libadwaita openssh-clients
git clone https://github.com/mordu646/familytux.git
cd familytux
./install.sh
```

The script puts the app into `~/.local`, no `sudo` needed.

- **Go** (`golang`) is only needed to set up screen time. Everything else works without it.
- **For backups** you also need `gnupg2`.
- **To update,** run `git pull` in the cloned folder, then `./install.sh` again.

For backups to the cloud, add `rclone` in both cases. **Just looking?** `familytux --demo` starts a demo with four made-up PCs, without connecting to anything.

## What it does

- **Pairing without a terminal:** with an install file made for the other PC, or with a short code
- **Overview:** CPU, RAM, storage and network of every PC, with groups to filter by
- **Updates:** dnf, apt and Flatpak, with a preview of what changes. Searching, installing and cleaning up can be queued and start by themselves
- **Software:** the PC's store with icons, categories, age ratings and search, from package sources and Flatpak
- **Clean up and restart:** says who is at the screen, and warns if a new kernel lacks the Wi-Fi driver
- **A quiet window on the other PC:** small and bright, with explanations instead of the whole app
- **Several PCs at once:** first one PC, then the rest if it went well
- **Screen time for children:** a daily limit, allowed times, bonus time, more time by PIN, lock now and an emergency off, through the [Hearthguard](https://github.com/Woitzi/hearthguard) service by [Woitzi](https://github.com/Woitzi)
- **Blocking websites and programs:** everything except your list, or only your list, and if you like every site with a keyword in its name. Only for children under 18. The other PC kindly says who to ask, and you allow things with one click. The guide openly says [how it can be bypassed](docs/guide.md#blocking-websites-and-programs)
- **Told when something stands out:** blocked things or a wrong PIN several times, a VPN, Tor, or protection turned off. FamilyTux never reads texts or keys, and the child's window says what is reported
- **"I need help":** a button on the other PC lets you know, even without words and always without a picture of the screen
- **Log:** who asked for help, a file or more time and when, what was sent and what stood out, for all PCs or one, also as a table. Only the entries are kept, not the files
- **View the screen:** at the press of a button, with mouse and keyboard if you like, over SSH and without an extra service. The other PC always shows it. Whether control can be refused there follows an age tier you choose
- **Files and folders:** drag them into the window with the screen and they land in the Downloads there, or fetch some from there. The clipboard goes back and forth at the press of a button, too. It works from there, too: "Dad, can you print this?" or "Can you send me the photos?"
- **Names that fit:** you choose who uses the PC and what you are called there, and its button says "Call Dad" or "Call Grandson"
- **Video calls:** in both directions, straight between the PCs, full screen and unmissable. Camera and microphone only turn on when somebody accepts, and whether a call can be refused follows the same age tier
- **Backups:** documents, pictures and other folders of every account, picked with a tick and stored encrypted in a local folder, OneDrive or Google Drive. If you like, only what is missing comes back
- **Moving to a new PC:** FamilyTux backs up itself with one click, including PCs, rules and key. The new PC carries on without pairing again. [How it works](docs/guide.md#9-taking-familytux-to-a-new-pc)
- **On the go:** reach your PCs from another network, too, through an encrypted tunnel over a small server of your own. Only FamilyTux goes through it. [How it works](docs/guide.md#on-the-go)
- **Securing access:** a passphrase for your key, and a switch on each PC that turns off logging in over the network with a password. [How it works](docs/guide.md#10-protecting-access-even-better)

It supports Fedora (dnf 5), Debian and Ubuntu. Atomic desktops such as Silverblue are only displayed for now. So far, only Fedora Workstation 45 with GNOME has been tried on real devices, see [Limits by target system](docs/guide.md#limits-by-target-system).

![The store of a PC](docs/screenshots/software.png)

## Add a PC

The easiest way is an install file made for exactly one PC. The PC that makes it and the other one need Fedora:

1. In FamilyTux, click **+**, then **Invite a new PC …**, and save the install file, for example on a USB stick
2. On the other PC, install it with a double-click, open FamilyTux and click **Pair**
3. Both PCs show a number. If it is the same, confirm it on yours

![Inviting a PC: enter a name, save the file, and the next steps](docs/screenshots/invite.png)

The file is valid for seven days and only once, and contains no secret. FamilyTux has to be open on both PCs meanwhile.

You install FamilyTux on **your** PC only. The file brings a small program of its own to the other one (`familytux-client`): time left, pairing and calls, nothing else. On Fedora, FamilyTux keeps it up to date from your PC.

If FamilyTux is already installed on the other PC, a code works too:

1. On the other PC, open FamilyTux and click **Have this PC looked after**. It shows you a code
2. In FamilyTux, click **+**, choose the PC and type the code

![The other PC shows the code](docs/screenshots/pairing.png)

FamilyTux then asks who uses the PC and what you are called there. If it is a child, it carries on from there: it can create an account without administrator rights and set up screen time.

Both PCs have to be on the same network. The code is valid for ten minutes and only once. Both PCs use it to check that nobody sits in between, and then only exchange public keys. How that works is in [`koppeln.py`](familytux/koppeln.py).

Servers and PCs with their own SSH access also work without a code:

1. On the other PC: `sudo systemctl enable --now sshd`
2. On yours: `ssh-copy-id USER@ADDRESS` (run `ssh-keygen` first if you have no key)
3. In FamilyTux, click **+**, choose **Add without a code …** and enter name, address and a user with administrator rights

On these PCs, FamilyTux asks for that user's password once for updates, software and restarts. It stays in memory until you close the app and never appears on a command line. Everything that runs on the PCs is in [`skripte.py`](familytux/skripte.py).

## Screen time

![The Rules tab with a request for 15 minutes](docs/screenshots/time.png)

On the page of a PC, open the **Rules** tab, click **Set up screen time …** and choose the child's account, not yours, or create a new one. FamilyTux then asks which programs and games the child should get from another account. Sign-ins only come along if you turn that on. Only this puts a service on the PC: the Hearthguard agent, slightly extended and built from [`hearthguard/`](hearthguard/HERKUNFT.md). It counts and locks even when your device is off. It never locks administrators, and it refuses to set itself up without a second account that has administrator rights. The emergency off also works on the PC itself.

After logging in, the child sees the time left (on Fedora) and can ask for 15 more minutes with a button. You answer yes or no, right from the notification. When you are away, a parent can add 15 minutes there with a PIN, even if your device is off. You choose it beforehand in the **Rules** tab. Have a look: `familytux --demo --kind`.

<img src="docs/screenshots/child.png" width="300" alt="The window on the child's PC with the time left">

## View the screen

![The screen of the child's PC in the demo](docs/screenshots/view.png)

On the page of a PC, click the eye on the left. You see the screen as long as the window is open. FamilyTux uses GNOME's screen sharing for this: the orange sign lights up at the top right of the other PC, and a click on it stops the viewing. If nobody is logged in, the window waits and starts by itself as soon as somebody logs in there. What runs there is in [`blick_helfer.py`](familytux/blick_helfer.py). The other PC needs GNOME, Fedora Workstation comes with everything required.

**Control** at the top of the window takes over mouse and keyboard. At setup you choose who uses the other PC, and that decides whether it can be refused there: under 12 cannot refuse, 12 to 17 can say no twice a day and the third time it goes ahead, from 18 a no is a no. The other PC shows in plain words which rule applies, and you can change the tier later in the **Rules** tab or with the button in this window. Note: GNOME's orange sign always lets the other side end it, but you can simply start again.

**Files and clipboard:** drag files or whole folders into this window, or click the button for it. They land in the Downloads of whoever is logged in there and belong to them. The button next to it gets some from there, from that account's home folder. The third button sends over what you copied, or gets what was copied there: text, links, pictures or files. The other PC shows a notice each time, and adults have to agree before you see their files or get their clipboard. FamilyTux does not copy what a password manager marks as secret. What runs there is in [`datei_helfer.py`](familytux/datei_helfer.py).

![Messages from the other PC: help, a file and a request](docs/screenshots/mail.png)

**Messages from the other PC:** the small window there has **I need help**, **Send a file …** and **Ask for a file …**, each with a short message. It stays at the bottom of your window until you answer it. If your FamilyTux is closed, it waits. What runs there is in [`post.py`](familytux/post.py).

## Video call

![A video call in the demo](docs/screenshots/call.png)

On the page of a PC, click the receiver on the left. The call appears full screen on the other PC and cannot be missed. It follows the same age tier as taking control: under 12 it opens at once, 12 to 17 can decline twice a day, from 18 a no is a no. The other PC's camera and microphone only turn on after a clear **Accept**, and turn off again when the call ends. Whoever uses the other PC can call you, too: children in their window once screen time is set up, adults after opening FamilyTux there. The button carries your name, for example **Call Dad**. FamilyTux has to be open on your PC for that. Picture and sound only travel over the SSH connection. The other PC needs Fedora for this.

## Backups

![The Backup tab with the personal folders](docs/screenshots/backup.png)

Under **Backups** in the toolbar on the left you choose once where backups go. Then click an account in the **Backup** tab of a PC and tick what matters to you. A backup runs when you click **Back up now**, not on a schedule. When restoring, **Only bring back what is missing** returns deleted files and leaves everything else as it is. The [guide](docs/guide.md#8-backing-up-pictures-and-documents) takes you through it step by step.

The archives are encrypted with AES-256. **Without the password nobody can open them, not even you.** Write it down and keep it away from your PC.

## Security

- FamilyTux runs the normal `ssh` program. Keys, agent and `~/.ssh/config` work as in the terminal. For paired PCs it creates its own key, `~/.ssh/familytux`.
- Pairing creates an administrator account named `familytux` on the other PC. It has no password, so it only works with your key. Whoever has that key controls the PC, so encrypt your device and lock your screen.
- **Protect the key …** in the toolbar on the left gives the key a passphrase. On the disk it is then only stored encrypted. While FamilyTux is running, an `ssh-agent` of its own keeps it ready in memory and ends together with it. Without a passphrase, a copy of the file is enough to get into all paired PCs. Six characters are the minimum, three or four random words are recommended: a short one is quickly found by trying if somebody has the file.
- The switch **SSH with a key only** creates `/etc/ssh/sshd_config.d/00-familytux.conf` on the other PC. Before and after, FamilyTux checks that it can still get in itself, otherwise it takes the change back. Turning it off or unpairing removes the file again.
- Your password for other PCs stays in memory until you close the app. Cloud access is stored in `~/.config/familytux/rclone.conf`.
- Pairing turns on SSH on the other PC and opens it in the firewall. Unpairing turns it off again if it was off before.
- FamilyTux keeps its connection open. So that GNOME does not warn about a remote session at every restart, three lines in `/etc/pam.d/sshd` mark it as a background service. Logins with other accounts still show up. What they do is in [`fernsitzung.sh`](familytux/fernsitzung.sh).
- With a website list, the web connections of the child's account go through the Hearthguard service on that same PC. It only reads the name of the site, decrypts nothing, and reports only what was blocked. Keywords are only compared with that name.
- For children under 18, the service also reports whether a VPN is on, whether the child uses Tor and whether the PIN was wrong several times. This only goes to your PC and can be turned off in the **Rules** tab.
- Messages from the other PC wait there in the sender's account until your FamilyTux fetches them over SSH. Files only come when you click **Accept**.
- The backup of FamilyTux itself also contains the key to your PCs. That is why it only exists encrypted with a password (AES-256 through `gpg`). Whoever has the file and the password gets into all PCs with administrator rights.
- The log is only on your PC in `~/.local/state/familytux/protokoll.db`, not readable for other accounts. Entries are dropped after a year, and you can clear it at any time.
- Every command that runs on the PCs is in [`skripte.py`](familytux/skripte.py).

Found a security problem? Please report it privately, see [SECURITY.md](SECURITY.md).

## Remove

1. On the page of every PC you paired, click the trash can on the left and **Unpair**. This cleans up everything there: screen time with all its locks, the program, the account and the key. Afterwards you see what was removed and what stayed. The child's account is only deleted if you tick that. Do this first, you still need FamilyTux for it
2. PCs without pairing: click **Remove screen time from this PC …** in the **Rules** tab if you set it up. On PCs paired before 0.9.0, also delete the line ending in `familytux` from `~/.ssh/authorized_keys` there
3. Remove FamilyTux itself. If you installed it from source, run `./uninstall.sh` in the cloned folder instead:

```bash
sudo dnf remove familytux
sudo dnf copr remove mordu/familytux
```

Your PC list and settings in `~/.config/familytux`, history and log in `~/.local/state/familytux` and the key `~/.ssh/familytux` are kept.

## Troubleshooting

**The other PC does not show up.** Both have to be on the same network with FamilyTux open. When pairing by code, the other PC has to be showing it, and you can also type its address.

**The key is rejected.** Check the user name, then refresh with <kbd>F5</kbd>.

**No picture when viewing the screen.** Somebody has to be logged in there, and the PC needs GNOME. If the window shows a message, please add it to an issue.

**After an update, something is missing on the other PC.** Leave FamilyTux open on your PC for a few minutes while the other one is on. It updates it by itself.

**The other PC cannot be unpaired any more.** The commands to clean up by hand are in the [guide](docs/guide.md#getting-rid-of-it).

**Rendering glitches.** Start the app with `GSK_RENDERER=cairo familytux`. Vulkan warnings in the terminal are harmless.

**Something else?** Please open an [issue](https://github.com/mordu646/familytux/issues), ideally with the terminal output. Remove addresses and names first.

## Planned

None of this is built yet, but it is on the list:

- **On the go without a server:** straight from PC to PC, with a DNS provider of your choice. That will not work in every network

## What comes from where?

| Source | What FamilyTux contains of it |
|---|---|
| [**Kleeblatt**](https://github.com/mordu646/kleeblatt) by mordu | The foundation of the app, as of 0.7.0: the overview with readings and history, the SSH connection, services, the package list, updates with apt, notifications, and the core of the backups (encrypting, checking, cloud, restoring). About a quarter of the app's lines of code come from there unchanged |
| [**Hearthguard**](https://github.com/Woitzi/hearthguard) by [Woitzi](https://github.com/Woitzi) | The screen time service, version 0.9.0: it counts the time, enforces the daily limit and allowed times, locks, and brings the emergency off. It is in [`hearthguard/`](hearthguard/), without Hearthguard's main application |
| [**Tuxync**](https://github.com/pacmanics/tuxync) by [pacmanics](https://github.com/pacmanics) | No code, but the spark for this project |
| **New in FamilyTux** | Pairing and inviting, the program on the other PC, dnf and Flatpak, the store, several PCs at once, viewing and control, video calls, files, the clipboard, messages, the help button and the log, moving to a new PC, the passphrase for the key, age tiers and names, the interface for screen time, and picking personal folders. In the Hearthguard service: asking for more time, the PIN, ringing, the blocking of websites and programs, and noticing a VPN or Tor |

What exactly was changed in the service is listed in [`HERKUNFT.md`](hearthguard/HERKUNFT.md) (in German).

## Dedication

To **[pacmanics](https://github.com/pacmanics)** for [Tuxync](https://github.com/pacmanics/tuxync), which lit the spark, and to **[Woitzi](https://github.com/Woitzi)** for [Hearthguard](https://github.com/Woitzi/hearthguard), which shows how parental controls work on Linux. Thank you for sharing your code.

## License

[GPL-3.0](LICENSE). FamilyTux grew out of [Kleeblatt](https://github.com/mordu646/kleeblatt) ([MIT](LICENSES/Kleeblatt-MIT.txt)).

---
by **mordu** · [wiki.mordulab.bid](https://wiki.mordulab.bid)
