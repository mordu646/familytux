import base64
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from familytux import namen, unterwegs
from familytux.unterwegs import AUS, DIREKT, SERVER, Unterwegs
from familytux.verbindung import SSH, Fehler, Server

M, S, K = ("M" * 43 + "=", "S" * 43 + "=", "K" * 43 + "=")
LEO = Server("Leo", "leo.local", "familytux", 0, "x")
TREFF = Server("Dein Server", "vps", "ubuntu")
# Spielt tunnel.sh an diesem Gerät: meldet den Schlüssel und nimmt die Angaben, solange sie mit "ende" aufhören
MASTER = ("sh", "-c", 'if [ "$1" = abbauen ]; then echo @@bereit; read -r z; echo @@weg; exit; fi; echo "@@schluessel ' + M + '"; cat > "$0"; '
          'if [ "$(tail -n 1 "$0")" = ende ]; then echo @@fertig; else echo "@@fehler abbruch"; fi')


class FalschesSSH:
    def __init__(self, aus=()):
        self.aus, self.rief = set(aus), []

    def hostname(self, server):
        return {"vps": "vps.example.org", "nas": "192.168.1.5"}[server.adresse]

    def braucht_passwort(self, _server):
        return False

    def ausfuehren(self, server, skript, zeit=0):
        if server.adresse in self.aus:
            raise Fehler("weg", "offline")
        letzte = skript[skript.rindex("case ${1:-}"):]
        self.rief.append((server.adresse, next(w for w in ("einrichten", "vorbereiten", "abschied", "erneuern", "lage", "weg") if f"' {w} " in letzte), skript))
        return f"@@schluessel {S if server.adresse == 'vps' else K}\n@@fertig\n"


class Basis(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.ordner = Path(d.name)
        self.datei, self.angaben = self.ordner / "unterwegs.json", self.ordner / "master"
        self.ssh = FalschesSSH()
        self.u = self.neu()

    def neu(self):
        return Unterwegs(self.datei, (*MASTER, str(self.angaben)))


class Einrichten(Basis):
    def test_ueber_server(self):
        self.assertEqual(self.u.weg(), AUS)
        self.assertEqual(self.u.adresse(LEO), "")
        self.u.ueber_server(self.ssh, TREFF)
        self.assertEqual(self.u.weg(), SERVER)
        self.assertIn(f"gegen {S} {self.u.d['netz']}.0/24 vps.example.org 51820 0", self.angaben.read_text())
        self.assertTrue(self.u.fehlt(LEO))
        self.u.pc_dazu(self.ssh, LEO)
        self.assertFalse(self.u.fehlt(LEO))
        self.assertEqual(self.u.adresse(LEO), self.u.d["netz"] + ".3")
        # erst kennt der Server den PC, dann ruft der PC an
        self.assertEqual([r[:2] for r in self.ssh.rief[1:]], [("leo.local", "vorbereiten"), ("vps", "einrichten"), ("leo.local", "einrichten")])
        self.assertIn(f"gegen {K} {self.u.d['netz']}.3/32 - 0 22", self.u.fuer_server())
        self.assertEqual(self.neu().adresse(LEO), self.u.adresse(LEO))

    def test_nur_gekoppelte(self):
        self.u.ueber_server(self.ssh, TREFF)
        self.assertFalse(self.u.fehlt(Server("NAS", "nas", "nic")))

    def test_abgelehnt_aendert_nichts(self):
        u = Unterwegs(self.datei, ("false",))
        with self.assertRaises(Fehler) as f:
            u.ueber_server(self.ssh, TREFF)
        self.assertEqual(f.exception.art, "abgelehnt")
        self.assertEqual((u.weg(), self.ssh.rief, self.datei.exists()), (AUS, [], False))

    def test_server_nicht_da(self):
        self.ssh.aus.add("vps")
        with self.assertRaises(Fehler):
            self.u.ueber_server(self.ssh, TREFF)
        self.assertEqual(self.u.d, {})
        self.assertNotIn("ende", self.angaben.read_text())

    def test_adresse_von_zuhause(self):
        with self.assertRaises(Fehler):
            self.u.ueber_server(self.ssh, Server("x", "nas"))

    def test_anderer_server(self):
        self.u.ueber_server(self.ssh, TREFF)
        self.u.pc_dazu(self.ssh, LEO)
        with mock.patch.object(self.ssh, "hostname", lambda _s: "neu.example.org"):
            self.u.ueber_server(self.ssh, TREFF)
        self.assertTrue(self.u.fehlt(LEO))

    def test_kaputte_datei(self):
        for t in ("", "[]", "{}", '{"netz": "1; rm"}', '{"weg": "server"}'):
            self.datei.write_text(t)
            self.assertEqual(self.neu().weg(), AUS, t)


class Abbauen(Basis):
    def test_aus(self):
        self.u.ueber_server(self.ssh, TREFF)
        mia = Server("Mia", "mia.local", "familytux")
        self.u.pc_dazu(self.ssh, LEO)
        self.u.pc_dazu(self.ssh, mia)
        self.ssh.aus.add("mia.local")
        with mock.patch.object(self.u, "hier_an", lambda: True):
            self.assertEqual(self.u.ausschalten(self.ssh, [LEO, mia]), ["Mia"])
        self.assertEqual((self.u.weg(), self.u.adresse(LEO)), (AUS, ""))
        self.assertTrue(self.u.uebrig(mia))
        self.ssh.aus.clear()
        self.u.aufraeumen(self.ssh, mia)
        self.assertFalse(self.u.uebrig(mia))

    def test_entkoppelt_und_umgezogen(self):
        self.u.ueber_server(self.ssh, TREFF)
        self.u.pc_dazu(self.ssh, LEO)
        ip, neu = self.u.adresse(LEO), Server("Leo", "192.168.1.9", "familytux")
        self.u.umziehen(LEO, neu)
        self.assertEqual((self.u.adresse(neu), self.u.adresse(LEO)), (ip, ""))
        self.u.pc_weg(self.ssh, neu)
        self.assertEqual(json.loads(self.datei.read_text())["pcs"], {})
        self.assertNotIn(K, self.u.fuer_server())


def dns(**k):
    return {"art": "dynv6", "url": namen.ANBIETER["dynv6"][2], "nutzer": "", "geheim": "a&b", "namen": {"": "papa.example.org", "leo.local:0": "leo.example.org"}} | k


class Direkt(Basis):
    def test_eine_frage_fuer_alle(self):
        mia = Server("Mia", "mia.local", "familytux")
        offen = self.u.direkt(self.ssh, dns(), [LEO, mia])
        self.assertEqual(list(offen), ["Mia"])          # für sie gibt es noch keinen Namen
        self.assertEqual(self.u.weg(), DIREKT)
        hier = self.angaben.read_text()
        self.assertIn("name papa.example.org\nurl https://dynv6.com/api/update?zone=papa.example.org&token=a%26b&ipv4={ip4}&ipv6={ip6}\n", hier)
        self.assertIn(f"gegen {K} {self.u.d['netz']}.3/32 leo.example.org 51823 0", hier)
        self.assertIn(f"gegen {M} {self.u.d['netz']}.2/32 papa.example.org 51820 0", self.ssh.rief[-1][2])
        self.assertEqual(self.u.adresse(LEO), self.u.d["netz"] + ".3")
        self.assertEqual(self.datei.stat().st_mode & 0o777, 0o600)

    def test_spaeter_dazu(self):
        self.u.direkt(self.ssh, dns())
        self.assertTrue(self.u.fehlt(LEO))
        self.u.pc_dazu(self.ssh, LEO)
        # Der PC ist fertig, aber dieses Gerät braucht dafür noch einmal das Passwort
        self.assertEqual((self.u.fehlt(LEO), self.u.nicht_hier(LEO), self.u.adresse(LEO)), (False, True, ""))
        self.u.nachziehen()
        self.assertEqual((self.u.nicht_hier(LEO), self.u.adresse(LEO)), (False, self.u.d["netz"] + ".3"))

    def test_neues_skript(self):
        """Nach einem Update bekommt der PC das neue Skript, und der Tunnel dorthin gilt dabei weiter."""
        self.u.direkt(self.ssh, dns(), [LEO])
        self.assertFalse(self.u.veraltet(LEO))
        del self.u.d["pcs"][self.u._wer(LEO)]["skript"]     # so steht es von 0.23.5 da
        self.assertTrue(self.u.veraltet(LEO))
        self.assertTrue(self.u.adresse(LEO))
        self.u.erneuern(self.ssh, LEO)
        self.assertEqual(self.ssh.rief[-1][:2], ("leo.local", "erneuern"))
        self.assertFalse(self.neu().veraltet(LEO))

    def test_hin_und_her(self):
        self.u.ueber_server(self.ssh, TREFF)
        self.u.pc_dazu(self.ssh, LEO)
        self.u.direkt(self.ssh, dns(), [LEO])
        self.assertEqual(self.ssh.rief[-1][:2], ("vps", "weg"))
        self.assertTrue(self.u.adresse(LEO))
        self.u.ueber_server(self.ssh, TREFF)
        self.assertEqual((self.u.weg(), self.u.fehlt(LEO)), (SERVER, True))
        self.assertNotIn("dns", self.u.d)

    def test_abgelehnt(self):
        with self.assertRaises(Fehler):
            Unterwegs(self.datei, ("false",)).direkt(self.ssh, dns(), [LEO])
        self.assertEqual((self.ssh.rief, self.datei.exists()), ([], False))

    def test_geht_hier_schief(self):
        u = Unterwegs(self.datei, ("sh", "-c", f'echo "@@schluessel {M}"; cat >/dev/null; echo "@@fehler tunnel"'))
        with self.assertRaises(Fehler):
            u.direkt(self.ssh, dns(), [LEO])
        self.assertEqual((u.weg(), self.ssh.rief[-1][:2]), (AUS, ("leo.local", "abschied")))

    def test_desec(self):
        d = dns(art=namen.DESEC, url=namen.ANBIETER[namen.DESEC][2], domain="ft-1.dedyn.io", namen={})
        self.u.direkt(self.ssh, d, [LEO])
        self.assertEqual(self.u.d["dns"]["namen"], {"": "ft2.ft-1.dedyn.io", "leo.local:0": "ft3.ft-1.dedyn.io"})
        with mock.patch.object(namen, "vergessen") as v:
            self.u.ausschalten(self.ssh, [LEO])
        v.assert_called_once()

    def test_umziehen(self):
        self.u.direkt(self.ssh, dns(), [LEO])
        neu = Server("Leo", "192.168.1.9", "familytux")
        self.u.umziehen(LEO, neu)
        self.assertEqual(self.u.name(neu), "leo.example.org")


class Namen(unittest.TestCase):
    def test_fremde_url(self):
        for ein, url, mehr in (
                (" dyn.example.org ", "https://dyn.example.org/nic/update?hostname={name}&myip={ip}", {}),
                ("https://a.de/u?h=x&domain=<domain>&p=<pass>&i=<ipaddr>&6=<ip6addr>&l=<ip6lanprefix>", "https://a.de/u?h=x&domain={name}&p={geheim}&i={ip4}&6={ip6}", {}),
                # No-IP nennt Benutzer und Passwort in der Adresse, und die noch mit http
                ("http://nic:ge%40heim@dynupdate.no-ip.com/nic/update?hostname=leo.ddns.net&myip=1.2.3.4", "https://dynupdate.no-ip.com/nic/update?hostname={name}&myip={ip}",
                 {"nutzer": "nic", "geheim": "ge@heim", "endung": "ddns.net"}),
                # Dynu für die FritzBox
                ("https://api.dynu.com/nic/update?hostname=<domain>&myip=<ipaddr>&myipv6=<ip6addr>&password=<pass>", "https://api.dynu.com/nic/update?hostname={name}&myip={ip4}&myipv6={ip6}&password={geheim}", {}),
                ("curl \"https://dyn.example.org/up?token=abc&amp;host=leo.example.org&ip=\"", "https://dyn.example.org/up?token={geheim}&host={name}&ip={ip}", {"geheim": "abc", "endung": "example.org"}),
                ("update.dedyn.io", namen.ANBIETER[namen.DESEC][2], {})):
            r = namen.einlesen(ein)
            self.assertEqual(r, {"art": namen.ANDERER, "url": url, "nutzer": "", "geheim": "", "endung": ""} | mehr, ein)
        for t in ("https://a.de/?q=abc&ipv4=<ipaddr>", "https://a.de/{name}\\"):
            with self.assertRaises(ValueError, msg=t):
                namen.einlesen(t)

    def test_bekannte_url(self):
        """Was es bei den Anbietern zum Kopieren gibt, und was FamilyTux daraus macht"""
        for t, art, geheim, endung in (
                ("https://ddnss.de/upd.php?key=abc123&host=a2251.ddnss.eu", "ddnss", "abc123", "ddnss.eu"),
                ("https://www.ddnss.de/upd.php?key=abc123&host=all", "ddnss", "abc123", ""),
                ("https://dynv6.com/api/update?zone=leo.dynv6.net&token=T_1&ipv4=auto", "dynv6", "T_1", "dynv6.net"),
                ("http://dynv6.com/api/update?hostname=<domain>&token=<username>&ipv4=<ipaddr>", "dynv6", "", ""),
                ('echo url="https://www.duckdns.org/update?domains=leo&token=a7c4-d0&ip=" | curl -k -K -', "duckdns", "a7c4-d0", ""),
                ("https://duckdns.org/update/leo/a7c4-d0", "duckdns", "a7c4-d0", ""),
                ("https://ipv64.net/nic/update?key=K9&domain=leo.ipv64.net", "ipv64", "K9", "ipv64.net"),
                ("https://ipv4.ipv64.net/nic/update?key=K9&ip=<ipaddr>&ip6=<ip6addr>", "ipv64", "K9", ""),
                ("https://<username>:<passwd>@dyndns.strato.com/nic/update?hostname=<domain>&myip=<ipaddr>,<ip6addr>", "strato", "", ""),
                ("https://update.spdyn.de/nic/update?hostname=<domain>&myip=<ipaddr>", "spdyn", "", "")):
            self.assertTrue(namen.ist_url(t))
            r = namen.einlesen(t)
            self.assertEqual((r["art"], r["geheim"], r["endung"]), (art, geheim, endung), t)
        for t, endung in (("abc123&host=a2251.ddnss.de", "ddnss.de"), ("key=abc123", ""), ("key=abc123&host=all", "")):
            r = namen.einlesen(t, "ddnss")
            self.assertEqual((namen.ist_url(t), r["art"], r["geheim"], r["endung"]), (True, "ddnss", "abc123", endung), t)
        for t in ("abc123", "a&b", "x=y", ""):
            self.assertFalse(namen.ist_url(t), t)

    def test_urteil(self):
        s = unterwegs.SKRIPT.read_text()
        fkt = s[s.index("urteil() {"):s.index("# Direkter Weg: Dem DNS")]
        seite = "<html><head><title>DDNSS</title></head>\n<body disabled><p>{}</p></body></html>"
        for code, text, stand in (
                (200, "good 1.2.3.4", "gut"), (200, "OK", "gut"), (200, "addresses updated", "gut"), (200, seite.format('"Updated 1 hostname."'), "gut"),
                (200, "badauth", "abgelehnt"), (200, seite.format("nohost"), "abgelehnt"), (200, "KO", "abgelehnt"), (200, "!donator", "abgelehnt"), (401, "", "abgelehnt"),
                (200, "ucount", "limit"), (200, "911", "spaeter"), (503, "x", "spaeter"), (429, "", "spaeter"), ("000", "", "spaeter")):
            p = subprocess.run(["sh", "-c", fkt + 'urteil "$1" "$2"', "sh", str(code), text], capture_output=True, text=True)
            self.assertEqual(p.stdout.strip(), stand, (code, text))

    def test_voll(self):
        for n, e, soll in (("a2251", "ddnss.de", "a2251.ddnss.de"), (" A2251. ", ".ddnss.de", "a2251.ddnss.de"), ("leo.ddnss.eu", "ddnss.de", "leo.ddnss.eu"), ("", "ddnss.de", "")):
            self.assertEqual(namen.voll(n, e), soll)
        for n, e in (("a2251", ""), ("le o", "ddnss.de"), ("größe", "ddnss.de")):
            with self.assertRaises(ValueError):
                namen.voll(n, e)

    def test_ddnss(self):
        d = dns(url=namen.ANBIETER["ddnss"][2], geheim="abc")
        self.assertEqual(namen.angaben(d, "leo.ddnss.de"), ["name leo.ddnss.de", "url https://ddnss.de/upd.php?key=abc&host=leo.ddnss.de&ip={ip4}&ip6={ip6}"])

    def test_zugang(self):
        d = dns(url=namen.ANBIETER["spdyn"][2], geheim='x"y')
        self.assertEqual(namen.angaben(d, "leo.spdns.org")[2], "zugang bGVvLnNwZG5zLm9yZzp4Ink=")      # leo.spdns.org:x"y
        d = dns(url=namen.ANBIETER["spdyn"][2], geheim="", je={"leo.spdns.de": "t1", "papa.spdns.de": "t2"})
        self.assertEqual([namen.angaben(d, n)[2] for n in d["je"]], ["zugang " + base64.b64encode(t).decode() for t in (b"leo.spdns.de:t1", b"papa.spdns.de:t2")])
        self.assertIn("domains=leo&", namen.angaben(dns(url=namen.ANBIETER["duckdns"][2]), "leo.duckdns.org")[1])


class Stille(unittest.TestCase):
    def test_lebenszeichen(self):
        """Was ankommt, zählt. Ein frischer Handschlag ohne Verkehr danach ist keine Verbindung."""
        t = unterwegs.SKRIPT.read_text()
        teil = t[t.index("horchen() {"):t.index("# Beim direkten Weg klopfen beide")]
        with tempfile.TemporaryDirectory() as d:
            def stille(hand, rein, uhr):
                zeile = "\t".join((K, "(none)", "x:1", "10.1.1.3/32", str(hand), str(rein), "5", "25"))
                skript = f'k=familytux; horch="{d}/horch"; date() {{ echo {uhr}; }}; wg() {{ printf "kopf\\n%s\\n" "{zeile}"; }}\n{teil}\nhorchen; stille {K}'
                return int(subprocess.run(["sh", "-c", skript], capture_output=True, text=True, check=True).stdout)
            self.assertEqual(stille(0, 0, 1000), 1000)      # noch nie
            self.assertEqual(stille(1010, 148, 1030), 0)
            self.assertEqual(stille(1010, 212, 1060), 0)
            self.assertEqual(stille(1010, 212, 1090), 30)
            self.assertEqual(stille(1010, 212, 1120), 60)
            self.assertEqual(stille(1130, 92, 1150), 0)     # wieder da, der Zähler fing neu an
        with tempfile.TemporaryDirectory() as d:            # beim ersten Mal zählt der Handschlag
            self.assertEqual(stille(900, 5000, 1000), 100)


def stueck(von, bis):
    t = unterwegs.SKRIPT.read_text()
    return t[t.index(von):t.index(bis)]


def sh(skript):
    return subprocess.run(["sh", "-c", skript], capture_output=True, text=True).stdout.strip()


class Port(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.py = Path(d.name) / "port.py"
        self.py.write_text(stueck("import hashlib, ipaddress", "\nPY\n") + "\n")

    def test_gegenstelle(self):
        """Wohin geklopft wird, je nachdem, was beim DNS-Anbieter steht"""
        teil = stueck("treffpunkt() {", "# Kommt WireGuard mit bloßem")
        for v6, sekunde, route, soll in (
                ("64:ff9b::cb00:7102", 0, "default", "203.0.113.2 51823"),      # hat das Mobilfunknetz aus der IPv4-Adresse gebaut
                ("2001:db8::5", 0, "default", "2001:db8::5 51823"),
                ("2001:db8::5", 30, "default", "203.0.113.2 51823"),
                ("2001:db8::5", 0, "", "203.0.113.2 51823"),                    # hier gibt es kein IPv6
                ("100::f000:b813", 0, "default", "203.0.113.2 47123"),
                ("100::f3fe:1", 0, "default", "203.0.113.2 51823")):
            s = f'o=/gibtsnicht; ip() {{ echo {route}; }}; date() {{ echo {sekunde}; }}; python3() {{ echo {v6}; }}; getent() {{ echo 203.0.113.2; }}\n{teil}\ntreffpunkt x 51823'
            self.assertEqual(sh(s), soll)
        s = f'o=/gibtsnicht; python3() {{ echo 100::f00f:1; }}; getent() {{ echo 203.0.113.2; }}\n{teil}\nnachschlagen x; echo "$hat6 $art"'
        self.assertEqual(sh(s), "ja wechselt")

    def test_eintrag(self):
        """Der Port kommt nur dann zum DNS-Anbieter, wenn es ohne ihn nicht geht."""
        teil = stueck("eintragen() {", "# Wann hat sich wer zuletzt gemeldet")
        for nat, ip6, hat6, ohne, soll in (
                ("bleibt", "", "", 0, "100::f00c:ca6c"), ("bleibt", "2001:db8::1", "", 0, "2001:db8::1"), ("unklar", "", "", 0, "100::f00c:ca6c"),
                ("fest-47123", "", "", 0, "100::f00c:b813"), ("wechselt", "", "", 0, "100::f00e:1"),
                ("wechselt", "2001:db8::1", "", 0, "100::f00f:1"), ("fest-47123", "2001:db8::1", "ja", 0, "2001:db8::1"),
                ("fest-47123", "", "", 999000, "")):
            s = (f'nat={nat}; ip4=203.0.113.1; ip6={ip6}; zaehler=3; ohnemarke={ohne}; date() {{ echo 1000000; }}; wert() {{ echo 51820; }}; gegen() {{ echo "S w host 1 2"; }}; '
                 f'nachschlagen() {{ v4=1; hat6={hat6}; }}\n{teil}\neintragen')
            self.assertEqual(sh(s), soll)
            if soll.startswith("100::"):        # die App liest dasselbe
                with mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", (x, 0)) for x in ("203.0.113.1", soll)]):
                    self.assertEqual(unterwegs._adressen("x")[1:], (bool(ip6), nat == "wechselt"))

    def test_gebaute_adresse(self):
        for v6, soll in (("64:ff9b::cb00:7102", False), ("2001:db8::5", True)):
            with mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", (x, 0)) for x in ("203.0.113.2", v6)]):
                self.assertEqual(unterwegs._adressen("x")[1:], (soll, False))

    def test_lage(self):
        u = Unterwegs(Path(self.py).with_name("u.json"))
        u.d = {"weg": DIREKT, "netz": "10.1.1", "pcs": {u._wer(LEO): {"nr": 3, "schluessel": K, "fertig": True, "name": "leo.example.org", "skript": unterwegs._skript_stand()}}}
        lage = self.py.with_name("lage")
        for nat, v6, erwartet in (("unklar", (), {"udp"}), ("wechselt", ("100::f002:1",), {"port"}), ("wechselt", (), set()), ("bleibt", (), set())):
            lage.write_text(f"@@tunnel an\n@@gegen {K} - 0 0\n@@dns gut\n@@nat {nat}\n")
            with mock.patch.object(unterwegs, "LAGE", lage), mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", (x, 0)) for x in ("203.0.113.2", *v6)]):
                r = u._pruefen_direkt([LEO])
            self.assertEqual(set(r["geht_nicht"].values()), erwartet)
            self.assertEqual(bool(r["suche"]), nat == "wechselt" and not v6)

    def test_versuch(self):
        u = Unterwegs(Path(self.py).with_name("u.json"))
        u.d = {"weg": DIREKT, "netz": "10.1.1", "pcs": {u._wer(LEO): {"nr": 3, "schluessel": K, "fertig": True, "name": "leo.example.org"}}}
        lage, jetzt = self.py.with_name("lage"), int(unterwegs.time.time())
        with mock.patch.object(unterwegs, "LAGE", lage):
            self.assertIsNone(u.versuch(LEO))
            for zeile, soll in ((f"{K} {jetzt - 185} 7 festbleibt", (3, 7, False)), (f"{K} {jetzt} 1 bleibtwechselt", (0, 1, True)), (f"{K} {jetzt} 0 festbleibt", None), (K, None)):
                lage.write_text(f"@@tunnel an\n@@suche {zeile}\n")
                self.assertEqual(u.versuch(LEO), soll)

    def test_reicht_nicht(self):
        teil, p = stueck("reicht_nicht() {", "suchen() {"), self.py.with_name("suche")
        for zeilen, soll in (("S x 1000 3 festbleibt", "ja"), ("S x 1030 3 festbleibt", "nein"), ("S x 1000 2 festbleibt", "nein"), ("S x 1000 9 wechseltbleibt", "nein"),
                             ("S x 1000 3 festbleibt\nT x 1000 3 festwechselt", "nein")):
            p.write_text(zeilen + "\n")
            self.assertEqual(sh(f"suche={p}; date() {{ echo 1080; }}\n{teil}\nreicht_nicht && echo ja || echo nein"), soll)

    def test_notiz(self):
        teil = stueck("notiz() {", "protokoll() {")
        p = self.py.with_name("protokoll")
        sh(f"proto={p}\n{teil}\nnotiz eins; notiz eins; notiz zwei")
        self.assertEqual([z.split()[1] for z in p.read_text().splitlines()], ["eins", "zwei"])

    def test_python_teil(self):
        compile(self.py.read_text(), "port.py", "exec")


class Weg(unittest.TestCase):
    def setUp(self):
        self.ssh = SSH()
        self.ssh.tunnel = lambda s: "10.77.5.3" if s is LEO else ""

    def test_zuhause_hat_vorrang(self):
        with mock.patch.object(self.ssh, "_zuhause", lambda _s: True):
            self.assertEqual(self.ssh.weg(LEO, True), "")
            self.assertNotIn("HostName", " ".join(self.ssh.befehl(LEO)))

    def test_durch_den_tunnel(self):
        with mock.patch.object(self.ssh, "_zuhause", lambda _s: False):
            self.assertEqual(self.ssh.weg(LEO, True), "10.77.5.3")
        b = self.ssh.befehl(LEO)
        self.assertIn("HostName=10.77.5.3", b)
        self.assertIn("HostKeyAlias=leo.local", b)
        self.assertEqual(b[-2:], ["leo.local", "sh -s"])

    def test_ohne_tunnel_wird_nicht_gesucht(self):
        with mock.patch.object(self.ssh, "_zuhause", side_effect=AssertionError):
            self.assertEqual(self.ssh.weg(TREFF, True), "")

    def test_fremdes_geraet_unter_derselben_adresse(self):
        mein, fremd = "AAAAC3NzaC1lZDI1NTE5AAAAImein", "AAAAC3NzaC1lZDI1NTE5AAAAIfremd"
        for da, erwartet in ((mein, True), (fremd, False)):
            antworten = [mock.Mock(stdout=f"# leo SSH-2.0\nleo.local ssh-ed25519 {da}\n"), mock.Mock(stdout=f"# Host leo.local found: line 1\nleo.local ssh-ed25519 {mein}\n")]
            with mock.patch("familytux.verbindung.subprocess.run", side_effect=antworten):
                self.assertEqual(self.ssh._zuhause(LEO), erwartet)


if __name__ == "__main__":
    unittest.main()
