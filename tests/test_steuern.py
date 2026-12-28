import json
import subprocess
import unittest
from datetime import date, timedelta

from familytux import skripte, steuern
from familytux.blick_helfer import teil


class Server:
    def __init__(self, benutzer="familytux", adresse="10.0.0.5", port=22):
        self.benutzer, self.adresse, self.port = benutzer, adresse, port


class Regeln(unittest.TestCase):
    def test_stufe_wird_gemerkt(self):
        r = steuern.Steuerregeln(None)
        s = Server()
        self.assertEqual(r.stufe(s), "")
        r.setzen(s, steuern.TEENIE)
        self.assertEqual(r.stufe(s), steuern.TEENIE)

    def test_zaehler_steuern_und_anruf_getrennt(self):
        r = steuern.Steuerregeln(None)
        s = Server()
        r.setzen(s, steuern.TEENIE)
        r.abgelehnt(s, "steuern")
        self.assertEqual(r.nein(s, "steuern"), 1)
        self.assertEqual(r.nein(s, "anruf"), 0)
        r.abgelehnt(s, "anruf")
        self.assertEqual(r.nein(s, "steuern"), 1)
        self.assertEqual(r.nein(s, "anruf"), 1)

    def test_zugelassen_setzt_zurueck(self):
        r = steuern.Steuerregeln(None)
        s = Server()
        r.setzen(s, steuern.TEENIE)
        r.abgelehnt(s, "steuern")
        r.zugelassen(s, "steuern")
        self.assertEqual(r.nein(s, "steuern"), 0)

    def test_zaehler_gilt_nur_heute(self):
        r = steuern.Steuerregeln(None)
        s = Server()
        r.setzen(s, steuern.TEENIE)
        r.abgelehnt(s, "steuern")
        r.alle[r._wer(s)]["tag"] = (date.today() - timedelta(days=1)).isoformat()
        self.assertEqual(r.nein(s, "steuern"), 0)

    def test_offen_bis_angekommen(self):
        r = steuern.Steuerregeln(None)
        s = Server()
        r.setzen(s, steuern.KLEIN)
        zettel = r.offen(s, "kind")
        self.assertTrue(zettel)
        self.assertEqual(json.loads(zettel)["stufe"], "klein")
        r.angekommen(s, zettel)
        self.assertEqual(r.offen(s, "kind"), "")
        # Eine neue Stufe muss wieder hin.
        r.setzen(s, steuern.GROSS)
        self.assertTrue(r.offen(s, "kind"))

    def test_umziehen_und_behalten(self):
        r = steuern.Steuerregeln(None)
        a, b = Server(), Server(adresse="10.0.0.9")
        r.setzen(a, steuern.KLEIN)
        r.umziehen(a, b)
        self.assertEqual(r.stufe(b), steuern.KLEIN)
        self.assertEqual(r.stufe(a), "")
        r.behalten([a])
        self.assertEqual(r.stufe(b), "")


class Ablauf(unittest.TestCase):
    def test_klein_fragt_nicht(self):
        gilt = json.loads(steuern.regel(steuern.KLEIN, konto="kind"))["gilt"]
        self.assertNotIn("frage", gilt)
        self.assertEqual(gilt["hinweis"][2], "")        # kein Beenden-Knopf

    def test_teenie_fragt_und_zaehlt_runter(self):
        gilt = json.loads(steuern.regel(steuern.TEENIE, nein=0, konto="kind"))["gilt"]
        self.assertIn("frage", gilt)
        self.assertTrue(gilt["danach"])                 # beim Zeitablauf trotzdem los
        self.assertTrue(gilt["hinweis"][2])             # mit Beenden-Knopf
        # nach zwei Mal kein Fragen mehr
        erschoepft = json.loads(steuern.regel(steuern.TEENIE, nein=steuern.FREI, konto="kind"))["gilt"]
        self.assertNotIn("frage", erschoepft)

    def test_gross_fragt_ohne_danach(self):
        gilt = json.loads(steuern.regel(steuern.GROSS, konto="kind"))["gilt"]
        self.assertIn("frage", gilt)
        self.assertFalse(gilt["danach"])                # ohne Antwort passiert nichts

    def test_teil_waehlt_nach_konto(self):
        r = json.loads(steuern.regel(steuern.KLEIN, konto="kind"))
        klein, anderes = teil(r, "kind")
        self.assertFalse(anderes)
        self.assertNotIn("frage", klein)
        gross, anderes = teil(r, "papa")               # ein Erwachsener am selben PC
        self.assertTrue(anderes)
        self.assertIn("frage", gross)

    def test_anrufregel(self):
        klein = json.loads(steuern.anrufregel(steuern.KLEIN, konto="kind"))
        self.assertTrue(klein["gilt"]["sofort"])
        teenie = json.loads(steuern.anrufregel(steuern.TEENIE, nein=0, konto="kind"))
        self.assertFalse(teenie["gilt"]["sofort"])
        self.assertEqual(teenie["gilt"]["noch"], steuern.FREI)
        erschoepft = json.loads(steuern.anrufregel(steuern.TEENIE, nein=steuern.FREI, konto="kind"))
        self.assertTrue(erschoepft["gilt"]["sofort"])
        gross = json.loads(steuern.anrufregel(steuern.GROSS, konto="kind"))
        self.assertFalse(gross["gilt"]["sofort"])
        self.assertEqual(gross["gilt"]["noch"], -1)


class Skript(unittest.TestCase):
    def test_steuerregel_ist_gueltige_shell(self):
        s = skripte.steuerregel(steuern.merkzettel(steuern.KLEIN, "kind"))
        self.assertEqual(subprocess.run(["sh", "-n"], input=s, text=True).returncode, 0)
        self.assertIn("/etc/familytux/steuern", s)


if __name__ == "__main__":
    unittest.main()
