"""Vier erfundene PCs für `familytux --demo`. Hier wird nichts verbunden und nichts ausgeführt."""
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from . import ordnerwahl, protokoll, sicherung, skripte
from .appkatalog import App, Katalog, Quelle
from .i18n import sprache, tr
from .kinderapps import Daten, Eigene, Kinderapps
from .verbindung import Fehler, Server
from .zeiten import DIENST, Zeiten, Zeitplan, kontoname, rest, tag
from .unterwegs import AUS, DIREKT, SERVER as UEBER_SERVER, Unterwegs
from .ziele import Archivdatei

SERVER = [
    Server("Wohnzimmer", "192.0.2.10", gruppe="Familie"),
    Server("Kinder-PC", "192.0.2.11", gruppe="Familie"),
    Server("Heimserver", "192.0.2.12", gruppe="Technik"),
    Server("Werkstatt", "192.0.2.13", gruppe="Technik"),
]
DEBIAN = "Heimserver"
SPIELT = "Kinder-PC"        # hier sitzt gerade jemand

DNF_UPDATES = [     # Name, neu, alt, Sicherheit
    ("firefox", "146.0.1-1.fc45", "146.0-2.fc45", True),
    ("openssl-libs", "1:3.5.5-1.fc45", "1:3.5.4-2.fc45", True),
    ("mesa-dri-drivers", "26.2.4-1.fc45", "26.2.3-1.fc45", False),
    ("gnome-shell", "51.2-1.fc45", "51.1-3.fc45", False),
]
APT_UPDATES = [
    "openssl/stable-security 3.5.4-1~deb13u2 amd64 [upgradable from: 3.5.4-1~deb13u1]",
    "curl/stable 8.14.1-2+deb13u3 amd64 [upgradable from: 8.14.1-2+deb13u2]",
]
DNF_PAKETE = [      # Name, Version, Bytes, Grund, Beschreibung
    ("firefox", "146.0-2.fc45", 268_000_000, "Group", "Mozilla Firefox Web browser"),
    ("gcompris-qt", "26.1-1.fc45", 412_000_000, "User", "Educational software suite for kids"),
    ("gnome-shell", "51.1-3.fc45", 9_800_000, "Group", "Window management and application launching for GNOME"),
    ("inkscape", "1.4.3-2.fc45", 139_000_000, "User", "Vector-based drawing program using SVG"),
    ("bash", "5.3.9-1.fc45", 8_300_000, "Group", "The GNU Bourne Again shell"),
    ("openssh-server", "10.2p1-3.fc45", 1_600_000, "Group", "An open source SSH server daemon"),
    ("qt6-qtmultimedia", "6.10.1-1.fc45", 11_200_000, "Dependency", "Qt6 - Multimedia support"),
    ("supertuxkart", "1.5-2.fc45", 32_000_000, "User", "Kids 3D go-kart racing game featuring Tux"),
    ("supertuxkart-data", "1.5-2.fc45", 672_000_000, "Dependency", "3D go-kart racing game data"),
    ("tuxpaint", "0.9.35-1.fc45", 24_000_000, "User", "Drawing program designed for young children"),
]
APT_PAKETE = [("bash", "5.2.37-2", 7300, "GNU Bourne Again SHell"), ("curl", "8.14.1-2+deb13u2", 500, "command line tool for transferring data"),
              ("openssh-server", "1:10.0p1-7", 2000, "secure shell (SSH) server"), ("openssl", "3.5.4-1~deb13u1", 2400, "Secure Sockets Layer toolkit"),
              ("nginx", "1.26.3-3", 1300, "small, powerful, scalable web/proxy server"),
              ("nginx-common", "1.26.3-3", 390, "small, powerful, scalable web/proxy server - common files"),
              ("jellyfin", "10.11.5", 170000, "free software media system")]
FLATPAK = [("org.kde.krita", "Krita", "5.3.1", "612,4 MB")]
KATALOG = [("childsplay", "Suite of educational games for young children"), ("extremetuxracer", "High speed arctic racing game featuring Tux"),
           ("frozen-bubble", "Frozen Bubble arcade game"), ("gnome-chess", "GNOME Chess game"), ("supertux", "Jump'n run like game"),
           ("supertuxkart", "Kids 3D go-kart racing game featuring Tux")]


APPS = [        # Kennung, Name, Bereich, Alter, für Kinder, Pakete, Flatpak, Beschreibung deutsch und englisch
    ("net.supertuxkart.SuperTuxKart", "SuperTuxKart", "spielen", 13, False, "supertuxkart", True, "Kartrennen mit Tux und seinen Freunden", "Kart racing with Tux and friends"),
    ("org.kde.gcompris", "GCompris", "lernen", 0, True, "gcompris-qt", True, "Lernspiele für Kinder von 2 bis 10 Jahren", "Educational games for children aged 2 to 10"),
    ("org.tuxpaint.Tuxpaint", "Tux Paint", "erstellen", 0, True, "tuxpaint", True, "Malprogramm für Kinder", "Drawing program for children"),
    ("org.supertuxproject.SuperTux", "SuperTux", "spielen", 4, False, "supertux", True, "Hüpfspiel mit Tux im Antarktisland", "Jump and run with Tux in Antarctica"),
    ("org.gnome.Chess", "Schach", "spielen", 0, False, "gnome-chess", True, "Schach gegen den Computer oder zu zweit", "Play chess against the computer or a friend"),
    ("org.frozen_bubble.frozen-bubble", "Frozen Bubble", "spielen", 0, False, "frozen-bubble", False, "Bunte Blasen abschießen", "Shoot colourful bubbles"),
    ("org.kde.ktuberling", "KTuberling", "spielen", 0, True, "ktuberling", True, "Dem Kartoffelmännchen ein Gesicht geben", "Give the potato guy a face"),
    ("org.kde.kanagram", "Kanagram", "lernen", 0, True, "kanagram", True, "Buchstaben zu Wörtern ordnen", "Put letters in order to form words"),
    ("org.stellarium.Stellarium", "Stellarium", "lernen", 0, False, "stellarium", True, "Der Sternenhimmel auf dem Bildschirm", "The night sky on your screen"),
    ("org.kde.krita", "Krita", "erstellen", 0, False, "krita", True, "Digitales Malen und Zeichnen", "Digital painting and drawing"),
    ("org.inkscape.Inkscape", "Inkscape", "erstellen", 0, False, "inkscape", True, "Vektorgrafiken zeichnen", "Draw vector graphics"),
    ("org.videolan.VLC", "VLC", "erstellen", 0, False, "", True, "Spielt fast jedes Video und jede Musik", "Plays almost any video and music"),
    ("org.libreoffice.LibreOffice.writer", "LibreOffice Writer", "arbeiten", 0, False, "libreoffice-writer", False, "Briefe und Texte schreiben", "Write letters and documents"),
    ("org.mozilla.firefox", "Firefox", "kontakte", None, False, "firefox", True, "Im Internet surfen", "Browse the web"),
    ("org.gnome.Builder", "Builder", "entwickeln", 0, False, "gnome-builder", True, "Programme für GNOME schreiben", "Write apps for GNOME"),
    ("org.gnome.Calculator", "Taschenrechner", "werkzeuge", 0, False, "gnome-calculator", True, "Rechnen und Einheiten umwandeln", "Calculate and convert units"),
]


def ablauf():
    """Ablaufdatum wie von openssl, demnächst"""
    return time.strftime("%b %d %H:%M:%S %Y", time.gmtime(time.time() + 86400 * 48.5))


BLICK = """
import cairo, io, json, math, sys, time
from gi.repository import GdkPixbuf
print(json.dumps({"monitore": 2, "nummer": int(sys.argv[1])}), flush=True)
b, h, t, zweiter = 1280, 720, 0, sys.argv[1] == "1"
while True:
    f = cairo.ImageSurface(cairo.FORMAT_RGB24, b, h)
    c = cairo.Context(f)
    c.set_source_rgb(*((.36, .27, .55) if zweiter else (.12, .36, .62))); c.paint()
    c.set_source_rgb(0, 0, 0); c.rectangle(0, 0, b, 32); c.fill()
    c.set_source_rgb(1, .47, 0); c.arc(b - 120, 16, 11, math.pi / 2, 3 * math.pi / 2); c.arc(b - 90, 16, 11, -math.pi / 2, math.pi / 2); c.fill()
    c.set_source_rgb(1, 1, 1); c.select_font_face("sans-serif", 0, 1); c.set_font_size(15); c.move_to(b / 2 - 20, 21); c.show_text(time.strftime("%H:%M"))
    c.set_source_rgb(.98, .98, .98); c.rectangle(200, 110, 880, 500); c.fill()
    c.set_source_rgb(.45, .8, .95); c.rectangle(220, 160, 840, 430); c.fill()
    c.set_source_rgb(.35, .7, .3); c.rectangle(220, 500, 840, 90); c.fill()
    x, y = 260 + t * 9 % 740, 470 - abs(math.sin(t / 5)) * 150
    c.set_source_rgb(.1, .1, .12); c.save(); c.translate(x, y); c.scale(28, 36); c.arc(0, 0, 1, 0, 7); c.restore(); c.fill()
    c.set_source_rgb(1, 1, 1); c.save(); c.translate(x, y + 8); c.scale(17, 24); c.arc(0, 0, 1, 0, 7); c.restore(); c.fill()
    c.set_source_rgb(1, .7, .1); c.move_to(x - 6, y - 12); c.line_to(x + 6, y - 12); c.line_to(x, y - 2); c.fill()
    f.flush(); p = io.BytesIO(); f.write_to_png(p)
    l = GdkPixbuf.PixbufLoader(); l.write(p.getvalue()); l.close()
    sys.stdout.buffer.write(l.get_pixbuf().save_to_bufferv("jpeg", ["quality"], ["80"])[1]); sys.stdout.buffer.flush()
    t += 1; time.sleep(.125)
"""


ANRUF = """
import json, struct, sys, time
def raus(**z):
    d = json.dumps(z).encode(); sys.stdout.buffer.write(struct.pack(">cI", b"J", len(d)) + d); sys.stdout.buffer.flush()
raus(art="klingelt"); time.sleep(3); raus(art="annehmen"); raus(art="geraete", kamera=True, mikro=True)
while sys.stdin.buffer.read(1):
    pass
"""


ABLAGE = """import json, sys, time
time.sleep(.5)
b = sys.argv[2].encode()
print(json.dumps({"bereit": 1} if sys.argv[1] == "ablage_nehmen" else {"art": "text", "groesse": len(b)}), flush=True)
if sys.argv[1] == "ablage_nehmen":
    print('{"gut": 1}', flush=True)
else:
    sys.stdout.buffer.write(b)
"""


class DemoMedien:
    """Zwei gemalte Gesichter. In der Demo bleiben die echte Kamera und das echte Mikrofon aus."""
    fehlt = False

    def __init__(self, _senden, fern, eigen, geaendert, empfangend=False):
        self.geaendert, self.kamera_da, self.mikro_da, self.empfangend = geaendert, True, True, empfangend
        self.kamera_an = self.mikro_an = not empfangend
        fern(640, 480, self._gesicht((.95, .75, .45), (.35, .2, .1), (.55, .78, .9)))
        eigen(640, 480, self._gesicht((.85, .65, .5), (.15, .15, .2), (.75, .7, .6)))

    @staticmethod
    def _gesicht(haut, haar, wand):
        import cairo        # nur hier nötig, die Tests laufen ohne
        f = cairo.ImageSurface(cairo.FORMAT_RGB24, 640, 480)
        c = cairo.Context(f)

        def rund(farbe, x, y, b, h, von=0, bis=2 * math.pi):
            c.set_source_rgb(*reversed(farbe))      # Cairo legt Blau zuerst ab, GTK will Rot zuerst.
            c.save()
            c.translate(x, y)
            c.scale(b, h)
            c.arc(0, 0, 1, von, bis)
            c.restore()
            c.fill()
        c.set_source_rgb(*reversed(wand))
        c.paint()
        rund((.25, .45, .7), 320, 500, 190, 130)
        rund(haar, 320, 210, 125, 140)
        rund(haut, 320, 240, 100, 120)
        rund(haar, 320, 190, 112, 90, math.pi)
        for x in (285, 355):
            rund((.1, .1, .1), x, 235, 10, 13)
        rund((.7, .2, .2), 320, 285, 38, 26, 0, math.pi)
        f.flush()
        return bytes(f.get_data())

    def annehmen(self):
        self.empfangend, self.kamera_an, self.mikro_an = False, True, True
        self.geaendert()

    def kamera(self, an):
        self.kamera_an = an
        self.geaendert()

    def mikro(self, an):
        self.mikro_an = an
        self.geaendert()

    def ganzes_bild(self):
        pass

    def empfangen(self, art, daten):
        pass

    def schliessen(self):
        pass


class Demo:
    medien = DemoMedien
    demo = True

    def __init__(self):
        self.start = time.time() - 86400 * 3
        self.zaehler = {}
        self.updates = {"Wohnzimmer": DNF_UPDATES[:], "Kinder-PC": DNF_UPDATES[:2], DEBIAN: APT_UPDATES[:]}
        self.neustart = {"Kinder-PC"}
        self.sauber = set()
        self.ssh_lage = {DEBIAN: "an"}
        self.dazu = {s.name: {} for s in SERVER}        # in dieser Sitzung installiert
        self.weg = {s.name: set() for s in SERVER}
        self.starts = Counter()
        self.ordner = None

    # In der Demo braucht nichts ein Passwort.
    def braucht_passwort(self, server):
        return False

    def schluessel_probe(self, server):
        self._da(server)

    def passwort_merken(self, server, passwort):
        pass

    def rechte_vergessen(self, server):
        pass

    def _da(self, server):
        if server.name == "Werkstatt":
            time.sleep(.3)
            raise Fehler(tr("Der PC ist nicht erreichbar."), "offline")

    def ausfuehren(self, server, skript, zeit=40):
        self._da(server)
        name = server.name
        apt = name == DEBIAN
        n = [s.name for s in SERVER].index(name) if server in SERVER else 1
        if skript == skripte.METRIKEN:
            return self._metriken(name, n)
        if skript == skripte.SYSTEM:
            return self._system(name, n, apt)
        if skript in skripte.SOFTWARE.values():
            return self._software(name, apt)
        if skript in (skripte.ssh_nur_schluessel(True), skripte.ssh_nur_schluessel(False)):
            time.sleep(1)
            self.ssh_lage[name] = "an" if skript == skripte.ssh_nur_schluessel(True) else "aus"
            return f"@@ssh\n{self.ssh_lage[name]}\n@@fertig\n"
        if skript == skripte.DIENSTE:
            return ("sshd.service loaded active running OpenSSH server daemon\n"
                    "NetworkManager.service loaded active running Network Manager\n"
                    + ("nginx.service loaded active running A high performance web server\n" if apt else
                       "gdm.service loaded active running GNOME Display Manager\n"))
        if skript == skripte.NEUSTART_PRUEFEN:
            return "\n".join(["@@treiber", "@@angemeldet", *(["kind"] if name == SPIELT else []), "@@fertig"])
        if skript == skripte.STARTKENNUNG:
            return f"{name}-{self.starts[name]}\n"
        if skript == sicherung.skript_vorschlaege():
            return "/etc\n/srv\n"
        if skript == ordnerwahl.skript_konten():
            return _demokonten()
        if skript.startswith(sicherung._WURZEL) and "--no-wildcards-match-slash" in skript:     # ein Ordner im Baum
            oben = re.search(r"-- '?(home/[^'\n]*?)'? 2>", skript)[1]
            return "".join(f"{oben}/{o}/\n" for o in DEMOORDNER.get(oben.rsplit("/", 1)[-1], ()))
        if "--totals" in skript:
            return f"Total bytes written: {1_900_000_000 * max(1, skript.count('home/'))} (1,9GiB, 9GiB/s)\n@@rc 0\n"
        if "@@fertig" in skript:        # Katalogsuche
            return self._suche(skript)
        return self._vorschau(name, skript, apt)

    def _system(self, name, n, apt):
        kernel = "6.12.57+deb13-amd64" if apt else "7.1.8-300.fc45.x86_64"
        neu = self.updates.get(name, [])
        zeilen = ["@@os", 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"' if apt else 'PRETTY_NAME="Fedora Linux 45 (Workstation Edition)"',
                  "@@kernel", kernel, "x86_64", "@@paket", "apt" if apt else "dnf", "@@treiber",
                  "@@angemeldet", *(["kind"] if name == SPIELT else []), "@@kernel_neu", kernel,
                  "@@ssh", self.ssh_lage.get(name, "aus"), "@@neustart", *(["ja"] if name in self.neustart else []), "@@release", "@@fehler", "@@updates", *(neu if apt else [])]
        if not apt:
            zeilen += ["@@dnf_neu", *(f"{u[0]}\t{u[1]}\tx86_64" for u in neu), "@@dnf_sicher", *(u[0] for u in neu if u[3]),
                       "@@dnf_alt", *(f"{u[0]}\t{u[2]}\tx86_64" for u in neu)]
        return "\n".join(zeilen + ["@@flatpak", *(["org.kde.krita\tKrita\t5.3.2"] if name == "Wohnzimmer" and neu else []), "@@gehalten",
                                   "@@zertifikate", *([f"443\tnotAfter={ablauf()} GMT\tsubject=CN=heim.example.org\t"] if apt else []),
                                   "@@listenalter", "5400", "@@internet", f"{11 + n}.3", "@@fertig"])

    def _software(self, name, apt):
        alles = [p for p in self.dazu[name].items() if p[0] not in self.weg[name]]
        flatpak, dazu = [p for p in alles if "." in p[0]], [p for p in alles if "." not in p[0]]
        if apt:
            pakete = [p for p in APT_PAKETE if p[0] not in self.weg[name]] + [(a, "1.0-1", 9000, b) for a, b in dazu]
            zeilen = ["@@pakete", *(f"ii \t{a}\t{b}\t{c}\t{d}\t{'required' if a in ('bash', 'openssl') else 'optional'}\t\t"
                                    f"{'nginx-common' if a == 'nginx' else ''}\t" for a, b, c, d in pakete),
                      "@@manuell", "nginx", "jellyfin", "openssh-server", *(a for a, _b in dazu), "@@erststart", "@@verlauf", "@@flatpak"]
        else:
            pakete = [p for p in DNF_PAKETE if p[0] not in self.weg[name]] + [(a, "1.0-1.fc45", 9_000_000, "User", b) for a, b in dazu]
            zeilen = ["@@dnf", *(f"{a}\t0:{b}\t{c}\t{d}\t{e}" for a, b, c, d, e in pakete),
                      "@@flatpak", *("\t".join(f) for f in FLATPAK if f[0] not in self.weg[name]), *(f"{a}\t{a.split('.')[-1]}\t1.5\t90 MB" for a, _b in flatpak)]
        return "\n".join([*zeilen, "@@fertig"])

    def _suche(self, skript):
        time.sleep(.5)
        begriff = (re.search(r"search (?:-- )?'?([^' ]+)", skript) or ["", ""])[1].lower()
        treffer = [(a, b) for a, b in KATALOG if begriff in f"{a} {b}".lower()]
        if "@@apt" in skript:
            return "\n".join(["@@apt", *(f"{a} - {b}" for a, b in treffer), "@@flatpak", "@@fertig"])
        return "\n".join(["@@dnf", *(f" {a}.x86_64\t{b}" for a, b in treffer), "@@flatpak",
                          *(["net.supertuxkart.SuperTuxKart\tSuperTuxKart\tA 3D open-source kart racing game\tflathub"]
                            if begriff in "supertuxkart kart racing game" else []), "@@fertig"])

    def _vorschau(self, name, skript, apt):
        time.sleep(.4)
        was = re.search(r"(?:-s|-q) (install|remove)(?: --assumeno)? (\S+)", skript)
        neu, weg, alt = [], [], []
        if was:
            (neu if was[1] == "install" else weg).append(was[2])
            if was[2] == "supertuxkart":
                (neu if was[1] == "install" else weg).append("supertuxkart-data")
        elif "autoremove" in skript:
            weg = [] if name in self.sauber else ["libfuse2t64"] if apt else ["libreplaygain", "qt5-qtsvg"]
        else:
            alt = [u.split("/")[0] if apt else u[0] for u in self.updates.get(name, [])]
        cache = "@@cache 184320\n" if "autoremove" in skript and name not in self.sauber else ""
        if apt:
            return "".join([*(f"Inst {p} [alt] (neu)\n" for p in alt), *(f"Inst {p} (neu)\n" for p in neu), *(f"Remv {p} [alt]\n" for p in weg), cache])
        if not (alt or neu or weg):
            return "Nothing to do.\n" + cache
        return "Package Arch Version Repository Size\n" + "".join(
            f"{titel}:\n" + "".join(f" {p} x86_64 1 fedora 1 MiB\n" for p in liste)
            for titel, liste in (("Upgrading", alt), ("Installing", neu), ("Removing", weg)) if liste) + "\nTransaction Summary:\n" + cache

    def _metriken(self, name, n):
        t = time.time()
        z = self.zaehler.setdefault(name, dict(t=t - 5, ges=1000, frei=900, rx=10**9, tx=10**8))
        dt, z["t"] = t - z["t"], t
        last = min(.95, max(.02, .12 + .1 * n + .1 * math.sin(t / 25 + n) + random.uniform(-.05, .05)))
        z["ges"] += int(dt * 100000)
        z["frei"] += int(dt * 100000 * (1 - last))
        z["rx"] += int(dt * random.uniform(2e4, 9e5) * (n + 1))
        z["tx"] += int(dt * random.uniform(1e4, 2e5) * (n + 1))
        ram = 16 * 1024**2 if n == 0 else 8 * 1024**2
        frei = int(ram * (.55 - .12 * n + .02 * math.sin(t / 60)))
        voll = [41, 63, 83][min(n, 2)]
        return "\n".join([
            "@@cpu", f"cpu {z['ges'] - z['frei']} 0 0 {z['frei']} 0 0 0 0 0 0", "@@kerne", "4", "@@speicher",
            f"MemTotal: {ram} kB", f"MemAvailable: {frei} kB", "SwapTotal: 0 kB", "SwapFree: 0 kB",
            "@@last", f"{last * 4:.2f} {last * 3.6:.2f} {last * 3.2:.2f} 1/200 4242", "@@laufzeit", f"{t - self.start:.2f} 0",
            "@@route", "enp1s0", "@@netz", "a", "b", f"enp1s0: {z['rx']} 0 0 0 0 0 0 0 {z['tx']} 0 0 0 0 0 0 0",
            "@@platten", f"/dev/sda1 ext4 48000000 {480000 * voll} 1 {voll}% /", "@@fertig"])

    def verfolgen(self, server, skript, zeile):
        self._da(server)
        name = server.name
        zeile("Demo: Es wird nichts wirklich installiert.\n")
        was = re.search(r"als_root (?:apt-get|dnf|flatpak) .*?(uninstall|install|remove)\b.* (\S+); echo", skript)
        if was:
            time.sleep(1.2)
            zeile(f"{was[1]} {was[2]}\n")
            if was[1] == "install":
                self.weg[name].discard(was[2])
                self.dazu[name][was[2]] = dict(KATALOG).get(was[2], "")
            else:
                self.weg[name] |= {was[2], was[2] + "-data"}
        elif "autoremove" in skript:
            time.sleep(.8)
            self.sauber.add(name)
        elif "upgrade" in skript:
            for u in self.updates.get(name, []):
                time.sleep(.4)
                zeile(f"Upgrading {u.split('/')[0] if isinstance(u, str) else u[0]} ...\n")
            self.updates[name] = []
        else:
            time.sleep(1)
        return 0

    def neustarten(self, server, skript):
        self._da(server)
        self.neustart.discard(server.name)
        self.starts[server.name] += 1

    def katalog(self):
        time.sleep(.8)
        apps = []
        for i, (kennung, name, bereich, alter, kinder, paket, flatpak, de, en) in enumerate(APPS):
            quellen = [Quelle("dnf", paket, "Fedora Linux", "1.5")] if paket else []
            quellen += [Quelle("flatpak", kennung, "Flathub", "1.5", "flathub")] if flatpak else []
            kurz = de if sprache() == "de" else en
            apps.append(App(kennung, name, kurz, tr("Das ist die Demo. Auf einem echten PC stehen hier Beschreibung, Symbol und Bilder aus dessen Katalog."),
                            [bereich], f"{name} {de} {en} {paket}".lower(), "GPL-3.0-or-later", "", "", alter, kinder, int(time.time()) - i * 86400,
                            [("/demo", "demo.png")], [], quellen))
        return Katalog(sorted(apps, key=lambda a: a.name.lower()), "GNOME Software")

    def erreichbar(self, server):
        self._da(server)
        return random.uniform(.6, 3), "LAN"

    def blick(self, server, nummer, _regel=""):
        """Ein gemalter Bildschirm, auf dem sich etwas bewegt."""
        self._da(server)
        return subprocess.Popen([sys.executable, "-c", BLICK, str(nummer)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def datei(self, server, art, angaben):
        """Derselbe Helfer wie auf einem echten PC, nur in einem Ordner mit ein paar erfundenen Dateien und ohne Meldung"""
        self._da(server)
        if art.startswith("ablage"):        # die echte Zwischenablage bleibt in der Demo unberührt
            t = tr("Treffen am Samstag um 15 Uhr am Zoo")
            return subprocess.Popen([sys.executable, "-c", ABLAGE, art, t], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if not self.ordner:
            self.ordner = tempfile.TemporaryDirectory(prefix="familytux-demo-")
            for name, kb in (("Downloads/Bastelbogen.pdf", 840), ("Downloads/Minispiel.zip", 5200), ("Bilder/Pinguin.png", 310), ("Dokumente/Referat Wale.odt", 92)):
                p = Path(self.ordner.name) / name
                p.parent.mkdir(exist_ok=True)
                p.write_bytes(bytes(kb * 1024))
        a = json.loads(angaben) | {"hinweis": None, "frage": None}
        return subprocess.Popen([sys.executable, "-I", str(Path(__file__).with_name("datei_helfer.py")), art, json.dumps(a)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env={**os.environ, "HOME": self.ordner.name, "XDG_CONFIG_HOME": self.ordner.name})

    def anruf(self, server, art, name, regel=""):
        self._da(server)
        return subprocess.Popen([sys.executable, "-c", ANRUF], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def terminal(self, server):
        raise Fehler(tr("In der Demo gibt es kein Terminal."))


class DemoZiel:
    def __init__(self, titel, voll=True):
        self.titel = titel
        jetzt = time.time()
        self.archive = [Archivdatei(sicherung.archivname(SERVER[n], jetzt - t * 86400), g, jetzt - t * 86400)
                        for n, t, g in ((0, 9.2, 412_300_000), (0, 38.1, 398_700_000), (1, 21.4, 96_100_000)) if voll]

    def liste(self):
        return sorted(self.archive, key=lambda a: a.zeit, reverse=True)

    def frei(self):
        return 3_900_000_000 if self.titel == "OneDrive" else 812_000_000_000

    def loeschen(self, name):
        self.archive = [a for a in self.archive if a.name != name]


def demo_sichern(ssh, server, ordner, passwort, ziel, lauf, hinweis="", ohne=()):
    for nr, schritt in enumerate((tr("Packe und verschlüssele: {} (ungepackt {})").format("208 MB", "893 MB"), tr("Prüfe das Archiv …"),
                    tr("Lade hoch zu {} …").format(ziel.titel)), 1):
        lauf.schritt = tr("Schritt {} von 3").format(nr)
        for i in range(10):
            lauf.pruefen()
            lauf.melden(schritt, i / 10)
            time.sleep(.12)
    a = Archivdatei(sicherung.archivname(server), 415_800_000, time.time())
    ziel.archive.append(a)
    return sicherung.Ergebnis(a.name, a.groesse, sicherung.Inhalt([o.lstrip("/") for o in ordner], {}, 3184, 936_000_000), False)


class DemoKinderapps(Kinderapps):
    def angebot(self, server, kind):
        time.sleep(.8)
        return ([Eigene("familie", "com.rtosta.zapzap", "ZapZap"), Eigene("familie", "org.kde.krita", "Krita")],
                [Daten("familie", "prism", ".local/share/PrismLauncher", 3_400_000), Daten("familie", "steam", ".local/share/Steam", 41_000_000)])

    def geben(self, server, kind, programme, spiele):
        time.sleep(3)


DEMOPROGRAMME = {"org.gnome.Nautilus": tr("Dateien"), "com.discordapp.Discord": "Discord", "org.mozilla.firefox": "Firefox", "org.gnome.Calculator": tr("Taschenrechner"), "org.gimp.GIMP": "GIMP",
                 "org.libreoffice.LibreOffice.writer": "LibreOffice Writer", "io.github.Mindustry": "Mindustry", "com.valvesoftware.Steam": "Steam", "org.tuxpaint.Tuxpaint": "Tux Paint", "org.videolan.VLC": "VLC"}


DEMOORDNER = {tr("Dokumente"): (tr("Schule"), tr("Steuer"), tr("Rezepte")), tr("Bilder"): (tr("Urlaub"), tr("Geburtstag"), tr("Bildschirmfotos")), tr("Spiele"): (tr("Welten"),)}


def _demokonten():
    arten = (("DESKTOP", tr("Schreibtisch")), ("DOWNLOAD", tr("Downloads")), ("DOCUMENTS", tr("Dokumente")), ("MUSIC", tr("Musik")), ("PICTURES", tr("Bilder")), ("VIDEOS", tr("Videos")))
    aus = []
    for k, n in (("lena", "Lena"), ("familie", tr("Familie"))):
        aus += [f"@@konto\t{k}\t{n}\t/home/{k}", *(f'XDG_{a}_DIR="$HOME/{o}"' for a, o in arten), "@@ordner", f"home/{k}/", *(f"home/{k}/{o}/" for _a, o in arten),
                f"home/{k}/{tr('Spiele')}/", f"home/{k}/.config/", f"home/{k}/.minecraft/"]
    return "\n".join(aus) + "\n"


class DemoZeiten(Zeiten):
    """Ein erfundener Dienst auf dem Kinder-PC. Er zählt nicht weiter, reagiert aber auf jede Änderung."""
    def __init__(self, ssh):
        super().__init__(ssh, None)
        jetzt = datetime.now()
        werte = [2900, 5400, 3300, 4100, 5400, 1800, 4700]
        self.plaene[self._wer(SERVER[1])] = Zeitplan("demo", "kind", 90, zeiten={tag(jetzt - timedelta(days=i)): w for i, w in enumerate(werte)},
                                                     spiele={tag(jetzt): {"1127400": 1700, "105600": 900}},
                                                     seiten_art="block", seiten_nicht=["discord.com", "tiktok.com"], programme=["com.discordapp.Discord"], programmnamen=dict(DEMOPROGRAMME))
        self.namen = {"1127400": "Mindustry", "105600": "Terraria"}
        self.aus = False
        self.frage = {"at": jetzt.isoformat(), "minutes": 15}

    def _rufen(self, server, nachricht):
        time.sleep(.4)
        self.ssh._da(server)
        self.aus = nachricht.get("emergency_off", self.aus)
        z = self.plan(server)
        if "answer_ask" in nachricht:
            self.frage = None
        um = datetime.now().astimezone()
        zu = [{"kind": "site", "name": "www.tiktok.com", "count": 3, "last": um.isoformat()}, {"kind": "site", "name": "discord.com", "count": 1, "last": (um - timedelta(minutes=50)).isoformat()},
              {"kind": "app", "name": "Discord", "count": 2, "last": um.isoformat()}]
        return {"blocked": zu, "apps": [{"id": k, "name": n} for k, n in DEMOPROGRAMME.items()] if nachricht.get("apps") else None,
                "ask": self.frage if server == SERVER[1] else None, "pin_set": bool(z and z.pin), "device_id": z.geraet if z else "demo-" + server.name, "version": DIENST, "emergency_off": self.aus, "active": True, "uninstalling": True,
                "locked": bool(z) and not self.aus and rest(z, datetime.now()) == 0, "game_app_id": "1127400" if server == SERVER[1] else ""}

    def konten(self, server):
        time.sleep(.5)
        return "x86_64", [("familie", "Familie", True)] + [("kind", "Kind", False)] * (server in SERVER)

    def konto_anlegen(self, server, name, passwort):
        time.sleep(1)
        return kontoname(name, {"familie"}) or "kind"

    def einrichten(self, server, arch, konto, abriegeln, admin_weg=False):
        time.sleep(1.5)
        z = self.plaene.setdefault(self._wer(server), Zeitplan("demo-" + server.name, konto))
        z.abgeriegelt = abriegeln
        self.abgleichen(server)


def demo_protokoll():
    p, jetzt, wo = protokoll.Protokoll(None), time.time(), SERVER[1]
    for vor, art, text, datei, lage in (
            (2 * 3600, protokoll.HILFE, tr("Jemand schreibt mir komische Sachen"), "", "gesehen"), (3 * 3600, protokoll.ANGEBOT, tr("Kannst du das ausdrucken?"), tr("Hausaufgabe.pdf"), "da"),
            (4 * 3600, protokoll.ZEIT, "15", "", "ja"), (26 * 3600, protokoll.BITTE, tr("Die Fotos vom Zoo"), "Zoo.zip", "da"), (27 * 3600, protokoll.ALARM, "seite", "tiktok.com", "")):
        p.dazu(wo, art, str(vor), "Lena", text, datei, zeit=jetzt - vor)
        if lage:
            p.lage(wo, art, str(vor), lage)
    p.dazu(SERVER[0], protokoll.GESCHICKT, "g", datei=tr("Anleitung Drucker.pdf"), lage="da", zeit=jetzt - 28 * 3600)
    p.dazu(SERVER[0], protokoll.ANRUF, "a", lage="verpasst", zeit=jetzt - 50 * 3600)
    return p


class DemoUnterwegs(Unterwegs):
    def __init__(self):
        super().__init__(None)

    @staticmethod
    def geht(server):
        return server.name != DEBIAN

    def hier_an(self):
        return self.weg() != AUS

    def ueber_server(self, ssh, server, port=0, sagen=lambda _t: None):
        for t in (tr("Dieses Gerät wird vorbereitet …"), tr("Dein Server wird eingerichtet …"), tr("Der Tunnel wird gestartet …")):
            sagen(t)
            time.sleep(.8)
        self.d = {"weg": UEBER_SERVER, "netz": "10.77.5", "server": [server.adresse, server.benutzer, server.port, server.schluessel], "host": server.adresse, "port": port,
                  "pcs": {self._wer(s): {"nr": i + 3, "fertig": s.name != "Werkstatt"} for i, s in enumerate(SERVER) if self.geht(s)}}

    def ausschalten(self, ssh, pcs, sagen=lambda _t: None):
        time.sleep(.8)
        self.d["weg"] = AUS
        return []

    @staticmethod
    def desec(_mail, _passwort):
        time.sleep(.8)
        return "beispiel.dedyn.io", "demo"

    def direkt(self, ssh, dns, pcs=(), port=0, sagen=lambda _t: None):
        for t in (tr("Dieses Gerät wird vorbereitet …"), tr("Der Tunnel wird gestartet …")):
            sagen(t)
            time.sleep(.8)
        self.d = {"weg": DIREKT, "netz": "10.77.5", "dns": dns, "port": port, "pcs": {self._wer(s): {"nr": i + 3, "fertig": s.name != "Werkstatt"} for i, s in enumerate(SERVER) if self.geht(s)}}
        return {}

    def nicht_hier(self, server):
        return False

    def adresse(self, server):
        return ""

    def versuch(self, server):
        return (3, 7, False) if self.weg() == DIREKT and server.name == "Werkstatt" else None

    def steht(self, server):
        return False

    def protokolle(self, ssh, erreichbar, andere):
        return "Demo"

    def pruefen(self, ssh, pcs):
        time.sleep(1)
        return {"hier": True, "dns": "gut", "namen": {}, "server": True, "zugang": "", "pcs": {self._wer(s): 20 for s in pcs if self.geht(s)}}
