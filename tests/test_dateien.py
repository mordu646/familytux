import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from familytux import datei_helfer, dateien, skripte
from familytux.verbindung import Fehler


class Ssh:
    """Statt über SSH läuft der Helfer hier, in einem eigenen Heimverzeichnis."""
    def __init__(self, heim):
        self.heim = heim

    def datei(self, _server, art, angaben):
        umgebung = {"HOME": self.heim, "PATH": "/usr/bin:/bin", "XDG_CONFIG_HOME": self.heim}
        return subprocess.Popen([sys.executable, "-I", datei_helfer.__file__, art, angaben], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=umgebung)


class Uebertragen(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.dort, self.hier = Path(o.name).resolve() / "dort", Path(o.name).resolve() / "hier"
        for p in (self.dort / "Downloads", self.dort / "Bilder", self.hier):
            p.mkdir(parents=True)
        self.u = dateien.Uebertragung(Ssh(str(self.dort)), None)

    def test_schicken(self):
        inhalt = os.urandom(700_001)
        (self.hier / "Foto ü.png").write_bytes(inhalt)
        stand = []
        for name in ("Foto ü.png", "Foto ü (1).png"):       # Vorhandenes bleibt
            self.assertEqual(self.u.schicken(str(self.hier / "Foto ü.png"), None, lambda da, ganz: stand.append((da, ganz))), name)
            self.assertEqual((self.dort / "Downloads" / name).read_bytes(), inhalt)
        self.assertEqual(stand[-1], (700_001, 700_001))
        self.assertEqual(len(list((self.dort / "Downloads").iterdir())), 2)

    def test_leere_datei(self):
        (self.hier / "leer").touch()
        self.assertEqual(self.u.schicken(str(self.hier / "leer"), None, lambda *_: None), "leer")

    def test_holen(self):
        inhalt = os.urandom(600_000)
        (self.dort / "Bilder" / "a.jpg").write_bytes(inhalt)
        self.assertEqual(self.u.holen("Bilder/a.jpg", str(self.hier), None, lambda *_: None), "a.jpg")
        self.assertEqual((self.hier / "a.jpg").read_bytes(), inhalt)

    def test_liste(self):
        (self.dort / "Bilder" / "b").mkdir()
        (self.dort / "Bilder" / "a.jpg").write_bytes(b"123")
        (self.dort / "Bilder" / ".geheim").touch()
        (self.dort / "Bilder" / "raus").symlink_to("/etc")
        pfad, liste = self.u.liste("Bilder")
        self.assertEqual((pfad, [x[:3] for x in liste if not x[1]], [x[0] for x in liste]), ("Bilder", [["a.jpg", False, 3]], ["b", "a.jpg"]))
        self.assertEqual(self.u.liste()[0], "Downloads")
        self.assertEqual(self.u.liste("")[0], "")

    def test_nichts_ausserhalb(self):
        (self.dort / "Bilder" / "raus").symlink_to("/etc/passwd")
        for pfad in ("/etc/passwd", "../hier", "Bilder/raus", "Bilder"):
            with self.assertRaises(Fehler, msg=pfad):
                self.u.holen(pfad, str(self.hier), None, lambda *_: None)
        self.assertEqual(list(self.hier.iterdir()), [])

    def test_ordner_hin_und_her(self):
        o = self.hier / "Spiel"
        (o / "sub" / "leer").mkdir(parents=True)
        (o / "a.bin").write_bytes(os.urandom(600_000))
        (o / "sub" / ".ü.txt").write_text("x")
        (o / "null").touch()
        (o / "raus").symlink_to("/etc/passwd")
        stand = []
        self.assertEqual(self.u.ordner_schicken(str(o), None, lambda *x: stand.append(x)), ("Spiel", 1))
        self.assertEqual(self.u.ordner_schicken(str(o), None, lambda *_: None), ("Spiel (1)", 1))
        self.assertEqual(stand[-1], (600_001, 600_001))
        self.assertEqual(self.u.ordner_holen("Downloads/Spiel", str(self.hier), None, lambda *_: None), ("Spiel (1)", 0))
        neu = self.hier / "Spiel (1)"
        self.assertEqual({str(p.relative_to(neu)) for p in neu.rglob("*")}, {"a.bin", "null", "sub", "sub/leer", "sub/.ü.txt"})
        self.assertEqual((neu / "a.bin").read_bytes(), (o / "a.bin").read_bytes())
        for pfad in ("", "..", "/etc"):
            with self.assertRaises(Fehler):
                self.u.ordner_holen(pfad, str(self.hier), None, lambda *_: None)

    def test_ordner_bleibt_im_ordner(self):
        def eintrag(pfad, groesse=1, art="datei"):
            return json.dumps({art: pfad.encode().hex(), "groesse": groesse}).encode() + b"\n" + b"x" * min(groesse, 9)
        ende = b'{"ende": 1}\n'
        for roh in (eintrag("../boese") + ende, eintrag("/tmp/boese") + ende, eintrag("a/../../b") + ende, eintrag("..", 0, "ordner") + ende, eintrag("a"), eintrag("a", 1 << 40) + ende,
                    eintrag("a") + eintrag("a") + ende, b"Unsinn\n"):
            try:
                e = datei_helfer.ordner_ablegen(str(self.hier), "Neu", 5, io.BufferedReader(io.BytesIO(roh)))
            except FileExistsError:
                e = None
            self.assertIsNone(e, roh[:60])
        self.assertEqual(list(self.hier.iterdir()), [])
        self.assertEqual(datei_helfer.ordner_ablegen(str(self.hier), "Neu", 5, io.BufferedReader(io.BytesIO(eintrag("a/b") + ende))), ("Neu", 0))

    def test_kopierte_dateien(self):
        (self.dort / "Bilder" / "Zoo ü.jpg").touch()
        with unittest.mock.patch.object(datei_helfer, "heim", lambda: str(self.dort)):
            f = datei_helfer.kopierte_dateien
            self.assertEqual(f(f"file://{self.dort}/Bilder/Zoo%20%C3%BC.jpg\r\nfile://{self.dort}/Bilder\r\nfile:///etc/passwd\r\nfile://{self.dort}\r\n".encode()),
                             [["Bilder/Zoo ü.jpg", False], ["Bilder", True]])
            self.assertIsNone(f(b"https://example.org/\r\n"))

    def test_ohne_ja_keine_liste(self):
        with self.assertRaises(Fehler):         # Hier gibt es niemanden, der antworten könnte.
            self.u.liste(None, ["?", "?", "ja", "nein", 1], "jemand-anderes")

    def test_abgerissen(self):
        ordner = str(self.hier)
        teile = [b"abc", b""]
        self.assertIsNone(datei_helfer.ablegen(ordner, "x", 10, lambda _n: teile.pop(0)))
        self.assertEqual(os.listdir(ordner), [])

    def test_namen(self):
        for roh, sauber in (("../../x.txt", "x.txt"), (".bashrc", "bashrc"), ("a\nb", "a_b"), ("", "Datei"), ("..", "Datei")):
            self.assertEqual(datei_helfer.sauberer_name(roh), sauber)
        self.assertLess(len(datei_helfer.sauberer_name("ä" * 400 + ".png").encode()), 230)

    def test_skript(self):
        s = skripte.datei("nehmen", json.dumps({"name": "a'b"}))
        self.assertEqual(subprocess.run(["sh", "-n"], input=s, text=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
