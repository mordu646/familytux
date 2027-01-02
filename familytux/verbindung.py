"""SSH über das normale OpenSSH-Programm. Schlüssel, Agent und ~/.ssh/config gelten wie im Terminal."""
import ipaddress
import json
import os
import re
import socket
import subprocess
import threading
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from . import skripte
from .i18n import tr
from .pfade import SERVERLISTE

STEUERUNG = Path(os.environ.get("XDG_RUNTIME_DIR") or Path.home() / ".cache") / "familytux"


WEG_GILT = 90       # Sekunden. Erneuert wird vorher, bei jeder Messung der Antwortzeit


def _host_schluessel(text):
    """Aus Zeilen von ssh-keyscan oder known_hosts"""
    return {tuple(z.split()[1:3]) for z in text.splitlines() if z and not z.startswith(("#", "@")) and len(z.split()) >= 3}


class Fehler(Exception):
    """Mit einer Meldung, die man so anzeigen kann. art: offline, schluessel, hostkey, sudo oder sonst"""
    def __init__(self, text, art="sonst"):
        super().__init__(text)
        self.art = art


@dataclass
class Server:
    name: str
    adresse: str            # Hostname, IP oder ein Host aus ~/.ssh/config
    benutzer: str = ""
    port: int = 0           # 0 = wie in ~/.ssh/config, sonst 22
    schluessel: str = ""    # leer = Agent und Standardschlüssel
    gruppe: str = ""        # freiwillig, zum Filtern und für Sammelaktionen

    def pruefen(self):
        if not self.name.strip():
            raise ValueError(tr("Bitte einen Namen eingeben."))
        # Ein führender Bindestrich würde von ssh als Option gelesen.
        if not re.fullmatch(r"[A-Za-z0-9_\[:][A-Za-z0-9_.:%\]-]*", self.adresse):
            raise ValueError(tr("Die Adresse ist kein gültiger Hostname und keine IP."))
        if self.benutzer and not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", self.benutzer):
            raise ValueError(tr("Der Benutzername enthält ungültige Zeichen."))
        if not 0 <= self.port <= 65535:
            raise ValueError(tr("Der Port muss zwischen 1 und 65535 liegen."))

    def ziel(self):
        a = []
        if self.port:
            a += ["-p", str(self.port)]
        if self.benutzer:
            a += ["-l", self.benutzer]
        if self.schluessel:
            a += ["-i", os.path.expanduser(self.schluessel), "-o", "IdentitiesOnly=yes"]
        return a + ["--", self.adresse]


def gruppen(server):
    """{Name: [PCs]}, nach Namen sortiert"""
    namen = sorted({s.gruppe for s in server if s.gruppe}, key=str.lower)
    return {n: [s for s in server if s.gruppe == n] for n in namen}


def zuordnen(server, alt, neu, drin):
    """Neue Gruppe für jeden PC. alt: bisheriger Name der Gruppe oder leer, neu: ihr Name, drin: ein Haken je PC"""
    return [neu if d else "" if alt and s.gruppe == alt else s.gruppe for s, d in zip(server, drin)]


def laden():
    try:
        return [Server(**s) for s in json.loads(SERVERLISTE.read_text())]
    except FileNotFoundError:
        return []


def als_text(liste):
    return json.dumps([asdict(s) for s in liste], indent=2, ensure_ascii=False) + "\n"


def aus_text(text):
    """Liest eine exportierte Liste. Sie kommt von außen, darum wird jeder Eintrag geprüft."""
    try:
        liste = [Server(**s) for s in json.loads(text)]
        if not all(isinstance(w, str) for s in liste for w in (s.name, s.adresse, s.benutzer, s.schluessel, s.gruppe)) \
                or not all(type(s.port) is int for s in liste):
            raise TypeError
    except (ValueError, TypeError):
        raise ValueError(tr("Das ist keine Geräteliste von FamilyTux.")) from None
    for s in liste:
        s.pruefen()
    return liste


def speichern(liste):
    SERVERLISTE.parent.mkdir(parents=True, exist_ok=True)
    neu = SERVERLISTE.with_suffix(".neu")
    neu.write_text(als_text(liste))
    neu.replace(SERVERLISTE)


def config_hosts():
    """Hosts aus ~/.ssh/config als Vorschläge, ohne Muster."""
    try:
        text = (Path.home() / ".ssh" / "config").read_text()
    except OSError:
        return []
    return [h for z in re.findall(r"(?im)^\s*Host\s+(.+)$", text) for h in z.split() if not set(h) & set("*?!\"")]


def deuten(fehlertext):
    t = fehlertext.lower()
    if "remote host identification has changed" in t:
        return Fehler(tr("Achtung: Der PC meldet sich mit einem anderen Host-Schlüssel als bisher. "
                      "Kläre erst, warum, bevor du dich verbindest."), "hostkey")
    if "host key verification failed" in t:
        return Fehler(tr("Der PC ist diesem Gerät noch nicht bekannt. Verbinde dich einmal im Terminal "
                      "und bestätige dort den Fingerabdruck. Danach auf Neu abfragen klicken."), "hostkey")
    if "permission denied" in t:
        return Fehler(tr("Der PC lehnt den SSH-Schlüssel ab. Stimmen Benutzer und Schlüssel? "
                      "Danach auf Neu abfragen klicken."), "schluessel")
    if "not in the sudoers" in t or "not allowed to" in t and "sudo" in t or "may not run sudo" in t:
        return Fehler(tr("Dieser Benutzer darf auf dem PC keine Verwaltungsaufgaben ausführen. Trag einen Benutzer mit "
                         "Administratorrechten ein."), "sudo")
    if "incorrect password" in t or "authentication failed" in t or "no password was provided" in t or "incorrect authentication" in t:
        return Fehler(tr("Das Passwort stimmt nicht."), "passwort")
    if "sudo:" in t:
        return Fehler(tr("Dafür fehlen dem Benutzer die Rechte. Mehr dazu steht in der Anleitung (F1) unter „Rechte auf den PCs“."), "sudo")
    if any(x in t for x in ("timed out", "no route", "refused", "could not resolve", "unreachable", "closed by")):
        return Fehler(tr("Der PC ist nicht erreichbar."), "offline")
    zeilen = [z for z in fehlertext.strip().splitlines() if z.strip()]
    return Fehler(zeilen[-1] if zeilen else tr("Unbekannter Fehler."))


class SSH:
    demo = False

    def __init__(self):
        self._passwoerter = {}      # nur im Arbeitsspeicher, weg mit dem Ende der App
        self._rechte = {}
        from .tresor import Tresor      # braucht selbst Teile von hier
        self.tresor = Tresor()
        self.tunnel = lambda _server: ""        # Adresse des PCs im Tunnel für unterwegs, siehe unterwegs.py
        self._wege = {}             # (Adresse im Tunnel oder leer, gilt bis)

    @staticmethod
    def _wer(server):
        return server.adresse, server.port, server.benutzer

    # --- Heimnetz oder Tunnel ---
    def _zuhause(self, server):
        """Antwortet unter der Adresse im Heimnetz wirklich dieser PC? In einem fremden Netz kann dort ein ganz anderes Gerät stehen."""
        wer = server.adresse if server.port in (0, 22) else f"[{server.adresse}]:{server.port}"
        try:
            da = subprocess.run(["ssh-keyscan", "-T", "3", "-p", str(server.port or 22), server.adresse], capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL).stdout
            kennt = subprocess.run(["ssh-keygen", "-F", wer], capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL).stdout
        except (OSError, subprocess.TimeoutExpired):
            return False
        return bool(_host_schluessel(da) & _host_schluessel(kennt))

    def weg(self, server, neu=False):
        """Die Adresse im Tunnel, wenn der PC gerade nur darüber zu erreichen ist, sonst leer. Das Heimnetz hat immer Vorrang."""
        im_tunnel = self.tunnel(server)
        if not im_tunnel:
            return ""
        wer = self._wer(server)
        alt, bis = self._wege.get(wer, ("", 0))
        if neu or time.monotonic() > bis and threading.current_thread() is not threading.main_thread():
            alt = "" if self._zuhause(server) else im_tunnel
            self._wege[wer] = alt, time.monotonic() + WEG_GILT
        return alt

    def _umleitung(self, server):
        """Im Tunnel gilt derselbe Host-Schlüssel wie im Heimnetz. Der Server dazwischen kann sich also nicht als der PC ausgeben."""
        ip = self.weg(server)
        wer = server.adresse if server.port in (0, 22) else f"[{server.adresse}]:{server.port}"
        return ["-o", f"HostName={ip}", "-o", f"HostKeyAlias={wer}"] if ip else []

    def hostname(self, server):
        """Wohin ssh diesen Eintrag wirklich führt. ~/.ssh/config kann Kurznamen kennen."""
        g = subprocess.run(["ssh", "-G", *server.ziel()], capture_output=True, text=True, timeout=5)
        return next((z.split(" ", 1)[1] for z in g.stdout.splitlines() if z.startswith("hostname ")), server.adresse)

    # --- Rechte ---
    def braucht_passwort(self, server):
        """Fragt einmal nach, ob sudo ein Passwort will. Danach gilt die Antwort bis zum Ende der App."""
        wer = self._wer(server)
        if wer in self._passwoerter:
            return False
        if wer not in self._rechte:
            self._rechte[wer] = self.ausfuehren(server, skripte.RECHTE).strip()
        return self._rechte[wer] == "passwort"

    def passwort_merken(self, server, passwort):
        """Prüft das Passwort mit genau einem Versuch und merkt es sich, wenn es stimmt. Sonst Fehler."""
        self._starten(server, skripte.mit_passwort(skripte.PASSWORT_PRUEFEN, passwort), 40)
        self._passwoerter[self._wer(server)] = passwort

    def rechte_vergessen(self, server):
        """Nach einem Fehler von sudo: beim nächsten Mal wieder fragen."""
        self._passwoerter.pop(self._wer(server), None)
        self._rechte[self._wer(server)] = "passwort"

    def _eingabe(self, server, skript):
        return skripte.mit_passwort(skript, self._passwoerter.get(self._wer(server)))

    def befehl(self, server, kommando="sh -s"):
        STEUERUNG.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Eine Verbindung bleibt offen und wird wiederverwendet, sonst meldet sich die App alle paar Sekunden neu an.
        return ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6",
                "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3",
                "-o", "ControlMaster=auto", "-o", f"ControlPath={STEUERUNG}/%C", "-o", "ControlPersist=180",
                *self._umleitung(server), *self.tresor.optionen(server), *server.ziel(), kommando]

    def schluessel_probe(self, server):
        """Meldet sich frisch an, an der offenen Verbindung vorbei und nur mit Schlüssel. Fehler, wenn das nicht geht"""
        b = self.befehl(server, "true")
        try:
            p = subprocess.run([b[0], "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "PreferredAuthentications=publickey", *b[1:]],
                               capture_output=True, text=True, errors="replace", timeout=20, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise Fehler(tr("Der PC antwortet nicht rechtzeitig."), "offline") from None
        if p.returncode:
            raise deuten(p.stderr)

    def ausfuehren(self, server, skript, zeit=40):
        return self._starten(server, self._eingabe(server, skript), zeit)

    def _starten(self, server, skript, zeit):
        try:
            p = subprocess.run(self.befehl(server), input=skript, capture_output=True, text=True,
                               errors="replace", timeout=zeit)
        except subprocess.TimeoutExpired:
            raise Fehler(tr("Der PC antwortet nicht rechtzeitig."), "offline") from None
        if p.returncode:
            raise deuten(p.stderr)
        return p.stdout

    @staticmethod
    def _als_root(server):
        return replace(server, benutzer="root", schluessel=str(Path.home() / ".ssh" / "familytux"))

    def agent(self, server, text, zeit=20):
        """Eine Nachricht an den Hearthguard-Dienst. Er hat einen eigenen Zugang, der nur diesen einen Befehl erlaubt, darum ohne Passwort."""
        try:
            p = subprocess.run(self.befehl(self._als_root(server), "hearthguard"), input=text, capture_output=True, text=True, errors="replace", timeout=zeit)
        except subprocess.TimeoutExpired:
            raise Fehler(tr("Der PC antwortet nicht rechtzeitig."), "offline") from None
        if p.returncode:
            raise deuten(p.stderr)
        return p.stdout

    def blick(self, server, nummer, regel=""):
        """Startet die Übertragung des Bildschirms. Wer sie liest und beendet, steht in blick.py.
        Mit regel bleibt die Eingabe offen, darüber laufen dann Maus und Tasten."""
        p = subprocess.Popen(self.befehl(server), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            p.stdin.write(self._eingabe(server, skripte.blick(nummer, regel)).encode())
            p.stdin.flush()
            if not regel:
                p.stdin.close()
        except BrokenPipeError:     # ssh kam nicht durch, die Meldung steht in stderr
            pass
        return p

    def datei(self, server, art, angaben, konto=""):
        """Nimmt eine Datei entgegen oder gibt eine heraus. Wer liest und schreibt, steht in dateien.py."""
        p = subprocess.Popen(self.befehl(server), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            p.stdin.write(self._eingabe(server, skripte.datei(art, angaben, konto)).encode())
            p.stdin.flush()
        except BrokenPipeError:
            pass
        return p

    def anruf(self, server, art, name, regel=""):
        """Startet das Fenster für den Anruf am anderen PC. Über Ein- und Ausgabe laufen Bild und Ton, siehe anruf.py."""
        p = subprocess.Popen(self.befehl(server), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            p.stdin.write(self._eingabe(server, skripte.anruf(art, name, regel)).encode())
            p.stdin.flush()
        except BrokenPipeError:
            pass
        return p

    def ablegen(self, server, roh, summe):
        """Legt eine Datei in einem neuen Ordner auf dem PC ab und liefert dessen Pfad."""
        try:
            p = subprocess.run(self.befehl(server, skripte.ABLEGEN.format(summe)), input=roh, capture_output=True, timeout=120)
        except subprocess.TimeoutExpired:
            raise Fehler(tr("Der PC antwortet nicht rechtzeitig."), "offline") from None
        if p.returncode:
            raise deuten(p.stderr.decode(errors="replace"))
        return p.stdout.decode().strip()

    def holen(self, server, skript, grenze, zeit=300):
        """Wie ausfuehren(), aber für Dateien: liefert Bytes, höchstens so viele wie erlaubt."""
        with subprocess.Popen(self.befehl(server), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
            wecker = threading.Timer(zeit, p.kill)
            wecker.start()
            try:
                p.stdin.write(skript.encode())
                p.stdin.close()
                roh = p.stdout.read(grenze + 1)
                if len(roh) > grenze:
                    p.kill()
                    raise Fehler(tr("Die Datei ist größer als erwartet."))
                fehler = p.stderr.read().decode(errors="replace")
            except BrokenPipeError:
                fehler = p.stderr.read().decode(errors="replace")
            finally:
                wecker.cancel()
        if p.returncode:
            raise deuten(fehler)
        return roh

    def neu_anmelden(self, server):
        """Die offenen Verbindungen nehmen nichts Neues mehr an. Was gerade läuft, läuft darin zu Ende."""
        for s, kommando in ((server, "sh -s"), (self._als_root(server), "hearthguard")):
            subprocess.run(self.befehl(s, kommando)[:1] + ["-O", "stop"] + self.befehl(s, kommando)[1:-1], capture_output=True, stdin=subprocess.DEVNULL, timeout=10)

    def neustarten(self, server, skript):
        try:
            self.ausfuehren(server, skript, 20)
        except Fehler as f:
            # Beim Herunterfahren reißt die Verbindung ab. Das ist kein Fehler.
            if f.art != "offline":
                raise

    def verfolgen(self, server, skript, zeile):
        """Ruft zeile(text) für jede Ausgabezeile auf und liefert den Rückgabewert des Vorgangs."""
        p = subprocess.Popen(self.befehl(server), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace")
        skript = self._eingabe(server, skript)
        gestartet, ende, letzte = False, None, []
        with p:
            try:
                p.stdin.write(skript)
                p.stdin.close()
            except BrokenPipeError:     # ssh kam gar nicht erst durch, die Meldung steht in der Ausgabe
                pass
            for z in p.stdout:
                if z.startswith("@@ende "):
                    ende = int(z.split()[1])
                elif z.startswith("@@start"):
                    gestartet = True
                else:
                    letzte = letzte[-20:] + [z]
                    zeile(z)
        if not gestartet:
            raise deuten("".join(letzte))
        if ende is None:
            raise Fehler(tr("Die Verbindung ist abgerissen. Der Vorgang läuft auf dem PC wahrscheinlich weiter."),
                         "offline")
        if ende:
            sudo = [z for z in letzte if z.startswith("sudo:") or "sudoers" in z]
            if sudo:
                raise deuten("".join(sudo))
        return ende

    def erreichbar(self, server):
        """(Antwortzeit in ms, "LAN" | "WAN" | "VPN") per TCP auf den SSH-Port, None bei ProxyJump."""
        g = subprocess.run(["ssh", "-G", *server.ziel()], capture_output=True, text=True, timeout=5)
        cfg = dict(z.split(" ", 1) for z in g.stdout.splitlines() if " " in z)
        if cfg.get("proxyjump", "none") != "none" or cfg.get("proxycommand", "none") != "none":
            return None
        tunnel = self.weg(server, neu=True)
        start = time.monotonic()
        try:
            with socket.create_connection((tunnel or cfg.get("hostname", server.adresse), int(cfg.get("port", 22))), 5) as s:
                ms = (time.monotonic() - start) * 1000
                ip = ipaddress.ip_address(s.getpeername()[0].split("%")[0])
        except OSError:
            raise Fehler(tr("Der PC ist nicht erreichbar."), "offline") from None
        if tunnel:
            return ms, tr("Unterwegs")
        if ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10"):
            return ms, "VPN"
        return ms, "LAN" if ip.is_private else "WAN"

    def terminal(self, server):
        try:
            dazu = self._umleitung(server) + self.tresor.optionen(server)
        except Fehler:          # dann fragt ssh im Terminal selbst nach der Passphrase
            dazu = []
        for t in (["ptyxis", "--new-window", "--"], ["gnome-terminal", "--"], ["xdg-terminal-exec"]):
            try:
                # Das Fenster sieht aus wie das eigene Terminal, darum steht zuerst da, wo man ist.
                subprocess.Popen([*t, "sh", "-c", 'printf "\\n%s\\n\\n" "$0"; exec ssh "$@"',
                                  tr("Du bist jetzt auf „{}“. Was du hier eintippst, passiert dort und nicht auf deinem PC. Mit „exit“ gehst du wieder.").format(server.name),
                                  *dazu, *server.ziel()], start_new_session=True)
                return
            except FileNotFoundError:
                continue
        raise Fehler(tr("Kein Terminal gefunden."))
