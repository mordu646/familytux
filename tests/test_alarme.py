import unittest
from datetime import datetime, timedelta, timezone

from familytux import alarme, sperrliste, steuern
from familytux.sperrliste import NUR
from familytux.verbindung import Server
from familytux.zeiten import Zeiten, Zeitplan

from test_zeiten import Dienst

PC = Server("Kinder-PC", "10.0.0.5", "familytux")
JETZT = datetime(2026, 12, 29, 15, 0, tzinfo=timezone.utc)


def seite(mal, name="a.de", **w):
    return {"blocked": [{"kind": "site", "name": name, "count": 9, "tries": mal, "last": "2026-12-29T15:00:00Z"} | w]}


class Alarme(unittest.TestCase):
    def setUp(self):
        self.z = Zeitplan("abc", "kind")

    def arten(self, stand, wann=JETZT):
        return [a["art"] for a in alarme.pruefen(self.z, stand, wann)]

    def test_erst_wenn_es_oft_ist_und_einmal_am_tag(self):
        self.assertEqual([self.arten(seite(n)) for n in (1, 2, 2, 3, 4, 9)], [[], [], [], ["seite"], [], []])
        morgen = JETZT + timedelta(days=1)
        self.assertEqual([self.arten(seite(n), morgen) for n in (9, 11, 12)], [[], [], ["seite"]])

    def test_dienst_neu_gestartet(self):
        self.assertEqual([self.arten(seite(n)) for n in (2, 1)], [[], ["seite"]])      # zwei vorher und einer danach

    def test_schlagwort_sofort(self):
        self.assertEqual(self.arten(seite(0, word="xxx")), [])      # hat nur eine andere Seite mitgeladen
        self.assertEqual(self.arten(seite(1, word="xxx")), ["wort"])

    def test_schutz(self):
        self.assertEqual(self.arten({"pin_wrong": 2, "detours": None}), [])
        self.assertEqual(self.arten({"pin_wrong": 3, "detours": [{"kind": "vpn", "name": "tun0"}, {"kind": "tor", "name": "Tor"}], "child_is_admin": True, "filter_error": "nft"}),
                         ["vpn", "tor", "pin", "admin"])
        self.z.woerter = ["xxx"]
        self.assertEqual(self.arten({"filter_error": "nft"}), ["filter"])

    def test_not_aus(self):
        self.z.not_aus_hier = True
        self.assertEqual(self.arten({"emergency_off": True}), [])
        self.arten({})
        self.assertEqual(self.arten({"emergency_off": True}), ["notaus"])

    def test_nur_unter_18_und_nur_wenn_gewollt(self):
        for stufe, an, da in ((steuern.KLEIN, True, 1), (steuern.TEENIE, True, 1), (steuern.GROSS, True, 0), (steuern.TEENIE, False, 0)):
            dienst, regeln = Dienst(), steuern.Steuerregeln(None)
            dienst.antwort = {"pin_wrong": 5}
            z = Zeiten(dienst, None, regeln=regeln)
            z.plaene[z._wer(PC)] = Zeitplan("abc", "kind", alarme=an)
            regeln.setzen(PC, stufe)
            z.abgleichen(PC)
            self.assertEqual((len(z.neue_alarme(PC)), len(z.plan(PC).auffaellig), dienst.post[-1]["desired"]["watch"]), (da, da, bool(da)))
            self.assertEqual(z.neue_alarme(PC), [])

    def test_jeder_alarm_hat_worte(self):
        for art in (alarme.SEITE, alarme.PROGRAMM, alarme.WORT, alarme.PIN, alarme.VPN, alarme.TOR, alarme.NOT_AUS, alarme.ADMIN, alarme.FILTER, alarme.STUMM):
            self.assertTrue(all(alarme.satz({"art": art, "name": "x", "at": ""})), art)


class Woerter(unittest.TestCase):
    def test_eingabe(self):
        for ein, aus in ((" Porn ", "porn"), ("Glücksspiel", "gluecksspiel"), ("ab", ""), ("a b c", ""), ("123", ""), ("", "")):
            self.assertEqual(sperrliste.wort(ein), aus, ein)
        self.assertTrue(all(sperrliste.wort(w) == w for w in sperrliste.WOERTER))

    def test_auch_ohne_liste(self):
        z = Zeitplan("abc", "kind", woerter=["xxx"], woerter_aus=["a.xxx"])
        self.assertEqual(sperrliste.filter_fuer(z, steuern.KLEIN, "")["sites"], {"mode": "", "list": [], "words": ["xxx"], "except": ["a.xxx"]})
        self.assertIsNone(sperrliste.filter_fuer(z, steuern.GROSS, ""))
        z.seiten_art = NUR
        self.assertEqual(sperrliste.filter_fuer(z, steuern.KLEIN, "")["sites"]["mode"], NUR)


if __name__ == "__main__":
    unittest.main()
