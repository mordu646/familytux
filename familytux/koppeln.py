"""Zwei PCs mit einem kurzen Code bekannt machen.

Der betreute PC zeigt den Code, am Adminplatz tippt man ihn ein. Übertragen werden nur öffentliche Dinge: der
SSH-Schlüssel des Adminplatzes, dazu Benutzer und Host-Schlüssel des betreuten PCs. Der Code beweist beiden Seiten,
dass sie von der richtigen Gegenstelle kommen (HMAC-SHA256, Schlüssel per scrypt aus Code und zwei Zufallszahlen).

Der Code hat 40 Bit und gilt nur einmal und wenige Minuten. Wer mitliest, müsste ihn in dieser Zeit durchprobieren und
für jeden Versuch scrypt rechnen. Danach nützt er nichts mehr, denn geheime Daten schützt er nicht.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import subprocess
import threading
import time
from pathlib import Path

from .i18n import tr
from .verbindung import Server

PORT = 47147
ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"    # ohne I, O, 0 und 1, die verwechselt man
LAENGE = 8
GUELTIG = 600           # Sekunden
VERSUCHE = 5
ZEILE = 16384           # Bytes, mehr braucht keine Nachricht
GEDULD = 10             # Sekunden auf die nächste Zeile der Gegenstelle
SCHLUESSEL = Path.home() / ".ssh" / "familytux"
SCHLUESSELART = r"(?:ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(?:256|384|521)) [A-Za-z0-9+/]+={0,2}"
HOSTSCHLUESSEL = r"[a-z][a-z0-9@.-]* [A-Za-z0-9+/]+={0,2}"      # jede Art, OpenSSH bekommt immer wieder neue
BENUTZER = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,31}"


class Fehler(Exception):
    pass


def neuer_code():
    return "".join(secrets.choice(ZEICHEN) for _ in range(LAENGE))


def schoen(code):
    return f"{code[:4]}-{code[4:]}"


def lesen(eingabe):
    """Der Code, wie jemand ihn abtippt: Kleinbuchstaben, Striche und Leerzeichen sind egal. None, wenn er nicht stimmen kann."""
    code = re.sub(r"[\s-]", "", eingabe).upper()
    return code if len(code) == LAENGE and set(code) <= set(ZEICHEN) else None


def _beweis(code, zufall, wer, *zeilen):
    schluessel = hashlib.scrypt(code.encode(), salt=zufall, n=2 ** 15, r=8, p=1, maxmem=2 ** 26, dklen=32)
    return hmac.new(schluessel, b"\n".join([b"familytux 1", wer, *zeilen]), "sha256").hexdigest()


class _Leitung:
    """Zeilen mit einer Obergrenze für Länge und Zeit"""
    def __init__(self, s):
        self.s, self.rest = s, b""

    def senden(self, zeile):
        self.s.sendall(zeile + b"\n")

    def zeile(self, geduld=GEDULD):
        bis = time.monotonic() + geduld
        while b"\n" not in self.rest:
            uebrig = bis - time.monotonic()
            if uebrig <= 0 or len(self.rest) > ZEILE:
                raise Fehler(tr("Der andere PC hat nicht richtig geantwortet."))
            self.s.settimeout(uebrig)
            stueck = self.s.recv(4096)
            if not stueck:
                raise EOFError
            self.rest += stueck
        zeile, self.rest = self.rest.split(b"\n", 1)
        return zeile


def _json(roh):
    d = json.loads(roh)
    if not isinstance(d, dict):
        raise ValueError
    return d


class Angebot:
    """Der betreute PC. Wartet auf den Adminplatz und prüft dessen Beweis.

    einrichten(schluessel, name) trägt den Schlüssel ein und liefert die Angaben für den Adminplatz.
    melden(was) kommt aus einem Thread: "falsch", "verbraucht", "gekoppelt" oder ein Fehler.
    """
    def __init__(self, einrichten, melden, port=PORT):
        self.einrichten, self.melden = einrichten, melden
        self._schloss = threading.Lock()
        self._ende = False
        self.erneuern()
        try:
            self._horcher = socket.create_server(("", port))
        except OSError:
            self._horcher = socket.create_server(("", 0))
        self.port = self._horcher.getsockname()[1]
        threading.Thread(target=self._warten, daemon=True).start()

    def erneuern(self):
        with self._schloss:
            self.code, self.bis, self.versuche = neuer_code(), time.monotonic() + GUELTIG, VERSUCHE

    def beenden(self):
        self._ende = True
        try:
            self._horcher.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self._horcher.close()

    def _warten(self):
        while not self._ende:
            try:
                s, _von = self._horcher.accept()
            except OSError:
                return
            with s:
                try:
                    self._gespraech(_Leitung(s))
                except (OSError, EOFError, ValueError, KeyError, TypeError, Fehler):
                    pass        # Abbruch oder Unsinn von außen, der Code bleibt gültig

    def _gespraech(self, l):
        gruss = json.dumps({"familytux": 1, "zufall": secrets.token_hex(16)}).encode()
        l.senden(gruss)
        anfrage, beweis = l.zeile(), l.zeile().decode("ascii")
        a = _json(anfrage)
        zufall = bytes.fromhex(_json(gruss)["zufall"]) + bytes.fromhex(a["zufall"])
        with self._schloss:
            code = self.code if self.versuche > 0 and time.monotonic() < self.bis and not self._ende else None
            self.versuche -= bool(code)
            uebrig = self.versuche
        if code is None:
            l.senden(b'{"fehler": "abgelaufen"}')
            return
        if not hmac.compare_digest(_beweis(code, zufall, b"adminplatz", gruss, anfrage), beweis):
            l.senden(b'{"fehler": "code"}')
            self.melden("falsch" if uebrig else "verbraucht")
            return
        with self._schloss:
            self.versuche = 0       # ein Code gilt nur einmal
        schluessel, name = a["schluessel"], str(a.get("name", ""))[:64]
        if not re.fullmatch(SCHLUESSELART, schluessel):
            raise ValueError
        try:
            antwort = json.dumps(self.einrichten(schluessel, name)).encode()
        except Exception as f:
            l.senden(b'{"fehler": "einrichten"}')
            self.melden(f)
            return
        l.senden(antwort)
        l.senden(_beweis(code, zufall, b"betreut", gruss, anfrage, antwort).encode())
        self.melden("gekoppelt")


def koppeln(adresse, port, code, schluessel, name):
    """Der Adminplatz. Liefert die geprüften Angaben des betreuten PCs, dazu die Adresse, unter der er geantwortet hat."""
    try:
        s = socket.create_connection((adresse, port), 6)
    except OSError:
        raise Fehler(tr("Der andere PC antwortet nicht. Zeigt er den Code noch an, und sind beide im selben Netz?")) from None
    with s:
        l = _Leitung(s)
        try:
            gruss = l.zeile()
            eigener = secrets.token_bytes(16)
            zufall = bytes.fromhex(_json(gruss)["zufall"]) + eigener
            anfrage = json.dumps({"zufall": eigener.hex(), "schluessel": schluessel, "name": name}).encode()
            l.senden(anfrage)
            l.senden(_beweis(code, zufall, b"adminplatz", gruss, anfrage).encode())
            antwort = l.zeile(90)
            a = _json(antwort)
            if "fehler" in a:
                raise Fehler({"code": tr("Der Code stimmt nicht. Schau noch mal auf den anderen PC."),
                              "abgelaufen": tr("Der Code gilt nicht mehr. Lass dir am anderen PC einen neuen zeigen."),
                              }.get(a["fehler"]) or tr("Der andere PC konnte den Zugang nicht einrichten. Dort steht, warum."))
            if not hmac.compare_digest(_beweis(code, zufall, b"betreut", gruss, anfrage, antwort), l.zeile().decode("ascii")):
                raise Fehler(tr("Der andere PC kennt den Code nicht. Ich habe nichts eingetragen."))
            if not re.fullmatch(BENUTZER, a["benutzer"]) or not a["hostschluessel"] or type(a["ssh_port"]) is not int \
                    or not all(re.fullmatch(HOSTSCHLUESSEL, k) for k in a["hostschluessel"]):
                raise ValueError
            return a | {"adresse": s.getpeername()[0]}
        except (OSError, EOFError, ValueError, KeyError, TypeError):
            raise Fehler(tr("Der andere PC hat nicht richtig geantwortet.")) from None


def eigener_schluessel(pfad=SCHLUESSEL):
    """Der öffentliche Teil des Schlüssels, den FamilyTux für gekoppelte PCs benutzt. Fehlt er, entsteht er hier."""
    if not pfad.exists():
        pfad.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "familytux", "-f", str(pfad)], check=True, capture_output=True,
                       stdin=subprocess.DEVNULL)
    # Aus dem privaten Teil gelesen, damit eine fehlende oder alte .pub-Datei nicht stört
    p = subprocess.run(["ssh-keygen", "-y", "-P", "", "-f", str(pfad)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise Fehler(tr("Der Schlüssel {} lässt sich nicht lesen.").format(pfad))
    return " ".join(p.stdout.split()[:2])


def beste_adresse(name, ip):
    """Der Name im Heimnetz, wenn er zu dieser IP führt. Er bleibt gültig, wenn der Router eine neue IP vergibt."""
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*\.local", name or ""):
        try:
            if ip in {a[4][0] for a in socket.getaddrinfo(name, None, socket.AF_INET)}:
                return name
        except OSError:
            pass
    return ip


def bekannt_machen(adresse, port, hostschluessel, datei=None):
    """Trägt die geprüften Host-Schlüssel ein, damit SSH nicht mehr nachfragt. Alte Einträge der Adresse fallen weg."""
    datei = datei or Path.home() / ".ssh" / "known_hosts"
    datei.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    wer = adresse if port in (0, 22) else f"[{adresse}]:{port}"
    if datei.exists():
        subprocess.run(["ssh-keygen", "-R", wer, "-f", str(datei)], capture_output=True, stdin=subprocess.DEVNULL)
    alt = datei.read_text() if datei.exists() else ""
    with open(os.open(datei, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "w") as f:
        f.write(("\n" if alt and not alt.endswith("\n") else "") + "".join(f"{wer} {k}\n" for k in hostschluessel))


def eintragen(name, gruppe, host, a):
    """Macht aus den geprüften Angaben eines gekoppelten PCs einen Eintrag für die Übersicht."""
    adresse = beste_adresse(host, a["adresse"])
    bekannt_machen(adresse, a["ssh_port"], a["hostschluessel"])
    s = Server(name, adresse, a["benutzer"], 0 if a["ssh_port"] == 22 else a["ssh_port"], str(SCHLUESSEL), gruppe)
    s.pruefen()
    return s
