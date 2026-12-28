import json
import os
import subprocess
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path

from familytux import kind, skripte, steuern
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



class Namen(unittest.TestCase):
    def test_erwachsene_haben_immer_die_letzte_stufe(self):
        r, s = steuern.Steuerregeln(None), Server()
        r.setzen(s, steuern.KLEIN, "grosseltern", " Enkel ")
        self.assertEqual((r.stufe(s), r.wer(s), r.name(s), r.erwachsen(s)), (steuern.GROSS, "grosseltern", "Enkel", True))
        r.setzen(s, steuern.KLEIN, "kind", "Papa")
        self.assertEqual((r.stufe(s), r.erwachsen(s)), (steuern.KLEIN, False))

    def test_neuer_name_setzt_den_zaehler_nicht_zurueck(self):
        r, s = steuern.Steuerregeln(None), Server()
        r.setzen(s, steuern.TEENIE, "kind")
        r.abgelehnt(s, "anruf")
        r.setzen(s, steuern.TEENIE, name="Mama")
        self.assertEqual((r.nein(s, "anruf"), r.wer(s)), (1, "kind"))
        self.assertEqual(json.loads(r.offen(s, "leni"))["name"], "Mama")

    def test_alte_kopplung(self):
        r, s = steuern.Steuerregeln(None), Server()
        r.alle[r._wer(s)] = {"stufe": "klein"}
        self.assertEqual((r.wer(s), r.name(s)), ("kind", ""))
        self.assertEqual(kind.anruftitel({"stufe": "klein", "konto": "x"}), "Eltern anrufen")
        self.assertEqual(kind.anruftitel({"wer": "grosseltern"}), "Familie anrufen")
        self.assertEqual(kind.anruftitel({"wer": "kind", "name": "Papa"}), "Papa anrufen")

    def test_sauber(self):
        self.assertEqual(steuern.sauber("  <b>Oma</b> &\n Opa "), "bOma/b + Opa")
        self.assertEqual(len(steuern.sauber("x" * 99)), steuern.LAENGE)

    def test_name_nur_fuer_das_konto_des_kindes(self):
        r = json.loads(steuern.regel(steuern.TEENIE, konto="leni", name="Papa"))
        self.assertIn("Papa", r["gilt"]["frage"][0])
        self.assertNotIn("Papa", json.dumps(r["sonst"]))


class Klingeln(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o, self.nein = Path(o.name) / "rufen", Path(o.name) / "nein"
        self.o.mkdir()

    def rufen(self, was=""):
        return kind.rufen(was, str(self.o), str(self.nein))

    def warten(self, bekannt=""):
        s = skripte.ruf_warten(bekannt).replace("/var/lib/familytux/rufen", str(self.o)).replace("-ge 25", "-ge 0")
        return subprocess.run(["sh"], input=s, capture_output=True, text=True).stdout.partition("@@ruf")[2].strip()

    def test_anruf(self):
        self.assertEqual(self.rufen(), {})
        self.assertEqual(self.warten(), "")
        a = self.rufen("start")
        self.assertEqual(self.warten(), a["at"])
        self.nein.write_text(a["at"] + "\n")
        self.assertEqual(self.rufen()["answer"], "no")
        time.sleep(.002)
        self.assertNotIn("answer", self.rufen("start"))      # ein neuer Anruf beginnt von vorn
        self.rufen("stop")
        self.assertEqual((self.rufen(), self.warten()), ({}, ""))

    def test_fremdes_zaehlt_nicht(self):
        for n in ("99999-1", "x", f"{os.getuid()}-1;id"):
            (self.o / n).touch()
        alt = self.o / f"{os.getuid()}-5"
        alt.touch()
        os.utime(alt, (1, 1))
        self.assertEqual(self.warten(), "")


if __name__ == "__main__":
    unittest.main()

class Kein_Familienmitglied(unittest.TestCase):
    def test_ohne_namen_steht_dort_admin(self):
        r, s = steuern.Steuerregeln(None), Server()
        for wer in ("freund", "erwachsen"):
            r.setzen(s, steuern.GROSS, wer, "")
            self.assertEqual(r.name(s), "Admin")
        r.setzen(s, steuern.GROSS, "eltern", "Tochter")
        self.assertEqual((r.name(s), r.erwachsen(s)), ("Tochter", True))
