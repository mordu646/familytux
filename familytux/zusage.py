"""Der eingeladene PC: die Einladung lesen und sich beim Adminplatz melden. Wie das abläuft, steht in einladung.py."""
import hashlib
import json
import re
import secrets
import socket
import threading
import time
from pathlib import Path

from .angebot import PORT, SCHLUESSELART, Fehler, _json, _Leitung

AM_PC = Path("/etc/familytux/einladung.json")
BEDENKZEIT = 180        # Sekunden, um die Zahlen zu vergleichen


def kennzahl(nummer):
    """So meldet sich ein eingeladener PC im Netz, ohne die Nummer selbst zu verraten."""
    return hashlib.sha256(b"familytux einladung " + nummer.encode()).hexdigest()[:16]


def am_pc(pfad=AM_PC, uhr=time.time):
    """Die Einladung, mit der FamilyTux auf diesen PC kam. None, wenn es keine gibt oder sie abgelaufen ist."""
    try:
        e = json.loads(pfad.read_text())
        gut = re.fullmatch(r"[0-9a-f]{32}", e["nummer"]) and re.fullmatch(SCHLUESSELART, e["schluessel"]) and e["bis"] > uhr()
        return e if gut and isinstance(e["von"], str) and isinstance(e["name"], str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def zahl(angaben, frage, zufall, schluessel):
    h = hashlib.sha256(b"\n".join([b"familytux 2", angaben, frage, zufall, schluessel.encode()])).digest()
    return f"{int.from_bytes(h[:8]) % 1000000:06d}"


def schoen(z):
    return f"{z[:3]} {z[3:]}"


class Zusage:
    """Der neue PC. Wartet auf den Adminplatz aus der Einladung.

    einrichten(schluessel, name) trägt den Schlüssel ein. melden(was, wert) kommt aus einem Thread:
    "zahl" mit der Zahl, "abgelehnt", "gekoppelt" oder "fehler" mit dem Fehler.
    """
    def __init__(self, einladung, angaben, einrichten, melden, port=PORT):
        self.e, self.angaben, self.einrichten, self.melden = einladung, angaben, einrichten, melden
        self._ende = False
        try:
            self._horcher = socket.create_server(("", port))
        except OSError:
            self._horcher = socket.create_server(("", 0))
        self.port = self._horcher.getsockname()[1]
        threading.Thread(target=self._warten, daemon=True).start()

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
            gezeigt = []
            with s:
                try:
                    self._gespraech(_Leitung(s), gezeigt)
                    continue
                except (OSError, EOFError, ValueError, KeyError, TypeError, Fehler):
                    pass
            if gezeigt and not self._ende:
                self.melden("abgelehnt", None)

    def _gespraech(self, l, gezeigt):
        zufall = secrets.token_hex(16)
        angaben = json.dumps(self.angaben | {"familytux": 2, "nummer": self.e["nummer"],
                                             "zusage": hashlib.sha256(zufall.encode()).hexdigest()}).encode()
        l.senden(angaben)
        frage = l.zeile()
        if len(bytes.fromhex(_json(frage)["zufall"])) != 16:
            raise ValueError
        l.senden(json.dumps({"zufall": zufall}).encode())
        gezeigt.append(True)
        self.melden("zahl", zahl(angaben, frage, zufall.encode(), self.e["schluessel"]))
        if _json(l.zeile(BEDENKZEIT))["ja"] is not True:
            raise Fehler
        try:
            self.einrichten(self.e["schluessel"], self.e["von"])
        except Exception as f:
            gezeigt.clear()
            l.senden(b'{"fertig": false}')
            self.melden("fehler", f)
            return
        l.senden(b'{"fertig": true}')
        self.melden("gekoppelt", None)
