import subprocess
import tempfile
import unittest
from pathlib import Path

from familytux import ordnerwahl as o
from familytux import sicherung as s
from familytux import ziele
from familytux.ordnerwahl import Auswahl
from familytux.verbindung import Fehler, Server

from test_sicherung import Hier

H = "/home/kind"


class Haken(unittest.TestCase):
    def test_an_und_aus(self):
        a = Auswahl()
        a.setzen(H + "/Bilder", True)
        self.assertEqual((a.zustand(H + "/Bilder"), a.zustand(H + "/Bilder/Neu"), a.zustand(H + "/Bilderbuch"), a.zustand(H)), (True, True, False, None))
        a.setzen(H + "/Bilder/Alt", False)
        self.assertEqual((a.ordner, a.ohne, a.zustand(H + "/Bilder")), ([H + "/Bilder"], [H + "/Bilder/Alt"], None))
        a.setzen(H + "/Bilder", True)           # ein Klick auf „zum Teil“ nimmt alles
        self.assertEqual((a.ordner, a.ohne), ([H + "/Bilder"], []))
        a.setzen(H + "/Bilder", False)
        self.assertEqual((a.ordner, a.ohne), ([], []))

    def test_mitten_im_abgewaehlten(self):
        kinder = {H + "/A/B": [H + "/A/B/C", H + "/A/B/D"], H + "/A/B/C": [H + "/A/B/C/E", H + "/A/B/C/F"]}
        a = Auswahl([H + "/A"], [H + "/A/B"])
        a.setzen(H + "/A/B/C/E", True, lambda p: kinder.get(p, ()))
        self.assertEqual({p[len(H):]: a.zustand(p) for p in (H + "/A/B/C/E", H + "/A/B/C/F", H + "/A/B/C", H + "/A/B/D")},
                         {"/A/B/C/E": True, "/A/B/C/F": False, "/A/B/C": None, "/A/B/D": False})

    def test_merkzettel(self):
        m, pc = s.Merkzettel(None), Server("A", "a")
        m.ordner_setzen(pc, ["/etc", H + "/Bilder"], [H + "/Bilder/Alt", H + "/Weg/x"])
        self.assertEqual(m.ohne(pc), [H + "/Bilder/Alt"])
        m.ordner_setzen(pc, ["/etc"])
        self.assertEqual(m.ohne(pc), [])

    def test_kurz(self):
        k = o.Konto("kind", "Kind", H)
        self.assertEqual(o.kurz(k, ["/etc", "/home/kindermann/A"], []), "Nichts ausgewählt")
        self.assertEqual(o.kurz(k, [H + "/A", H + "/B"], [H + "/A/x"]), "A, B · nicht alles darin")
        self.assertIn("Erweitert", o.kurz(k, ["/home"], []))


class Echt(unittest.TestCase):
    """Die Befehle laufen wirklich, mit einem Testordner als Wurzel."""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ort = Path(t.name)
        self.pc, self.h = self.ort / "pc", self.ort / "pc/home/kind"
        for p in ("Grüße/tief", "Mein [x]*?/innen", "Bilder/Alt/ganz alt", "Bilder/Neu", "Spiele/Welten", ".config", "zwei\nzeilen"):
            (self.h / p).mkdir(parents=True)
        for p in ("Bilder/Alt/a", "Bilder/Neu/n", "Spiele/Welten/w", "Spiele/gross"):
            (self.h / p).write_text(p)
        (self.h / "Verweis").symlink_to("/etc")
        alt = s.ZWISCHENLAGER
        s.ZWISCHENLAGER = self.ort / "lager"
        self.addCleanup(setattr, s, "ZWISCHENLAGER", alt)

    def test_ordner_im_baum(self):
        def drin(p):
            return o.ordner_lesen(Hier(self.pc).ausfuehren(None, o.skript_unterordner(p)).splitlines(), p)
        self.assertEqual(drin(H), [H + "/" + n for n in (".config", "Bilder", "Grüße", "Mein [x]*?", "Spiele")])
        self.assertEqual(drin(H + "/Mein [x]*?"), [H + "/Mein [x]*?/innen"])
        self.assertEqual(drin(H + "/Grüße"), [H + "/Grüße/tief"])

    def test_konten(self):
        (self.h / ".config/user-dirs.dirs").write_text('XDG_PICTURES_DIR="$HOME/Bilder"\nXDG_MUSIC_DIR="/etc"\nXDG_DOCUMENTS_DIR="$HOME/Verweis"\nXDG_VIDEOS_DIR="$HOME/../x"\n')
        skript = o.skript_konten()
        skript = skript.replace("getent passwd |", f"printf 'gast:x:1003:1003::{H}:/bin/bash\\nkind:x:1001:1001:Das Kind,,:{H}:/bin/bash\\nfamilytux:x:1002:1:::/bin/sh\\nwww:x:33:33::/:/bin/sh\\n' |").replace('-d "$h"', f'-d "{self.pc}$h"')
        gast, k = o.konten_lesen(Hier(self.pc).ausfuehren(None, skript))
        self.assertEqual((gast.name, gast.ort), ("gast", H))    # ohne vollen Namen
        self.assertEqual((k.name, k.titel, k.ort, k.lesbar), ("kind", "Das Kind", H, True))
        self.assertEqual((k.ordner[0], k.arten, k.ueblich()), (H + "/Bilder", {H + "/Bilder": "PICTURES"}, [H + "/Bilder"]))
        self.assertIn(H + "/.config", k.ordner)

    def test_sichern_und_zurueck(self):
        for name in ("skript_packen", "skript_groesse"):
            echt = getattr(s, name)
            setattr(s, name, lambda *a, f=echt: Hier(self.pc)._um(f(*a)))
            self.addCleanup(setattr, s, name, echt)
        (self.ort / "ziel").mkdir()
        ziel = ziele.Ordner(self.ort / "ziel")
        s.sichern(Hier(self.pc), Server("A", "a"), [H + "/Bilder", H + "/Spiele/Welten"], "geheim wort", ziel, s.Lauf(), ohne=[H + "/Bilder/Alt"])
        datei = self.ort / "ziel/FamilyTux" / ziel.liste()[0].name
        inhalt = s.lesen(datei, "geheim wort", s.Lauf())
        self.assertEqual((sorted(inhalt.ordner), inhalt.dateien), (["home/kind/Bilder", "home/kind/Spiele"], 2))
        neu = self.ort / "neu"
        (neu / "home/kind").mkdir(parents=True)
        s.wiederherstellen(Hier(neu), None, datei, "geheim wort", inhalt, list(inhalt.ordner), "", s.Lauf())
        da = sorted(str(p.relative_to(neu / "home/kind")) for p in neu.rglob("*") if p.is_file())
        self.assertEqual(da, ["Bilder/Neu/n", "Spiele/Welten/w"])
        self.assertEqual((neu / "home/kind/Spiele").stat().st_mode, (self.h / "Spiele").stat().st_mode)

    def test_nur_was_fehlt(self):
        subprocess.run(["tar", "-czf", self.ort / "a.tgz", "-C", self.pc, "home/kind/Bilder"], check=True)
        (self.h / "Bilder/Neu/n").write_text("geändert")
        (self.h / "Bilder/Alt/a").unlink()
        for name, rc in (("ein Verweis", 0), ("Zeile\ndarin", 8)):
            (self.h / "Bilder" / name).symlink_to("/etc")
            with open(self.ort / "a.tgz", "rb") as f:
                p = subprocess.run(Hier(self.pc).befehl(None, s.befehl_auspacken(["home/kind/Bilder"], fehlend=True)), stdin=f, capture_output=True, text=True)
            self.assertEqual(p.returncode, rc, p.stderr)
        self.assertEqual(((self.h / "Bilder/Neu/n").read_text(), (self.h / "Bilder/Alt/a").read_text()), ("geändert", "Bilder/Alt/a"))

    def test_kein_umweg_ueber_verweise(self):
        """Das Konto könnte einen Ordner durch einen Verweis auf einen Systemordner ersetzt haben."""
        subprocess.run(["tar", "-czf", self.ort / "a.tgz", "-C", self.pc, "home/kind/Bilder/Neu"], check=True)
        ziel, neu = self.ort / "etc", self.ort / "neu"
        ziel.mkdir()

        def auspacken(ordner):
            with open(self.ort / "a.tgz", "rb") as f:
                return subprocess.run(Hier(neu).befehl(None, s.befehl_auspacken([ordner])), stdin=f, capture_output=True, text=True)
        (neu / "home/kind/Bilder").mkdir(parents=True)
        (neu / "home/kind/Bilder/Neu").symlink_to(ziel)
        self.assertEqual(auspacken("home/kind/Bilder/Neu").returncode, 0)
        self.assertEqual(list(ziel.iterdir()), [])
        with open(self.ort / "a.tgz", "rb") as f:       # dasselbe, wenn nur Fehlendes zurückkommt
            (neu / "home/kind/Bilder/Neu").unlink(missing_ok=True) if (neu / "home/kind/Bilder/Neu").is_symlink() else (neu / "home/kind/Bilder/Neu").rename(neu / "weg")
            (neu / "home/kind/Bilder/Neu").symlink_to(ziel)
            p = subprocess.run(Hier(neu).befehl(None, s.befehl_auspacken(["home/kind/Bilder/Neu"], fehlend=True)), stdin=f, capture_output=True, text=True)
        self.assertEqual((p.returncode, list(ziel.iterdir())), (0, []), p.stderr)
        (neu / "home/kind/Bilder").rename(neu / "home/kind/y")
        (neu / "home/kind/Bilder").symlink_to(ziel)
        p = auspacken("home/kind/Bilder/Neu")
        self.assertEqual((p.returncode, list(ziel.iterdir())), (8, []))
        self.assertIsInstance(s._tar_fehler(p.stderr), Fehler)
        self.assertIn("Verweis", str(s._tar_fehler(p.stderr)))


if __name__ == "__main__":
    unittest.main()
