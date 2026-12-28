"""Einen PC einladen: eine Installationsdatei vom Adminplatz, die genau zu ihm gehört, und danach der Vergleich einer Zahl wie bei Bluetooth.

Die Datei ist das kleine Programm für betreute PCs als RPM (klientpaket.py), dazu eine Einladung mit Nummer, Ablauf und öffentlichem Schlüssel des Adminplatzes. Ein
Geheimnis steht nicht darin: Wer sie findet, kann sich melden, kommt aber ohne das Ja am Adminplatz nicht weiter.

Ablauf im Heimnetz, eine Zeile JSON je Nachricht:
  1. Der neue PC schickt seine Angaben und die Prüfsumme einer Zufallszahl, die er noch nicht verrät.
  2. Der Adminplatz schickt seine Zufallszahl, erst danach verrät der neue PC die eigene.
  3. Beide zeigen eine sechsstellige Zahl aus allem zusammen. Sitzt jemand dazwischen, sind die Zahlen verschieden, und weil jeder
     sich vorher festlegen muss, bleibt ihm ein Versuch mit einer Chance von eins zu einer Million.
Den Schlüssel, den der neue PC einträgt, nimmt er aus der Einladung und nie aus dem Netz.
"""
import hashlib
import json
import re
import secrets
import socket
import time

from .angebot import BENUTZER, HOSTSCHLUESSEL, Fehler, _json, _Leitung
from .i18n import tr
from .pfade import ORDNER
from .zusage import kennzahl, zahl

DATEI = ORDNER / "einladungen.json"
GUELTIG = 7 * 86400


# --- Adminplatz: Einladungen merken ---
class Einladungen:
    """Offene Einladungen dieses Adminplatzes. Nur wer hier steht, kann sich melden."""
    def __init__(self, datei=DATEI, uhr=time.time):
        self.datei, self.uhr, self.alle = datei, uhr, {}
        try:
            self.alle = json.loads(datei.read_text()) if datei else {}
        except FileNotFoundError:
            pass

    def _sichern(self):
        if self.datei:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            neu = self.datei.with_suffix(".neu")
            neu.write_text(json.dumps(self.alle, indent=2, ensure_ascii=False))
            neu.replace(self.datei)

    def offen(self):
        return {k: e for k, e in self.alle.items() if e["bis"] > self.uhr()}

    def neu(self, name, gruppe):
        nummer = secrets.token_hex(16)
        self.alle = self.offen() | {nummer: {"name": name, "gruppe": gruppe, "bis": int(self.uhr()) + GUELTIG}}
        self._sichern()
        return nummer

    def weg(self, nummer):
        if self.alle.pop(nummer, None):
            self._sichern()

    def zu(self, kennung):
        """Die Nummer der offenen Einladung, zu der eine Kennung aus dem Netz gehört"""
        return next((n for n in self.offen() if kennzahl(n) == kennung), None)


def inhalt(nummer, eintrag, schluessel, von):
    """Was in der Installationsdatei steht, damit der neue PC weiß, zu wem er gehört"""
    return {"familytux": 1, "nummer": nummer, "bis": eintrag["bis"], "name": eintrag["name"], "von": von, "schluessel": schluessel}


# --- das Gespräch, siehe zusage.py ---
class Anfrage:
    """Der Adminplatz: verbindet sich mit einem PC, der sich mit einer offenen Einladung meldet. Danach steht in zahl, was zu vergleichen ist."""
    def __init__(self, adresse, port, nummer, schluessel):
        try:
            self.s = socket.create_connection((adresse, port), 6)
        except OSError:
            raise Fehler(tr("Der eingeladene PC antwortet nicht.")) from None
        self.l = _Leitung(self.s)
        try:
            angaben = self.l.zeile()
            a = _json(angaben)
            if a["nummer"] != nummer or not re.fullmatch(BENUTZER, a["benutzer"]) or type(a["ssh_port"]) is not int or not 0 < a["ssh_port"] < 65536 \
                    or not a["hostschluessel"] or not all(re.fullmatch(HOSTSCHLUESSEL, k) for k in a["hostschluessel"]):
                raise ValueError
            frage = json.dumps({"zufall": secrets.token_hex(16)}).encode()
            self.l.senden(frage)
            zufall = _json(self.l.zeile())["zufall"].encode()
            if hashlib.sha256(zufall).hexdigest() != a["zusage"]:
                raise ValueError
            self.zahl = zahl(angaben, frage, zufall, schluessel)
            self.angaben = a | {"adresse": self.s.getpeername()[0]}
        except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError, Fehler):
            self.s.close()
            raise Fehler(tr("Der andere PC hat nicht richtig geantwortet.")) from None

    def nein(self):
        with self.s:
            try:
                self.l.senden(b'{"ja": false}')
            except OSError:
                pass

    def ja(self):
        """Die Zahlen sind gleich. Liefert die Angaben des PCs, sobald er fertig ist."""
        with self.s:
            try:
                self.l.senden(b'{"ja": true}')
                if _json(self.l.zeile(90))["fertig"] is not True:
                    raise Fehler(tr("Der andere PC konnte den Zugang nicht einrichten. Dort steht, warum."))
            except (OSError, EOFError, ValueError, KeyError, TypeError):
                raise Fehler(tr("Der andere PC hat nicht richtig geantwortet.")) from None
        return self.angaben
