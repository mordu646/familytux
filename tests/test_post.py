import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from familytux import datei_helfer, post, skripte
from familytux.dateien import Uebertragung
from familytux.verbindung import Fehler


class Hier:
    """Statt über SSH läuft der Helfer gleich hier, mit einem eigenen Zuhause."""
    def __init__(self, heim):
        self.heim = heim

    def datei(self, _server, art, angaben, konto=""):
        assert konto == "kind"
        return subprocess.Popen([sys.executable, "-I", "-c", Path(datei_helfer.__file__).read_text(), art, angaben], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                env={"HOME": str(self.heim), "PATH": os.environ["PATH"]})


class Post(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.heim, alt = Path(t.name), os.environ.get("HOME")
        os.environ["HOME"] = t.name
        self.addCleanup(lambda: os.environ.__setitem__("HOME", alt) if alt else os.environ.pop("HOME"))
        self.weg = lambda: Uebertragung(Hier(self.heim), None, "kind")

    def test_datei_hin_und_antwort(self):
        d = self.heim / "Haus aufgabe.pdf"
        d.write_bytes(b"x" * 1000)
        nr = post.schreiben(post.DATEI, " Kannst du das drucken? ", str(d))
        b, = self.weg().briefe()
        self.assertEqual((b["id"], b["art"], b["text"], b["name"], b["groesse"]), (nr, "datei", "Kannst du das drucken?", "Haus aufgabe.pdf", 1000))
        ziel = self.heim / "master"
        ziel.mkdir()
        self.assertEqual(self.weg().holen(b["pfad"], str(ziel), None, lambda *_: None), "Haus aufgabe.pdf")
        self.weg().beantworten(b, True, b["name"])
        self.assertEqual(self.weg().briefe(), [])
        b, = post.briefe()
        self.assertEqual(b["antwort"], {"ja": True, "name": "Haus aufgabe.pdf"})
        self.assertEqual(sorted(os.listdir(Path(post.ordner()) / nr)), ["antwort.json", "brief.json"])
        self.assertTrue(d.exists())
        post.weg(nr)
        self.assertEqual(post.briefe(), [])

    def test_bitte_und_datei_zurueck(self):
        post.schreiben(post.BITTE, "die Fotos")
        b, = self.weg().briefe()
        q = self.heim / "foto.png"
        q.write_bytes(b"bild")
        self.assertEqual(self.weg().schicken(str(q), None, lambda *_: None), "foto.png")
        self.assertEqual((self.heim / "Downloads/foto.png").read_bytes(), b"bild")
        self.weg().beantworten(b, False)
        self.assertEqual(post.briefe()[0]["antwort"]["ja"], False)

    def test_zurueckgenommen(self):
        nr = post.schreiben(post.HILFE, "x")
        b, = self.weg().briefe()
        post.weg(nr)
        with self.assertRaises(Fehler):
            self.weg().beantworten(b, True)

    def test_nicht_zu_viele(self):
        for i in range(post.HOECHSTENS):
            Path(post.ordner(), str(i), "x").parent.mkdir(parents=True)
            Path(post.ordner(), str(i), "brief.json").write_text(json.dumps({"art": "hilfe"}))
        with self.assertRaises(post.Voll):
            post.schreiben(post.HILFE)

    def test_nichts_von_ausserhalb(self):
        """Wer seine eigene Nachricht fälscht, darf damit nicht mehr herausgeben als sein eigenes Konto."""
        o = Path(post.ordner(), "7")
        o.mkdir(parents=True)
        (o / "brief.json").write_text(json.dumps({"art": "datei", "name": "../../../../../../etc/hostname"}))
        (o / "hostname").symlink_to("/etc/hostname")
        b = self.weg().briefe()
        with self.assertRaises(Fehler):
            self.weg().holen(b[0]["pfad"], str(self.heim), None, lambda *_: None)

    def test_warten(self):
        nr = post.schreiben(post.HILFE, "x")
        s = skripte.post_warten("").replace("getent passwd", f'printf "gast:x:1001:1::/nirgends:/bin/sh\\nkind:x:1002:1::{self.heim}:/bin/sh\\n"').replace('sudo -n "$frei"', 'env "$frei"')
        aus = lambda s: subprocess.run(["sh"], input=s, capture_output=True, text=True, timeout=5).stdout
        self.assertEqual(aus(s).split(), ["@@post", "kind/" + nr])
        self.weg().beantworten({"id": nr}, True)
        self.assertEqual(aus(s.replace("-ge 25", "-ge 0")).split(), ["@@post"])


if __name__ == "__main__":
    unittest.main()
