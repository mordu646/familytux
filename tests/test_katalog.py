import gzip
import hashlib
import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from familytux import appkatalog, i18n

XML = """<components origin="{}">
<component type="desktop-application"><id>org.x.Malen.desktop</id>{}<name>Paint</name><name xml:lang="de">Malen</name>
<summary>Draw</summary><description><p>One</p><p xml:lang="de">Eins</p></description>
<categories><category>Graphics</category></categories><icon type="cached" width="64" height="64">malen.png</icon>
<content_rating type="oars-1.1"/></component>
<component type="desktop-application"><id>org.x.Spiel</id>{}<name>Spiel</name><summary>S</summary>
<categories><category>Game</category></categories><icon type="cached" width="64" height="64">spiel.png</icon>
<content_rating type="oars-1.1"><content_attribute id="violence-realistic">intense</content_attribute></content_rating></component>
</components>"""
PAKET = XML.format("fedora", "<pkgname>malen</pkgname>", "<pkgname>x; reboot</pkgname>")
FLATPAK = XML.format("flathub", '<bundle type="flatpak">app/org.x.Malen/x86_64/stable</bundle>', '<bundle type="flatpak">app/org.x.Spiel/x86_64/stable</bundle>')
PFADE = {"/usr/share/swcatalog/xml/fedora.xml.gz": PAKET, "/var/lib/flatpak/appstream/flathub/x86_64/active/appstream.xml.gz": FLATPAK}


class SSH:
    def __init__(self, falsch=False):
        self.dateien = {p: gzip.compress(t.encode()) for p, t in PFADE.items()}
        self.geholt, self.falsch = 0, falsch

    def ausfuehren(self, server, skript, zeit):
        return "laden\tgnome-software\n" + "".join(
            f"datei\t{hashlib.sha256(d).hexdigest()}\t{len(d)}\t{p}\n" for p, d in self.dateien.items())

    def holen(self, server, skript, grenze, zeit=300):
        self.geholt += 1
        if self.falsch:
            return b"etwas anderes"
        for p, d in self.dateien.items():
            if p in skript:
                return d
        puffer = io.BytesIO()
        with tarfile.open(fileobj=puffer, mode="w") as tar:
            for name in ("usr/share/swcatalog/icons/fedora/64x64/malen.png", "../../boese"):
                m = tarfile.TarInfo(name)
                m.size = 3
                tar.addfile(m, io.BytesIO(b"PNG"))
        return puffer.getvalue()


class Appkatalog(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.ordner = Path(ordner.name)
        for p in (patch.object(appkatalog, "LAGER", self.ordner / "katalog"), patch.object(appkatalog, "sprache", lambda: "de")):
            p.start()
            self.addCleanup(p.stop)

    def test_laden_und_zusammenfuehren(self):
        ssh = SSH()
        k = appkatalog.laden(ssh, None, "dnf", "Fedora Linux")
        self.assertEqual([a.name for a in k.apps], ["Malen", "Spiel"])
        self.assertEqual(k.laden, "GNOME Software")
        malen, spiel = k.apps
        self.assertEqual([(q.art, q.name, q.remote) for q in malen.quellen], [("dnf", "malen", ""), ("flatpak", "org.x.Malen", "flathub")])
        self.assertEqual([q.name for q in spiel.quellen], ["org.x.Spiel"])      # ein Paketname mit Befehl darin fällt weg
        self.assertEqual((malen.text, malen.alter), ("Eins", 0))
        self.assertEqual(spiel.alter, 14)         # wie in der Tabelle von AppStream
        self.assertEqual([a.name for a in k.suche("mal")], ["Malen"])
        self.assertNotIn(spiel, k.fuer_kinder())
        self.assertEqual(ssh.geholt, 2)
        appkatalog.laden(ssh, None, "dnf", "Fedora Linux")
        self.assertEqual(ssh.geholt, 2)         # beim zweiten Mal kommt nichts mehr übers Netz

    def test_falscher_inhalt(self):
        with self.assertRaises(appkatalog.Fehler):
            appkatalog.laden(SSH(falsch=True), None, "dnf", "Fedora Linux")

    def test_symbole(self):
        k = appkatalog.laden(SSH(), None, "dnf", "Fedora Linux")
        da = appkatalog.symbole_holen(SSH(), None, k.apps)
        self.assertEqual(list(da), [k.apps[0].kennung])
        self.assertEqual(da[k.apps[0].kennung].read_bytes(), b"PNG")
        self.assertFalse(list(self.ordner.rglob("boese")))

    def test_nur_https(self):
        with self.assertRaises(ValueError):
            appkatalog.bild_holen("http://example.org/a.png")

    def test_bereiche_uebersetzt(self):
        self.assertFalse([b[1] for b in appkatalog.BEREICHE if b[1] not in i18n.EN])


if __name__ == "__main__":
    unittest.main()
