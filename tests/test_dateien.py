import json
import os
import subprocess
import sys
import tempfile
import unittest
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
