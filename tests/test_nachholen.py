import tempfile
import unittest
from pathlib import Path

from familytux.nachholen import Nachholliste
from familytux.verbindung import Server


class Nachholen(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.datei = Path(ordner.name) / "familytux" / "nachholen.json"
        self.a, self.b = Server("A", "a", "nic", 22), Server("B", "b")

    def test_ueberlebt_einen_neustart(self):
        Nachholliste(self.datei).setzen(self.a, True)
        liste = Nachholliste(self.datei)
        self.assertIn(Server("Anderer Name", "a", "nic", 22), liste)
        self.assertNotIn(self.b, liste)
        liste.setzen(self.a, False)
        self.assertNotIn(self.a, Nachholliste(self.datei))

    def test_entfernte_pcs_werden_vergessen(self):
        liste = Nachholliste(self.datei)
        liste.setzen(self.a, True)
        liste.setzen(self.b, True)
        liste.behalten([self.b])
        self.assertEqual([s in Nachholliste(self.datei) for s in (self.a, self.b)], [False, True])

    def test_kaputte_datei(self):
        self.datei.parent.mkdir()
        for inhalt in ("{", "{}", "[1]"):
            self.datei.write_text(inhalt)
            self.assertNotIn(self.a, Nachholliste(self.datei))


if __name__ == "__main__":
    unittest.main()
