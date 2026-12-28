import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from familytux import skripte, zeiten
from familytux.verbindung import Fehler, Server
from familytux.zeiten import Zeiten, Zeitplan, fenster_rest, rest, tag

PC = Server("Kinder-PC", "kind.local", "papa")


class Dienst:
    """Merkt sich, was ankommt, und antwortet wie der Dienst."""
    def __init__(self):
        self.da, self.post, self.antwort = True, [], {}

    def agent(self, server, text, zeit=20):
        if not self.da:
            raise Fehler("weg", "offline")
        self.post.append(json.loads(text))
        return json.dumps({"device_id": "abc", "version": "0.9.0", "error": ""} | self.antwort)


class Rechnen(unittest.TestCase):
    def test_fenster(self):
        um = lambda h, m=0: datetime(2026, 12, 28, h, m)
        self.assertIsNone(fenster_rest("", "", um(3)))
        self.assertEqual(fenster_rest("08:00", "20:00", um(19, 30)), 1800)
        self.assertEqual(fenster_rest("08:00", "20:00", um(20)), 0)
        self.assertEqual(fenster_rest("08:00", "20:00", um(7, 59)), 0)
        self.assertEqual(fenster_rest("22:00", "02:00", um(23)), 3 * 3600)
        self.assertEqual(fenster_rest("22:00", "02:00", um(1)), 3600)
        self.assertEqual(fenster_rest("22:00", "02:00", um(12)), 0)

    def test_rest(self):
        jetzt = datetime(2026, 12, 28, 19, 30)
        heute = tag(jetzt)
        z = Zeitplan("abc", "kind", 60, zeiten={heute: 3000})
        self.assertEqual(rest(z, jetzt), 600)
        z.bonus = {heute: 3600}
        self.assertEqual(rest(z, jetzt), 4200)
        z.von, z.bis = "08:00", "20:00"
        self.assertEqual(rest(z, jetzt), 1800)
        z.gesperrt = heute
        self.assertEqual(rest(z, jetzt), 0)
        self.assertGreater(rest(z, jetzt + timedelta(hours=13)), 0)     # am nächsten Morgen ist die Sperre vorbei


class Konto(unittest.TestCase):
    def test_anmeldename(self):
        self.assertEqual(zeiten.kontoname("Jörg Ümit", ()), "joerg")
        self.assertEqual(zeiten.kontoname("Zoé", {"zoe", "zoe2"}), "zoe3")
        self.assertEqual(zeiten.kontoname("root", {"root"}), "root2")
        self.assertEqual(zeiten.kontoname("  1. ", ()), "")
        self.assertEqual(zeiten.kontoname("$(reboot)", ()), "reboot")

    def test_passwort_steht_in_keinem_befehl(self):
        s = skripte.konto_anlegen("mia", "Mia's PC", "a'b $c")
        for zeile in s.splitlines():
            if "$c" in zeile:
                self.assertTrue(zeile.startswith("printf "))        # in der Shell eingebaut, kein eigener Prozess


class Ablauf(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self.ordner.cleanup)
        self.datei = Path(self.ordner.name) / "zeiten.json"
        self.dienst = Dienst()
        self.z = Zeiten(self.dienst, self.datei)
        self.z.plaene[self.z._wer(PC)] = Zeitplan("abc", "kind", 60)
        self.heute = tag(datetime.now())

    def test_nummer_steigt_und_zeit_wird_nie_weniger(self):
        self.dienst.antwort = {"totals": {self.heute: 500}}
        self.z.abgleichen(PC)
        self.dienst.antwort = {"totals": {self.heute: 20}}
        self.z.abgleichen(PC)
        self.assertGreater(self.dienst.post[1]["seq"], self.dienst.post[0]["seq"])
        self.assertEqual(self.dienst.post[1]["desired"]["own"], {self.heute: 500})
        self.assertEqual(self.z.plan(PC).zeiten[self.heute], 500)

    def test_offline_wird_nachgeholt(self):
        self.dienst.da = False
        with self.assertRaises(Fehler):
            self.z.aendern(PC, limit=30)
        neu = Zeiten(self.dienst, self.datei)       # auch nach einem Neustart von FamilyTux
        self.assertTrue(neu.plan(PC).offen)
        self.dienst.da = True
        neu.abgleichen(PC)
        self.assertFalse(neu.plan(PC).offen)
        self.assertEqual(self.dienst.post[-1]["desired"]["rules"]["limit_seconds"], 1800)

    def test_bonus_hebt_sperre_auf(self):
        self.z.sperren(PC, True)
        self.assertEqual(self.dienst.post[-1]["desired"]["blocked_day"], self.heute)
        self.z.bonus(PC, -15)
        self.assertEqual(self.dienst.post[-1]["desired"]["blocked_day"], self.heute)
        self.z.bonus(PC, 30)
        self.assertEqual(self.dienst.post[-1]["desired"]["blocked_day"], "")
        self.assertEqual(self.dienst.post[-1]["desired"]["bonus"], {self.heute: 900})

    def test_weniger_als_nichts_gibt_es_nicht(self):
        self.z.plan(PC).limit, self.z.plan(PC).zeiten[self.heute] = 90, 80 * 60
        self.z.bonus(PC, -15)
        self.assertEqual(self.dienst.post[-1]["desired"]["bonus"], {self.heute: -600})
        self.assertEqual(zeiten.budget(self.z.plan(PC), self.heute), 0)
        davor = len(self.dienst.post)
        self.z.bonus(PC, -15)
        self.assertEqual(len(self.dienst.post), davor)
        self.z.bonus(PC, 15)        # und danach zählt jede Minute wieder
        self.assertEqual(zeiten.budget(self.z.plan(PC), self.heute), 900)

    def test_15_minuten_sind_15_minuten(self):
        """Die Zeit ist um, das Kind ist aber noch zwei Minuten angemeldet."""
        z = self.z.plan(PC)
        z.zeiten[self.heute] = 3600
        self.dienst.antwort = {"totals": {self.heute: 3600 + 120}}
        self.z.bonus(PC, 15)
        self.assertEqual(zeiten.budget(z, self.heute), 900)
        self.dienst.antwort = {"totals": {self.heute: 3720 + 900 + 60}, "ask": {"at": "2026-12-28T14:00:00Z", "minutes": 15}}
        self.z.abgleichen(PC)
        self.z.antworten(PC, True)
        self.assertEqual(zeiten.budget(z, self.heute), 900)

    def test_warten(self):
        self.dienst.antwort = {"rev": "a"}
        self.z.abgleichen(PC)
        self.assertFalse(self.z.warten(PC))
        self.assertEqual(self.dienst.post[-1], {"device_id": "abc", "wait": zeiten.WARTEN, "rev": "a"})
        self.dienst.antwort = {"rev": "b"}
        self.assertTrue(self.z.warten(PC))

    def test_ausschalten(self):
        self.z.ausschalten(PC, 15)
        um = self.dienst.post[-1]["desired"]["shutdown_at"]
        self.assertIsNotNone(datetime.fromisoformat(um).tzinfo)
        self.dienst.antwort = {"shutdown_done": datetime.fromisoformat(um).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")}
        self.z.abgleichen(PC)
        self.assertEqual(self.z.plan(PC).aus_um, "")

    def test_altes_ausschalten_verfaellt(self):
        self.z.plan(PC).aus_um = (datetime.now().astimezone() - timedelta(hours=2)).isoformat()
        self.z.abgleichen(PC)
        self.assertIsNone(self.dienst.post[-1]["desired"]["shutdown_at"])

    def test_frage_beantworten(self):
        frage = {"at": "2026-12-28T14:00:00Z", "minutes": 30}
        self.dienst.antwort = {"ask": frage}
        self.z.sperren(PC, True)
        self.assertEqual(self.z.plan(PC).frage, frage)
        self.dienst.antwort = {}
        self.z.antworten(PC, True)
        letzte = self.dienst.post[-1]
        self.assertEqual(letzte["answer_ask"], {"at": frage["at"], "granted": True})
        self.assertEqual((letzte["desired"]["bonus"], letzte["desired"]["blocked_day"]), ({self.heute: 1800}, ""))
        self.z.antworten(PC, True)      # ein zweiter Klick gibt nicht noch einmal Zeit
        self.z.abgleichen(PC)
        self.assertNotIn("answer_ask", self.dienst.post[-1])
        self.assertEqual(self.z.plan(PC).bonus, {self.heute: 1800})

    def test_pin(self):
        import base64
        import hashlib
        self.assertTrue(zeiten.pin_gut("4711"))
        for falsch in ("", "123", "123456789", "12a4", "٤٧١١"):
            self.assertFalse(zeiten.pin_gut(falsch))
        self.dienst.da = False
        with self.assertRaises(Fehler):
            self.z.pin_setzen(PC, "4711")
        p = self.z.plan(PC)
        self.assertTrue(p.offen)
        self.assertNotIn("4711", self.datei.read_text())
        self.dienst.da, heute = True, tag(datetime.now())
        self.dienst.antwort = {"pin_set": True, "pin_bonus": {heute: 900}, "pin_used": ["2026-12-28T18:45:00Z"]}
        self.z.abgleichen(PC)       # beim nächsten Kontakt nachgeholt
        h = self.dienst.post[-1]["desired"]["pin"]
        self.assertEqual(base64.b64decode(h["hash"]), hashlib.pbkdf2_hmac("sha256", b"4711", base64.b64decode(h["salt"]), h["rounds"]))
        self.assertTrue(p.pin_da)
        self.assertEqual(zeiten.erlaubt(p, heute), p.limit * 60 + 900)
        self.dienst.antwort = {}
        self.z.pin_setzen(PC, "")
        self.assertIsNone(self.dienst.post[-1]["desired"]["pin"])
        self.assertFalse(p.pin_da)

    def test_pin_ueber_die_uhrzeit_hinaus(self):
        jetzt = datetime(2026, 12, 28, 20, 5)
        z = Zeitplan("abc", "kind", 60, von="08:00", bis="20:00")
        self.assertEqual(rest(z, jetzt), 0)
        z.pin_bis = datetime(2026, 12, 28, 20, 15).astimezone().isoformat()
        self.assertEqual(rest(z, jetzt), 600)

    def test_antwort_kommt_spaeter_an(self):
        self.z.plan(PC).frage = {"at": "2026-12-28T14:00:00Z", "minutes": 30}
        self.dienst.da = False
        with self.assertRaises(Fehler):
            self.z.antworten(PC, False)
        self.dienst.da = True
        Zeiten(self.dienst, self.datei).abgleichen(PC)
        self.assertEqual(self.dienst.post[-1]["answer_ask"]["granted"], False)
        self.assertEqual(self.dienst.post[-1]["desired"]["bonus"], {})

    def test_version_passt_zum_quelltext(self):
        quelle = Path(zeiten.__file__).parent.parent / "hearthguard/internal/agent/agent.go"
        self.assertIn(f'const Version = "{zeiten.DIENST}"', quelle.read_text())

    def test_fremder_pc(self):
        self.dienst.antwort = {"device_id": "xyz", "totals": {self.heute: 999}}
        with self.assertRaises(Fehler):
            self.z.abgleichen(PC)
        self.assertEqual(self.z.plan(PC).zeiten, {})

    def test_fehler_des_dienstes(self):
        self.dienst.antwort = {"error": "kaputt"}
        with self.assertRaisesRegex(Fehler, "kaputt"):
            self.z.abgleichen(PC)

    def test_datei_ist_privat(self):
        self.z.abgleichen(PC)
        self.assertEqual(self.datei.stat().st_mode & 0o777, 0o600)

    def test_root_wird_nicht_ausgesperrt(self):
        with self.assertRaisesRegex(Fehler, "root"):
            self.z.einrichten(Server("X", "x", "root"), "x86_64", "kind", True)

    def test_programm_fehlt(self):
        with self.assertRaises(Fehler):
            zeiten.programm("riscv64")

    def test_eigenes_konto_zaehlt_nicht_als_administrator(self):
        """Der Dienst glaubt SUDO_USER, dass sich jemand am PC anmelden kann. Das Konto familytux hat aber kein Passwort."""
        with tempfile.TemporaryDirectory() as d:
            for name, inhalt in (("id", '[ "$1" = -un ] && echo "$WER" || echo 1000'), ("agent", 'echo "Admin: ${SUDO_USER-keiner}"'),
                                 ("sudo", 'export SUDO_USER="$WER"; while [ "${1#-}" != "$1" ]; do shift; done; exec env "$@"')):
                (Path(d) / name).write_text("#!/bin/sh\n" + inhalt + "\n")
                (Path(d) / name).chmod(0o755)
            for wer, erwartet in (("familytux", "keiner"), ("papa", "papa")):
                ort = Path(d) / wer
                ort.mkdir()
                (ort / "agent").symlink_to(Path(d) / "agent")
                p = subprocess.run(["sh", "-c", skripte.zeit_einrichten(str(ort), "kind", "schluessel", True, False)], capture_output=True, text=True,
                                   env=dict(os.environ, PATH=f"{d}:{os.environ['PATH']}", WER=wer))
                self.assertEqual(p.stdout.strip(), f"Admin: {erwartet}", p.stderr)
