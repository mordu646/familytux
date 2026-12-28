import os
import struct
import subprocess
import sys
import threading
import time
import unittest

from familytux import anruf, geraete, skripte
from familytux.gegenstelle import umgebung


class Ende:
    """Eine Seite des Anrufs an einem Rohr"""
    def __init__(self, ein, aus):
        self.da, self.grund, self.fertig = [], None, threading.Event()
        self.l = anruf.Leitung(os.fdopen(ein, "rb"), os.fdopen(aus, "wb"), lambda *x: self.da.append(x), self.ende)

    def ende(self, grund):
        self.grund = grund
        self.fertig.set()

    def warten(self, anzahl):
        bis = time.monotonic() + 5
        while len(self.da) < anzahl and time.monotonic() < bis:
            time.sleep(.01)
        return self.da


def paar():
    a, b = os.pipe(), os.pipe()
    return Ende(a[0], b[1]), Ende(b[0], a[1])


class Leitung(unittest.TestCase):
    def test_hin_und_her(self):
        hier, dort = paar()
        hier.l.melden("frueh")              # wartet, bis drüben jemand zuhört
        time.sleep(.3)
        self.assertEqual(dort.da, [])
        dort.l.antworten()
        dort.l.melden("klingelt")
        self.assertEqual(hier.warten(1)[0], (anruf.ZEICHEN, {"art": "klingelt"}))
        self.assertEqual(dort.warten(1)[0][1]["art"], "frueh")
        hier.l.senden(anruf.TON, b"ton")
        self.assertEqual(dort.warten(2)[1], (anruf.TON, b"ton"))
        hier.l.melden("auflegen")
        hier.l.schliessen("auflegen")
        self.assertTrue(dort.fertig.wait(5) and hier.fertig.wait(5))
        self.assertEqual((dort.grund, hier.grund), ("auflegen", "auflegen"))

    def test_abgerissen_und_unsinn(self):
        for daten in (b"", b"Unsinn von der Shell\n", anruf.KOPF.pack(b"V", 1 << 30)):
            r, w = os.pipe()
            e = Ende(r, os.open(os.devnull, os.O_WRONLY))
            os.write(w, daten)
            os.close(w)
            self.assertTrue(e.fertig.wait(5))
            self.assertEqual(e.grund, "abgerissen")

    def test_stau(self):
        """Kommt drüben nichts an, fallen Bilder weg, und weiter geht es mit einem vollständigen."""
        r, _w = os.pipe()
        e = Ende(r, os.open(os.devnull, os.O_WRONLY))
        bestellt = []
        e.l.brauche_ganzes = lambda: bestellt.append(1)
        for _ in range(10):
            e.l.senden(anruf.BILD, b"\0" + bytes(50_000))
        self.assertLess(sum(map(len, e.l.post)), 250_000)
        e.l.bestaetigt, e.l.geschickt = 10 ** 6, 10 ** 6
        e.l.post.clear()
        e.l.senden(anruf.BILD, b"\0alt")
        self.assertEqual((len(e.l.post), bestellt), (0, [1]))
        e.l.senden(anruf.BILD, b"\1ganz")
        e.l.senden(anruf.BILD, b"\0neu")
        self.assertEqual(len(e.l.post), 2)


def prozess(text):
    return [sys.executable, "-c", "import os, sys, time\nsys.path.insert(0, '.')\nfrom familytux.geraete import *\n" + text]


class Geraete(unittest.TestCase):
    """Was immer Kamera und Mikrofon anstellen, das Fenster darf nie warten."""
    def lauf(self, text, geduld=.6, **mehr):
        alt, anruf.GEDULD = anruf.GEDULD, geduld
        self.addCleanup(setattr, anruf, "GEDULD", alt)
        da, zu, fertig = [], [], threading.Event()
        g = anruf.Geraet("film", 0, lambda *x: da.append(x), lambda c: (zu.append(c), fertig.set()), befehl=prozess(text), **mehr)
        self.addCleanup(g.stopp)
        return g, da, zu, fertig

    def test_klemmt(self):
        g, _da, zu, fertig = self.lauf("time.sleep(60)")
        von = time.monotonic()
        for _ in range(300):
            g.senden(geraete.BILD, bytes(50_000))       # niemand liest das
        self.assertLess(time.monotonic() - von, .5)
        self.assertTrue(fertig.wait(8))
        self.assertFalse(g.lief)
        self.assertEqual(len(zu), 1)

    def test_bleibt_stehen(self):
        g, da, _zu, fertig = self.lauf("raus(BILD, b'eins'); time.sleep(60)", geduld=1.5, stetig=True)
        self.assertTrue(fertig.wait(8))
        self.assertEqual((da, g.lief), ([(geraete.BILD, b"eins")], True))

    def test_auflegen_beendet_sofort(self):
        g, _da, zu, fertig = self.lauf("time.sleep(60)", geduld=30)
        g.stopp()
        g.p.wait(5)
        self.assertFalse(fertig.wait(.3))       # Selbst beendet, da gibt es nichts zu melden.
        self.assertEqual(zu, [])

    def test_ohne_gegenseite_endet_der_prozess(self):
        g, _da, _zu, _fertig = self.lauf("threading.Thread(target=lesen, args=(print,)).start(); time.sleep(60)", geduld=30)
        g.p.stdin.close()
        self.assertEqual(g.p.wait(5), 0)

    def test_wege_zur_kamera(self):
        class G:
            def __init__(self, caps, **e):
                self.caps, self.e = caps, e

            def get_caps(self):
                return self

            def to_string(self):
                return self.caps

            def get_properties(self):
                return self

            def get_string(self, name):
                return self.e.get(name.rsplit(".", 1)[1])
        a, b = G("video/x-raw, format=YUY2; image/jpeg", path="/dev/video0"), G("image/jpeg")
        self.assertEqual(geraete.kamerawege([a, b]), [(a, "video/x-raw"), (a, "image/jpeg"), (b, "image/jpeg"),
                                                      ("/dev/video0", "video/x-raw"), ("/dev/video0", "image/jpeg")])


class Skript(unittest.TestCase):
    def test_melden_ohne_sitzung(self):
        s = skripte.anruf("klingeln", "Oma's PC")
        self.assertEqual(subprocess.run(["sh", "-n"], input=s, text=True).returncode, 0)
        # Hier fehlt FamilyTux unter /usr/share, das muss als Rahmen ankommen.
        aus = subprocess.run(["sh", "-s"], input=s.replace(skripte.FAMILYTUX, "/gibt/es/nicht").encode(), capture_output=True).stdout
        art, laenge = struct.unpack(">cI", aus[:5])
        self.assertEqual((art, len(aus) - 5, aus[5:]), (b"J", laenge, b'{"art": "fehlt"}'))

    def test_umgebung(self):
        self.assertEqual(umgebung("LANG=de_DE.UTF-8\nPATH=/x\nDISPLAY=:0", ["wayland-1", "wayland-0"]),
                         {"LANG": "de_DE.UTF-8", "DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"})
        self.assertEqual(umgebung("WAYLAND_DISPLAY=wayland-5", ["wayland-0"])["WAYLAND_DISPLAY"], "wayland-5")
