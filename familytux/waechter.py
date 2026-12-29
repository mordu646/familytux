"""Fragt jeden PC in einem eigenen Thread ab und meldet Änderungen im GTK-Hauptprogramm."""
import threading
import time
from collections import deque

from gi.repository import GLib, GObject

from . import auswertung, skripte
from .i18n import tr
from .verbindung import Fehler

TAKT = 5            # Sekunden zwischen zwei Messungen, solange die Seite des PCs offen ist
TAKT_FERN = 60      # sonst: Das schont die Akkus und beide Prozessoren
TAKT_OFFLINE = 20
TAKT_WEG = 30       # Antwortzeit messen
TAKT_SYSTEM = 900
VERLAUF = 120       # Messpunkte. Gezeigt werden davon die letzten zehn Minuten


class Beobachter(GObject.Object):
    __gsignals__ = {"neu": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, server, ssh, archiv):
        super().__init__()
        self.server, self.ssh, self.archiv = server, ssh, archiv
        self.schreibt = False                   # eine Wiederherstellung schreibt gerade auf den PC
        self.sicherung_alter = lambda: None     # Tage seit der letzten Sicherung
        self.status = "verbinde"     # verbinde, online, offline, fehler
        self.meldung = ""
        self.fehlerart = ""
        self.metriken = None
        self.system = None
        self.weg = None              # (ms, LAN/WAN/VPN)
        self.verlauf = {k: deque(maxlen=VERLAUF) for k in ("cpu", "ram", "platte", "runter", "hoch")}
        self.nah = False             # Seite ist offen, also öfter messen
        self.vorgang = ""            # Text, solange eine Aktion läuft
        self.schlange = []           # eingereihte Aktionen: [(name, was, art, schon bestätigt)]
        self.belegt = False          # eine Paketaktion wartet noch auf Vorschau, Antwort oder Passwort
        self.zeitfehler = ""         # warum der letzte Abgleich der Bildschirmzeit nicht ging
        self.ssh_lage = ""           # an, aus, fest oder leer = unbekannt, siehe skripte.SSH_LAGE
        self.vorgemerkt = False      # Updates nachholen, sobald der PC wieder da ist
        self._wecker = threading.Event()
        self._ende = False
        self._system_faellig = 0
        threading.Thread(target=self._schleife, daemon=True).start()

    def beenden(self):
        self._ende = True
        self._wecker.set()

    def auffrischen(self):
        """Sofort alles neu abfragen."""
        self._system_faellig = 0
        self._wecker.set()

    def beobachten(self, nah):
        self.nah = nah
        if nah:
            self._wecker.set()

    def _melden(self, **werte):
        def setzen():
            if self._ende:
                return
            punkt = werte.get("metriken")
            for k, v in werte.items():
                setattr(self, k, v)
            if werte.get("system") and werte["system"].ssh:
                self.ssh_lage = werte["system"].ssh
            if punkt and punkt.cpu is not None:
                for k in self.verlauf:
                    self.verlauf[k].append((time.time(), getattr(punkt, k)))
                self.archiv.merken(self.server, punkt)
            self.emit("neu")
        GLib.idle_add(setzen)

    def _schleife(self):
        vorher, weg_faellig = None, 0
        while not self._ende:
            self._wecker.clear()
            pause = TAKT if self.nah else TAKT_FERN
            try:
                if time.monotonic() >= weg_faellig:
                    self._melden(weg=self.ssh.erreichbar(self.server))
                    weg_faellig = time.monotonic() + TAKT_WEG
                m = auswertung.metriken(self.ssh.ausfuehren(self.server, skripte.METRIKEN), vorher)
                if vorher is None:
                    pause = 1.5      # CPU und Netz brauchen eine zweite Messung
                vorher = m
                self._melden(metriken=m, status="online", meldung="", fehlerart="")
                if time.monotonic() >= self._system_faellig:
                    # Erst den Termin setzen: Ein auffrischen() während der Abfrage soll nicht verloren gehen.
                    self._system_faellig = time.monotonic() + TAKT_SYSTEM
                    s = auswertung.system(self.ssh.ausfuehren(self.server, skripte.SYSTEM, 240))
                    if s.neu_anmelden:
                        self.ssh.neu_anmelden(self.server)
                    self._melden(system=s)
            except Fehler as f:
                vorher, weg_faellig, pause = None, 0, TAKT_OFFLINE
                self._system_faellig = 0
                if f.art in ("schluessel", "hostkey", "gesperrt"):
                    pause = None     # Nicht weiter anklopfen, sonst sperrt fail2ban das Gerät. Weiter mit auffrischen().
                self._melden(status="offline" if f.art == "offline" else "fehler", meldung=str(f), fehlerart=f.art)
            except Exception as e:   # unerwartete Ausgabe darf die Abfrage nicht für immer beenden
                vorher, pause = None, TAKT_OFFLINE
                self._system_faellig = 0
                self._melden(status="fehler", meldung=tr("Antwort nicht verstanden: {}").format(e), fehlerart="sonst")
            self._wecker.wait(pause)
