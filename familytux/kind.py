"""Die Seite des Kindes: fragt den Dienst auf diesem PC nach der Restzeit und bittet um mehr. Kein GTK, damit es sich testen lässt.

Der Anschluss gehört dem Konto des Kindes und kann nur das. Regeln ändern oder Sperren aufheben geht darüber nicht.
"""
import json
import os
import socket
import time
from datetime import datetime

from .i18n import tr

ANSCHLUSS = "/run/hearthguard-session/agent.sock"
DIENST = "/usr/local/bin/hearthguard-agent"


def zugang(pfad=ANSCHLUSS):
    """Ist das hier das Konto, für das die Bildschirmzeit gilt?"""
    return os.access(pfad, os.R_OK | os.W_OK) and os.stat(pfad).st_uid == os.getuid()


def warten(sekunden=20, pfad=ANSCHLUSS):
    """Nach dem Anmelden: Der Dienst startet vielleicht gerade erst."""
    ende = time.monotonic() + sekunden
    while os.path.exists(DIENST) and not os.path.exists(pfad) and time.monotonic() < ende:
        time.sleep(1)
    return zugang(pfad)


def fragen(minuten=0, pfad=ANSCHLUSS):
    """Holt den Stand, mit minuten bittet es dabei um mehr Zeit."""
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(5)
        s.connect(pfad)
        s.sendall(json.dumps({"ask": minuten}).encode() + b"\n")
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
