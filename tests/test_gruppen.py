import unittest

from familytux.verbindung import Server, gruppen, zuordnen


class Gruppen(unittest.TestCase):
    def setUp(self):
        self.server = [Server("A", "a", gruppe="Familie"), Server("B", "b", gruppe="Technik"), Server("C", "c")]

    def test_auflisten(self):
        self.assertEqual({n: [s.name for s in l] for n, l in gruppen(self.server).items()}, {"Familie": ["A"], "Technik": ["B"]})

    def test_anlegen_nimmt_pcs_aus_ihrer_alten_gruppe(self):
        self.assertEqual(zuordnen(self.server, "", "Neu", [False, True, True]), ["Familie", "Neu", "Neu"])

    def test_umbenennen_und_austragen(self):
        self.assertEqual(zuordnen(self.server, "Familie", "Kinder", [False, False, True]), ["", "Technik", "Kinder"])

    def test_aufloesen(self):
        self.assertEqual(zuordnen(self.server, "Familie", "", [False] * 3), ["", "Technik", ""])


if __name__ == "__main__":
    unittest.main()
