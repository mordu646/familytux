"""dnf und Flatpak. Die Ausgaben stammen von dnf5 5.4 auf Fedora 45."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from familytux import auswertung as a
from familytux import skripte
from familytux.herkunft import DAZU, SELBST, SYSTEM

TABELLE = """Package           Arch   Version      Repository      Size
Upgrading:
 tuxmalen         noarch 0:2.0-1.fc45 neu          0.0   B
   replacing tuxmalen noarch 0:1.0-1.fc45 alt      0.0   B
Installing:
 tuxspiel         noarch 0:1.0-1.fc45 neu          0.0   B
Installing dependencies:
 tuxklang         noarch 0:1.0-1.fc45 neu          0.0   B
Removing unused dependencies:
 altspiel         noarch 0:1.0-1.fc45 alt          0.0   B

Transaction Summary:
 Installing:         2 packages
 Upgrading:          1 package
Operation aborted by the user.
"""


class Vorschau(unittest.TestCase):
    def test_tabelle(self):
        self.assertEqual(a.vorschau(TABELLE, "dnf"), (["tuxmalen"], ["tuxspiel", "tuxklang"], ["altspiel"]))

    def test_nichts_zu_tun(self):
        self.assertEqual(a.vorschau("Nothing to do.\n@@cache 4\n", "dnf"), ([], [], []))

    def test_fehler_kommt_durch(self):
        with self.assertRaisesRegex(ValueError, "No match for argument: nix"):
            a.vorschau("Failed to resolve the transaction:\nNo match for argument: nix\n", "dnf")


class Stand(unittest.TestCase):
    def system(self, **mehr):
        teile = {"os": 'PRETTY_NAME="Fedora Linux 45 (Workstation Edition)"', "kernel": "7.1.8-300.fc45.x86_64\nx86_64", "paket": "dnf",
                 "treiber": "", "angemeldet": "", "kernel_neu": "7.1.8-300.fc45.x86_64", "neustart": "", "fehler": "", "updates": "",
                 "flatpak": "", "gehalten": "", "listenalter": "5", "internet": "", **mehr}
        return a.system("".join(f"@@{k}\n{v}\n" for k, v in teile.items() if v or k) .replace("\n\n", "\n") + "@@fertig\n")

    def test_updates(self):
        self.assertTrue(self.system(dnf_unklar="ja", dnf_neu="").updates_unklar)
        self.assertFalse(self.system(dnf_neu="").updates_unklar)
        s = self.system(dnf_neu="tuxmalen\t0:2.0-1\tnoarch\nkernel-core\t7.2.1-300\tx86_64\nglibc\t2.44-1\ti686",
                        dnf_sicher="kernel-core", dnf_alt="tuxmalen\t1.0-1\tnoarch\nkernel-core\t7.1.7-300\tx86_64\nkernel-core\t7.1.8-300\tx86_64",
                        flatpak="org.kde.krita\tKrita\t5.3.2", flatpak_eigene="papa\tcom.rtosta.zapzap\tZapZap\t6.2\npapa\torg.kde.Platform\tKDE Application Platform\t")
        self.assertEqual([(u.name, u.neu, u.konto) for u in s.updates if u.konto], [("KDE Application Platform", "", "papa"), ("ZapZap", "6.2", "papa")])
        self.assertTrue(self.system(flatpak_unklar="fedora: not allowed").flatpak_unklar)
        self.assertEqual(self.system(flatpak="org.kde.Platform\tKDE Application Platform\t\t6.11").updates[0].neu, "6.11")
        self.assertEqual([(u.name, u.alt, u.neu, u.sicherheit, u.flatpak) for u in s.updates if not u.konto],
                         [("kernel-core", "7.1.8-300", "7.2.1-300", True, False), ("glibc", "–", "2.44-1", False, False),
                          ("tuxmalen", "1.0-1", "2.0-1", False, False), ("Krita", "", "5.3.2", False, True)])

    def test_neuer_kernel_ohne_wlan_treiber(self):
        s = self.system(kernel_neu="7.1.8-300.fc45.x86_64\n7.2.1-300.fc45.x86_64", treiber="wl", angemeldet="kind")
        self.assertTrue(s.neustart)
        self.assertEqual((s.treiber_fehlt, s.angemeldet), (["wl"], ["kind"]))
        self.assertFalse(self.system().neustart)


class Software(unittest.TestCase):
    def test_herkunft(self):
        text = "@@dnf\n" + "\n".join(f"p{i}\t0:1-1\t1024\t{g}\tText\tmit Tab" for i, g in enumerate(
            ("User", "Dependency", "Weak Dependency", "Group", "External User"))) + \
            "\n@@flatpak\norg.kde.krita\tKrita\t5.3.1\t612,4\xa0MB\nLocale\n@@fertig\n"
        p = a.software(text)
        self.assertEqual([x.woher for x in p], [SELBST, SELBST, DAZU, DAZU, SYSTEM, SYSTEM])
        self.assertEqual((p[0].titel, p[0].groesse, p[0].flatpak), ("Krita", 612_400_000, True))

    def test_suche(self):
        f = a.suche("@@dnf\nMatched fields: name, summary\n tux.x86_64\tEin Spiel\n tux.i686\tEin Spiel\n tux.src\tEin Spiel\n"
                    "@@flatpak\nnet.x.Tux\tTux\tSpiel\tflathub,fedora\nNo matches found\n@@fertig\n")
        self.assertEqual([(x.name, x.art, x.quelle) for x in f], [("net.x.Tux", "flatpak", "flathub"), ("tux", "dnf", "")])


class Skripte(unittest.TestCase):
    def test_keine_befehle_im_paketnamen(self):
        for name in ("a; reboot", "-y", "$(id)", "a b", "", "a'b"):
            with self.assertRaises(ValueError):
                skripte.aktion("installieren", "dnf", (name,))
            with self.assertRaises(ValueError):
                skripte.vorschau("entfernen", "apt", (name,))
        self.assertIn("install libstdc++", skripte.aktion("installieren", "dnf", ("libstdc++",)))

    def test_suchbegriff_bleibt_text(self):
        s = skripte.suche("x'; touch /tmp/boese; ' $(id) -rf", "dnf").split("dnf -q search ")[1].split(" 2>/dev/null")[0]
        aus = subprocess.run(["sh", "-c", f"printf '%s\\n' {s}"], capture_output=True, text=True).stdout.split("\n")
        self.assertEqual(aus[:-1], ["x';", "touch", "/tmp/boese;", "'", "$(id)"])

    def test_syntax(self):
        alle = [skripte.METRIKEN, skripte.SYSTEM, *skripte.SOFTWARE.values(), skripte.DIENSTE, skripte.RECHTE, skripte.NEUSTART,
                skripte.NEUSTART_PRUEFEN, skripte.PASSWORT_PRUEFEN, skripte.suche("tux", "dnf"), skripte.suche("tux", "apt")]
        alle += [skripte.aktion(n, art, ("tux",), True) for art, b in skripte.BEFEHLE.items() for n in b]
        alle += [skripte.vorschau(n, art, ("tux",)) for art in ("dnf", "apt") for n in skripte.BEFEHLE[art] if n != "listen"]
        for s in alle:
            self.assertEqual(subprocess.run(["sh", "-n"], input=s, text=True, capture_output=True).stderr, "", s)

    def test_passwort_nur_wo_noetig(self):
        self.assertNotIn("geheim", skripte.mit_passwort(skripte.SYSTEM, "geheim"))
        s = skripte.mit_passwort("als_root() { printf %s \"$KL_PW\"; env | grep -c geheim; }\nals_root", "ge'heim $x")
        self.assertEqual(subprocess.run(["sh", "-s"], input=s, text=True, capture_output=True).stdout, "ge'heim $x0\n")


class Flatpak(unittest.TestCase):
    def test_was_schon_neu_ist_steht_nicht_da(self):
        """Flatpak meldet Pakete aus Fedoras Quelle auch dann, wenn genau dieser Stand schon installiert ist."""
        with tempfile.TemporaryDirectory() as o:
            alt, neu = "runtime/org.gimp.Neu/x86_64/stable", "runtime/org.fedoraproject.Platform/x86_64/f45"
            for ref, stand in ((alt, "aaaaaaaaaaaaaaaa"), (neu, "e10a582b8000ffff")):
                os.makedirs(f"{o}/{ref}/active")
                Path(o, ref, "active/deploy").write_bytes(b"\0alt-id\0" + stand.encode() + b"\0")
            zeilen = f"{alt}\tbbbbbbbbbbbb\torg.gimp.Neu\tGimp\t\tstable\n{neu}\te10a582b8000\torg.fedoraproject.Platform\tFedora Platform\t\tf45\n"
            Path(o, "liste").write_text(zeilen)
            Path(o, "flatpak").write_text(f"#!/bin/sh\ncase $1 in list) echo fedora;; remotes) printf 'fedora\\tx\\n';; remote-ls) cat {o}/liste;; esac\n")
            os.chmod(o + "/flatpak", 0o755)
            text = skripte._FLATPAK_NEU.replace("/var/lib/flatpak", o).split("echo @@flatpak_eigene")[0]
            r = subprocess.run(["sh", "-c", text], capture_output=True, text=True, env=os.environ | {"PATH": o + ":" + os.environ["PATH"]})
        self.assertEqual(r.stdout, "org.gimp.Neu\tGimp\t\tstable\n")


if __name__ == "__main__":
    unittest.main()
