import csv
import io
import os
import tempfile
import time
import unittest
from pathlib import Path

from familytux import protokoll as p
from familytux.verbindung import Server


class Protokoll(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.pfad = Path(t.name) / "a" / "p.db"
        self.p, self.a, self.b = p.Protokoll(self.pfad), Server("Kinder-PC", "k", "familytux"), Server("Oma", "o", "familytux")

    def test_einmal_und_erste_antwort(self):
        for _ in range(2):          # nach einem Neustart liegt dieselbe Nachricht noch drüben
            self.p.dazu(self.a, p.BITTE, "kind/1", "kind", "die Fotos", zeit=time.time() + 999)
        self.p.dazu(self.b, p.BITTE, "kind/1", "oma", "x")
        self.p.lage(self.a, p.BITTE, "kind/1", "da", "zoo.zip")
        self.p.lage(self.a, p.BITTE, "kind/1", "zurueck")
        e, = p.Protokoll(self.pfad).lesen(self.a)
        self.assertEqual((e.pc, e.lage, e.datei, e.text), ("Kinder-PC", "da", "zoo.zip", "die Fotos"))
        self.assertLessEqual(e.zeit, time.time())
        self.assertEqual(len(self.p.lesen()), 2)
        self.assertEqual(os.stat(self.pfad).st_mode & 0o777, 0o600)

    def test_zurueckgenommen(self):
        for nr in "12":
            self.p.dazu(self.a, p.HILFE, "kind/" + nr, "kind")
        self.p.dazu(self.a, p.ANRUF, "kind/3")
        self.p.nur_noch(self.a, {"kind/2"})
        self.assertEqual({e.id[-1]: e.lage for e in self.p.lesen()}, {"1": "zurueck", "2": "", "3": ""})

    def test_umziehen_filtern_leeren(self):
        self.p.dazu(self.a, p.HILFE, "kind/1", "kind")
        self.p.dazu(self.a, p.GESCHICKT, datei="x", lage="da")
        self.p.dazu(self.b, p.ALARM, text="vpn", datei="tun0")
        neu = Server("Kinder-PC", "neu.local", "familytux")
        self.p.umziehen(self.a, neu)
        self.p.lage(neu, p.HILFE, "kind/1", "gesehen")
        self.assertEqual(self.p.lesen(self.a), [])
        self.assertEqual([(e.art, e.lage) for e in self.p.lesen(neu, "nachrichten")], [(p.HILFE, "gesehen")])
        self.assertEqual(len(self.p.lesen(None, "alarme")), 1)
        self.p.leeren(neu)
        self.assertEqual([e.pc for e in self.p.lesen()], ["Oma"])

    def test_alt_faellt_weg(self):
        self.p.dazu(self.a, p.HILFE, "1", zeit=time.time() - p.AUFHEBEN - 9)
        self.assertEqual(p.Protokoll(self.pfad).lesen(), [])

    def test_tabelle_fuehrt_nichts_aus(self):
        self.p.dazu(self.a, p.ANGEBOT, "kind/1", "kind", '=HYPERLINK("x")\n"a", b', "-1.pdf", "da")
        for art in (p.HILFE, p.BITTE, p.GEHOLT, p.ANRUF):
            self.p.dazu(self.a, art, "9")
        self.p.dazu(self.a, p.ZEIT, "9", text="15")
        self.p.dazu(self.a, p.ALARM, text="seite", datei="x.de")
        z = list(csv.reader(io.StringIO(p.als_tabelle(self.p.lesen()))))
        self.assertEqual({len(x) for x in z}, {9})
        self.assertEqual(z[-1][5:7], ["'-1.pdf", '\'=HYPERLINK("x") "a", b'])


if __name__ == "__main__":
    unittest.main()
