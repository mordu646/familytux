"""Die Seite des Kindes: fragt den Dienst auf diesem PC nach der Restzeit und bittet um mehr. Kein GTK, damit es sich testen lässt.

Der Anschluss gehört dem Konto des Kindes und kann nur das. Regeln ändern oder Sperren aufheben geht darüber nicht. Eine PIN prüft der Dienst, nicht dieses Fenster.
"""
import json
import os
import pwd
import socket
import time
from datetime import datetime

from .i18n import tr

WARTEN = 15
ANSCHLUSS = "/run/hearthguard-session/agent.sock"
DIENST = "/usr/local/bin/hearthguard-agent"
STEUERN = "/etc/familytux/steuern"
RUFEN, NEIN = "/var/lib/familytux/rufen", "/var/lib/familytux/nein"


def steuerregel(pfad=STEUERN):
    """Was der Adminplatz hier abgelegt hat: {"stufe": .., "konto": .., "wer": .., "name": ..} oder leer. So kann das kleine Programm erklären, was gilt."""
    try:
        with open(pfad) as f:
            w = json.load(f)
        if w.get("stufe") not in ("klein", "teenie", "gross"):
            return {}
        n = w.get("name")
        return w | {"name": "".join(c for c in n if c.isprintable() and c not in "<>&")[:24] if isinstance(n, str) else ""}
    except (OSError, ValueError, AttributeError):
        return {}


def erwachsen(regel):
    """Gehört der PC laut Adminplatz einem Erwachsenen und keinem Kind?"""
    return regel.get("wer", "") not in ("", "kind")


def bei(regel):
    """Wer sich um den PC kümmert, passend zu "bei", "von" und "zu". Ein eigener Name bleibt immer, wie er ist."""
    return regel.get("name") or (tr("deiner Familie") if erwachsen(regel) else tr("deinen Eltern"))


def anruftitel(regel):
    n = regel.get("name")
    return tr("{} anrufen").format(n) if n else tr("Familie anrufen") if erwachsen(regel) else tr("Eltern anrufen")


def zugang(pfad=ANSCHLUSS):
    """Ist das hier das Konto, für das die Bildschirmzeit gilt?"""
    return os.access(pfad, os.R_OK | os.W_OK) and os.stat(pfad).st_uid == os.getuid()


def betreut():
    """Wird dieser PC von einem anderen betreut? Beim Koppeln entsteht dafür ein eigenes Konto, beim Entkoppeln verschwindet es."""
    try:
        return pwd.getpwnam("familytux").pw_dir == "/home/familytux"
    except KeyError:
        return False


def warten(sekunden=20, pfad=ANSCHLUSS):
    """Nach dem Anmelden: Der Dienst startet vielleicht gerade erst."""
    ende = time.monotonic() + sekunden
    while os.path.exists(DIENST) and not os.path.exists(pfad) and time.monotonic() < ende:
        time.sleep(1)
    return zugang(pfad)


def anrufen(was="", pfad=ANSCHLUSS):
    """was: "start" klingelt am Adminplatz, "stop" legt wieder auf, leer sieht nur nach. Liefert den eigenen Anruf oder {}"""
    return _rufen({"call": was}, 5, pfad).get("call") or {} if zugang(pfad) else rufen(was)


def rufen(was="", ordner=None, nein=None):
    """Dasselbe ohne den Dienst für die Bildschirmzeit: Eine leere Datei heißt „es klingelt“, der Adminplatz sieht über SSH danach (skripte.ruf_warten).
    Beim Annehmen räumt das Fenster für den Anruf sie weg."""
    ordner, nein, ich = ordner or RUFEN, nein or NEIN, f"{os.getuid()}-"
    da = sorted(n for n in os.listdir(ordner) if n.startswith(ich) and os.stat(os.path.join(ordner, n)).st_uid == os.getuid())
    if was in ("start", "stop"):
        for n in da:
            os.unlink(os.path.join(ordner, n))
        da = []
    if was == "start":
        da = [ich + str(int(time.time() * 1000))]
        os.close(os.open(os.path.join(ordner, da[0]), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
    if not da:
        return {}
    try:
        with open(nein) as f:
            abgelehnt = f.read(64).strip() == da[-1]
    except OSError:
        abgelehnt = False
    return {"at": da[-1]} | ({"answer": "no"} if abgelehnt else {})


def ruft_gerade():
    """Hat hier gerade jemand selbst angerufen? Nur dann darf ein Rückruf ohne weitere Frage aufgehen. Danach gilt der Anruf als angekommen."""
    try:
        if zugang():
            ja = anrufen().get("answer") == "yes"
        else:
            a = rufen()
            ja = bool(a) and time.time() - int(a["at"].split("-")[1]) / 1000 < 90
        anrufen("stop")
        return ja
    except (OSError, ValueError):
        return False

def fragen(minuten=0, pin="", stand="", pfad=ANSCHLUSS):
    """Holt den Stand, mit stand erst, wenn er sich geändert hat oder WARTEN Sekunden um sind. Mit minuten bittet es dabei um mehr Zeit, mit pin verlängern die Eltern gleich hier."""
    return _rufen({"pin": pin} if pin else {"ask": minuten} if minuten or not stand else {"wait": WARTEN, "rev": stand}, 5 + (WARTEN if stand else 0), pfad)


def _rufen(nachricht, zeit, pfad):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(zeit)
        s.connect(pfad)
        s.sendall(json.dumps(nachricht).encode() + b"\n")
        with s.makefile() as f:
            return json.loads(f.readline(1 << 16))


def bitte(stand, jetzt, wer=""):
    """(Text zur letzten Frage, darf es jetzt fragen?) wer: siehe bei()"""
    wer = wer or tr("deinen Eltern")
    f = stand.get("ask")
    if not f:
        return "", True
    if not f.get("answer"):
        return tr("Deine Frage ist unterwegs zu {}. Die Antwort kommt, sobald FamilyTux dort offen ist.").format(wer), False
    darf = jetzt >= datetime.fromisoformat(stand["ask_from"])
    return (tr("Ja! Du hast {} Minuten mehr bekommen.").format(f["minutes"]) if f["answer"] == "yes" else tr("Diesmal kam von {} ein Nein.").format(wer)), darf


def uhrzeit(zeitstempel):
    return datetime.fromisoformat(zeitstempel).astimezone().strftime("%H:%M")


def pin_fehler(stand):
    """Warum die PIN nicht galt. Leer = sie galt"""
    art = stand.get("error", "")
    if art and stand.get("pin_from"):
        return tr("Zu viele falsche Versuche. Ab {} geht es wieder.").format(uhrzeit(stand["pin_from"]))
    return {"": "", "pin": tr("Die PIN stimmt nicht."), "locked": tr("Der PC ist für heute gesperrt. Das hebt nur FamilyTux auf dem anderen Gerät auf.")}.get(
        art, tr("Mit PIN geht es gerade nicht."))
