"""Das Protokoll am Adminplatz: Hilferufe, Bitten, Dateien, Anrufe und Auffälliges, für alle PCs. Kein GTK, damit es sich testen lässt.

Aufgehoben werden nur Einträge, nie die Dateien selbst. Alles bleibt auf diesem Gerät, nach einem Jahr fällt es weg.
"""
import csv
import io
import os
import sqlite3
import time
from dataclasses import dataclass

from . import alarme
from .archiv import schluessel
from .i18n import tr
from .pfade import PROTOKOLL

AUFHEBEN = 365 * 86400
HILFE, BITTE, ANGEBOT, GESCHICKT, GEHOLT, ABLAGE_HIN, ABLAGE_HER, ZEIT, ANRUF, ALARM = "hilfe", "bitte", "angebot", "geschickt", "geholt", "ablage_hin", "ablage_her", "zeit", "anruf", "alarm"
GRUPPEN = {"nachrichten": (HILFE, BITTE, ANGEBOT, ZEIT, ANRUF), "dateien": (ANGEBOT, GESCHICKT, GEHOLT, ABLAGE_HIN, ABLAGE_HER, BITTE), "alarme": (ALARM,)}
SPALTEN = "id", "zeit", "wo", "pc", "konto", "art", "text", "datei", "lage", "lage_zeit"


@dataclass
class Eintrag:
    id: str
    zeit: float
    wo: str             # Zugang des PCs, bleibt beim Umbenennen gleich
    pc: str             # wie er damals hieß
    konto: str
    art: str
    text: str
    datei: str
    lage: str
    lage_zeit: float


class Protokoll:
    def __init__(self, pfad=PROTOKOLL):
        try:
            self._oeffnen(pfad)
        except (OSError, sqlite3.Error):        # lieber ohne Protokoll starten als gar nicht
            self._oeffnen(None)

    def _oeffnen(self, pfad):
        if pfad:
            pfad.parent.mkdir(parents=True, exist_ok=True)
            os.close(os.open(pfad, os.O_CREAT | os.O_WRONLY, 0o600))        # darin stehen Nachrichten der Familie
            os.chmod(pfad, 0o600)
        self.db = sqlite3.connect(pfad or ":memory:")
        self.db.execute("CREATE TABLE IF NOT EXISTS eintrag (id TEXT PRIMARY KEY, zeit REAL, wo TEXT, pc TEXT, konto TEXT, art TEXT, "
                        "text TEXT, datei TEXT, lage TEXT, lage_zeit REAL)")
        self.db.execute("DELETE FROM eintrag WHERE zeit < ?", (time.time() - AUFHEBEN,))
        self.db.commit()

    def _tun(self, befehl, werte=()):
        try:
            with self.db:
                self.db.execute(befehl, werte)
        except sqlite3.Error:           # Eine volle Platte darf keine Nachricht aufhalten.
            pass

    def dazu(self, server, art, kennung="", konto="", text="", datei="", lage="", zeit=None):
        """Neuer Eintrag. Dieselbe Kennung am selben PC zählt nur einmal."""
        jetzt = time.time()
        wo = schluessel(server)
        zeit = min(zeit or jetzt, jetzt)        # Die Uhr am anderen PC könnte vorgehen.
        self._tun("INSERT OR IGNORE INTO eintrag VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (f"{wo} {art} {kennung or time.time_ns()}", zeit, wo, server.name, konto, art, text, datei, lage, jetzt if lage else 0))

    def lage(self, server, art, kennung, lage, datei=""):
        """Was daraus wurde. Die erste Antwort gilt."""
        self._tun("UPDATE eintrag SET lage = ?, lage_zeit = ?, datei = CASE WHEN ? = '' THEN datei ELSE ? END WHERE id = ? AND lage = ''",
                  (lage, time.time(), datei, datei, f"{schluessel(server)} {art} {kennung}"))

    def nur_noch(self, server, kennungen):
        """Offene Nachrichten, die am anderen PC nicht mehr warten, hat jemand zurückgenommen, vielleicht als FamilyTux hier zu war."""
        for e in self.lesen(server):
            kennung = e.id.partition(f" {e.art} ")[2]
            if not e.lage and e.art in (HILFE, BITTE, ANGEBOT) and kennung not in kennungen:
                self.lage(server, e.art, kennung, "zurueck")

    def umziehen(self, alt, neu):
        """Hat der PC einen neuen Zugang, gehören seine Einträge weiter zu ihm."""
        a, n = schluessel(alt), schluessel(neu)
        if a != n:
            self._tun("UPDATE OR IGNORE eintrag SET wo = ?, id = ? || substr(id, ?) WHERE wo = ?", (n, n, len(a) + 1, a))

    def lesen(self, server=None, gruppe="", ab=0, anzahl=-1):
        """Die neuesten zuerst"""
        wo, werte = [], []
        if server:
            wo.append("wo = ?")
            werte.append(schluessel(server))
        if gruppe:
            arten = GRUPPEN[gruppe]
            wo.append(f"art IN ({','.join('?' * len(arten))})")
            werte += arten
        try:
            return [Eintrag(*z) for z in self.db.execute(
                f"SELECT {','.join(SPALTEN)} FROM eintrag {'WHERE ' + ' AND '.join(wo) if wo else ''} ORDER BY zeit DESC, rowid DESC LIMIT ? OFFSET ?", (*werte, anzahl, ab))]
        except sqlite3.Error:
            return []

    def leeren(self, server=None):
        self._tun("DELETE FROM eintrag" + (" WHERE wo = ?" if server else ""), (schluessel(server),) if server else ())


# --- Lesbar machen ---
def titel(e):
    wer = e.konto or e.pc
    if e.art == ALARM:
        return alarme.satz({"art": e.text, "name": e.datei})[0]
    return {HILFE: tr("{} braucht Hilfe"), BITTE: tr("{} bittet um eine Datei"), ANGEBOT: tr("{} schickt eine Datei"), ZEIT: tr("{} möchte mehr Zeit"),
            ANRUF: tr("Anruf von {}"), GESCHICKT: tr("Datei an {} geschickt"), GEHOLT: tr("Datei von {} geholt"),
            ABLAGE_HIN: tr("Zwischenablage an {} geschickt"), ABLAGE_HER: tr("Zwischenablage von {} geholt")}[e.art].format(wer)


def inhalt(e):
    """Dateiname und Nachricht in einer Zeile"""
    if e.art == ALARM:
        return ""
    if e.art == ZEIT:
        return tr("{} Minuten").format(e.text)
    return " · ".join(t for t in (e.datei, tr("„{}“").format(" ".join(e.text.split())) if e.text else "") if t)


def ergebnis(e):
    if e.art == ALARM:
        return ""
    return {"": tr("Offen"), "gesehen": tr("Gesehen"), "ja": tr("Ja"), "nein": tr("Nein"), "da": tr("Angekommen"), "panne": tr("Nicht angekommen"),
            "zurueck": tr("Zurückgenommen"), "verpasst": tr("Verpasst")}.get(e.lage, e.lage)


def _zelle(t):
    """Eine Tabelle würde Text mit diesen Zeichen am Anfang als Formel ausführen, und der Text kommt vom anderen PC."""
    t = " ".join(t.split())
    return "'" + t if t[:1] in ("=", "+", "-", "@") else t


def als_tabelle(eintraege):
    aus = io.StringIO()
    w = csv.writer(aus)
    w.writerow([tr("Datum"), tr("Uhrzeit"), tr("PC"), tr("Konto"), tr("Was"), tr("Datei"), tr("Nachricht"), tr("Ergebnis"), tr("Beantwortet am")])
    for e in eintraege:
        t = time.localtime(e.zeit)
        w.writerow([time.strftime("%Y-%m-%d", t), time.strftime("%H:%M", t), *map(_zelle, (
            e.pc, e.konto, titel(e), "" if e.art == ALARM else e.datei, "" if e.art == ALARM else inhalt(e) if e.art == ZEIT else e.text, ergebnis(e))),
            time.strftime("%Y-%m-%d %H:%M", time.localtime(e.lage_zeit)) if e.lage_zeit and e.lage_zeit - e.zeit > 1 else ""])
    return aus.getvalue()
