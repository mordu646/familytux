import json
import unittest
from datetime import datetime

from familytux import sperrliste, steuern, zeiten
from familytux.sperrliste import NICHT, NUR, adresse, lesbar
from familytux.verbindung import Server
from familytux.zeiten import Zeiten, Zeitplan

from test_zeiten import Dienst

PC = Server("Kinder-PC", "10.0.0.5", "familytux")


class Adressen(unittest.TestCase):
    def test_was_jemand_eintippt(self):
        for ein, aus in (("https://www.YouTube.com/watch?v=1", "youtube.com"), ("  Beispiel.de. ", "beispiel.de"), ("*.tiktok.com", "tiktok.com"),
                         ("http://jemand@spiel.example:8080/a?b#c", "spiel.example"), ("m.youtube.com", "m.youtube.com"), ("www.de", "www.de")):
            self.assertEqual(adresse(ein), aus, ein)

    def test_keine_webseite(self):
        for ein in ("", "youtube", "1.2.3.4", "a b.de", "http://", "-a.de", "[::1]", "x" * 64 + ".de", "a..de", "ä" * 70 + ".de"):
            self.assertEqual(adresse(ein), "", ein)

    def test_umlaute(self):
        self.assertEqual(adresse("Straße.de"), "xn--strae-oqa.de")
        self.assertEqual(lesbar("www.xn--mnchen-3ya.de"), "www.münchen.de")
        self.assertEqual(lesbar("xn--\u00fc.de"), "xn--\u00fc.de")      # Unsinn vom anderen PC darf nicht stören


class Listen(unittest.TestCase):
    def plan(self, **w):
        return Zeitplan("abc", "kind", **w)

    def test_nur_unter_18(self):
        z = self.plan(seiten_art=NICHT, seiten_nicht=["beispiel.de"], programme=["spiel"])
        for stufe, da in ((steuern.KLEIN, True), (steuern.TEENIE, True), (steuern.GROSS, False), ("", False)):
            self.assertEqual(bool(sperrliste.filter_fuer(z, stufe, "Papa")), da, stufe)
        self.assertEqual(sperrliste.filter_fuer(z, steuern.TEENIE, "Papa"),
                         {"sites": {"mode": "block", "list": ["beispiel.de"]}, "apps": {"mode": "block", "list": ["spiel"]}, "by": "Papa"})

    def test_leere_listen(self):
        self.assertIsNone(sperrliste.filter_fuer(self.plan(), steuern.KLEIN, ""))
        self.assertIsNone(sperrliste.filter_fuer(self.plan(seiten_art=NICHT, seiten_nur=["a.de"]), steuern.KLEIN, ""))
        # „Nur die Liste“ gilt auch, wenn noch nichts daraufsteht.
        f = sperrliste.filter_fuer(self.plan(seiten_art=NUR), steuern.KLEIN, "")
        self.assertEqual((f["sites"], f["apps"]), ({"mode": "allow", "list": []}, {"mode": "", "list": []}))

    def test_was_dazugehoert(self):
        zu = sperrliste.filter_fuer(self.plan(seiten_art=NICHT, seiten_nicht=["youtube.com"]), steuern.KLEIN, "")["sites"]["list"]
        self.assertIn("youtu.be", zu)
        self.assertNotIn("gstatic.com", zu)     # das brauchen auch andere Seiten
        auf = sperrliste.filter_fuer(self.plan(seiten_art=NUR, seiten_nur=["de.wikipedia.org"]), steuern.KLEIN, "")["sites"]["list"]
        self.assertEqual(auf, ["de.wikipedia.org", "wikimedia.org"])
        for s, paar in sperrliste.VERWANDT.items():
            for x in (s, *paar[0], *paar[1]):
                self.assertEqual(adresse(x), x)
        for s in (*sperrliste.VORSCHLAG_NICHT, *sperrliste.VORSCHLAG_NUR["de"], *sperrliste.VORSCHLAG_NUR["en"]):
            self.assertEqual(adresse(s), s)

    def test_freigeben_findet_den_eintrag(self):
        self.assertEqual(sperrliste.eintrag(["beispiel.de", "youtube.com"], "r1.googlevideo.com"), "youtube.com")
        self.assertEqual(sperrliste.eintrag(["beispiel.de"], "nichtbeispiel.de"), "")
        self.assertEqual((sperrliste.kuerzer("www.a.de"), sperrliste.kuerzer("www.de")), ("a.de", "www.de"))

    def test_programme(self):
        namen = {"a": "A", "b": "B"}
        self.assertEqual(sperrliste.zu(self.plan(programme=["a"], programmnamen=namen)), ["a"])
        self.assertEqual(sperrliste.zu(self.plan(programme_art=NUR, programme=["a"], programmnamen=namen)), ["b"])


class Unterwegs(unittest.TestCase):
    def test_dienst_bekommt_was_gerade_gilt(self):
        dienst, regeln = Dienst(), steuern.Steuerregeln(None)
        z = Zeiten(dienst, None, regeln=regeln)
        z.plaene[z._wer(PC)] = Zeitplan("abc", "kind")
        regeln.setzen(PC, steuern.KLEIN, steuern.KIND, "Oma")
        z.aendern(PC, seiten_art=NICHT, seiten_nicht=["a.de"])
        self.assertEqual(dienst.post[-1]["desired"]["filter"]["by"], "Oma")
        regeln.setzen(PC, steuern.GROSS)        # der 18. Geburtstag
        z.abgleichen(PC)
        self.assertIsNone(dienst.post[-1]["desired"]["filter"])

    def test_programme_holen(self):
        dienst = Dienst()
        z = Zeiten(dienst, None)
        z.plaene[z._wer(PC)] = Zeitplan("abc", "kind")
        with self.assertRaises(zeiten.Fehler):      # ein älterer Dienst
            z.programme(PC)
        dienst.antwort = {"apps": [{"id": "steam", "name": "Steam"}]}
        self.assertEqual(z.programme(PC), {"steam": "Steam"})
        self.assertEqual(json.loads(json.dumps(zeiten.asdict(z.plan(PC))))["programmnamen"], {"steam": "Steam"})
        self.assertIsNone(zeiten.auftrag(z.plan(PC), datetime.now().astimezone())["desired"]["filter"])


if __name__ == "__main__":
    unittest.main()
