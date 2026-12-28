import io
import unittest

from familytux import skripte
from familytux.blick import Blick, Zerleger, warum

A, B = b"\xff\xd8\xffeins\xff\x00\xff\xd9", b"\xff\xd8\xffzwei\xff\xd9"
KOPF = b'{"monitore": 1, "nummer": 0}\n'


class Zerlegen(unittest.TestCase):
    def test_in_kleinen_stuecken(self):
        z, bilder = Zerleger(), []
        for i in range(len(KOPF + A + B)):
            b = z.dazu((KOPF + A + B)[i:i + 1])
            if b:
                bilder.append(b)
        self.assertEqual((z.kopf["monitore"], bilder, z.rest), (1, [A, B], b""))

    def test_nur_das_neueste(self):
        z = Zerleger()
        self.assertEqual(z.dazu(KOPF + A + B + A[:5]), B)
        self.assertEqual(z.dazu(A[5:]), A)

    def test_beendet(self):
        z = Zerleger()
        z.dazu(KOPF + A + b'{"beendet": true}\n')
        self.assertTrue(z.beendet)


class Ablauf(unittest.TestCase):
    def los(self, ausgabe, fehler=b""):
        class P:
            stdout, stderr = io.BufferedReader(io.BytesIO(ausgabe)), io.BytesIO(fehler)
            terminate = wait = lambda self: None

        class Ssh:
            blick = staticmethod(lambda *_: P())
        import threading
        fertig, texte, bilder = threading.Event(), [], []
        Blick(Ssh, None, 0, lambda _k: None, bilder.append, lambda t: (texte.append(t), fertig.set()))
        self.assertTrue(fertig.wait(5))
        return texte[0], bilder

    def test_ende(self):
        self.assertIn("am PC beendet", self.los(KOPF + A + b'{"beendet": true}\n')[0])
        self.assertIn("abgerissen", self.los(KOPF + A)[0])
        self.assertIn("niemand", self.los(b'{"fehler": "niemand"}\n')[0])
        self.assertIn("nicht erreichbar", self.los(b"", b"ssh: connect to host x: No route to host")[0])
        self.assertIn("nicht geklappt", self.los(b"Unsinn\n")[0])

    def test_skript_enthaelt_den_helfer(self):
        s = skripte.blick(1)
        self.assertIn("org.gnome.Mutter.ScreenCast", s)
        self.assertIn("als_root", s)        # sonst käme das Passwort nicht mit


class Gruende(unittest.TestCase):
    def test_grund_steht_in_der_meldung(self):
        self.assertIn("no element", warum("strom", "no element"))
        self.assertNotEqual(warum("beendet"), warum("irgendwas"))
