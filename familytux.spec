Name:           familytux
Version:        0.23.9
Release:        1%{?dist}
Summary:        Look after the family's Linux PCs over SSH

# Two programs that already come stripped, one for each kind of PC to look after
%global debug_package %{nil}
%global __brp_strip %{nil}

# FamilyTux and the Hearthguard service are GPL-3.0-only, FamilyTux contains code from Kleeblatt (MIT)
License:        GPL-3.0-only AND MIT
URL:            https://github.com/mordu646/familytux
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz

ExclusiveArch:  x86_64 aarch64
BuildRequires:  golang >= 1.27
BuildRequires:  python3
BuildRequires:  python3-gobject
BuildRequires:  desktop-file-utils
BuildRequires:  appstream
BuildRequires:  gnupg2
BuildRequires:  openssh-clients
BuildRequires:  tar
BuildRequires:  rpm-build

Requires:       python3 >= 3.11
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gobject-introspection
Requires:       gtk4
Requires:       libadwaita >= 1.8
Requires:       openssh-clients
# Pairing by code: a PC that is to be looked after turns on its SSH server
Requires:       polkit
Recommends:     openssh-server
# Reaching PCs on the go
Recommends:     wireguard-tools
Recommends:     nftables
# Invitations: builds the install file for another PC
Recommends:     rpm-build
Recommends:     avahi
# Viewing the screen of this PC (already part of Fedora Workstation)
Recommends:     pipewire-gstreamer
Recommends:     gstreamer1-plugins-good
# Video calls: cancels the echo, and the ringing
Recommends:     gstreamer1-plugins-bad-free
Recommends:     sound-theme-freedesktop
Recommends:     nss-mdns
Requires:       hicolor-icon-theme
# Encrypted backups, and uploading them to a cloud
Recommends:     gnupg2
Recommends:     libsecret
# App catalogues of Debian and Ubuntu PCs
Recommends:     python3-pyyaml
Suggests:       rclone

%description
FamilyTux looks after several Fedora, Debian and Ubuntu PCs from one place:
health, updates, software, clean-up, restarts and backups, on one PC or on many
at once. It works over plain SSH, no extra service runs on the other PCs.
Only screen time for children puts the small Hearthguard service on their PC.
An install file made for one PC, or a short code, pairs two PCs without a
terminal. FamilyTux is installed on one PC only and brings a small window to the
PCs it looks after by itself.

%prep
%autosetup

%build
# The app is pure Python. The screen time service (hearthguard/HERKUNFT.md) has no dependencies outside of Go.
cd hearthguard
export CGO_ENABLED=0 GOTOOLCHAIN=local GOFLAGS=-mod=readonly GOCACHE=%{_builddir}/go-cache
for arch in amd64 arm64; do
    GOARCH=$arch go build -trimpath -ldflags "-s -w" -o ../bau/hearthguard-agent-$arch ./cmd/hearthguard-agent
done
cd ..
# The small program for PCs that are looked after. FamilyTux brings it there itself, over SSH or as an invitation.
/usr/bin/python3 -B -c 'from familytux.klientpaket import bauen; bauen("bau/familytux-client.rpm")'

%install
install -d %{buildroot}%{_datadir}/%{name}/%{name}
install -p -m 0644 %{name}/*.py %{buildroot}%{_datadir}/%{name}/%{name}/
install -p -m 0755 %{name}/einrichten.sh %{name}/passphrase.sh %{name}/tunnel.sh %{buildroot}%{_datadir}/%{name}/%{name}/
install -p -m 0644 %{name}/fernsitzung.sh %{buildroot}%{_datadir}/%{name}/%{name}/
install -D -p -m 0644 data/bid.mordulab.FamilyTux.policy %{buildroot}%{_datadir}/polkit-1/actions/bid.mordulab.FamilyTux.policy
install -d %{buildroot}%{_libexecdir}/%{name}
install -p -m 0755 bau/hearthguard-agent-* %{buildroot}%{_libexecdir}/%{name}/
install -p -m 0644 bau/familytux-client.rpm %{buildroot}%{_datadir}/%{name}/
install -D -p -m 0644 data/bid.mordulab.FamilyTux.Betreut.desktop %{buildroot}%{_datadir}/%{name}/klient/bid.mordulab.FamilyTux.Betreut.desktop
install -d %{buildroot}%{_bindir}
cat > %{buildroot}%{_bindir}/%{name} <<'EOF'
#!/bin/sh
PYTHONPATH=%{_datadir}/%{name} exec /usr/bin/python3 -B -m %{name} "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/%{name}
install -D -p -m 0644 data/bid.mordulab.FamilyTux.desktop %{buildroot}%{_datadir}/applications/bid.mordulab.FamilyTux.desktop
install -D -p -m 0644 data/bid.mordulab.FamilyTux.Kind.desktop %{buildroot}%{_sysconfdir}/xdg/autostart/bid.mordulab.FamilyTux.Kind.desktop
install -D -p -m 0644 data/bid.mordulab.FamilyTux.metainfo.xml %{buildroot}%{_metainfodir}/bid.mordulab.FamilyTux.metainfo.xml
install -D -p -m 0644 data/bid.mordulab.FamilyTux.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/bid.mordulab.FamilyTux.svg

%check
(cd hearthguard && CGO_ENABLED=0 GOTOOLCHAIN=local GOCACHE=%{_builddir}/go-cache go test ./internal/agent ./internal/protocol)
LANG=de_DE.UTF-8 /usr/bin/python3 -B -m unittest discover -s tests
desktop-file-validate %{buildroot}%{_datadir}/applications/bid.mordulab.FamilyTux.desktop
desktop-file-validate %{buildroot}%{_sysconfdir}/xdg/autostart/bid.mordulab.FamilyTux.Kind.desktop
appstreamcli validate --no-net %{buildroot}%{_metainfodir}/bid.mordulab.FamilyTux.metainfo.xml

# The running tunnel keeps its keys and addresses and only takes the new script.
%post
[ ! -s /etc/familytux/tunnel/angaben ] || sh %{_datadir}/%{name}/%{name}/tunnel.sh erneuern >/dev/null 2>&1 || :

%files
%license LICENSE LICENSES/Kleeblatt-MIT.txt
%doc README.md README.de.md CHANGELOG.md
%{_bindir}/%{name}
%{_datadir}/%{name}/
%{_libexecdir}/%{name}/
%{_datadir}/polkit-1/actions/bid.mordulab.FamilyTux.policy
%{_datadir}/applications/bid.mordulab.FamilyTux.desktop
%config(noreplace) %{_sysconfdir}/xdg/autostart/bid.mordulab.FamilyTux.Kind.desktop
%{_metainfodir}/bid.mordulab.FamilyTux.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/bid.mordulab.FamilyTux.svg

%changelog
* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.9-1
- On the go: the direct way connects faster from phone hotspots and shows what it is doing

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.8-1
- On the go: the direct way also copes with home routers that remember early attempts

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.7-1
- On the go: the direct way copes with networks that change the port number

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.6-1
- On the go: the check mark only shows when the PC really answers

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.5-1
- The window "On the go" updates by itself

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.4-1
- More DNS providers, and FamilyTux reads what they give you to copy

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.3-1
- Paste the whole update URL of the DNS provider

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.2-1
- Short names are enough for the direct way

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.1-1
- DDNSS.de as a DNS provider for the direct way

* Sat Jan 02 2027 mordu <mordu646@users.noreply.github.com> - 0.23.0-1
- Reach your PCs on the go, through a server of your own or directly

* Tue Dec 29 2026 mordu <mordu646@users.noreply.github.com> - 0.22.1-1
- The passphrase for the key needs six characters instead of ten

* Tue Dec 29 2026 mordu <mordu646@users.noreply.github.com> - 0.22.0-1
- Protect the key to the paired PCs with a passphrase
- A switch per PC: SSH with a key only

* Tue Dec 29 2026 mordu <mordu646@users.noreply.github.com> - 0.21.0-1
- Back up FamilyTux itself and carry on with it on a new PC without pairing again

* Tue Dec 29 2026 mordu <mordu646@users.noreply.github.com> - 0.20.0-1
- The view starts by itself once somebody logs in on the other PC
- Send and get the clipboard and whole folders
- Restore a backup from any of your places

* Tue Dec 29 2026 mordu <mordu646@users.noreply.github.com> - 0.19.0-1
- A log of requests, files, calls and anything noticed, for all PCs or one
- The "Time" tab is called "Rules" now

* Tue Dec 29 2026 mordu <mordu646@users.noreply.github.com> - 0.18.1-1
- Backups and restoring start again instead of staying at "Starting …", and can be cancelled at any time

* Tue Dec 29 2026 mordu <mordu646@users.noreply.github.com> - 0.18.0-1
- Tells you when something stands out on a child's PC, and keywords for names of websites
- The other PC can ask for help, send a file or ask for one

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.17.0-1
- Backups of personal folders, picked per account from a folder tree
- Restoring can bring back only what is missing and leave everything else alone

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.16.0-1
- Websites and programs can be blocked, or only selected ones allowed, for a child under 18
- The other PC says who to ask, and what was refused can be allowed with one click

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.15.0-1
- You choose who uses a PC and what you are called there, so its button says "Call Dad" instead of "Call parents"
- PCs of adults have no screen time and no texts for children, and adults can call from their PC, too
- Files can be sent and fetched in the window with the screen of the other PC

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.14.0-1
- Taking control and video calls now follow an age tier chosen at setup: under 12 cannot refuse, 12 to 17 can decline twice a day, 18 and older decide every time
- An incoming call is shown full screen and unmissable; the child's camera and microphone only turn on after a big Accept
- The looked-after PC explains in plain words which rule applies
- Searching, installing updates and cleaning up can be queued and start by themselves

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.13.0-1
- Video calls work with real cameras and can no longer freeze the window
- Hide Flatpak updates that are already installed
- Extra time is no longer reduced by the time a child has gone over

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.12.0-1
- PCs that are looked after get a small program of their own, FamilyTux keeps it up to date from here
- Unpairing removes everything FamilyTux brought to the other PC and says what stayed

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.11.0-1
- Control mouse and keyboard of another PC while viewing its screen
- Video calls between the PCs
- Find Flatpak updates when Fedora's own Flatpak source is set up

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.10.0-1
- A small bright window with explanations on PCs that are looked after
- Programs are visible again for locked-down child accounts, the screen view works on more screens
- Questions and changes of the screen time arrive at once
- Take over programs and games for a child from another account

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.9.0-1
- A parent can add 15 minutes with a PIN at the child's PC
- Paired PCs get an account of their own for FamilyTux, unpairing removes it

* Mon Dec 28 2026 mordu <mordu646@users.noreply.github.com> - 0.8.0-1
- Invite a PC with its own install file and confirm the same number on both

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.7.0-1
- Set up a child's PC in one go: pair, create the account, limit screen time

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.6.0-1
- View the screen of another PC, always with a visible sign there

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.5.1-1
- Children ask for 15 instead of 30 more minutes

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.5.0-1
- Show children the time left and let them ask for 30 more minutes

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.4.0-1
- Screen time for children through the Hearthguard service by Woitzi

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.3.0-1
- Pair a PC with a short code, no terminal needed
- Update all PCs with one button

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.2.5-1
- Show the name of the PC in the header bar, tabs move down in narrow windows

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.2.4-1
- The window grows with the toolbar, arrows scroll it on small screens

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.2.3-1
- Install updates later when a PC is switched off
- Report unreachable Fedora repositories instead of "up to date"

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.2.2-1
- Larger toolbar, its size can be set to small, medium or large
- Create groups from the toolbar
- Continue running tasks in the background

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.2.1-1
- Require gobject-introspection, without it the app may not start
- Say why there is no store when a PC is offline

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.2.0-1
- Store view with icons, categories and search
- Toolbar on the left instead of menus

* Sun Dec 27 2026 mordu <mordu646@users.noreply.github.com> - 0.1.0-1
- First version
