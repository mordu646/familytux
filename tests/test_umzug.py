import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from familytux import protokoll, sicherung, umzug, verbindung
from familytux.verbindung import Fehler, Server


class Umzug(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.o = Path(t.name)
        m = mock.patch.object(sicherung, "ZWISCHENLAGER", self.o / "cache")
        m.start()
        self.addCleanup(m.stop)
        self.alt, self.neu = self._geraet("alt"), self._geraet("neu")
        ordner, key, log = self.alt
        ordner.mkdir(parents=True)
        key.parent.mkdir()
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "familytux", "-f", str(key)], check=True)
        teil = " ".join(key.with_name("familytux.pub").read_text().split()[:2])
        key.with_name("known_hosts").write_text(f"kind.local {teil}\n[oma.local]:2222 {teil}\nfremd.example {teil}\n")
        (ordner / "steuern.json").write_text('{"a": 1}')
        (ordner / "rclone.conf").write_text("[onedrive]\n")
        self.liste = [Server("Kinder-PC", "kind.local", "familytux", 0, str(key), "Familie"), Server("Oma", "oma.local", "familytux", 2222, str(key)),
                      Server("Server", "srv", "root", 0, str(Path.home() / ".ssh" / "eigen"))]
        protokoll.Protokoll(log).dazu(self.liste[0], protokoll.HILFE, "kind/1", "kind", "hallo")

    def _geraet(self, name):
        return self.o / name / "conf", self.o / name / "ssh" / "familytux", self.o / name / "state" / "protokoll.db"

    def _einsetzen(self, inhalt):
        with mock.patch.object(umzug, "SCHLUESSEL", self.neu[1]):
            return umzug.einsetzen(inhalt, *self.neu)

    def test_hin_und_zurueck(self):
        inhalt, ziel = umzug.sammeln(self.liste, *self.alt), self.o / "f.tar.gz.gpg"
        umzug.schreiben(inhalt, "geheim wort 1", ziel, sicherung.Lauf())
        self.assertEqual(os.stat(ziel).st_mode & 0o777, 0o600)
        self.assertNotIn(b"kind.local", ziel.read_bytes())
        with self.assertRaises(Fehler) as f:
            umzug.lesen(ziel, "falsch", sicherung.Lauf())
        self.assertEqual(f.exception.art, "passwort")
        self.assertIsNone(self._einsetzen(umzug.lesen(ziel, "geheim wort 1", sicherung.Lauf())))
        ordner, key, log = self.neu
        self.assertEqual(key.read_bytes(), self.alt[1].read_bytes())
        self.assertEqual({os.stat(p).st_mode & 0o777 for p in (key, log, ordner / "server.json", ordner / "rclone.conf")}, {0o600})
        self.assertEqual([s["schluessel"] for s in json.loads((ordner / "server.json").read_text())], [str(key), str(key), str(Path.home() / ".ssh" / "eigen")])
        self.assertEqual([e.text for e in protokoll.Protokoll(log).lesen()], ["hallo"])
        self.assertEqual([z.split()[0] for z in key.with_name("known_hosts").read_text().splitlines()], ["kind.local", "[oma.local]:2222"])

    def test_bisheriges_bleibt_erhalten(self):
        ordner, key, _log = self.neu
        ordner.mkdir(parents=True)
        key.parent.mkdir()
        key.write_text("alter schlüssel")
        (ordner / "zeiten.json").write_text("{}")
        alt = self._einsetzen(umzug.sammeln(self.liste, *self.alt))
        self.assertEqual({p.name: p.read_text() for p in alt.iterdir()}, {"ssh-familytux": "alter schlüssel", "zeiten.json": "{}"})
        self.assertFalse((ordner / "zeiten.json").exists())

    def test_volle_platte_aendert_nichts(self):
        ordner, key, _log = self.neu
        ordner.mkdir(parents=True)
        (ordner / "server.json").write_text("[]")
        with mock.patch.object(Path, "replace", side_effect=OSError(28, "voll")), self.assertRaises(OSError):
            self._einsetzen(umzug.sammeln(self.liste, *self.alt))
        self.assertEqual((ordner / "server.json").read_text(), "[]")
        self.assertFalse(key.exists())

    def test_nimmt_nur_eigenes(self):
        gut = umzug.sammeln(self.liste, *self.alt)
        self.assertNotIn("../boese", umzug.auspacken(umzug.packen(gut | {"../boese": b"x"})))
        for schlecht in (b"", b"unsinn", umzug.packen({}), umzug.packen(gut | {"server.json": b"[1]"}), umzug.packen(gut | {"zeiten.json": b"{"}),
                         umzug.packen(gut | {"angaben.json": b"{}"})):
            with self.assertRaises(Fehler):
                umzug.auspacken(schlecht)

    def test_anderes_heim(self):
        inhalt = umzug.sammeln(self.liste, *self.alt)
        a = json.loads(inhalt["angaben.json"]) | {"heim": "/home/frueher"}
        inhalt["server.json"] = verbindung.als_text([Server("S", "s", "root", 0, "/home/frueher/.ssh/x")]).encode()
        self.assertEqual(umzug.pcs(inhalt | {"angaben.json": json.dumps(a).encode()})[0].schluessel, str(Path.home() / ".ssh" / "x"))


if __name__ == "__main__":
    unittest.main()
