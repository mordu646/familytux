import threading
import time
import unittest
from unittest import mock

from familytux import sammeln
from familytux.demo import SERVER, SPIELT, Demo
from familytux.sammeln import AUSGELASSEN, FEHLER, FERTIG, Ausgelassen, Sammellauf
from familytux.verbindung import Fehler


class Lauf(unittest.TestCase):
    def laufen(self, arbeit, erst_einer=True, n=6):
        lauf = Sammellauf(range(n), arbeit, lambda *_: None, erst_einer)
        lauf.laufen()
        return [lauf.stand[i] for i in range(n)]

    def test_probe_schuetzt_den_rest(self):
        gemacht = []

        def arbeit(i):
            gemacht.append(i)
            raise Fehler("kaputt")
        self.assertEqual(self.laufen(arbeit), [FEHLER] + [AUSGELASSEN] * 5)
        self.assertEqual(gemacht, [0])

    def test_ausgelassen_ist_keine_probe(self):
        def arbeit(i):
            if i == 0:
                raise Ausgelassen("sitzt jemand")
            if i == 1:
                raise Fehler("kaputt")
        self.assertEqual(self.laufen(arbeit), [AUSGELASSEN, FEHLER] + [AUSGELASSEN] * 4)

    def test_ein_fehler_haelt_ohne_probe_niemanden_auf(self):
        def arbeit(i):
            if i == 2:
                raise ValueError("unerwartet")
        self.assertEqual(self.laufen(arbeit, False), [FERTIG, FERTIG, FEHLER, FERTIG, FERTIG, FERTIG])

    def test_hoechstens_vier(self):
        schloss, jetzt, meist = threading.Lock(), 0, 0

        def arbeit(_i):
            nonlocal jetzt, meist
            with schloss:
                jetzt += 1
                meist = max(meist, jetzt)
            time.sleep(.02)
            with schloss:
                jetzt -= 1
        self.laufen(arbeit, False, 12)
        self.assertEqual(meist, 4)


class Neustart(unittest.TestCase):
    def test_niemanden_rauswerfen(self):
        kind = next(s for s in SERVER if s.name == SPIELT)
        with self.assertRaises(Ausgelassen):
            sammeln.neustart(Demo(), mock.Mock(server=kind), pause=0)

    def test_wartet_auf_den_neuen_start(self):
        self.assertTrue(sammeln.neustart(Demo(), mock.Mock(server=SERVER[0]), pause=0))

    def test_kommt_nicht_wieder(self):
        d = Demo()
        d.neustarten = lambda *_: None
        with self.assertRaises(Fehler):
            sammeln.neustart(d, mock.Mock(server=SERVER[0]), warten=.05, pause=.01)


if __name__ == "__main__":
    unittest.main()
