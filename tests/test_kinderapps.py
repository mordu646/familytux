import subprocess
import unittest

from familytux import kinderapps as k


class Kinderapps(unittest.TestCase):
    def test_angebot(self):
        eigene, daten = k.angebot("@@eigene\npapa\tcom.rtosta.zapzap\tZapZap\nmama\tcom.rtosta.zapzap\tZapZap\n"
                                  "@@daten\npapa\tprism\t.local/share/PrismLauncher\t2048\n@@fertig\n")
        self.assertEqual([(e.kennung, e.name) for e in eigene], [("com.rtosta.zapzap", "ZapZap")])
        self.assertEqual(daten, [k.Daten("papa", "prism", ".local/share/PrismLauncher", 2048)])

    def test_anmeldung_nur_auf_wunsch(self):
        d = k.Daten("papa", "prism", ".local/share/PrismLauncher", 1)
        self.assertIn("--exclude=./accounts.json", k.kopieren(d, "kind", False))
        self.assertNotIn("accounts.json", k.kopieren(d, "kind", True))
        s = k.Daten("papa", "steam", ".local/share/Steam", 1)       # bei Steam geht sie nie mit
        self.assertIn("loginusers.vdf", k.kopieren(s, "kind", True))

    def test_skripte_sind_gueltig(self):
        for s in (k.angebot_skript("kind"), k.fuer_alle("org.kde.krita"), k.kopieren(k.Daten("papa", "steam", "x y", 1), "kind", True)):
            self.assertEqual(subprocess.run(["bash", "-n"], input=s, text=True, capture_output=True).stderr, "")
        self.assertRaises(ValueError, k.fuer_alle, "x; rm")


if __name__ == "__main__":
    unittest.main()
