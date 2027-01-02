"""Der Weg zu den PCs, wenn sie nicht im selben Netz sind. Ohne GTK.

Ein WireGuard-Tunnel, durch den nur FamilyTux läuft. Was auf den einzelnen Seiten geschieht, steht in tunnel.sh. Hier steht, wer dazugehört und
in welcher Reihenfolge eingerichtet wird. Die geheimen Schlüssel bleiben auf den PCs, hier liegen nur die öffentlichen.
"""
import hashlib
import ipaddress
import json
import re
import secrets
import shlex
import socket
import subprocess
import threading
import time
from pathlib import Path

from . import namen
from .i18n import tr
from .pfade import ORDNER
from .skripte import _ROOT
from .verbindung import Fehler, Server

DATEI = ORDNER / "unterwegs.json"
SKRIPT = Path(__file__).resolve().with_name("tunnel.sh")
AUS, SERVER, DIREKT = "aus", "server", "direkt"
PORT = 51820
KONTO = "familytux"         # nur gekoppelte PCs, siehe einrichten.sh
GERAET = Path("/sys/class/net/familytux")
MARKE = ipaddress.ip_network("100::/64")     # darin steckt der Port, siehe nachschlagen() in tunnel.sh
LAGE = Path("/run/familytux-tunnel.lage")     # schreibt tunnel.sh alle 30 Sekunden
PROTOKOLL = Path("/run/familytux-tunnel.protokoll")     # jeder Versuch beim direkten Weg, ohne Adressen und Schlüssel
WG = r"[A-Za-z0-9+/]{43}="


def _fehler(text):
    """Aus der Ausgabe von tunnel.sh. None, wenn alles gut ging"""
    m = re.search(r"^@@fehler (\w+)", text, re.M)
    return m and Fehler({
        "laden": tr("WireGuard ließ sich dort nicht installieren. Hat das Gerät Internet?"),
        "tunnel": tr("Der Tunnel ließ sich dort nicht starten. Vielleicht fehlt dem Kernel WireGuard."),
        "vergeben": tr("Dieser PC hat schon einen Tunnel zu jemand anderem, der ihn betreut. Der bleibt."),
        "abbruch": tr("Die Einrichtung wurde abgebrochen. Hier ist alles wie vorher."),
    }.get(m[1]) or tr("Der Tunnel ließ sich dort nicht einrichten."))


def _schluessel(text):
    f = _fehler(text)
    m = re.search(rf"^@@schluessel ({WG})$", text, re.M)
    if f or not m:
        raise f or Fehler(tr("Der Tunnel ließ sich dort nicht einrichten."))
    return m[1]


def _ueber_ssh(ssh, server, befehl, eingabe="", zeit=300):
    """Bringt tunnel.sh als root auf den PC und ruft es dort auf."""
    holen = 'd=$(mktemp -d) && printf %s "$1" > "$d/tunnel.sh" && printf %s "$3" | sh "$d/tunnel.sh" "$2"; rc=$?; rm -rf "$d"; exit $rc'
    try:
        text = ssh.ausfuehren(server, _ROOT + f"als_root sh -c {shlex.quote(holen)} sh {shlex.quote(SKRIPT.read_text())} {befehl} {shlex.quote(eingabe)} || [ $? = 1 ]\n", zeit)
        if "@@" not in text:        # so weit kam das Skript gar nicht
            raise Fehler(tr("Dafür fehlen dem Benutzer die Rechte. Mehr dazu steht in der Anleitung (F1) unter „Rechte auf den PCs“."), "sudo")
        return text
    except Fehler as f:
        if f.art == "sonst":
            raise Fehler(f"{server.name}: {f}") from None
        raise

FRISCH = 100         # Sekunden. Beim direkten Weg melden sich beide Seiten alle 25, und nachgesehen wird alle 30.


def wie_lange(minuten):
    return tr("weniger als einer Minute") if not minuten else tr("einer Minute") if minuten == 1 else tr("{} Minuten").format(minuten) if minuten < 120 else tr("{} Stunden").format(minuten // 60)


def _skript_stand():
    return hashlib.sha256(SKRIPT.read_bytes()).hexdigest()[:16]


def _hier(art, ziel):
    """Unter welcher Adresse spricht dieses Gerät gerade mit dem Internet? Verschickt wird dabei nichts."""
    with socket.socket(art, socket.SOCK_DGRAM) as s:
        try:
            s.connect((ziel, 9))
            return s.getsockname()[0]
        except OSError:
            return ""


def _adressen(name):
    """(IPv4, hat IPv6, Port wechselt je Ziel). Was ein Mobilfunknetz aus der IPv4-Adresse gebaut hat (DNS64), zählt nicht als IPv6."""
    try:
        alle = {ipaddress.ip_address(a[4][0].split("%")[0]) for a in socket.getaddrinfo(name, None, type=socket.SOCK_DGRAM)}
    except (OSError, UnicodeError):
        alle = set()
    v4 = {a for a in alle if a.version == 4}
    v6 = {a for a in alle if a.version == 6 and a.packed[-4:] not in {b.packed for b in v4}}
    zeichen = next((a.packed[13] for a in v6 if a in MARKE), 0)
    return v4, bool(zeichen & 1 or v6 and not any(a in MARKE for a in v6)), bool(zeichen & 2)


def _privat(host):
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False


class Unterwegs:
    desec = staticmethod(namen.desec)       # für die Demo austauschbar

    def __init__(self, datei=DATEI, als_root=("pkexec", str(SKRIPT))):
        self.datei, self.als_root = datei, list(als_root)
        self._schloss = threading.RLock()       # es richtet immer nur einer ein
        try:
            self.d = json.loads(datei.read_text()) if datei else {}
            if not isinstance(self.d, dict) or self.d and not re.fullmatch(r"10\.\d{1,3}\.\d{1,3}", self.d["netz"]):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError):
            self.d = {}

    # --- was gilt ---
    def weg(self):
        return self.d.get("weg", AUS)

    def server(self):
        s = self.d.get("server")
        return Server(tr("Dein Server"), *s) if s else None

    @staticmethod
    def _wer(server):
        return f"{server.adresse}:{server.port}"

    @staticmethod
    def geht(server):
        return server.benutzer == KONTO

    def adresse(self, server):
        """Die Adresse des PCs im Tunnel, leer ohne Tunnel dorthin"""
        pc = self.d.get("pcs", {}).get(self._wer(server))
        if not pc or not pc.get("fertig") or self.weg() == AUS or self.weg() == DIREKT and pc["schluessel"] not in self.d.get("hier", []):
            return ""
        return self._ip(pc["nr"])

    def hier_an(self):
        """Steht der Tunnel an diesem Gerät? Nach einem Umzug zum Beispiel noch nicht."""
        return GERAET.exists()

    def _sichern(self):
        if self.datei:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            neu = self.datei.with_suffix(".neu")
            neu.unlink(missing_ok=True)
            neu.touch(0o600)        # darin steht vielleicht das Token vom DNS-Anbieter
            neu.write_text(json.dumps(self.d, indent=2, ensure_ascii=False) + "\n")
            neu.replace(self.datei)

    # --- Angaben für tunnel.sh ---
    def _ip(self, nr):
        return f"{self.d['netz']}.{nr}"

    def _kopf(self, rolle, nr, port=0):
        return [f"rolle {rolle}", f"ip {self._ip(nr)}", f"netz {self.d['netz']}.0/24", f"master {self._ip(2)}", f"port {port}"]

    def fuer_server(self):
        z = self._kopf("server", 1, self.d["port"]) + [f"gegen {self.d['master']} {self._ip(2)}/32 - 0 0"]
        z += [f"gegen {p['schluessel']} {self._ip(p['nr'])}/32 - 0 {p['ssh']}" for p in self.d["pcs"].values()]
        return "\n".join(z + ["ende", ""])

    def _zum_server(self):
        return f"gegen {self.d['serverschluessel']} {self.d['netz']}.0/24 {self.d['host']} {self.d['port']} 0"

    def fuer_master(self):
        if self.weg() != DIREKT:
            return "\n".join(self._kopf("master", 2) + [self._zum_server(), "ende", ""])
        z = self._kopf("master", 2, self.d["port"]) + namen.angaben(self.d["dns"], self.name())
        z += [f"gegen {p['schluessel']} {self._ip(p['nr'])}/32 {p['name']} {self._port(p)} 0" for p in self.d["pcs"].values() if p.get("fertig")]
        return "\n".join(z + ["ende", ""])

    def fuer_pc(self, pc):
        if self.weg() != DIREKT:
            return "\n".join(self._kopf("betreut", pc["nr"]) + [f"ssh {pc['ssh']}", self._zum_server(), "ende", ""])
        return "\n".join(self._kopf("betreut", pc["nr"], self._port(pc)) + [f"ssh {pc['ssh']}", *namen.angaben(self.d["dns"], pc["name"]),
                                                                            f"gegen {self.d['master']} {self._ip(2)}/32 {self.name()} {self.d['port']} 0", "ende", ""])

    def _port(self, pc):
        """Jeder hat seinen eigenen. Stehen zwei Geräte hinter demselben Router, kämen sie sich sonst in die Quere."""
        return (self.d["port"] + pc["nr"] - 1024) % 64512 + 1024

    def name(self, server=None):
        """Der Name eines PCs beim DNS-Anbieter, ohne Angabe der von diesem Gerät. Leer, wenn noch keiner eingetragen ist."""
        dns = self.d.get("dns", {})
        if dns.get("art") == namen.DESEC:
            return f"ft{self.d['pcs'][self._wer(server)]['nr'] if server else 2}.{dns['domain']}"
        return dns.get("namen", {}).get(self._wer(server) if server else "", "")

    def nicht_hier(self, server):
        """Direkter Weg: Der PC ist fertig, aber dieses Gerät kennt ihn noch nicht. Dafür braucht es noch einmal das Passwort."""
        pc = self.d.get("pcs", {}).get(self._wer(server), {})
        return self.weg() == DIREKT and bool(pc.get("fertig")) and not self.adresse(server)

    # --- einrichten ---
    def ueber_server(self, ssh, server, port=PORT, sagen=lambda _t: None):
        """Der Weg über den eigenen Server. Fragt einmal nach dem Passwort für dieses Gerät. Geht etwas schief, gilt weiter das Bisherige."""
        with self._schloss:
            vorher, p = self._anfangen(), None
            try:
                host = ssh.hostname(server)
                if host.endswith(".local") or _privat(host):
                    raise Fehler(tr("Diese Adresse gilt nur zuhause. Trag die ein, unter der dein Server aus dem Internet zu erreichen ist."))
                sagen(tr("Dieses Gerät wird vorbereitet …"))
                p = self._hier_einrichten()
                if self.d.get("host") != host or self.weg() == DIREKT:      # ein anderer Server: Die PCs müssen ihn erst kennenlernen
                    for pc in self.d["pcs"].values():
                        pc["fertig"] = False
                self.d |= {"server": [server.adresse, server.benutzer, server.port, server.schluessel], "host": host, "port": port}
                sagen(tr("Dein Server wird eingerichtet …"))
                self.d["serverschluessel"] = _schluessel(_ueber_ssh(ssh, server, "einrichten", self.fuer_server()))
                sagen(tr("Der Tunnel wird gestartet …"))
                self.d["weg"] = SERVER
                self._hier_fertig(p)
                namen.vergessen(self.d.pop("dns", {}))
                self._sichern()
            except BaseException as f:
                self._zurueck(f, p, vorher)

    def _anfangen(self):
        vorher = json.loads(json.dumps(self.d))
        self.d.setdefault("netz", f"10.{secrets.randbelow(200) + 50}.{secrets.randbelow(254) + 1}")
        self.d.setdefault("pcs", {})
        return vorher

    def _hier_einrichten(self):
        """Fragt nach dem Passwort für dieses Gerät und merkt sich seinen Schlüssel. Der Rest folgt in _hier_fertig."""
        p = subprocess.Popen([*self.als_root, "einrichten"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            zeile = p.stdout.readline()
            if not zeile:
                raise Fehler(tr("Ohne die Erlaubnis für dieses Gerät geht es nicht. Es bleibt alles, wie es war."), "abgelehnt")
            self.d["master"] = _schluessel(zeile)
        except BaseException:
            self._schliessen(p)
            raise
        return p

    def _hier_fertig(self, p):
        rest, _ = p.communicate(self.fuer_master(), timeout=150)
        f = _fehler(rest)
        if f or "@@fertig" not in rest:
            raise f or Fehler(tr("Der Tunnel ließ sich dort nicht einrichten."))
        self.d["hier"] = [pc["schluessel"] for pc in self.d["pcs"].values() if pc.get("fertig")]

    @staticmethod
    def _schliessen(p):
        try:
            p.stdin.close()     # ohne "ende" nimmt tunnel.sh nichts an
        except OSError:
            pass
        p.stdout.close()
        p.wait()

    def _zurueck(self, fehler, p, vorher):
        if p:
            self._schliessen(p)
        self.d = vorher
        if isinstance(fehler, (OSError, subprocess.TimeoutExpired)):
            raise Fehler(tr("Der Tunnel ließ sich dort nicht einrichten.")) from None
        raise fehler

    def direkt(self, ssh, dns, pcs=(), port=PORT, sagen=lambda _t: None):
        """Der Weg ohne Server. pcs: die gekoppelten PCs, die gerade im Heimnetz sind. Für sie reicht die eine Frage nach dem Passwort.
        Liefert, was nicht ging: {Name des Geräts: warum}"""
        with self._schloss:
            vorher, p, fertig, offen = self._anfangen(), None, [], {}
            try:
                sagen(tr("Dieses Gerät wird vorbereitet …"))
                p = self._hier_einrichten()
                for pc in self.d["pcs"].values():
                    pc["fertig"] = False
                self.d |= {"weg": DIREKT, "dns": dns, "port": port}
                for s in pcs:
                    sagen(tr("„{}“ wird eingerichtet …").format(s.name))
                    try:
                        self._pc_direkt(ssh, s)
                        fertig.append(s)
                    except Fehler as f:
                        offen[s.name] = str(f)
                sagen(tr("Der Tunnel wird gestartet …"))
                self._hier_fertig(p)
                self._sichern()
            except BaseException as f:
                for s in fertig:        # Was eben noch ging, kommt beim nächsten Mal von selbst wieder dazu
                    if self._wer(s) in vorher.get("pcs", {}):
                        vorher["pcs"][self._wer(s)]["fertig"] = False
                    else:
                        try:
                            _ueber_ssh(ssh, s, "abschied", zeit=60)
                        except Fehler:
                            pass
                self._zurueck(f, p, vorher)
            if vorher.get("dns", {}).get("geheim") != dns["geheim"]:
                namen.vergessen(vorher.get("dns", {}), dns["namen"].values())
            if vorher.get("weg") == SERVER:
                try:
                    _ueber_ssh(ssh, self.server(), "weg", zeit=60)
                except Fehler as f:
                    offen[tr("Dein Server")] = str(f)
            return offen

    def _pc_direkt(self, ssh, server):
        wer, pcs = self._wer(server), self.d["pcs"]
        pc = (pcs.get(wer) or {"nr": self._frei()}) | {"ssh": server.port or 22, "fertig": False}
        pcs[wer] = pc
        pc["name"] = self.name(server)
        if not pc["name"]:
            raise Fehler(tr("Für diesen PC fehlt noch ein Name beim DNS-Anbieter."))
        if self.d["dns"].get("art") == namen.DESEC:
            self.d["dns"]["namen"] |= {"": self.name(), wer: pc["name"]}
        pc["schluessel"] = _schluessel(_ueber_ssh(ssh, server, "vorbereiten"))
        _schluessel(_ueber_ssh(ssh, server, "einrichten", self.fuer_pc(pc)))
        pc |= {"fertig": True, "skript": _skript_stand()}

    def nachziehen(self, sagen=lambda _t: None):
        """Direkter Weg: Dieses Gerät lernt die PCs kennen, die seit dem letzten Mal dazugekommen sind."""
        with self._schloss:
            vorher, p = self._anfangen(), None
            try:
                sagen(tr("Der Tunnel wird gestartet …"))
                alt = self.d.get("master")
                p = self._hier_einrichten()
                if alt != self.d["master"]:     # nach einem Umzug: Die PCs kennen dieses Gerät noch nicht
                    for pc in self.d["pcs"].values():
                        pc["fertig"] = False
                self._hier_fertig(p)
                self._sichern()
            except BaseException as f:
                self._zurueck(f, p, vorher)

    def _frei(self):
        return next(n for n in range(3, 255) if n not in {p["nr"] for p in self.d["pcs"].values()})

    def pc_dazu(self, ssh, server):
        """Bringt den Tunnel auf einen gekoppelten PC. Er muss dafür gerade erreichbar sein."""
        with self._schloss:
            if self.weg() == AUS or not self.geht(server):
                return
            if self.weg() == DIREKT:
                try:
                    self._pc_direkt(ssh, server)
                finally:
                    self._sichern()
                return
            self._darf(ssh)
            wer, pcs = self._wer(server), self.d["pcs"]
            schluessel = _schluessel(_ueber_ssh(ssh, server, "vorbereiten"))
            pc = pcs.get(wer) or {"nr": self._frei()}
            pcs[wer] = pc | {"schluessel": schluessel, "ssh": server.port or 22, "fertig": False}
            self._sichern()
            # Erst der Server, dann der PC. So kommt er beim ersten Anruf gleich durch.
            _schluessel(_ueber_ssh(ssh, self.server(), "einrichten", self.fuer_server()))
            text = _ueber_ssh(ssh, server, "einrichten", self.fuer_pc(pcs[wer]))
            _schluessel(text)
            pcs[wer] |= {"fertig": True, "skript": _skript_stand()}
            self._sichern()

    def veraltet(self, server):
        """Läuft auf dem PC noch das Skript einer früheren Version von FamilyTux?"""
        pc = self.d.get("pcs", {}).get(self._wer(server), {})
        return self.weg() != AUS and bool(pc.get("fertig")) and pc.get("skript") != _skript_stand()

    def erneuern(self, ssh, server):
        """Bringt das neue Skript auf den PC, auch durch den Tunnel. Schlüssel, Adressen und Verbindung bleiben."""
        with self._schloss:
            text = _ueber_ssh(ssh, server, "erneuern")
            if "@@fertig" not in text:
                _schluessel(text)
            pc = self.d.get("pcs", {}).get(self._wer(server))
            if pc:
                pc["skript"] = _skript_stand()
                self._sichern()

    def _darf(self, ssh):
        if ssh.braucht_passwort(self.server()):
            raise Fehler(tr("Dein Server will für Verwaltungsaufgaben ein Passwort. Öffne „Von unterwegs“ und gib es dort ein."), "sudo")

    def fehlt(self, server):
        return self.weg() != AUS and self.geht(server) and not self.d["pcs"].get(self._wer(server), {}).get("fertig")

    # --- wieder weg ---
    def pc_weg(self, ssh, server):
        """Nach dem Entkoppeln: Auch der Server soll den PC nicht mehr kennen."""
        with self._schloss:
            if self.d.get("pcs", {}).pop(self._wer(server), None):
                self._sichern()
                if self.weg() == SERVER:
                    self._darf(ssh)
                    _schluessel(_ueber_ssh(ssh, self.server(), "einrichten", self.fuer_server()))

    def umziehen(self, alt, neu):
        """Der PC hat im Heimnetz eine andere Adresse bekommen. Im Tunnel bleibt alles."""
        pcs = self.d.get("pcs", {})
        if self._wer(alt) != self._wer(neu) and self._wer(alt) in pcs:
            pcs[self._wer(neu)] = pcs.pop(self._wer(alt))
            dns = self.d.get("dns", {}).get("namen", {})
            if self._wer(alt) in dns:
                dns[self._wer(neu)] = dns.pop(self._wer(alt))
            self._sichern()

    def ausschalten(self, ssh, pcs, sagen=lambda _t: None):
        """Baut den Tunnel überall ab. Liefert die Namen der Geräte, die gerade nicht zu erreichen waren."""
        with self._schloss:
            sagen(tr("Der Tunnel wird abgebaut …"))
            offen, p = [], None
            if self.hier_an():
                p = subprocess.Popen([*self.als_root, "abbauen"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                if p.stdout.readline().strip() != "@@bereit":
                    p.communicate()
                    raise Fehler(tr("Ohne die Erlaubnis für dieses Gerät geht es nicht. Es bleibt alles, wie es war."), "abgelehnt")
            # Dieses Gerät kommt zuletzt dran: Die PCs sind vielleicht nur durch den Tunnel zu erreichen.
            server, kennt = self.server() if self.weg() == SERVER else None, self.d.get("pcs", {})
            for s in pcs:
                if self._wer(s) in kennt:
                    try:
                        _ueber_ssh(ssh, s, "abschied", zeit=60)
                        del kennt[self._wer(s)]
                    except Fehler:
                        kennt[self._wer(s)]["fertig"] = False
                        offen.append(s.name)
            if server:
                try:
                    _ueber_ssh(ssh, server, "weg", zeit=60)
                except Fehler:
                    offen.append(tr("Dein Server"))
            self.d["weg"] = AUS
            if p:
                p.communicate("weg\n", timeout=60)
            namen.vergessen(self.d.pop("dns", {}))
            self._sichern()
            return offen

    def aufraeumen(self, ssh, server):
        """Der PC war beim Ausschalten nicht da und hat seinen Tunnel noch."""
        with self._schloss:
            if self.weg() == AUS and self._wer(server) in self.d.get("pcs", {}):
                _ueber_ssh(ssh, server, "abschied", zeit=60)
                del self.d["pcs"][self._wer(server)]
                self._sichern()

    def uebrig(self, server):
        return self.weg() == AUS and self._wer(server) in self.d.get("pcs", {})

    # --- prüfen ---
    def pruefen(self, ssh, pcs):
        """Was geht jetzt gerade, von diesem Gerät und aus diesem Netz? {"hier": ..., "server": ..., PC: Sekunden seit dem letzten Lebenszeichen oder None}"""
        aus = {"hier": self.hier_an(), "server": False, "pcs": {}, "zugang": "", "dns": ""}
        if self.weg() == DIREKT:
            return aus | self._pruefen_direkt(pcs)
        for _ in range(4):
            if aus["hier"] and subprocess.run(["ping", "-n", "-c1", "-W2", self._ip(1)], capture_output=True, stdin=subprocess.DEVNULL).returncode == 0:
                aus["server"] = True
                break
            time.sleep(.5)
        try:
            a = {z.split()[1]: z.split()[2] for z in _ueber_ssh(ssh, self.server(), "lage", zeit=30).splitlines() if z.startswith("@@gegen ")}
        except Fehler as f:
            a, aus["zugang"] = {}, str(f)
        for s in pcs:
            pc = self.d["pcs"].get(self._wer(s))
            if pc:
                t = a.get(pc["schluessel"], "-")
                aus["pcs"][self._wer(s)] = int(t) if t.isdecimal() else None
        return aus

    def versuch(self, server):
        """(seit wie vielen Minuten, der wievielte Versuch, ob mit vielen Ports), solange sich die Geräte beim direkten Weg suchen. Sonst None"""
        pc = self.d.get("pcs", {}).get(self._wer(server), {})
        if self.weg() != DIREKT or not pc.get("fertig"):
            return None
        try:
            if time.time() - LAGE.stat().st_mtime > 120:
                return None
            z = next((z.split() for z in LAGE.read_text().splitlines() if z.startswith(f"@@suche {pc['schluessel']} ")), [])
        except OSError:
            return None
        return (max(0, int(time.time()) - int(z[2])) // 60, int(z[3]), "wechselt" in z[4]) if len(z) == 5 and int(z[3]) else None

    def steht(self, server):
        """Kam gerade etwas von diesem PC durch den Tunnel? Auskunft vom Skript, gefragt wird dabei niemand."""
        pc = self.d.get("pcs", {}).get(self._wer(server), {})
        try:
            alter = time.time() - LAGE.stat().st_mtime
            a = next((z.split()[2] for z in LAGE.read_text().splitlines() if z.startswith(f"@@gegen {pc.get('schluessel')} ")), "-")
        except OSError:
            return False
        return a.isdecimal() and int(a) + alter <= FRISCH

    def protokolle(self, ssh, erreichbar, andere):
        """Was beim Suchen passiert ist, von hier und von jedem PC, der gerade zu erreichen ist. Als Text zum Weitergeben"""
        try:
            hier = PROTOKOLL.read_text()
        except OSError:
            hier = ""
        teile = [(tr("Dieses Gerät"), hier)]
        for s in erreichbar:
            try:
                teile.append((s.name, _ueber_ssh(ssh, s, "protokoll", zeit=30).partition("@@protokoll\n")[2]))
            except Fehler as f:
                teile.append((s.name, str(f)))
        teile += [(s.name, tr("Nicht erreichbar")) for s in andere]
        return "\n\n".join(f"== {name} ==\n{t.strip() or tr('Noch nichts aufgezeichnet.')}" for name, t in teile) + "\n"

    def _pruefen_direkt(self, pcs):
        """Hier sieht tunnel.sh alles selbst. "namen": ob sich der PC beim DNS-Anbieter schon gemeldet hat.
        "geht_nicht": warum er gerade nicht zu erreichen ist: "udp" gesperrt, "port" wechselt auf beiden Seiten, "alt" ist das Skript dort"""
        try:
            text, alter = LAGE.read_text(), max(0, int(time.time() - LAGE.stat().st_mtime))
        except OSError:
            text, alter = "", 0
        zeilen = [z.split() for z in text.splitlines()]
        a = {z[1]: z[2] for z in zeilen if z[0] == "@@gegen"}
        r = {"pcs": {}, "namen": {}, "geht_nicht": {}, "suche": {}, "dns": next((z[1] for z in zeilen if z[0] == "@@dns" and len(z) > 1), "")}
        nat = next((z[1] for z in zeilen if z[0] == "@@nat" and len(z) > 1), "")
        for s in pcs:
            pc = self.d["pcs"].get(self._wer(s))
            if pc and pc.get("fertig"):
                t = a.get(pc["schluessel"], "-")
                r["pcs"][self._wer(s)] = int(t) + alter if t.isdecimal() else None
                v4, v6, wechselt = _adressen(pc["name"])
                r["namen"][self._wer(s)] = bool(v4 or v6)
                if r["pcs"][self._wer(s)] is not None and r["pcs"][self._wer(s)] <= FRISCH or v6 and _hier(socket.AF_INET6, "2001:db8::1"):
                    continue
                if nat == "unklar":
                    r["geht_nicht"][self._wer(s)] = "udp"
                elif nat == "wechselt" and wechselt:
                    r["geht_nicht"][self._wer(s)] = "port"
                elif nat == "wechselt" or nat.startswith("fest"):
                    r["geht_nicht" if self.veraltet(s) else "suche"][self._wer(s)] = "alt"
        return r
