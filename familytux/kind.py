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


def steuerregel(pfad=STEUERN):
    """Was der Adminplatz hier abgelegt hat: {"stufe": .., "konto": ..} oder leer. So kann das kleine Programm erklären, was gilt."""
    try:
        with open(pfad) as f:
            w = json.load(f)
        return w if w.get("stufe") in ("klein", "teenie", "gross") else {}
    except (OSError, ValueError, AttributeError):
        return {}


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
    return _rufen({"call": was}, 5, pfad).get("call") or {}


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


def bitte(stand, jetzt):
    """(Text zur letzten Frage, darf es jetzt fragen?)"""
    f = stand.get("ask")
    if not f:
        return "", True
    if not f.get("answer"):
        return tr("Deine Frage ist unterwegs. Deine Eltern sehen sie, sobald sie FamilyTux offen haben."), False
    darf = jetzt >= datetime.fromisoformat(stand["ask_from"])
    return (tr("Ja! Du hast {} Minuten mehr bekommen.").format(f["minutes"]) if f["answer"] == "yes" else tr("Diesmal haben deine Eltern Nein gesagt.")), darf


def uhrzeit(zeitstempel):
    return datetime.fromisoformat(zeitstempel).astimezone().strftime("%H:%M")


def pin_fehler(stand):
    """Warum die PIN nicht galt. Leer = sie galt"""
    art = stand.get("error", "")
    if art and stand.get("pin_from"):
        return tr("Zu viele falsche Versuche. Ab {} geht es wieder.").format(uhrzeit(stand["pin_from"]))
    return {"": "", "pin": tr("Die PIN stimmt nicht."), "locked": tr("Der PC ist für heute gesperrt. Das hebt nur FamilyTux am Gerät der Eltern auf.")}.get(
        art, tr("Mit PIN geht es gerade nicht."))
