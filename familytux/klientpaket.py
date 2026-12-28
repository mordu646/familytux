"""Das Paket für betreute PCs: familytux-client. Darin steckt nur das kleine Fenster mit Restzeit, Kopplung und Anruf, nichts von der Verwaltung.

Es liegt fertig im Paket des Adminplatzes, der es den PCs selbst bringt (betreuung.py). Mit einer Einladung darin ist es die
Installationsdatei für einen neuen PC.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import __version__
from .angebot import Fehler
from .i18n import tr
from .skripte import ADMINPLATZ
from .zusage import AM_PC

NAME = "familytux-client"
HIER = Path(__file__).resolve().parent
FERTIG = HIER.parent / "familytux-client.rpm"
# Ein Test prüft, dass genau diese Dateien zusammen laufen und keine davon überflüssig ist.
DATEIEN = ("__init__.py", "__main__.py", "angebot.py", "anruf.py", "anruffenster.py", "bausteine.py", "betreutdialog.py", "betreutfenster.py", "einrichten.sh",
           "gegenstelle.py", "i18n.py", "kind.py", "kindfenster.py", "klient.py", "nebenbei.py", "netzsuche.py", "pfade.py", "zusage.py")
# (Datei im Quellordner, Ort im Paket des Adminplatzes, Ort auf dem betreuten PC)
_FEST = "/usr/share/familytux/klient/"
BEILAGEN = (("data/bid.mordulab.FamilyTux.policy", "/usr/share/polkit-1/actions/bid.mordulab.FamilyTux.policy", "/usr/share/polkit-1/actions/bid.mordulab.FamilyTux.policy"),
            ("data/bid.mordulab.FamilyTux.Betreut.desktop", _FEST + "bid.mordulab.FamilyTux.Betreut.desktop", "/usr/share/applications/bid.mordulab.FamilyTux.desktop"),
            ("data/bid.mordulab.FamilyTux.Kind.desktop", "/etc/xdg/autostart/bid.mordulab.FamilyTux.Kind.desktop", "/etc/xdg/autostart/bid.mordulab.FamilyTux.Kind.desktop"),
            ("data/bid.mordulab.FamilyTux.svg", "/usr/share/icons/hicolor/scalable/apps/bid.mordulab.FamilyTux.svg", "/usr/share/icons/hicolor/scalable/apps/bid.mordulab.FamilyTux.svg"),
            ("LICENSE", "/usr/share/licenses/familytux/LICENSE", "/usr/share/licenses/familytux-client/LICENSE"),
            ("LICENSES/Kleeblatt-MIT.txt", "/usr/share/licenses/familytux/Kleeblatt-MIT.txt", "/usr/share/licenses/familytux-client/Kleeblatt-MIT.txt"))
SPEC = """%global debug_package %{{nil}}
%global __os_install_post %{{nil}}
Name:           {name}
Version:        {version}
Release:        {release}
Summary:        The small FamilyTux window for a PC that is looked after
License:        GPL-3.0-only AND MIT
URL:            https://github.com/mordu646/familytux
BuildArch:      noarch
AutoReqProv:    no
# Up to 0.11 these PCs had the whole FamilyTux. This package is only handed out by FamilyTux itself and is in no repository,
# so it never replaces the program of somebody who looks after others.
Obsoletes:      familytux
Requires:       python3 >= 3.11
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gobject-introspection
Requires:       gtk4
Requires:       libadwaita >= 1.8
Requires:       polkit
Requires:       hicolor-icon-theme
Requires:       openssh-server
Requires:       avahi
Recommends:     nss-mdns
Recommends:     pipewire-gstreamer
Recommends:     gstreamer1-plugins-good
Recommends:     gstreamer1-plugins-bad-free
Recommends:     sound-theme-freedesktop

%description
Shows a child how much screen time is left, pairs this PC with the one that looks
after it, and takes video calls from there. Managing PCs is not part of it.

%pre
{pruefung}
%install
cp -a {baum}/. %{{buildroot}}/

%files
%defattr(-,root,root,0755)
%dir /usr/share/familytux
%dir /usr/share/familytux/familytux
%dir /etc/familytux
%dir /usr/share/licenses/familytux-client
{dateien}
"""
# Ein Doppelklick auf eine Einladung am falschen Gerät darf niemandem die Verwaltung wegnehmen.
PRUEFUNG = ADMINPLATZ + """if adminplatz; then
    echo "On this PC, FamilyTux looks after other PCs. The small program for a PC that is looked after does not belong here." >&2
    exit 1
fi
"""


def _quelle(im_ordner, am_ort):
    for p in (HIER.parent / im_ordner, Path(am_ort)):
        if p.is_file():
            return p
    raise Fehler(tr("In deinem FamilyTux fehlt die Datei {}. Installier es noch einmal.").format(im_ordner))


def werkzeug_da():
    return shutil.which("rpmbuild") is not None


def werkzeug_holen():
    """rpmbuild gehört zu Fedora. Meist ist es mit FamilyTux schon da."""
    if not shutil.which("dnf"):
        raise Fehler(tr("Installationsdateien baut FamilyTux nur unter Fedora. Nimm hier den Code."))
    p = subprocess.run(["pkexec", "dnf", "install", "-y", "rpm-build"], capture_output=True, stdin=subprocess.DEVNULL)
    if p.returncode or not werkzeug_da():
        raise Fehler(tr("Das Paket rpm-build ließ sich nicht installieren."))


def bauen(ziel, einladung=None):
    """Schreibt das Paket nach ziel, mit einladung.inhalt() als Installationsdatei für einen neuen PC. Nichts davon braucht Administratorrechte."""
    with tempfile.TemporaryDirectory(prefix="familytux-") as o:
        o = Path(o)
        baum = o / "baum"
        dateien = []

        def dazu(ort, inhalt, recht=0o644):
            p = baum / ort.lstrip("/")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(inhalt)
            p.chmod(recht)
            dateien.append(("%config(noreplace) " if ort.startswith("/etc/xdg/") else "%license " if "/licenses/" in ort else "") + ort)
        for n in DATEIEN:
            dazu(f"/usr/share/familytux/familytux/{n}", (HIER / n).read_bytes(), 0o755 if n.endswith(".sh") else 0o644)
        dazu("/usr/bin/familytux", b'#!/bin/sh\nPYTHONPATH=/usr/share/familytux exec /usr/bin/python3 -B -m familytux "$@"\n', 0o755)
        for quelle, hier, dort in BEILAGEN:
            dazu(dort, _quelle(quelle, hier).read_bytes())
        (baum / "etc/familytux").mkdir(parents=True, exist_ok=True)
        if einladung:
            # Keine %config-Datei: Nach dem Koppeln ist sie weg, und mit einer neuen Einladung legt rpm sie nur so wieder an.
            dazu(str(AM_PC), json.dumps(einladung, ensure_ascii=False).encode())
        # Eine Einladung ist höher als das normale Paket derselben Version, aber niedriger als jede neue Version.
        release = f"1.z{int(time.time())}" if einladung else "1"
        spec = o / "familytux-client.spec"
        spec.write_text(SPEC.format(name=NAME, version=__version__, release=release, pruefung=PRUEFUNG, baum=baum, dateien="\n".join(dateien)))
        p = subprocess.run(["rpmbuild", "-bb", "--quiet", "--define", f"_topdir {o}/rpm", "--define", "_rpmfilename klient.rpm", str(spec)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, env=os.environ | {"LC_ALL": "C.UTF-8", "HOME": str(o)})
        fertig = o / "rpm/RPMS/klient.rpm"
        if p.returncode or not fertig.exists():
            raise Fehler(tr("Die Installationsdatei ließ sich nicht bauen: {}").format((p.stderr.strip().splitlines() or ["?"])[-1]))
        try:
            shutil.copyfile(fertig, ziel)       # ohne Rechte und Zeiten, ein USB-Stick kennt die oft nicht
        except OSError as f:
            raise Fehler(tr("Die Datei ließ sich nicht speichern: {}").format(f.strerror)) from None


def paket():
    """Das fertige Paket ohne Einladung als Bytes. Aus dem Quellordner gestartet entsteht es erst hier."""
    if FERTIG.is_file():
        return FERTIG.read_bytes()
    if not werkzeug_da():
        raise Fehler(tr("In deinem FamilyTux fehlt die Datei {}. Installier es noch einmal.").format(FERTIG.name))
    with tempfile.TemporaryDirectory(prefix="familytux-") as o:
        bauen(Path(o) / "klient.rpm")
        return (Path(o) / "klient.rpm").read_bytes()
