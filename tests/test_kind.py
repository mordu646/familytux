import json
import os
import socket
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from familytux import kind


class Kind(unittest.TestCase):
    def test_anschluss(self):
        with tempfile.TemporaryDirectory() as o:
            pfad = str(Path(o) / "s")
            self.assertFalse(kind.zugang(pfad))
            with socket.socket(socket.AF_UNIX) as s:
                s.bind(pfad)
                s.listen()
                os.chmod(pfad, 0o600)
                self.assertTrue(kind.zugang(pfad))
                angekommen = []

                def dienst():
                    c, _ = s.accept()
                    with c, c.makefile("rw") as f:
                        angekommen.append(json.loads(f.readline()))
                        f.write('{"rules": true, "remaining": 60}\n')
                t = threading.Thread(target=dienst)
                t.start()
                self.assertEqual(kind.fragen(30, pfad=pfad)["remaining"], 60)
                t.join()
                self.assertEqual(angekommen, [{"ask": 30}])
                t = threading.Thread(target=dienst)
                t.start()
                kind.fragen(stand="abc", pfad=pfad)
                t.join()
                self.assertEqual(angekommen[-1], {"wait": kind.WARTEN, "rev": "abc"})

    def test_bitte(self):
        jetzt = datetime.now(timezone.utc)
        frage = {"at": jetzt.isoformat(), "minutes": 30}
        spaeter = (jetzt + timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
        self.assertEqual(kind.bitte({}, jetzt), ("", True))
        self.assertFalse(kind.bitte({"ask": frage, "ask_from": spaeter}, jetzt)[1])
        ja = {"ask": frage | {"answer": "yes"}, "ask_from": spaeter}
        self.assertIn("30", kind.bitte(ja, jetzt)[0])
        self.assertFalse(kind.bitte(ja, jetzt)[1])
        self.assertTrue(kind.bitte(ja, jetzt + timedelta(minutes=11))[1])
