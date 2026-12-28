import hashlib
import json
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from familytux import einladung
from familytux.koppeln import Fehler, _Leitung

ADMIN, FREMD = "ssh-ed25519 AAAAadminplatz", "ssh-ed25519 AAAAfremd"
ANGABEN = {"benutzer": "papa", "ssh_port": 22, "hostschluessel": ["ssh-ed25519 AAAAhost"]}
WURZEL = Path(einladung.__file__).parent.parent


class Merken(unittest.TestCase):
    def test_gilt_einmal_und_nicht_ewig(self):
        with tempfile.TemporaryDirectory() as o:
            zeit = [1000]
            e = einladung.Einladungen(Path(o) / "e.json", lambda: zeit[0])
            a, b = e.neu("Kinder-PC", "Familie"), e.neu("Laptop", "")
            e = einladung.Einladungen(Path(o) / "e.json", lambda: zeit[0])      # nach einem Neustart
            self.assertEqual(e.zu(einladung.kennzahl(a)), a)
            self.assertIsNone(e.zu("fremd"))
            e.weg(a)
            self.assertIsNone(e.zu(einladung.kennzahl(a)))
            zeit[0] += einladung.GUELTIG
            self.assertIsNone(e.zu(einladung.kennzahl(b)))

    def test_am_pc(self):
        with tempfile.TemporaryDirectory() as o:
            p = Path(o) / "e.json"
            gut = {"nummer": "ab" * 16, "schluessel": ADMIN, "bis": 2000, "von": "Adminplatz", "name": "Kinder-PC"}
            for daten, erwartet in ((gut, True), (gut | {"bis": 999}, False), (gut | {"schluessel": "command=\"x\" ssh-ed25519 AAAA"}, False), ([], False)):
                p.write_text(json.dumps(daten))
                self.assertEqual(bool(einladung.am_pc(p, lambda: 1000)), erwartet)
            self.assertIsNone(einladung.am_pc(Path(o) / "fehlt"))


class Gespraech(unittest.TestCase):
    def setUp(self):
        self.gemeldet, self.eingetragen, self.da = [], [], threading.Event()
        self.nummer = "ab" * 16
        self.z = einladung.Zusage({"nummer": self.nummer, "schluessel": ADMIN, "von": "Adminplatz"}, ANGABEN,
                                  lambda s, n: self.eingetragen.append(s), self.melden, 0)
        self.addCleanup(self.z.beenden)

    def melden(self, was, wert):
        self.gemeldet.append((was, wert))
        if was != "zahl":
            self.da.set()

    def test_ja(self):
        a = einladung.Anfrage("127.0.0.1", self.z.port, self.nummer, ADMIN)
        self.assertEqual(self.eingetragen, [])      # vor dem Ja passiert nichts
        self.assertEqual(a.ja()["benutzer"], "papa")
        self.assertTrue(self.da.wait(5))
        self.assertEqual(self.gemeldet, [("zahl", a.zahl), ("gekoppelt", None)])
        self.assertEqual(self.eingetragen, [ADMIN])

    def test_nein(self):
        einladung.Anfrage("127.0.0.1", self.z.port, self.nummer, ADMIN).nein()
        self.assertTrue(self.da.wait(5))
        self.assertEqual((self.gemeldet[-1][0], self.eingetragen), ("abgelehnt", []))

    def test_fremder_adminplatz(self):
        # Wer die Einladung nicht gemacht hat, sieht eine andere Zahl, und eingetragen wird nie sein Schlüssel.
        a = einladung.Anfrage("127.0.0.1", self.z.port, self.nummer, FREMD)
        a.ja()
        self.assertNotEqual(self.gemeldet[0], ("zahl", a.zahl))
        self.assertNotIn(FREMD, self.eingetragen)

    def test_falsche_einladung(self):
        with self.assertRaises(Fehler):
            einladung.Anfrage("127.0.0.1", self.z.port, "cd" * 16, ADMIN)
        self.assertEqual(self.eingetragen, [])

    def test_wer_seine_zahl_nachtraeglich_aendert_faellt_auf(self):
        with socket.create_server(("127.0.0.1", 0)) as horcher:
            def betrug():
                s, _ = horcher.accept()
                with s:
                    l = _Leitung(s)
                    l.senden(json.dumps(ANGABEN | {"nummer": self.nummer, "zusage": hashlib.sha256(b"eins").hexdigest()}).encode())
                    l.zeile()
                    l.senden(b'{"zufall": "zwei"}')
            t = threading.Thread(target=betrug)
            t.start()
            with self.assertRaises(Fehler):
                einladung.Anfrage("127.0.0.1", horcher.getsockname()[1], self.nummer, ADMIN)
            t.join()


class Datei(unittest.TestCase):
    def test_gleiche_abhaengigkeiten_wie_das_paket(self):
        spec = WURZEL / "familytux.spec"
        braucht = set(re.findall(r"^Requires: +(.*)$", spec.read_text(), re.M))
        self.assertEqual(set(re.findall(r"^Requires: +(.*)$", einladung.BRAUCHT, re.M)), braucht)

    @unittest.skipUnless(shutil.which("rpmbuild"), "braucht rpmbuild")
    def test_bauen(self):
        with tempfile.TemporaryDirectory() as o:
            ziel = Path(o) / "FamilyTux-Kinder-PC.rpm"
            einladung.bauen(ziel, "ab" * 16, {"name": "Kinder-PC", "bis": 4000000000}, ADMIN, "Adminplatz")
            liste = subprocess.run(["rpm", "-qpl", ziel], capture_output=True, text=True, check=True).stdout.split("\n")
            self.assertIn("/etc/familytux/einladung.json", liste)
            self.assertIn("/usr/share/familytux/familytux/einladung.py", liste)
            self.assertIn("/usr/bin/familytux", liste)
