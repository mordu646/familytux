"""Eine Aktion auf vielen PCs: Reihenfolge, Probelauf und Ergebnis. Kein GTK, damit es sich testen lässt."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import auswertung, skripte
from .i18n import tr
from .verbindung import Fehler

GLEICHZEITIG = 4        # mehr würde das Heimnetz beim Herunterladen nur verstopfen
NEUSTART_WARTEN = 420   # Sekunden, bis ein PC nach dem Neustart wieder da sein soll

WARTET, LAEUFT, FERTIG, FEHLER, AUSGELASSEN = "wartet", "laeuft", "fertig", "fehler", "ausgelassen"


class Ausgelassen(Exception):
    """Absichtlich nicht gemacht. Das ist kein Fehler und hält die anderen nicht auf."""


class Sammellauf:
    def __init__(self, posten, arbeit, melden, erst_einer=False):
        """arbeit(posten) liefert den Text zum Ergebnis. melden(posten, stand, text) kommt aus fremden Threads."""
        self.posten, self.arbeit, self.melden, self.erst_einer = list(posten), arbeit, melden, erst_einer
        self.stand = {p: WARTET for p in self.posten}
        self.halt = False

    def _setzen(self, p, stand, text=""):
        self.stand[p] = stand
        self.melden(p, stand, text)

    def _einer(self, p):
        if self.halt:
            self._setzen(p, AUSGELASSEN, tr("Nicht mehr gestartet"))
            return
        self._setzen(p, LAEUFT)
        try:
            self._setzen(p, FERTIG, self.arbeit(p) or "")
        except Ausgelassen as a:
            self._setzen(p, AUSGELASSEN, str(a))
        except Exception as e:      # ein PC mit unerwarteter Antwort darf die anderen nicht aufhalten
            self._setzen(p, FEHLER, str(e))

    def laufen(self):
        """Kehrt erst zurück, wenn alle durch sind."""
        rest = list(self.posten)
        if self.erst_einer:
            while rest:             # Wer ausgelassen wird, taugt nicht als Probe. Dann ist der Nächste dran.
                p = rest.pop(0)
                self._einer(p)
                if self.stand[p] == FEHLER:
                    self.halt = True
                if self.stand[p] != AUSGELASSEN:
                    break
        with ThreadPoolExecutor(GLEICHZEITIG) as becken:
            list(becken.map(self._einer, rest))

    def anhalten(self):
        """Was läuft, läuft zu Ende. Neues beginnt nicht mehr."""
        self.halt = True

    def starten(self, fertig):
        def lauf():
            self.laufen()
            fertig()
        threading.Thread(target=lauf, daemon=True).start()


# --- Was auf einem einzelnen PC passiert ---
def paketaktion(ssh, b, name, was=(), art="", zeile=lambda _z: None):
    """Startet eine Aktion aus skripte.BEFEHLE und wartet darauf."""
    s = b.system
    letzte = []

    def merken(z):
        letzte[:] = letzte[-3:] + [z.strip()] if z.strip() else letzte
        zeile(z)
    rc = ssh.verfolgen(b.server, skripte.aktion(name, art or s.paket, was, any(u.flatpak for u in s.updates)), merken)
    if rc:
        raise Fehler(tr("Fehler (Code {}): {}").format(rc, " ".join(letzte)))
    return tr("Fertig.")


def neustart_hindernis(ssh, server):
    """(Wer am Bildschirm sitzt, welche Netzwerktreiber dem neuen Kernel fehlen), frisch abgefragt"""
    a = auswertung.abschnitte(ssh.ausfuehren(server, skripte.NEUSTART_PRUEFEN))
    return [z for z in a["angemeldet"] if z], [z for z in a["treiber"] if z]


def neustart(ssh, b, warten=NEUSTART_WARTEN, pause=5):
    """Startet neu, wenn niemand gestört wird, und wartet, bis der PC wieder da ist."""
    wer, treiber = neustart_hindernis(ssh, b.server)
    if treiber:
        raise Ausgelassen(tr("Dem neuen Kernel fehlt der Netzwerktreiber {}").format(", ".join(treiber)))
    if wer:
        raise Ausgelassen(tr("Gerade angemeldet: {}").format(", ".join(wer)))
    vorher = ssh.ausfuehren(b.server, skripte.STARTKENNUNG)
    ssh.neustarten(b.server, skripte.NEUSTART)
    ende = time.monotonic() + warten
    while time.monotonic() < ende:
        time.sleep(pause)
        try:
            if ssh.ausfuehren(b.server, skripte.STARTKENNUNG, 15) != vorher:
                return tr("Neu gestartet und wieder da.")
        except Fehler:
            pass            # noch nicht oben
    raise Fehler(tr("Nach dem Neustart nicht wieder erreichbar."), "offline")
