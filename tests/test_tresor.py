import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from familytux import angebot, tresor
from familytux.verbindung import Fehler, Server


def drin(optionen):
    dose = next(o.split("=", 1)[1] for o in optionen if o.startswith("IdentityAgent="))
    return subprocess.run(["ssh-add", "-L"], capture_output=True, text=True, env={**os.environ, "SSH_AUTH_SOCK": dose}).stdout


class Tresor(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.o = Path(t.name)
        self.key = self.o / "ssh" / "familytux"
        self.kennung = angebot.eigener_schluessel(self.key)
        self.t = tresor.Tresor(self.key, self.o / "lauf")
        self.addCleanup(self.t.schliessen)
        self.s = Server("a", "a", "familytux", 0, str(self.key))

    def aendern(self, alt, neu):
        self.t.umschluesseln(alt, neu, self.o)

    def test_schuetzen_aendern_und_entfernen(self):
        self.assertEqual((self.t.geschuetzt(), self.t.zu(), self.t.optionen(self.s)), (False, False, []))
        wort = r"Ein  Wörtchen \n $x 'mit' \"allem\" "
        self.aendern("", wort)
        self.assertEqual((self.t.geschuetzt(), self.t.zu()), (True, False))
        self.assertEqual(self.key.stat().st_mode & 0o777, 0o600)
        self.key.with_name("familytux.pub").unlink()
        self.assertEqual(angebot.eigener_schluessel(self.key), self.kennung)
        self.assertIn(self.kennung, drin(self.t.optionen(self.s)))
        self.assertEqual(self.t.optionen(Server("b", "b", "x", 0, "~/.ssh/anderer")), [])
        with self.assertRaises(Fehler) as f:
            self.aendern("falsch", "neues wort 12")
        self.assertEqual(f.exception.art, "passwort")
        self.assertIn(self.kennung, drin(self.t.optionen(self.s)))      # der alte Zustand gilt weiter
        self.aendern(wort, "neues wort 12")
        self.assertIn(self.kennung, drin(self.t.optionen(self.s)))
        self.aendern("neues wort 12", "")
        self.assertEqual((self.t.geschuetzt(), self.t.optionen(self.s)), (False, []))
        self.assertEqual([p.name for p in self.key.parent.iterdir()], ["familytux"])

    def test_gesperrt(self):
        self.aendern("", "geheimes wort")
        self.t.schliessen()
        self.assertTrue(self.t.zu())
        with self.assertRaises(Fehler) as f:
            self.t.optionen(self.s)
        self.assertEqual(f.exception.art, "gesperrt")
        with self.assertRaises(Fehler) as f:
            self.t.oeffnen("falsch")
        self.assertEqual(f.exception.art, "passwort")
        self.assertTrue(self.t.zu())
        self.t.oeffnen("geheimes wort")
        self.assertFalse(self.t.zu())

    def test_aufgehobene_kopien(self):
        o = self.o / "vorher-2026-01-01_00-00-00"
        o.mkdir()
        (o / "ssh-familytux").write_bytes(self.key.read_bytes())
        self.aendern("", "geheimes wort")
        self.assertTrue(angebot.geschuetzt(o / "ssh-familytux"))

    def test_endet_mit_familytux(self):
        self.aendern("", "geheimes wort")
        agent, dose = self.t._agent
        agent.stdin.close()         # so sieht es aus, wenn FamilyTux abstürzt
        agent.wait(5)
        for _ in range(150):
            if not dose.exists():
                break
            time.sleep(.1)
        self.assertFalse(dose.exists())
        self.t._agent = None

    def test_andere_formate(self):
        for art in (["-t", "rsa", "-b", "2048", "-m", "PEM"], ["-t", "rsa", "-b", "2048"], ["-t", "ecdsa"]):
            k = self.o / ("k" + str(len(list(self.o.iterdir()))))
            subprocess.run(["ssh-keygen", "-q", *art, "-N", "", "-f", str(k)], check=True)
            pub = " ".join(k.with_name(k.name + ".pub").read_text().split()[:2])
            self.assertEqual((angebot.oeffentlich(k), angebot.geschuetzt(k)), (pub, False))
            subprocess.run(["ssh-keygen", "-q", "-p", "-P", "", "-N", "geheim", *art[4:], "-f", str(k)], check=True, capture_output=True)
            self.assertTrue(angebot.geschuetzt(k))

    def test_helfer_ist_ausfuehrbar(self):
        self.assertTrue(os.access(tresor.HELFER, os.X_OK))


if __name__ == "__main__":
    unittest.main()
