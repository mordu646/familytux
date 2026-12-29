"""Zwei PCs mit einem kurzen Code bekannt machen.

Hier steht die Seite des betreuten PCs und was beide brauchen, die des Adminplatzes steht in koppeln.py.

Der betreute PC zeigt den Code, am Adminplatz tippt man ihn ein. Übertragen werden nur öffentliche Dinge: der
SSH-Schlüssel des Adminplatzes, dazu Benutzer und Host-Schlüssel des betreuten PCs. Der Code beweist beiden Seiten,
dass sie von der richtigen Gegenstelle kommen (HMAC-SHA256, Schlüssel per scrypt aus Code und zwei Zufallszahlen).

Der Code hat 40 Bit und gilt nur einmal und wenige Minuten. Wer mitliest, müsste ihn in dieser Zeit durchprobieren und
für jeden Versuch scrypt rechnen. Danach nützt er nichts mehr, denn geheime Daten schützt er nicht.
"""
import base64
import binascii
import hashlib
import hmac
import json
import re
import secrets
import socket
import subprocess
import threading
import time
from pathlib import Path

from .i18n import tr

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


def eigener_schluessel(pfad=SCHLUESSEL):
    """Der öffentliche Teil des Schlüssels, den FamilyTux für gekoppelte PCs benutzt. Fehlt er, entsteht er hier."""
    if not pfad.exists():
        pfad.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "familytux", "-f", str(pfad)], check=True, capture_output=True,
                       stdin=subprocess.DEVNULL)
    return oeffentlich(pfad)


def _teile(pfad):
    """(Verschlüsselung, öffentlicher Teil) aus einem Schlüssel im Format von OpenSSH. Beides steht dort offen, auch mit Passphrase."""
    try:
        t = pfad.read_bytes()
        roh = base64.b64decode(re.search(rb"-----BEGIN OPENSSH PRIVATE KEY-----(.*?)-----END", t, re.S)[1])
        if not roh.startswith(b"openssh-key-v1\0"):
            return None
        i, felder = 15, []
        for n in range(4):
            if n == 3:
                i += 4          # Anzahl der Schlüssel, immer 1
            laenge = int.from_bytes(roh[i:i + 4])
            felder.append(roh[i + 4:i + 4 + laenge])
            i += 4 + laenge
        art = felder[3][4:4 + int.from_bytes(felder[3][:4])].decode()
        return felder[0].decode(), f"{art} {base64.b64encode(felder[3]).decode()}"
    except (OSError, TypeError, ValueError, binascii.Error):
        return None


def geschuetzt(pfad=SCHLUESSEL):
    """Hat der Schlüssel eine Passphrase?"""
    t = _teile(pfad)
    if t:
        return t[0] != "none"
    try:
        return b"ENCRYPTED" in pfad.read_bytes()
    except OSError:
        return False


def oeffentlich(pfad):
    """Aus dem privaten Teil gelesen, damit eine fehlende oder alte .pub-Datei nicht stört."""
    t = _teile(pfad)
    if t and re.fullmatch(SCHLUESSELART, t[1]):
        return t[1]
    p = subprocess.run(["ssh-keygen", "-y", "-P", "", "-f", str(pfad)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise Fehler(tr("Der Schlüssel {} lässt sich nicht lesen.").format(pfad))
    return " ".join(p.stdout.split()[:2])
