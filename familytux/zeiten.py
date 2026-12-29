"""Bildschirmzeit: spricht mit dem Hearthguard-Dienst auf dem Kinder-PC und merkt sich hier, was dort gelten soll.

Der Dienst zählt und sperrt selbst, auch wenn dieses Gerät aus ist. Geschickt wird immer der ganze gewünschte Zustand mit
einer steigenden Nummer. Kommt er nicht an, geht er beim nächsten Kontakt noch einmal hinaus.
Kein GTK, damit es sich testen lässt.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import unicodedata
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from . import alarme, skripte, sperrliste
from .auswertung import abschnitte
from .i18n import tr
from .pfade import ORDNER
from .verbindung import Fehler

DATEI = ORDNER / "zeiten.json"
BEHALTEN = 31           # Tage, so lange merkt sich auch der Dienst seine Werte
DIENST = "0.9.0-familytux.6"      # die Version in hearthguard/, erst sie kennt Schlagwörter und erkennt VPN und Tor
PIN_RUNDEN = 300_000
WARTEN = 50             # Sekunden, so lange hält der Dienst eine Antwort zurück, wenn sich nichts ändert
MINDESTENS = (0, 7)     # 0.5 und 0.6 konnten den ganzen PC einfrieren
PROGRAMME = (Path("/usr/libexec/familytux"), Path(__file__).resolve().parent.parent / "bau")
ARCH = {"x86_64": "amd64", "aarch64": "arm64"}


@dataclass
class Zeitplan:
    """Was für das Kind auf einem PC gilt und was der Dienst zuletzt gemeldet hat"""
    geraet: str                     # Kennung des Dienstes
    konto: str
    limit: int = 90                 # Minuten am Tag
    von: str = ""                   # "HH:MM", beide leer = den ganzen Tag
    bis: str = ""
    bonus: dict = field(default_factory=dict)       # Tag: Sekunden
    gesperrt: str = ""              # Tag, an dem "Jetzt sperren" gilt
    aus_um: str = ""                # geplantes Ausschalten als Zeitstempel
    abgeriegelt: bool = False
    zeiten: dict = field(default_factory=dict)      # Tag: Sekunden
    spiele: dict = field(default_factory=dict)      # Tag: {Steam-Nummer: Sekunden}
    nummer: int = 0
    frage: dict = field(default_factory=dict)       # {"at", "minutes"}, das Kind wartet auf eine Antwort
    antwort: dict = field(default_factory=dict)     # {"at", "granted"}, noch nicht angekommen
    version: str = ""
    pin: dict = field(default_factory=dict)         # {"salt", "hash", "rounds"}, die PIN selbst merkt sich FamilyTux nicht
    pin_da: bool = False                            # der Dienst kennt eine PIN
    pin_bonus: dict = field(default_factory=dict)   # Tag: Sekunden, am PC per PIN dazugekommen
    pin_bis: str = ""                               # bis dahin gelten die erlaubten Uhrzeiten nicht
    pin_benutzt: list = field(default_factory=list) # Zeitstempel der letzten Verlängerungen
    pin_falsch: int = 0                             # falsche Versuche seit der letzten richtigen PIN
    seiten_art: str = ""            # Webseiten: "" = alle offen, sonst sperrliste.NICHT oder NUR
    seiten_nicht: list = field(default_factory=list)
    seiten_nur: list = field(default_factory=list)
    programme_art: str = sperrliste.NICHT           # NUR: neue Programme sind erst nach der Freigabe offen
    programme: list = field(default_factory=list)   # Kennungen aus dem App-Menü
    programmnamen: dict = field(default_factory=dict)       # Kennung: Name, zuletzt vom PC geholt
    woerter: list = field(default_factory=list)     # Webseiten mit so einem Wort im Namen bleiben zu
    woerter_aus: list = field(default_factory=list) # trotz Schlagwort freigegebene Seiten
    alarme: bool = True             # Bescheid geben, wenn etwas auffällt, siehe alarme.py
    auffaellig: list = field(default_factory=list)  # die letzten Alarme, der neueste zuerst
    alarm_merker: dict = field(default_factory=dict)
    not_aus_hier: bool = False      # der Not-Aus kam von diesem Gerät
    offen: bool = False             # eine Änderung ist noch nicht angekommen


def tag(jetzt):
    return jetzt.strftime("%Y-%m-%d")


def _minute(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def fenster_rest(von, bis, jetzt):
    """Sekunden bis zum Ende der erlaubten Zeit, 0 = gerade nicht erlaubt, None = keine Grenze. Über Mitternacht geht auch."""
    if not von or not bis or von == bis:
        return None
    s, v, b = jetzt.hour * 3600 + jetzt.minute * 60 + jetzt.second, _minute(von) * 60, _minute(bis) * 60
    if v < b:
        return b - s if v <= s < b else 0
    return 86400 - s + b if s >= v else b - s if s < b else 0


def erlaubt(z, tag):
    """Sekunden für diesen Tag mit allem, was dazukam"""
    return z.limit * 60 + z.bonus.get(tag, 0) + z.pin_bonus.get(tag, 0)


def budget(z, tag):
    """Sekunden, die von der Zeit für diesen Tag noch nicht verbraucht sind"""
    return max(erlaubt(z, tag) - z.zeiten.get(tag, 0), 0)


def mehr(z, tag, sekunden):
    """Das Extra für diesen Tag, wenn noch so viel dazukommt. Was das Kind schon überzogen hat, geht nicht davon ab: Nach dem Ende
    zählt die Zeit weiter, bis es abgemeldet ist, und 15 Minuten sollen 15 Minuten sein."""
    return z.bonus | {tag: z.bonus.get(tag, 0) + max(z.zeiten.get(tag, 0) - erlaubt(z, tag), 0) + sekunden}


def pin_gut(pin):
    return re.fullmatch(r"[0-9]{4,8}", pin) is not None


def pin_pruefwert(pin):
    salz = secrets.token_bytes(16)
    return {"salt": base64.b64encode(salz).decode(), "rounds": PIN_RUNDEN,
            "hash": base64.b64encode(hashlib.pbkdf2_hmac("sha256", pin.encode(), salz, PIN_RUNDEN)).decode()}


def rest(z, jetzt):
    """Sekunden, die heute noch übrig sind. Dieselbe Regel wie im Dienst."""
    if z.gesperrt == tag(jetzt):
        return 0
    r = budget(z, tag(jetzt))
    f = fenster_rest(z.von, z.bis, jetzt)
    if f is not None and z.pin_bis:
        f = max(f, int(datetime.fromisoformat(z.pin_bis).timestamp() - jetzt.timestamp()))
    return r if f is None else min(r, f)


def zeitzone():
    try:
        return os.path.realpath("/etc/localtime").split("/zoneinfo/", 1)[1]
    except IndexError:
        return "UTC"


def _kuerzen(d, jetzt):
    grenze = tag(jetzt - timedelta(days=BEHALTEN))
    for t in [t for t in d if t < grenze]:
        del d[t]


def auftrag(z, jetzt, stufe="", name=""):
    """Der gewünschte Zustand als Nachricht an den Dienst. jetzt mit Zeitzone, stufe und name: siehe steuern.Steuerregeln"""
    heute = tag(jetzt)
    return ({"answer_ask": z.antwort} if z.antwort else {}) | {"seq": z.nummer, "device_id": z.geraet, "desired": {
        "parent_time": jetzt.isoformat(), "time_zone": zeitzone(),
        "rules": {"limit_seconds": z.limit * 60, "from": z.von, "until": z.bis},
        "bonus": z.bonus, "pin": z.pin or None, "blocked_day": z.gesperrt, "shutdown_at": z.aus_um or None, "peers": {},
        "filter": sperrliste.filter_fuer(z, stufe, name), "watch": z.alarme and sperrliste.gilt(stufe),
        "own": {heute: z.zeiten.get(heute, 0)}}}


def uebernehmen(z, stand, jetzt):
    """Trägt ein, was der Dienst meldet. Gezählte Zeit wird nie weniger."""
    for t, s in (stand.get("totals") or {}).items():
        z.zeiten[t] = max(z.zeiten.get(t, 0), int(s))
    z.frage, z.version = stand.get("ask") or {}, stand.get("version", "")
    z.pin_da, z.pin_bonus, z.pin_bis = bool(stand.get("pin_set")), dict(stand.get("pin_bonus") or {}), stand.get("pin_until", "")
    z.pin_benutzt, z.pin_falsch = list(stand.get("pin_used") or ()), stand.get("pin_wrong", 0)
    if stand.get("games_today"):
        z.spiele[tag(jetzt)] = {str(k): int(s) for k, s in stand["games_today"].items()}
    for d in (z.zeiten, z.spiele, z.bonus):
        _kuerzen(d, jetzt)
    if z.aus_um:
        um, fertig = datetime.fromisoformat(z.aus_um), stand.get("shutdown_done")
        if fertig and datetime.fromisoformat(fertig) == um or jetzt - um > timedelta(minutes=10):
            z.aus_um = ""


def kontoname(name, vergeben):
    """Macht aus "Lena Sophie" den Anmeldenamen "lena". Leer, wenn sich keiner bilden lässt."""
    n = name.lower().translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().split()
    n = re.sub(r"[^a-z0-9]", "", n[0]).lstrip("0123456789")[:20] if n else ""
    return next(k for k in (n, *(f"{n}{i}" for i in range(2, 1000))) if k not in vergeben) if n else ""


def programm(arch):
    """Der Dienst für diese Prozessorart. Er kommt mit dem Paket von FamilyTux."""
    for ordner in PROGRAMME:
        p = ordner / f"hearthguard-agent-{ARCH.get(arch, arch)}"
        if p.is_file():
            return p
    raise Fehler(tr("Für diesen PC ({}) fehlt der Dienst für die Bildschirmzeit in deinem FamilyTux.").format(arch))


class Zeiten:
    """Alle Zeitpläne dieses Geräts. ssh braucht agent(server, text), ausfuehren() und ablegen().
    regeln: steuern.Steuerregeln, davon hängt ab, ob die Sperrlisten gelten"""
    def __init__(self, ssh, datei=DATEI, schluessel=None, regeln=None):
        self.ssh, self.datei, self.schluessel, self.regeln = ssh, datei, schluessel, regeln
        self.stand = {}         # Kennung: letzte Antwort des Dienstes, nur im Arbeitsspeicher
        self._neu = {}          # Kennung: Alarme, die noch niemand gesehen hat
        self._schloss = threading.RLock()
        self.plaene, self.namen = {}, {}
        try:
            d = json.loads(datei.read_text()) if datei else {}
            self.plaene = {k: Zeitplan(**p) for k, p in d.get("plaene", {}).items()}
            self.namen = d.get("spielnamen", {})
        except FileNotFoundError:
            pass

    @staticmethod
    def _wer(server):
        return f"{server.adresse}:{server.port}"

    def plan(self, server):
        return self.plaene.get(self._wer(server))

    def lage(self, server):
        z = self.plan(server)
        return self.stand.get(z.geraet) if z else None

    def _sichern(self):
        if self.datei:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            neu = self.datei.with_suffix(".neu")
            with open(os.open(neu, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                json.dump({"plaene": {k: asdict(p) for k, p in self.plaene.items()}, "spielnamen": self.namen}, f, indent=2, ensure_ascii=False)
            neu.replace(self.datei)

    # --- Gespräch mit dem Dienst ---
    def _rufen(self, server, nachricht, zeit=20):
        try:
            a = json.loads(self.ssh.agent(server, json.dumps(nachricht), zeit))
        except ValueError:
            raise Fehler(tr("Der Dienst für die Bildschirmzeit antwortet nicht richtig.")) from None
        if a.get("error"):
            raise Fehler(a["error"])
        return a

    def aendern(self, server, **werte):
        """Neue Regeln. Gespeichert sind sie sofort, kommen sie nicht an, steigt ein Fehler auf und abgleichen() holt es nach."""
        with self._schloss:
            z = self.plan(server)
            for k, v in werte.items():
                setattr(z, k, v)
            z.offen = True
            self._sichern()
        return self.abgleichen(server)

    def warten(self, server):
        """Kehrt zurück, sobald sich auf dem PC etwas geändert hat, etwa eine Frage des Kindes, spätestens nach WARTEN Sekunden.
        True = es gibt etwas Neues"""
        z, stand = self.plan(server), self.lage(server)["rev"]
        return self._rufen(server, {"device_id": z.geraet, "wait": WARTEN, "rev": stand}, WARTEN + 15).get("rev") != stand

    def bonus(self, server, minuten):
        """Weniger als nichts geht nicht: Abgezogen wird höchstens, was heute noch übrig ist."""
        z, heute = self.plan(server), tag(datetime.now())
        dazu = max(minuten * 60, -budget(z, heute)) if minuten < 0 else minuten * 60
        if not dazu:
            return self.lage(server)
        if minuten < 0:
            return self.aendern(server, bonus=z.bonus | {heute: z.bonus.get(heute, 0) + dazu})
        self._nachsehen(server, z, heute)
        return self.aendern(server, bonus=mehr(z, heute, dazu), gesperrt="")

    def _nachsehen(self, server, z, heute):
        """Kurz vor und nach dem Ende zählt jede Sekunde. Vor dem Verlängern den neuesten Stand holen."""
        if budget(z, heute) < 300:
            try:
                self.abgleichen(server)
            except Fehler:
                pass                # Dann gilt, was zuletzt bekannt war, und die Änderung kommt nach.

    def sperren(self, server, ja):
        return self.aendern(server, gesperrt=tag(datetime.now()) if ja else "")

    def pin_setzen(self, server, pin):
        """Damit verlängert man am PC selbst. Leer = keine PIN mehr"""
        return self.aendern(server, pin=pin_pruefwert(pin) if pin else {})

    def ausschalten(self, server, minuten):
        """None = doch nicht"""
        um = "" if minuten is None else (datetime.now().astimezone() + timedelta(minutes=minuten)).replace(microsecond=0).isoformat()
        return self.aendern(server, aus_um=um)

    def anruf(self, server):
        """Klingelt das Kind gerade? Die Uhrzeit, die den Anruf kennzeichnet, oder leer"""
        return ((self.lage(server) or {}).get("call") or {}).get("at", "")

    def anruf_antworten(self, server, wann, ja):
        z = self.plan(server)
        a = self.stand[z.geraet] = self._rufen(server, {"device_id": z.geraet, "answer_call": {"at": wann, "granted": ja}})
        return a

    def antworten(self, server, ja):
        """Die Frage des Kindes nach mehr Zeit"""
        with self._schloss:
            z, heute = self.plan(server), tag(datetime.now())
            if ja and z.frage:
                self._nachsehen(server, z, heute)
            f, z.frage = z.frage, {}
            if not f:
                return None         # schon beantwortet, zum Beispiel über die Benachrichtigung
            z.antwort = {"at": f["at"], "granted": ja}
            return self.aendern(server, **({"gesperrt": "", "bonus": mehr(z, heute, f["minutes"] * 60)} if ja else {}))

    def abgleichen(self, server):
        with self._schloss:         # einer nach dem anderen, sonst überholen sich zwei Nummern
            z, jetzt = self.plan(server), datetime.now().astimezone()
            if not z:
                return None
            z.nummer = max(z.nummer + 1, int(time.time() * 1000))
            if z.aus_um and jetzt - datetime.fromisoformat(z.aus_um) > timedelta(minutes=10):
                z.aus_um = ""       # der PC war aus, dann soll er nicht beim nächsten Start ausgehen
            a = self._rufen(server, auftrag(z, jetzt, *(self.regeln.stufe(server), self.regeln.name(server)) if self.regeln else ()))
            if a.get("device_id") != z.geraet:
                raise Fehler(tr("Unter dieser Adresse meldet sich ein anderer PC. Richte die Bildschirmzeit dort neu ein."))
            uebernehmen(z, a, jetzt)
            z.offen, z.antwort = False, {}
            self.stand[z.geraet] = a
            self._auffaellig(server, z, alarme.pruefen(z, a, jetzt))
            self._sichern()
            return a

    def _auffaellig(self, server, z, neue):
        """Ab 18 geht das niemanden mehr etwas an, dann wird auch nichts aufgehoben."""
        if neue and z.alarme and self.regeln and sperrliste.gilt(self.regeln.stufe(server)):
            z.auffaellig = (neue + z.auffaellig)[:alarme.BEHALTEN]
            self._neu.setdefault(z.geraet, []).extend(neue)

    def neue_alarme(self, server):
        """Was seit dem letzten Mal dazukam"""
        with self._schloss:
            z = self.plan(server)
            return self._neu.pop(z.geraet, []) if z else []

    def dienst_stumm(self, server):
        """Der PC ist an, aber der Dienst antwortet seit Minuten nicht."""
        with self._schloss:
            z = self.plan(server)
            if z:
                self._auffaellig(server, z, alarme.stumm(z, datetime.now().astimezone()))
                self._sichern()

    def alarme_leeren(self, server):
        with self._schloss:
            self.plan(server).auffaellig = []
            self._sichern()

    def programme(self, server):
        """Was auf dem PC im App-Menü des Kindes steht: {Kennung: Name}"""
        a = self._rufen(server, {"device_id": self.plan(server).geraet, "apps": True})
        if a.get("apps") is None:
            raise Fehler(tr("Der Dienst auf dem PC ist zu alt dafür. Erneuere ihn weiter unten."))
        with self._schloss:
            z = self.plan(server)
            z.programmnamen = {p["id"]: p["name"] for p in a["apps"]}
            self._sichern()
        return z.programmnamen

    def not_aus(self, server, an):
        z = self.plan(server)
        with self._schloss:
            z.not_aus_hier = an     # vorher, sonst meldet ein Abgleich dazwischen einen Alarm
            self._sichern()
        a = self._rufen(server, {"device_id": z.geraet, "emergency_off": an})
        if bool(a.get("emergency_off")) != an:
            raise Fehler(tr("Der Not-Aus ist nicht angekommen."))
        self.stand[z.geraet] = a
        return a

    # --- Einrichten ---
    def konten(self, server):
        """(Prozessorart, [(Konto, Anzeigename, hat Administratorrechte)])"""
        a = abschnitte(self.ssh.ausfuehren(server, skripte.KONTEN))
        return a["arch"][0], [(k, name or k, admin == "ja") for k, name, admin in (z.split("\t") for z in a["konten"])]

    def konto_anlegen(self, server, name, passwort):
        """Legt ein Konto ohne Administratorrechte an und liefert seinen Anmeldenamen."""
        name = " ".join(re.sub(r"[:,\\=]", " ", name).split())
        # Auch Namen von Systemdiensten sind vergeben.
        vergeben = set(self.ssh.ausfuehren(server, "getent passwd | cut -d: -f1; getent group | cut -d: -f1\n").split())
        konto = kontoname(name, vergeben)
        if not konto:
            raise Fehler(tr("Aus diesem Namen lässt sich kein Konto bilden. Nimm einen mit Buchstaben von a bis z."))
        self.ssh.ausfuehren(server, skripte.konto_anlegen(konto, name, passwort), 60)
        return konto

    def einrichten(self, server, arch, konto, abriegeln, admin_weg=False):
        """Bringt den Dienst auf den PC. Ein zweites Mal schadet nicht, dann wird er erneuert."""
        if server.benutzer == "root":       # der Dienst lässt root nur noch für seinen eigenen Befehl herein
            raise Fehler(tr("FamilyTux meldet sich auf diesem PC direkt als root an, das geht danach nicht mehr. Stell zuerst unter „Bearbeiten“ ein Konto mit Administratorrechten ein."))
        roh = programm(arch).read_bytes()
        ort = self.ssh.ablegen(server, roh, hashlib.sha256(roh).hexdigest())
        ausgabe = self.ssh.ausfuehren(server, skripte.zeit_einrichten(ort, konto, self.schluessel(), abriegeln, admin_weg), 90)
        a = self._rufen(server, {})
        version = tuple(int(t) for t in a["version"].split(".")[:2])
        if version < MINDESTENS:
            raise Fehler(tr("Auf dem PC läuft eine zu alte Version des Dienstes ({}).").format(a["version"]))
        with self._schloss:
            alt = self.plan(server)
            if alt and alt.geraet == a["device_id"]:
                alt.abgeriegelt = abriegeln
            else:
                self.plaene[self._wer(server)] = Zeitplan(a["device_id"], konto, abgeriegelt=abriegeln)
        self.abgleichen(server)
        return ausgabe

    def entfernen(self, server):
        """Der Dienst hebt alle Sperren auf und löscht sich."""
        z = self.plan(server)
        a = self._rufen(server, {"seq": max(z.nummer + 1, int(time.time() * 1000)), "device_id": z.geraet, "uninstall": True})
        if not a.get("uninstalling"):
            raise Fehler(tr("Der Dienst hat das Entfernen nicht bestätigt."))
        self.vergessen(server)

    def vergessen(self, server):
        with self._schloss:
            z = self.plaene.pop(self._wer(server), None)
            if z:
                self.stand.pop(z.geraet, None)
                self._sichern()

    def umziehen(self, alt, neu):
        """Der PC hat eine neue Adresse. Ob es wirklich derselbe ist, prüft der nächste Abgleich."""
        with self._schloss:
            if self._wer(alt) != self._wer(neu) and self._wer(neu) not in self.plaene and self.plan(alt):
                self.plaene[self._wer(neu)] = self.plaene.pop(self._wer(alt))
                self._sichern()

    # --- Spiele ---
    def spielname(self, nummer):
        """Fragt einmal beim Steam-Shop nach. Gesendet wird nur die Nummer des Spiels."""
        if nummer not in self.namen and nummer.isdecimal():
            try:
                with urllib.request.urlopen(f"https://store.steampowered.com/api/appdetails?filters=basic&appids={nummer}", timeout=8) as r:
                    e = json.loads(r.read(1 << 20))[nummer]
                self.namen[nummer] = str(e["data"]["name"])[:60] if e.get("success") else tr("Spiel {}").format(nummer)
                self._sichern()
            except (OSError, ValueError, KeyError, TypeError):
                return tr("Spiel {}").format(nummer)        # beim nächsten Mal wieder versuchen
        return self.namen.get(nummer, nummer)
