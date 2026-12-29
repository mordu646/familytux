"""Wann am Adminplatz ein Hinweis kommt, dass am PC des Kindes etwas auffällt. Kein GTK, damit es sich testen lässt.

Grundlage ist nur, was der Dienst ohnehin meldet: gesperrte Seiten und Programme, falsche PINs, ein VPN oder Tor und ob der Schutz
noch wirkt. Texte, Tasten und Bilder liest FamilyTux nicht. Jede Sache meldet sich höchstens einmal am Tag.
"""
from datetime import datetime, timedelta

from .i18n import tr

BEHALTEN = 30           # Alarme je PC
TAGE = 14               # so lange stehen sie im Reiter
OFT = 3                 # so viele Versuche an einem Tag fallen auf
FALSCH = 3              # so viele falsche PINs hintereinander

SEITE, PROGRAMM, WORT, PIN, VPN, TOR, NOT_AUS, ADMIN, FILTER, STUMM = "seite", "programm", "wort", "pin", "vpn", "tor", "notaus", "admin", "filter", "stumm"


def _einmal(z, heute, art, name=""):
    """Heute schon gemeldet? Merkt es sich gleich."""
    k = f"{art} {name}"
    if z.alarm_merker.get(k, [""])[0] == heute:
        return False
    z.alarm_merker[k] = [heute]
    return True


def _versuche(z, heute, b):
    """Versuche an diesem Tag. Der Dienst zählt seit seinem Start, darum zählt hier nur, was dazukommt."""
    k, mal = f"mal {b['kind']} {b['name']}", int(b.get("tries", 0))
    tag, zuletzt, summe = z.alarm_merker.get(k, (heute, 0, 0))
    summe = (summe if tag == heute else 0) + (mal - zuletzt if mal >= zuletzt else mal)
    z.alarm_merker[k] = [heute, mal, summe]
    return summe


def pruefen(z, stand, jetzt):
    """Was in der Antwort des Dienstes neu auffällt: [{"art", "name", "at"}]"""
    heute, aus = jetzt.strftime("%Y-%m-%d"), []
    gestern = (jetzt - timedelta(days=1)).strftime("%Y-%m-%d")
    alt = (jetzt - timedelta(days=TAGE)).isoformat()
    z.auffaellig = [a for a in z.auffaellig if a["at"] > alt]
    z.alarm_merker = {k: w for k, w in z.alarm_merker.items() if w[0] >= gestern}

    def dazu(art, name=""):
        if _einmal(z, heute, art, name):
            aus.append({"art": art, "name": name, "at": jetzt.isoformat(timespec="seconds")})
    for b in stand.get("blocked") or ():
        oft = _versuche(z, heute, b)
        if b["kind"] == "site" and b.get("word") and oft:
            dazu(WORT, b["name"])
        elif oft >= OFT:
            dazu(SEITE if b["kind"] == "site" else PROGRAMM, b["name"])
    for d in stand.get("detours") or ():
        dazu(TOR if d["kind"] == "tor" else VPN, d["name"])
    if stand.get("pin_wrong", 0) >= FALSCH:
        dazu(PIN)
    if not stand.get("emergency_off"):
        z.not_aus_hier = False
    elif not z.not_aus_hier:
        dazu(NOT_AUS)
    if stand.get("child_is_admin"):
        dazu(ADMIN)
    if stand.get("filter_error") and (z.seiten_art or z.woerter):
        dazu(FILTER)
    return aus


def stumm(z, jetzt):
    return [{"art": STUMM, "name": "", "at": jetzt.isoformat(timespec="seconds")}] if _einmal(z, jetzt.strftime("%Y-%m-%d"), STUMM) else []


def satz(a):
    """(Was ist passiert, was man tun kann)"""
    n = a["name"]
    return {
        SEITE: (tr("Mehrmals versucht: {}").format(n), tr("Die Seite ist gesperrt und blieb zu.")),
        PROGRAMM: (tr("Mehrmals gestartet: {}").format(n), tr("Das Programm ist gesperrt und wurde geschlossen.")),
        WORT: (tr("Schlagwort im Namen: {}").format(n), tr("Die Seite blieb zu. Das kann auch ein Versehen oder Werbung gewesen sein.")),
        PIN: (tr("Mehrmals eine falsche PIN"), tr("Jemand hat versucht, die Zeit zu verlängern.")),
        VPN: (tr("Ein VPN ist an: {}").format(n), tr("Damit lassen sich gesperrte Webseiten umgehen. Manche Familien und Schulen brauchen eins.")),
        TOR: (tr("Tor läuft"), tr("Damit lassen sich gesperrte Webseiten umgehen.")),
        NOT_AUS: (tr("Der Not-Aus wurde am PC eingeschaltet"), tr("Gerade gelten dort keine Regeln. Das geht nur mit dem Passwort eines Administrators.")),
        ADMIN: (tr("Das Konto hat jetzt Administratorrechte"), tr("Für Administratoren gilt keine Regel.")),
        FILTER: (tr("Webseiten werden gerade nicht gesperrt"), tr("Oben im Reiter steht, woran es liegt.")),
        STUMM: (tr("Der Dienst antwortet nicht mehr"), tr("Der PC ist an, aber die Bildschirmzeit meldet sich nicht. Starte ihn neu, und wenn das nicht hilft, richte sie noch einmal ein.")),
    }.get(a["art"], (a["art"], ""))


def wann(a):
    return datetime.fromisoformat(a["at"]).astimezone().strftime("%d.%m., %H:%M")
