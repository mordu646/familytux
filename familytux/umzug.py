"""FamilyTux selbst sichern und auf einem neuen PC zurückholen, ohne dort alles neu zu koppeln. Kein GTK, damit es sich testen lässt.

Heraus kommt eine normale .tar.gz.gpg, wie bei den anderen Sicherungen. Darin steckt auch der Schlüssel, der mit Administratorrechten auf
alle gekoppelten PCs kommt, darum gibt es sie nur verschlüsselt. Unverschlüsselt landet beim Lesen nichts auf der Platte.
"""
import gzip
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from . import __version__, i18n, sicherung, verbindung
from .angebot import SCHLUESSEL
from .i18n import tr
from .pfade import ORDNER, PROTOKOLL
from .verbindung import Fehler

SERVER, ANGABEN, KEY, BEKANNT, LOG = "server.json", "angaben.json", "schluessel", "bekannt.txt", "protokoll.db"
EINSTELLUNGEN = (SERVER, "steuern.json", "zeiten.json", "sicherung.json", "einstellungen.json", "einladungen.json", "unterwegs.json", "rclone.conf")
HOECHSTENS = 200 << 20
UMGEBUNG = "FAMILYTUX_UMZUG"
MELDUNG = []            # was nach dem Neustart zu sagen ist: (Titel, Text)


def dateiname():
    return f"FamilyTux_{time.strftime('%Y-%m-%d')}{sicherung.ENDUNG}"


def kennungen(liste):
    """Woran sich erkennen lässt, ob seit der letzten Sicherung PCs dazukamen"""
    return sorted(f"{s.benutzer}@{s.adresse}:{s.port}" for s in liste)


def _wer(s):
    return s.adresse if s.port in (0, 22) else f"[{s.adresse}]:{s.port}"


def _bekannte(liste, datei):
    """Die Einträge aus known_hosts für unsere PCs. Ohne sie würde SSH auf dem neuen PC die Verbindung ablehnen."""
    aus = []
    for s in liste:
        p = subprocess.run(["ssh-keygen", "-F", _wer(s), "-f", str(datei)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        aus += [z for z in p.stdout.splitlines() if z and not z.startswith("#")]
    return "".join(z + "\n" for z in dict.fromkeys(aus))


def sammeln(liste, ordner=ORDNER, key=SCHLUESSEL, log=PROTOKOLL):
    """{Name: Inhalt}"""
    aus = {n: (ordner / n).read_bytes() for n in EINSTELLUNGEN if (ordner / n).is_file()}
    aus[SERVER] = verbindung.als_text(liste).encode()
    if key.is_file():
        aus[KEY] = key.read_bytes()
    if log.is_file():
        try:
            db = sqlite3.connect(log)
            aus[LOG] = db.serialize()
            db.close()
        except sqlite3.Error:           # Auch ohne Protokoll ist die Sicherung etwas wert.
            pass
    aus[BEKANNT] = _bekannte(liste, key.with_name("known_hosts")).encode()
    aus[ANGABEN] = json.dumps({"familytux": __version__, "wann": int(time.time()), "heim": str(Path.home()), "key": str(key)}).encode()
    return aus


def packen(inhalt):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for name, daten in inhalt.items():
            m = tarfile.TarInfo("familytux/" + name)
            m.size, m.mode, m.mtime = len(daten), 0o600, int(time.time())
            t.addfile(m, io.BytesIO(daten))
    return b.getvalue()


def auspacken(roh):
    """Nimmt nur, was hineingehört. Fehler, wenn es keine Sicherung von FamilyTux selbst ist"""
    aus = {}
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(roh)) as g:
            daten = g.read(HOECHSTENS + 1)
        if len(daten) > HOECHSTENS:
            raise ValueError
        with tarfile.open(fileobj=io.BytesIO(daten)) as t:
            for m in t:
                name = m.name.removeprefix("familytux/")
                if m.isfile() and m.name != name and name in (*EINSTELLUNGEN, ANGABEN, KEY, BEKANNT, LOG):
                    aus[name] = t.extractfile(m).read()
        angaben = json.loads(aus[ANGABEN])
        if not all(isinstance(angaben[k], t) for k, t in (("wann", int), ("heim", str), ("key", str))):
            raise ValueError
        for n in EINSTELLUNGEN:
            if n.endswith(".json") and n in aus:
                json.loads(aus[n])
        verbindung.aus_text(aus[SERVER].decode())
    except (tarfile.TarError, EOFError, OSError, ValueError, KeyError, TypeError, AttributeError):
        raise Fehler(tr("Das ist keine Sicherung von FamilyTux selbst. Sicherungen eines PCs holst du auf seiner Seite unter „Sicherung“ zurück.")) from None
    return aus


def schreiben(inhalt, passwort, ziel, lauf):
    """Verschlüsselt nach ziel und liest zur Probe alles noch einmal."""
    ziel = Path(ziel)
    neu = ziel.with_name(f".{ziel.name}.teil")
    try:
        with tempfile.TemporaryFile() as fehler:
            with open(os.open(neu, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as aus:
                p = sicherung.verschluesseln(lauf, passwort, aus, fehler)
                p.communicate(packen(inhalt))
                aus.flush()
                try:
                    os.fsync(aus.fileno())
                except OSError:         # über Dateien eingebundene Freigaben kennen das nicht
                    pass
            fehler.seek(0)
            text = fehler.read().decode(errors="replace").strip()
        lauf.pruefen()
        if p.returncode:
            raise Fehler(tr("Verschlüsseln fehlgeschlagen: {}").format(text.splitlines()[-1] if text else p.returncode))
        if lesen(neu, passwort, lauf) != inhalt:
            raise Fehler(tr("Das Archiv ist beschädigt oder unvollständig."))
        neu.replace(ziel)
    except OSError as e:
        raise Fehler(tr("Speichern fehlgeschlagen: {}").format(e.strerror or e)) from None
    finally:
        neu.unlink(missing_ok=True)


def lesen(datei, passwort, lauf):
    if Path(datei).stat().st_size > HOECHSTENS:
        raise Fehler(tr("Das ist keine Sicherung von FamilyTux selbst. Sicherungen eines PCs holst du auf seiner Seite unter „Sicherung“ zurück."))
    with open(datei, "rb") as roh, tempfile.TemporaryFile() as fehler:
        p = sicherung.entschluesseln(lauf, passwort, roh, fehler)
        klar, _ = p.communicate()
        lauf.pruefen()
        fehler.seek(0)
        text = fehler.read().decode(errors="replace").lower()
    if sicherung.falsches_passwort(text):
        raise Fehler(tr("Das Passwort passt nicht zu diesem Archiv."), "passwort")
    if p.returncode:
        raise Fehler(tr("Das Archiv ist beschädigt oder unvollständig."))
    return auspacken(klar)


def pcs(inhalt):
    """Die PCs in der Sicherung, mit Pfaden für dieses Gerät: Hier kann der Benutzer anders heißen."""
    a, aus = json.loads(inhalt[ANGABEN]), []
    for s in verbindung.aus_text(inhalt[SERVER].decode()):
        if s.schluessel == a["key"]:
            s.schluessel = str(SCHLUESSEL)
        elif s.schluessel.startswith(a["heim"].rstrip("/") + "/"):
            s.schluessel = str(Path.home() / s.schluessel[len(a["heim"].rstrip("/")) + 1:])
        aus.append(s)
    return aus


def einsetzen(inhalt, ordner=ORDNER, key=SCHLUESSEL, log=PROTOKOLL):
    """Schreibt alles an seinen Platz. Was vorher da war, kommt in einen eigenen Ordner, dessen Pfad es liefert, oder None.
    Geht etwas schief, liegt danach wieder das Alte da."""
    liste = pcs(inhalt)
    ziele = {ordner / n: inhalt.get(n) for n in EINSTELLUNGEN}
    ziele[ordner / SERVER] = verbindung.als_text(liste).encode()
    if LOG in inhalt:
        ziele[log] = inhalt[LOG]
    if KEY in inhalt:
        ziele |= {key: inhalt[KEY], key.with_name(key.name + ".pub"): None}      # den öffentlichen Teil liest FamilyTux aus dem privaten
    alt = ordner / time.strftime("vorher-%Y-%m-%d_%H-%M-%S")
    weg = []
    for o in (ordner, key.parent, log.parent):
        o.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        for ziel in ziele:
            if ziel.exists():
                alt.mkdir(mode=0o700, exist_ok=True)
                dort = alt / (("ssh-" if ziel.parent == key.parent else "") + ziel.name)
                dort.write_bytes(ziel.read_bytes())
                dort.chmod(0o600)
                weg.append((ziel, dort))
        for ziel, daten in ziele.items():
            if daten is None:
                ziel.unlink(missing_ok=True)
                continue
            neu = ziel.with_name(ziel.name + ".neu")
            with open(os.open(neu, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                f.write(daten)
            neu.replace(ziel)
    except OSError:
        for ziel in ziele:
            ziel.unlink(missing_ok=True)
        for ziel, dort in weg:
            ziel.write_bytes(dort.read_bytes())
            ziel.chmod(0o600)
        raise
    zeilen = [z for z in inhalt.get(BEKANNT, b"").decode(errors="replace").splitlines() if re.fullmatch(r"[^\s#@]\S* [a-z][a-z0-9@.-]* [A-Za-z0-9+/]+={0,2}(?: .*)?", z)]
    if zeilen:
        bekannt = key.with_name("known_hosts")
        for s in liste if bekannt.exists() else ():
            subprocess.run(["ssh-keygen", "-R", _wer(s), "-f", str(bekannt)], capture_output=True, stdin=subprocess.DEVNULL)
        da = bekannt.read_text(errors="replace") if bekannt.exists() else ""
        with open(os.open(bekannt, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "w") as f:
            f.write(("\n" if da and not da.endswith("\n") else "") + "".join(z + "\n" for z in zeilen))
    return alt if weg else None


# --- Neustart ---
# FamilyTux hat seine Einstellungen im Speicher und schreibt sie laufend. Darum setzt erst ein frischer Start die alten ein, bevor er sie liest.
def neu_starten(inhalt):
    """Kehrt nicht zurück. Der Inhalt geht über den Arbeitsspeicher an den neuen Start."""
    fd = os.memfd_create("familytux")       # wird beim Neustart nicht geschlossen, siehe unten
    with open(os.dup(fd), "wb") as f:
        f.write(packen(inhalt))
    os.set_inheritable(fd, True)
    os.environ[UMGEBUNG] = str(fd)
    os.execv(sys.executable, sys.orig_argv)


def nach_neustart():
    """Ganz am Anfang aufrufen. Setzt ein, was neu_starten übergeben hat."""
    fd = os.environ.pop(UMGEBUNG, "")
    if not fd.isdecimal():
        return
    try:
        with open(int(fd), "rb") as f:
            f.seek(0)
            inhalt = auspacken(f.read())
        alt = einsetzen(inhalt)
    except (OSError, Fehler) as e:
        MELDUNG.append((tr("Hat nicht geklappt"), tr("Es ist alles noch so wie vorher. {}").format(e)))
        return
    i18n.neu_laden()
    liste = pcs(inhalt)
    fremd = [s.name for s in liste if s.schluessel != str(SCHLUESSEL)]
    t = [tr("Wieder da: {}.").format(", ".join(s.name for s in liste)) if liste else tr("In der Sicherung waren keine PCs."),
         tr("Es gelten die Regeln aus der Sicherung. Hast du danach noch etwas geändert, schau im Reiter „Regeln“ nach.")]
    if fremd:
        t.append(tr("Diese hast du ohne Kopplung eingetragen, sie brauchen hier noch deinen eigenen SSH-Schlüssel: {}.").format(", ".join(fremd)))
    t.append(tr("Benutz FamilyTux nur noch auf diesem PC, sonst überschreiben sich beide."))
    if alt and any((alt / n).exists() for n in ("server.json", "ssh-familytux")):
        t.append(tr("Was vorher hier war, liegt in {}.").format(alt))
    MELDUNG.append((tr("FamilyTux ist umgezogen"), "\n\n".join(t)))
