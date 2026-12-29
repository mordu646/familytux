"""Die Passphrase für den Schlüssel zu den gekoppelten PCs, ~/.ssh/familytux. Ohne GTK.

Ist er geschützt, startet FamilyTux einen eigenen ssh-agent und gibt ihm den Schlüssel einmal. So laufen alle Abfragen im Hintergrund weiter,
und auf der Platte liegt er nur verschlüsselt. Der Agent endet mit FamilyTux, auch wenn es abstürzt.
"""
import itertools
import os
import subprocess
import threading
from pathlib import Path

from . import angebot
from .angebot import SCHLUESSEL, geschuetzt, oeffentlich
from .i18n import tr
from .pfade import SERVERLISTE
from .verbindung import STEUERUNG, Fehler

HELFER = Path(__file__).with_name("passphrase.sh")
ZAEHLER = itertools.count(1)


def _rufen(befehl, *zeilen, **umgebung):
    """zeilen: was der Reihe nach auf die Fragen nach einer Passphrase geantwortet wird"""
    return subprocess.run(befehl, input="".join(z + "\n" for z in zeilen), capture_output=True, text=True, timeout=60,
                          env={**os.environ, "LC_ALL": "C", "SSH_ASKPASS": str(HELFER), "SSH_ASKPASS_REQUIRE": "force", **umgebung})


def _beenden(agent, dose):
    subprocess.run(["ssh-add", "-q", "-D"], capture_output=True, stdin=subprocess.DEVNULL, env={**os.environ, "SSH_AUTH_SOCK": str(dose)})
    agent.stdin.close()
    try:
        agent.wait(5)
    except subprocess.TimeoutExpired:
        agent.kill()
        agent.wait()
    dose.unlink(missing_ok=True)


class Tresor:
    def __init__(self, pfad=SCHLUESSEL, ordner=STEUERUNG):
        self.pfad, self.ordner = Path(pfad), Path(ordner)
        self._agent, self._schloss = None, threading.Lock()     # (Prozess, Dose), sobald der Schlüssel darin liegt
        self._versucht = threading.Event()
        self._versucht.set()

    # --- Zustand ---
    def geschuetzt(self):
        return geschuetzt(self.pfad)

    def offen(self):
        a = self._agent
        return bool(a) and a[0].poll() is None and a[1].exists()

    def zu(self):
        return self.geschuetzt() and not self.offen()

    def erst_versuchen(self):
        """Bis versucht() warten Verbindungen einen Moment, statt gleich zu melden, dass der Schlüssel gesperrt ist."""
        self._versucht.clear()

    def versucht(self):
        self._versucht.set()

    # --- Verbindungen ---
    def meint(self, server):
        return bool(server.schluessel) and os.path.expanduser(server.schluessel) == str(self.pfad)

    def optionen(self, server):
        """Was ssh zusätzlich braucht. Fehler, solange der Schlüssel gesperrt ist"""
        if not self.meint(server) or not self.geschuetzt():
            return []
        if threading.current_thread() is not threading.main_thread():
            self._versucht.wait(15)
        a = self._agent
        if not a or not self.offen():
            raise Fehler(tr("Der Schlüssel zu deinen PCs ist noch gesperrt. FamilyTux braucht die Passphrase."), "gesperrt")
        return ["-o", f"IdentityAgent={a[1]}", "-o", "ForwardAgent=no"]

    # --- Öffnen und schließen ---
    def oeffnen(self, wort):
        with self._schloss:
            self.ordner.mkdir(mode=0o700, parents=True, exist_ok=True)
            # Jedes Mal ein neuer Name: Ein alter Agent räumt beim Beenden seine eigene Dose weg, und das bis zu zehn Sekunden später.
            dose = self.ordner / f"agent-{os.getpid()}-{next(ZAEHLER)}"
            dose.unlink(missing_ok=True)
            # Der Agent lebt so lange wie cat, und cat so lange, wie FamilyTux die Leitung hält.
            try:
                agent = subprocess.Popen(["ssh-agent", "-a", str(dose), "sh", "-c", "echo da; exec cat >/dev/null"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError as e:
                raise Fehler(str(e)) from None
            bereit = agent.stdout.readline()
            agent.stdout.close()
            p = _rufen(["ssh-add", "-q", str(self.pfad)], wort, SSH_AUTH_SOCK=str(dose)) if bereit else None
            if p is None or p.returncode:
                _beenden(agent, dose)
                raise _deuten(p, self.pfad) if p else Fehler(tr("Der Schlüssel {} lässt sich nicht lesen.").format(self.pfad))
            alt, self._agent = self._agent, (agent, dose)
            if alt:
                _beenden(*alt)

    def schliessen(self):
        with self._schloss:
            alt, self._agent = self._agent, None
            if alt:
                _beenden(*alt)

    # --- Ändern ---
    def umschluesseln(self, alt, neu, ordner=SERVERLISTE.parent):
        """alt und neu: Passphrasen, leer = ohne. Arbeitet an einer Kopie und tauscht sie erst aus, wenn sie sich öffnen lässt."""
        angebot.eigener_schluessel(self.pfad)       # gibt es noch keinen, entsteht er hier
        kennung = oeffentlich(self.pfad)
        war = self.geschuetzt()
        kopie = self.pfad.with_name(self.pfad.name + ".neu")
        try:
            kopie.unlink(missing_ok=True)
            with open(os.open(kopie, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                f.write(self.pfad.read_bytes())
            p = _rufen(["ssh-keygen", "-q", "-p", "-a", "32", "-f", str(kopie)], *([alt] if war else []), neu, neu)
            if p.returncode:
                raise _deuten(p, self.pfad)
            if geschuetzt(kopie) != bool(neu) or oeffentlich(kopie) != kennung or \
                    _rufen(["ssh-keygen", "-y", "-f", str(kopie)], *([neu] if neu else [])).stdout.split()[:2] != kennung.split():
                raise Fehler(tr("Der neue Schlüssel ließ sich nicht prüfen. Es bleibt alles, wie es war."))
            with open(kopie, "rb") as f:
                os.fsync(f.fileno())
            kopie.replace(self.pfad)
        except OSError as e:
            raise Fehler(tr("Speichern fehlgeschlagen: {}").format(e.strerror or e)) from None
        finally:
            kopie.unlink(missing_ok=True)
        # Beim Umziehen hebt FamilyTux den alten Schlüssel auf. Ist es derselbe, soll er dort nicht offen liegen bleiben.
        for f in ordner.glob("vorher-*/ssh-" + self.pfad.name):
            try:
                if oeffentlich(f) == kennung:
                    f.write_bytes(self.pfad.read_bytes())
            except (OSError, Fehler, angebot.Fehler):
                pass
        if neu:
            self.oeffnen(neu)
        else:
            self.schliessen()


def _deuten(p, pfad):
    if "passphrase" in p.stderr.lower() or not p.stderr.strip():
        return Fehler(tr("Die Passphrase stimmt nicht."), "passwort")
    return Fehler(tr("Der Schlüssel {} lässt sich nicht lesen.").format(pfad) + " " + p.stderr.strip().splitlines()[-1])
