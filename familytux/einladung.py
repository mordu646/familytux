"""Einen PC einladen: eine Installationsdatei vom Adminplatz, die genau zu ihm gehört, und danach der Vergleich einer Zahl wie bei Bluetooth.

Die Datei ist FamilyTux selbst als RPM, dazu eine Einladung mit Nummer, Ablauf und öffentlichem Schlüssel des Adminplatzes. Ein
Geheimnis steht nicht darin: Wer sie findet, kann sich melden, kommt aber ohne das Ja am Adminplatz nicht weiter.

Ablauf im Heimnetz, eine Zeile JSON je Nachricht:
  1. Der neue PC schickt seine Angaben und die Prüfsumme einer Zufallszahl, die er noch nicht verrät.
  2. Der Adminplatz schickt seine Zufallszahl, erst danach verrät der neue PC die eigene.
  3. Beide zeigen eine sechsstellige Zahl aus allem zusammen. Sitzt jemand dazwischen, sind die Zahlen verschieden, und weil jeder
     sich vorher festlegen muss, bleibt ihm ein Versuch mit einer Chance von eins zu einer Million.
Den Schlüssel, den der neue PC einträgt, nimmt er aus der Einladung und nie aus dem Netz.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from . import __version__, zeiten
from .i18n import tr
from .koppeln import BENUTZER, HOSTSCHLUESSEL, PORT, SCHLUESSELART, Fehler, _json, _Leitung
from .pfade import ORDNER

DATEI = ORDNER / "einladungen.json"
AM_PC = Path("/etc/familytux/einladung.json")
GUELTIG = 7 * 86400
BEDENKZEIT = 180        # Sekunden, um die Zahlen zu vergleichen
HIER = Path(__file__).resolve().parent
# (Datei im Quellordner, Ort nach der Installation)
BEILAGEN = (("data/bid.mordulab.FamilyTux.policy", "/usr/share/polkit-1/actions/bid.mordulab.FamilyTux.policy"),
            ("data/bid.mordulab.FamilyTux.desktop", "/usr/share/applications/bid.mordulab.FamilyTux.desktop"),
            ("data/bid.mordulab.FamilyTux.Kind.desktop", "/etc/xdg/autostart/bid.mordulab.FamilyTux.Kind.desktop"),
            ("data/bid.mordulab.FamilyTux.metainfo.xml", "/usr/share/metainfo/bid.mordulab.FamilyTux.metainfo.xml"),
            ("data/bid.mordulab.FamilyTux.svg", "/usr/share/icons/hicolor/scalable/apps/bid.mordulab.FamilyTux.svg"),
            ("LICENSE", "/usr/share/licenses/familytux/LICENSE"),
            ("LICENSES/Kleeblatt-MIT.txt", "/usr/share/licenses/familytux/Kleeblatt-MIT.txt"))
# Dieselben Abhängigkeiten wie in familytux.spec, ein Test vergleicht sie.
BRAUCHT = """Requires:       python3 >= 3.11
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gobject-introspection
Requires:       gtk4
Requires:       libadwaita >= 1.8
Requires:       openssh-clients
Requires:       polkit
Requires:       hicolor-icon-theme
"""
# Am neuen PC nötig, sonst nur empfohlen: Er soll sich finden und verwalten lassen.
BRAUCHT_HIER = "Requires: openssh-server\nRequires: avahi\nRecommends: nss-mdns\nRecommends: pipewire-gstreamer\nRecommends: gstreamer1-plugins-good\nRecommends: gstreamer1-plugins-bad-free\nRecommends: sound-theme-freedesktop\n"
SPEC = """%global debug_package %{{nil}}
%global __os_install_post %{{nil}}
%global _binaries_in_noarch_packages_terminate_build 0
%global _build_id_links none
Name:           familytux
Version:        {version}
# Höher als das normale Paket derselben Version, aber niedriger als jede neue Version
Release:        1.z{stempel}
Summary:        Look after the family's Linux PCs over SSH
License:        GPL-3.0-only AND MIT
URL:            https://github.com/mordu646/familytux
BuildArch:      noarch
AutoReqProv:    no
{braucht}
%description
FamilyTux with an invitation: this PC will be looked after from the PC that made this file.

%install
cp -a {baum}/. %{{buildroot}}/

%files
%defattr(-,root,root,0755)
{dateien}
"""


# --- Adminplatz: Einladungen merken ---
class Einladungen:
    """Offene Einladungen dieses Adminplatzes. Nur wer hier steht, kann sich melden."""
    def __init__(self, datei=DATEI, uhr=time.time):
        self.datei, self.uhr, self.alle = datei, uhr, {}
        try:
            self.alle = json.loads(datei.read_text()) if datei else {}
        except FileNotFoundError:
            pass

    def _sichern(self):
        if self.datei:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            neu = self.datei.with_suffix(".neu")
            neu.write_text(json.dumps(self.alle, indent=2, ensure_ascii=False))
            neu.replace(self.datei)

    def offen(self):
        return {k: e for k, e in self.alle.items() if e["bis"] > self.uhr()}

    def neu(self, name, gruppe):
        nummer = secrets.token_hex(16)
        self.alle = self.offen() | {nummer: {"name": name, "gruppe": gruppe, "bis": int(self.uhr()) + GUELTIG}}
        self._sichern()
        return nummer

    def weg(self, nummer):
        if self.alle.pop(nummer, None):
            self._sichern()

    def zu(self, kennung):
        """Die Nummer der offenen Einladung, zu der eine Kennung aus dem Netz gehört"""
        return next((n for n in self.offen() if kennzahl(n) == kennung), None)


def kennzahl(nummer):
    """So meldet sich ein eingeladener PC im Netz, ohne die Nummer selbst zu verraten."""
    return hashlib.sha256(b"familytux einladung " + nummer.encode()).hexdigest()[:16]


# --- Adminplatz: Installationsdatei bauen ---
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


def bauen(ziel, nummer, eintrag, schluessel, von):
    """Schreibt die Installationsdatei nach ziel. Nichts davon braucht Administratorrechte."""
    with tempfile.TemporaryDirectory(prefix="familytux-") as o:
        o = Path(o)
        baum = o / "baum"
        dateien = []

        def dazu(ort, inhalt, recht=0o644):
            p = baum / ort.lstrip("/")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(inhalt)
            p.chmod(recht)
            dateien.append(ort)
        for f in sorted(HIER.glob("*.py")):
            dazu(f"/usr/share/familytux/familytux/{f.name}", f.read_bytes())
        dazu("/usr/share/familytux/familytux/einrichten.sh", (HIER / "einrichten.sh").read_bytes(), 0o755)
        dazu("/usr/share/familytux/familytux/fernsitzung.sh", (HIER / "fernsitzung.sh").read_bytes())
        dazu("/usr/bin/familytux", b'#!/bin/sh\nPYTHONPATH=/usr/share/familytux exec /usr/bin/python3 -B -m familytux "$@"\n', 0o755)
        for quelle, ort in BEILAGEN:
            dazu(ort, _quelle(quelle, ort).read_bytes())
        for ordner in reversed(zeiten.PROGRAMME):
            for f in ordner.glob("hearthguard-agent-*"):
                if f"/usr/libexec/familytux/{f.name}" not in dateien:
                    dazu(f"/usr/libexec/familytux/{f.name}", f.read_bytes(), 0o755)
        dazu(str(AM_PC), json.dumps({"familytux": 1, "nummer": nummer, "bis": eintrag["bis"], "name": eintrag["name"], "von": von,
                                     "schluessel": schluessel}, ensure_ascii=False).encode())
        # Die Einladung ist keine %config-Datei: Nach dem Koppeln ist sie weg, und mit einer neuen Einladung legt rpm sie nur so wieder an.
        zeilen = ["%dir /usr/share/familytux", "%dir /usr/share/familytux/familytux", "%dir /usr/libexec/familytux", "%dir /etc/familytux"]
        zeilen += [("%config(noreplace) " if d.startswith("/etc/xdg/") else "%license " if "/licenses/" in d else "") + d for d in dateien]
        (baum / "usr/libexec/familytux").mkdir(parents=True, exist_ok=True)
        spec = o / "familytux.spec"
        spec.write_text(SPEC.format(version=__version__, stempel=int(time.time()), braucht=BRAUCHT + BRAUCHT_HIER, baum=baum, dateien="\n".join(zeilen)))
        p = subprocess.run(["rpmbuild", "-bb", "--quiet", "--define", f"_topdir {o}/rpm", "--define", "_rpmfilename einladung.rpm", str(spec)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, env=os.environ | {"LC_ALL": "C.UTF-8", "HOME": str(o)})
        fertig = o / "rpm/RPMS/einladung.rpm"
        if p.returncode or not fertig.exists():
            raise Fehler(tr("Die Installationsdatei ließ sich nicht bauen: {}").format((p.stderr.strip().splitlines() or ["?"])[-1]))
        try:
            shutil.copyfile(fertig, ziel)       # ohne Rechte und Zeiten, ein USB-Stick kennt die oft nicht
        except OSError as f:
            raise Fehler(tr("Die Datei ließ sich nicht speichern: {}").format(f.strerror)) from None


# --- neuer PC: Einladung lesen ---
def am_pc(pfad=AM_PC, uhr=time.time):
    """Die Einladung, mit der FamilyTux auf diesen PC kam. None, wenn es keine gibt oder sie abgelaufen ist."""
    try:
        e = json.loads(pfad.read_text())
        gut = re.fullmatch(r"[0-9a-f]{32}", e["nummer"]) and re.fullmatch(SCHLUESSELART, e["schluessel"]) and e["bis"] > uhr()
        return e if gut and isinstance(e["von"], str) and isinstance(e["name"], str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


# --- das Gespräch ---
def zahl(angaben, frage, zufall, schluessel):
    h = hashlib.sha256(b"\n".join([b"familytux 2", angaben, frage, zufall, schluessel.encode()])).digest()
    return f"{int.from_bytes(h[:8]) % 1000000:06d}"


def schoen(z):
    return f"{z[:3]} {z[3:]}"


class Zusage:
    """Der neue PC. Wartet auf den Adminplatz aus der Einladung.

    einrichten(schluessel, name) trägt den Schlüssel ein. melden(was, wert) kommt aus einem Thread:
    "zahl" mit der Zahl, "abgelehnt", "gekoppelt" oder "fehler" mit dem Fehler.
    """
    def __init__(self, einladung, angaben, einrichten, melden, port=PORT):
        self.e, self.angaben, self.einrichten, self.melden = einladung, angaben, einrichten, melden
        self._ende = False
        try:
            self._horcher = socket.create_server(("", port))
        except OSError:
            self._horcher = socket.create_server(("", 0))
        self.port = self._horcher.getsockname()[1]
        threading.Thread(target=self._warten, daemon=True).start()

    def beenden(self):
        self._ende = True
        try:
            self._horcher.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self._horcher.close()

    def _warten(self):
        while not self._ende:
            try:
                s, _von = self._horcher.accept()
            except OSError:
                return
            gezeigt = []
            with s:
                try:
                    self._gespraech(_Leitung(s), gezeigt)
                    continue
                except (OSError, EOFError, ValueError, KeyError, TypeError, Fehler):
                    pass
            if gezeigt and not self._ende:
                self.melden("abgelehnt", None)

    def _gespraech(self, l, gezeigt):
        zufall = secrets.token_hex(16)
        angaben = json.dumps(self.angaben | {"familytux": 2, "nummer": self.e["nummer"],
                                             "zusage": hashlib.sha256(zufall.encode()).hexdigest()}).encode()
        l.senden(angaben)
        frage = l.zeile()
        if len(bytes.fromhex(_json(frage)["zufall"])) != 16:
            raise ValueError
        l.senden(json.dumps({"zufall": zufall}).encode())
        gezeigt.append(True)
        self.melden("zahl", zahl(angaben, frage, zufall.encode(), self.e["schluessel"]))
        if _json(l.zeile(BEDENKZEIT))["ja"] is not True:
            raise Fehler
        try:
            self.einrichten(self.e["schluessel"], self.e["von"])
        except Exception as f:
            gezeigt.clear()
            l.senden(b'{"fertig": false}')
            self.melden("fehler", f)
            return
        l.senden(b'{"fertig": true}')
        self.melden("gekoppelt", None)


class Anfrage:
    """Der Adminplatz: verbindet sich mit einem PC, der sich mit einer offenen Einladung meldet. Danach steht in zahl, was zu vergleichen ist."""
    def __init__(self, adresse, port, nummer, schluessel):
        try:
            self.s = socket.create_connection((adresse, port), 6)
        except OSError:
            raise Fehler(tr("Der eingeladene PC antwortet nicht.")) from None
        self.l = _Leitung(self.s)
        try:
            angaben = self.l.zeile()
            a = _json(angaben)
            if a["nummer"] != nummer or not re.fullmatch(BENUTZER, a["benutzer"]) or type(a["ssh_port"]) is not int or not 0 < a["ssh_port"] < 65536 \
                    or not a["hostschluessel"] or not all(re.fullmatch(HOSTSCHLUESSEL, k) for k in a["hostschluessel"]):
                raise ValueError
            frage = json.dumps({"zufall": secrets.token_hex(16)}).encode()
            self.l.senden(frage)
            zufall = _json(self.l.zeile())["zufall"].encode()
            if hashlib.sha256(zufall).hexdigest() != a["zusage"]:
                raise ValueError
            self.zahl = zahl(angaben, frage, zufall, schluessel)
            self.angaben = a | {"adresse": self.s.getpeername()[0]}
        except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError, Fehler):
            self.s.close()
            raise Fehler(tr("Der andere PC hat nicht richtig geantwortet.")) from None

    def nein(self):
        with self.s:
            try:
                self.l.senden(b'{"ja": false}')
            except OSError:
                pass

    def ja(self):
        """Die Zahlen sind gleich. Liefert die Angaben des PCs, sobald er fertig ist."""
        with self.s:
            try:
                self.l.senden(b'{"ja": true}')
                if _json(self.l.zeile(90))["fertig"] is not True:
                    raise Fehler(tr("Der andere PC konnte den Zugang nicht einrichten. Dort steht, warum."))
            except (OSError, EOFError, ValueError, KeyError, TypeError):
                raise Fehler(tr("Der andere PC hat nicht richtig geantwortet.")) from None
        return self.angaben
