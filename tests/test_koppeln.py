import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path

from familytux import angebot, koppeln
from familytux.netzsuche import adresse_lesen

A = "ssh-ed25519 AAAAadminplatz"
HOST = "ssh-mldsa44-ed25519 AAAAhost"      # eine Art, die FamilyTux nicht kennen muss


class Koppeln(unittest.TestCase):
    def setUp(self):
        self.eingetragen, self.gemeldet, self.da = [], [], threading.Event()
        self.angebot = angebot.Angebot(self.einrichten, self.melden, 0)
        self.addCleanup(self.angebot.beenden)

    def einrichten(self, schluessel, name):
        self.eingetragen.append((schluessel, name))
        return {"benutzer": "papa", "ssh_port": 22, "hostschluessel": [HOST]}

    def melden(self, was):
        self.gemeldet.append(was)
        self.da.set()

    def los(self, code, schluessel=A):
        return koppeln.koppeln("127.0.0.1", self.angebot.port, code, schluessel, "Adminplatz")

    def test_richtiger_code(self):
        a = self.los(self.angebot.code)
        self.assertEqual((a["benutzer"], a["hostschluessel"], a["adresse"]), ("papa", [HOST], "127.0.0.1"))
        self.assertEqual(self.eingetragen, [(A, "Adminplatz")])
        self.da.wait(5)
        self.assertEqual(self.gemeldet, ["gekoppelt"])

    def test_code_gilt_nur_einmal(self):
        code = self.angebot.code
        self.los(code)
        with self.assertRaises(angebot.Fehler):
            self.los(code)
        self.assertEqual(len(self.eingetragen), 1)

    def test_nach_fuenf_falschen_ist_schluss(self):
        for _ in range(angebot.VERSUCHE):
            with self.assertRaises(angebot.Fehler):
                self.los("AAAAAAAA")
        with self.assertRaises(angebot.Fehler):
            self.los(self.angebot.code)
        self.assertEqual(self.eingetragen, [])
        self.assertEqual(self.gemeldet, ["falsch"] * 4 + ["verbraucht"])
        self.angebot.erneuern()
        self.los(self.angebot.code)

    def test_abgelaufen(self):
        self.angebot.bis = 0
        with self.assertRaises(angebot.Fehler):
            self.los(self.angebot.code)
        self.assertEqual(self.eingetragen, [])

    def test_kein_fremder_text_im_schluessel(self):
        for k in (A + "\nssh-ed25519 AAAAboese", 'command="x" ' + A, A + " kommentar"):
            self.angebot.erneuern()
            with self.assertRaises(angebot.Fehler):
                self.los(self.angebot.code, k)
        self.assertEqual(self.eingetragen, [])

    def test_unsinn_beendet_das_angebot_nicht(self):
        for roh in (b"\n\n", b"{}\n{}\n", b"[]\nx\n", b"\xff\xfe\n\xff\n", b"x" * 40000):
            with socket.create_connection(("127.0.0.1", self.angebot.port)) as s:
                try:
                    s.sendall(roh)
                    s.shutdown(socket.SHUT_WR)
                    while s.recv(4096):
                        pass
                except OSError:
                    pass
        self.los(self.angebot.code)

    def _faelscher(self, aendern):
        """Sitzt dazwischen und verändert eine Zeile, Nummer 0 bis 4 in der Reihenfolge des Gesprächs."""
        horcher = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(horcher.close)

        def lauf():
            a, _ = horcher.accept()
            with a, socket.create_connection(("127.0.0.1", self.angebot.port)) as b:
                va, vb = a.makefile("rwb", 0), b.makefile("rwb", 0)
                for i, (von, nach) in enumerate(((vb, va), (va, vb), (va, vb), (vb, va), (vb, va))):
                    nach.write(aendern(i, von.readline()))
        threading.Thread(target=lauf, daemon=True).start()
        return horcher.getsockname()[1]

    def test_dazwischen_schluessel_tauschen(self):
        port = self._faelscher(lambda i, z: z.replace(b"AAAAadminplatz", b"AAAAangreifer") if i == 1 else z)
        with self.assertRaises(angebot.Fehler):
            koppeln.koppeln("127.0.0.1", port, self.angebot.code, A, "x")
        self.assertEqual(self.eingetragen, [])

    def test_dazwischen_host_tauschen(self):
        port = self._faelscher(lambda i, z: z.replace(b"AAAAhost", b"AAAAfremd") if i == 3 else z)
        with self.assertRaises(angebot.Fehler):
            koppeln.koppeln("127.0.0.1", port, self.angebot.code, A, "x")

    def test_falscher_pc_ohne_code(self):
        horcher = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(horcher.close)

        def lauf():
            a, _ = horcher.accept()
            with a:
                v = a.makefile("rwb", 0)
                v.write(b'{"zufall": "00"}\n')
                v.readline(), v.readline()
                v.write(json.dumps({"benutzer": "papa", "ssh_port": 22, "hostschluessel": [HOST]}).encode() + b"\n" + b"0" * 64 + b"\n")
        threading.Thread(target=lauf, daemon=True).start()
        with self.assertRaises(angebot.Fehler):
            koppeln.koppeln("127.0.0.1", horcher.getsockname()[1], "ABCDEFGH", A, "x")


class Eingaben(unittest.TestCase):
    def test_code_lesen(self):
        self.assertEqual(angebot.lesen(" k7qm-2fxp "), "K7QM2FXP")
        self.assertEqual(angebot.lesen(angebot.schoen("K7QM2FXP")), "K7QM2FXP")
        for t in ("", "K7QM2FX", "K7QM2FXPP", "K7QM2FX0", "K7QM2FXÄ"):
            self.assertIsNone(angebot.lesen(t), t)

    def test_adresse(self):
        self.assertEqual(adresse_lesen(" 10.0.0.5 "), ("10.0.0.5", angebot.PORT))
        self.assertEqual(adresse_lesen("10.0.0.5:4711"), ("10.0.0.5", 4711))

    def test_adresse_nur_bei_passendem_namen(self):
        for name in ("", "boese.example", "-x.local", "gibtsnicht-4711.local"):
            self.assertEqual(koppeln.beste_adresse(name, "10.0.0.5"), "10.0.0.5")

    def test_known_hosts(self):
        with tempfile.TemporaryDirectory() as o:
            d = Path(o) / ".ssh" / "known_hosts"
            koppeln.bekannt_machen("pc.local", 22, [HOST], d)
            d.write_text(d.read_text() + "anderer ssh-ed25519 AAAA")
            koppeln.bekannt_machen("pc.local", 2222, [HOST], d)
            self.assertEqual(d.read_text().splitlines(), ["pc.local " + HOST, "anderer ssh-ed25519 AAAA", "[pc.local]:2222 " + HOST])
            self.assertEqual(d.stat().st_mode & 0o77, 0)


if __name__ == "__main__":
    unittest.main()
