<p align="center"><img src="data/bid.mordulab.FamilyTux.svg" width="112" alt="FamilyTux icon"></p>

# FamilyTux

**FamilyTux** manages the children's screen time and looks after the whole family's Linux PCs, all from one place. It is a GTK4/Libadwaita app for GNOME that works over plain SSH.

FamilyTux itself needs no service on the other PCs. Only if you set up screen time, the [Hearthguard](https://github.com/Woitzi/hearthguard) service is added there.

🇩🇪 [Deutsche Version](README.de.md)

![All PCs at a glance](docs/screenshots/overview.png)

> **Prototype.** Try it on a PC you can do without first.

## What it does

- **Pairing by code:** the other PC shows a code, you type it in, done. No terminal
- **Overview:** CPU, RAM, storage and network of every PC, with groups to filter by
- **Updates:** dnf, apt and Flatpak, with a preview of what changes
- **Software:** the PC's store with icons, categories, age ratings and search, from package sources and Flatpak
- **Clean up and restart:** says who is at the screen, and warns if a new kernel lacks the Wi-Fi driver
- **Several PCs at once:** first one PC, then the rest if it went well
- **Screen time for children:** a daily limit, allowed times, bonus time, lock now and an emergency off, through the [Hearthguard](https://github.com/Woitzi/hearthguard) service by [Woitzi](https://github.com/Woitzi)
- **Backups:** folders, encrypted, to a local folder, OneDrive or Google Drive

It supports Fedora (dnf 5), Debian and Ubuntu. Atomic desktops such as Silverblue are only displayed for now.

![The store of a PC](docs/screenshots/software.png)

## Planned

- A look at the screen at the press of a button, always with a visible sign on the other PC
- Mouse, keyboard and files across PCs through [Tuxync](https://github.com/pacmanics/tuxync) by [pacmanics](https://github.com/pacmanics)

## Try it

```sh
sudo dnf install python3-gobject python3-cairo gobject-introspection gtk4 libadwaita
git clone https://github.com/mordu646/familytux && cd familytux
python3 -m familytux --demo   # four made-up PCs, nothing is connected
./install.sh                  # for your user only, remove with ./uninstall.sh
```

An RPM for COPR is prepared (`familytux.spec`), but not published yet.

## Add a PC

1. On the other PC, install and open FamilyTux and click **Have this PC looked after**. It shows you a code
2. In FamilyTux, click **+**, choose the PC and type the code

![The other PC shows the code](docs/screenshots/pairing.png)

Both PCs have to be on the same network. The code is valid for ten minutes and only once. Both PCs use it to check that nobody sits in between, and then only exchange public keys. How that works is in [`koppeln.py`](familytux/koppeln.py).

Servers and PCs with their own SSH access also work without a code:

1. On the other PC: `sudo systemctl enable --now sshd`
2. On yours: `ssh-copy-id USER@ADDRESS` (run `ssh-keygen` first if you have no key)
3. In FamilyTux, click **+**, choose **Add without a code …** and enter name, address and a user with administrator rights

For updates, software and restarts, FamilyTux asks for that user's password once. It stays in memory until you close the app and never appears on a command line. Everything that runs on the PCs is in [`skripte.py`](familytux/skripte.py).

## Screen time

![The Time tab with a request for 30 minutes](docs/screenshots/time.png)

On the page of a PC, open the **Time** tab, click **Set up screen time …** and choose the child's account. Only this puts a service on the PC: the Hearthguard agent, slightly extended and built from [`hearthguard/`](hearthguard/HERKUNFT.md). It counts and locks even when your device is off. It never locks administrators, and it refuses to set itself up without a second account that has administrator rights. The emergency off also works on the PC itself.

If FamilyTux is installed there too, the child sees the time left after logging in and can ask for 30 more minutes with a button. You answer yes or no, right from the notification. Have a look: `python3 -m familytux --demo --kind`.

<img src="docs/screenshots/child.png" width="300" alt="The window on the child's PC with the time left">

## Dedication

To **[pacmanics](https://github.com/pacmanics)** for [Tuxync](https://github.com/pacmanics/tuxync), which lit the spark, and to **[Woitzi](https://github.com/Woitzi)** for [Hearthguard](https://github.com/Woitzi/hearthguard), which shows how parental controls work on Linux. Thank you for sharing your code.

## License

[GPL-3.0](LICENSE). FamilyTux grew out of [Kleeblatt](https://github.com/mordu646/kleeblatt) ([MIT](LICENSES/Kleeblatt-MIT.txt)).
