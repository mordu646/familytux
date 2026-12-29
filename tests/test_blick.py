import io
import subprocess
import unittest

from familytux import skripte
from familytux.blick import Blick, Zerleger, anteil, taste, warum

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

    def test_warten_auf_die_anmeldung(self):
        def los(sitzung):
            falsch = f"loginctl() {{ [ $1 = list-sessions ] && echo '2 1000 x' || printf '{sitzung}'; }}\nsleep() {{ mal=99; }}\n"
            return subprocess.run(["sh"], input=falsch + skripte.anmeldung_warten(), capture_output=True, text=True).stdout
        an = r"Name=x\nUser=1000\nClass=user\nType=wayland\nActive=yes\n"
        self.assertEqual([los(s) for s in (an, an + r"LockedHint=yes\n", an.replace("=user", "=greeter"))], ["@@da\n", "", ""])

    def test_skript_enthaelt_den_helfer(self):
        s = skripte.blick(1)
        self.assertIn("org.gnome.Mutter.ScreenCast", s)
        self.assertIn("als_root", s)        # sonst käme das Passwort nicht mit


class Gruende(unittest.TestCase):
    def test_grund_steht_in_der_meldung(self):
        self.assertIn("no element", warum("strom", "no element"))
        self.assertNotEqual(warum("beendet"), warum("irgendwas"))


class Steuern(unittest.TestCase):
    def test_ereignisse(self):
        from familytux.blick_helfer import ereignis
        self.assertEqual(ereignis(["zeig", .5, 2], 101, 51, "s"), ("NotifyPointerMotionAbsolute", "(sdd)", ("s", 50, 50)))
        self.assertEqual(ereignis(["maus", 272, True], 1, 1, "s")[2], (272, True))
        self.assertEqual(ereignis(["zeichen", 97, False], 1, 1, "s")[0], "NotifyKeyboardKeysym")
        for quatsch in (["quatsch"], ["zeig", 1], ["maus", "x", True]):
            with self.assertRaises((ValueError, IndexError)):
                ereignis(quatsch, 1, 1, "s")

    def test_tasten(self):
        self.assertEqual(taste(38, 0x61), ("zeichen", 0x61))
        self.assertEqual(taste(9, 0xff1b), ("taste", 1))         # Esc
        self.assertEqual(taste(50, 0xffe1), ("taste", 42))       # Umschalt

    def test_rand_um_das_bild(self):
        self.assertEqual(anteil(100, 100, 200, 200, 160, 80), (.5, .5))
        self.assertEqual(anteil(0, 0, 200, 200, 160, 80), (0, 0))       # über dem Bild

    def test_skript(self):
        s = skripte.blick(0, '{"konto": "kind", "gilt": {}, "sonst": {}}')
        self.assertIn("mit_eingabe runuser", s)
        self.assertNotIn("mit_eingabe", skripte.blick(0))
        self.assertEqual(subprocess.run(["sh", "-n"], input=s, text=True).returncode, 0)

    def test_passwort_bleibt_bei_sudo(self):
        """Wie bei sudo -k -S: Die erste Zeile liest sudo, erst danach kommt das Programm dran."""
        probe = skripte._MIT_EINGABE.replace("sudo -k -S -p ''", "falsch")
        r = subprocess.run(["sh", "-c", "id() { echo 5; }; falsch() { read -r pw; echo \"sudo:$pw\"; \"$@\"; }\nKL_PW=geheim\n" + probe + "mit_eingabe cat"],
                           input="[\"da\"]\n", text=True, capture_output=True)
        self.assertEqual(r.stdout, 'sudo:geheim\n["da"]\n')
