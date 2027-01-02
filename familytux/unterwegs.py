"""Der Weg zu den PCs, wenn sie nicht im selben Netz sind. Ohne GTK.

Ein WireGuard-Tunnel, durch den nur FamilyTux läuft. Was auf den einzelnen Seiten geschieht, steht in tunnel.sh. Hier steht, wer dazugehört und
in welcher Reihenfolge eingerichtet wird. Die geheimen Schlüssel bleiben auf den PCs, hier liegen nur die öffentlichen.
"""
import ipaddress
import json
import re
import secrets
import shlex
import subprocess
import threading
import time
from pathlib import Path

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


def _privat(host):
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False


class Unterwegs:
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
        return f"{self.d['netz']}.{pc['nr']}" if pc and pc.get("fertig") and self.weg() != AUS else ""

    def hier_an(self):
        """Steht der Tunnel an diesem Gerät? Nach einem Umzug zum Beispiel noch nicht."""
        return GERAET.exists()

    def _sichern(self):
        if self.datei:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            neu = self.datei.with_suffix(".neu")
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
        return "\n".join(self._kopf("master", 2) + [self._zum_server(), "ende", ""])

    def fuer_pc(self, pc):
        return "\n".join(self._kopf("betreut", pc["nr"]) + [f"ssh {pc['ssh']}", self._zum_server(), "ende", ""])

    # --- einrichten ---
    def ueber_server(self, ssh, server, port=PORT, sagen=lambda _t: None):
        """Der Weg über den eigenen Server. Fragt einmal nach dem Passwort für dieses Gerät. Geht etwas schief, gilt weiter das Bisherige."""
        with self._schloss:
            vorher = json.loads(json.dumps(self.d))
            self.d.setdefault("netz", f"10.{secrets.randbelow(200) + 50}.{secrets.randbelow(254) + 1}")
            self.d.setdefault("pcs", {})
            p = None
            try:
                host = ssh.hostname(server)
                if host.endswith(".local") or _privat(host):
                    raise Fehler(tr("Diese Adresse gilt nur zuhause. Trag die ein, unter der dein Server aus dem Internet zu erreichen ist."))
                sagen(tr("Dieses Gerät wird vorbereitet …"))
                p = subprocess.Popen([*self.als_root, "einrichten"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                zeile = p.stdout.readline()
                if not zeile:
                    raise Fehler(tr("Ohne die Erlaubnis für dieses Gerät geht es nicht. Es bleibt alles, wie es war."), "abgelehnt")
                self.d["master"] = _schluessel(zeile)
                if self.d.get("host") != host:      # ein anderer Server: Die PCs müssen ihn erst kennenlernen
                    for pc in self.d["pcs"].values():
                        pc["fertig"] = False
                self.d |= {"server": [server.adresse, server.benutzer, server.port, server.schluessel], "host": host, "port": port}
                sagen(tr("Dein Server wird eingerichtet …"))
                self.d["serverschluessel"] = _schluessel(_ueber_ssh(ssh, server, "einrichten", self.fuer_server()))
                sagen(tr("Der Tunnel wird gestartet …"))
                rest, _ = p.communicate(self.fuer_master(), timeout=90)
                f = _fehler(rest)
                if f or "@@fertig" not in rest:
                    raise f or Fehler(tr("Der Tunnel ließ sich dort nicht einrichten."))
                self.d["weg"] = SERVER
                self._sichern()
            except BaseException as f:
                if p:
                    p.stdin.close()     # ohne "ende" nimmt tunnel.sh nichts an
                    p.stdout.close()
                    p.wait()
                self.d = vorher
                if isinstance(f, (OSError, subprocess.TimeoutExpired)):
                    raise Fehler(tr("Der Tunnel ließ sich dort nicht einrichten.")) from None
                raise

    def pc_dazu(self, ssh, server):
        """Bringt den Tunnel auf einen gekoppelten PC. Er muss dafür gerade erreichbar sein."""
        with self._schloss:
            if self.weg() == AUS or not self.geht(server):
                return
            self._darf(ssh)
            wer, pcs = self._wer(server), self.d["pcs"]
            schluessel = _schluessel(_ueber_ssh(ssh, server, "vorbereiten"))
            pc = pcs.get(wer) or {"nr": next(n for n in range(3, 255) if n not in {p["nr"] for p in pcs.values()})}
            pcs[wer] = pc | {"schluessel": schluessel, "ssh": server.port or 22, "fertig": False}
            self._sichern()
            # Erst der Server, dann der PC. So kommt er beim ersten Anruf gleich durch.
            _schluessel(_ueber_ssh(ssh, self.server(), "einrichten", self.fuer_server()))
            text = _ueber_ssh(ssh, server, "einrichten", self.fuer_pc(pcs[wer]))
            _schluessel(text)
            pcs[wer]["fertig"] = True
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
            server, kennt = self.server(), self.d.get("pcs", {})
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
        aus = {"hier": self.hier_an(), "server": False, "pcs": {}, "zugang": ""}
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
