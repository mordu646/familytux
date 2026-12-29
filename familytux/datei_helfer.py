"""Läuft auf dem anderen PC als der Benutzer, der dort gerade angemeldet ist, und nimmt Dateien an oder gibt welche heraus.

FamilyTux legt diese Datei dort nicht ab, sondern gibt sie beim Übertragen mit. Weil sie als dieser Benutzer läuft, gehören ihm neue
Dateien von Anfang an, und lesen lässt sich nur, was er selbst lesen darf. Am PC erscheint jedes Mal ein Hinweis.

Die Ausgabe beginnt mit einer Zeile JSON. Beim Annehmen folgt danach die Datei auf der Eingabe, beim Herausgeben auf der Ausgabe.
Das Ablegen ohne zu überschreiben braucht auch der Adminplatz, darum benutzt dateien.py die ersten Funktionen von hier mit.
"""
import json
import os
import pwd
import re
import shutil
import subprocess
import sys

STUECK = 1 << 18
RESERVE = 200 << 20     # so viel soll auf der Platte frei bleiben
HOECHSTENS = 2000       # Einträge je Ordner
POST = os.path.expanduser("~/.local/state/familytux/post")
MELDUNGEN = "org.freedesktop.Notifications"


def sauberer_name(name):
    """Nur der Dateiname, ohne Ordner und Steuerzeichen und kurz genug für jedes Dateisystem"""
    n = re.sub(r"[\x00-\x1f\x7f/]", "_", name.rsplit("/", 1)[-1]).strip().lstrip(".")
    stamm, ende = os.path.splitext(n)
    ende = ende if len(ende.encode()) <= 20 else ""
    stamm = (stamm if ende else n).encode(errors="replace")[:200].decode(errors="ignore")
    return (stamm + ende) or "Datei"


def ablegen(ordner, name, groesse, lesen, fortschritt=lambda _n: None):
    """Schreibt genau groesse Bytes aus lesen(n) nach ordner und liefert den Namen. Vorhandenes bleibt, die neue heißt dann „Bild (1).png“.
    Kommt weniger an, bleibt nichts liegen, und es gibt None."""
    name = sauberer_name(name)
    teil = os.path.join(ordner, f".{name[:60]}.{os.getpid()}.teil")
    fd = os.open(teil, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "wb") as f:
            da = 0
            while da < groesse:
                daten = lesen(min(STUECK, groesse - da))
                if not daten:
                    return None
                f.write(daten)
                da += len(daten)
                fortschritt(da)
            f.flush()
            os.fsync(f.fileno())
        stamm, ende = os.path.splitext(name)
        for i in range(10000):
            neu = f"{stamm} ({i}){ende}" if i else name
            try:
                os.link(teil, os.path.join(ordner, neu))      # schlägt fehl, wenn es den Namen schon gibt
                return neu
            except FileExistsError:
                continue
        return None
    finally:
        os.unlink(teil)


def heim():
    return os.path.realpath(os.path.expanduser("~"))


def downloads():
    try:
        o = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        o = ""
    if not o.startswith("/") or os.path.realpath(o) == heim():     # Ohne eigenen Ordner nennt xdg-user-dir das Heimverzeichnis.
        o = os.path.join(heim(), "Downloads")
    os.makedirs(o, exist_ok=True)
    return o


def im_heim(pfad):
    """Der echte Pfad, wenn er im Ordner des Benutzers liegt, sonst None. Verknüpfungen nach draußen zählen nicht."""
    p = os.path.realpath(os.path.join(heim(), pfad))
    return p if p == heim() or p.startswith(heim() + "/") else None


def auflisten(pfad):
    """Ordner zuerst, versteckte Einträge fehlen. [Name, ist ein Ordner, Größe, geändert]"""
    liste = []
    with os.scandir(pfad) as d:
        for e in d:
            try:
                if not e.name.startswith(".") and (e.is_dir() or e.is_file()) and im_heim(e.path):
                    s = e.stat()
                    liste.append([e.name, e.is_dir(), s.st_size, int(s.st_mtime)])
            except OSError:
                pass
    return sorted(liste, key=lambda x: (not x[1], x[0].lower()))[:HOECHSTENS]


def melden(**was):
    os.write(1, json.dumps(was).encode() + b"\n")


def _bus():
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def anzeigen(titel, inhalt, knoepfe=(), dringend=False):
        return bus.call_sync(MELDUNGEN, "/org/freedesktop/Notifications", MELDUNGEN, "Notify", GLib.Variant("(susssasa{sv}i)", (
            "FamilyTux", 0, "bid.mordulab.FamilyTux", titel, inhalt, list(knoepfe), {"urgency": GLib.Variant("y", 2 if dringend else 1)}, 0 if dringend else -1)),
            None, 0, 5000, None).unpack()[0]
    return bus, GLib, anzeigen


def hinweis(texte, name=""):
    """Sagt am PC Bescheid. Klappt das nicht, ist die Datei trotzdem übertragen."""
    if texte:
        try:
            _bus()[2](texte[0], texte[1].replace("{}", re.sub("[<>&]", "_", name)))
        except Exception:
            pass


def fragen(titel, inhalt, ja, nein, sekunden):
    """Nur mit einem ausdrücklichen Ja geht es weiter."""
    try:
        bus, GLib, anzeigen = _bus()
        schleife, antwort = GLib.MainLoop(), []

        def da(*s):
            nr_da, wert = s[5].unpack()
            if nr_da == nr:
                antwort.append(s[4] == "ActionInvoked" and wert == "ja")
                schleife.quit()
        nr = 0
        for was in ("ActionInvoked", "NotificationClosed"):
            bus.signal_subscribe(MELDUNGEN, MELDUNGEN, was, None, None, 0, da)
        nr = anzeigen(titel, inhalt, ["ja", ja, "nein", nein], True)
        GLib.timeout_add_seconds(sekunden, schleife.quit)
        schleife.run()
        bus.call_sync(MELDUNGEN, "/org/freedesktop/Notifications", MELDUNGEN, "CloseNotification", GLib.Variant("(u)", (nr,)), None, 0, 3000, None)
        return bool(antwort and antwort[0])
    except Exception:
        return False


def briefe():
    """Nachrichten dieses Kontos ohne Antwort. Geschrieben hat sie post.py, darum gilt hier nichts davon als sicher."""
    aus = []
    for n in sorted(os.listdir(POST))[:50] if os.path.isdir(POST) else ():
        o = os.path.join(POST, n)
        if not re.fullmatch("[0-9]{1,20}", n) or os.path.exists(os.path.join(o, "antwort.json")):
            continue
        try:
            with open(os.path.join(o, "brief.json")) as f:
                b = json.loads(f.read(1 << 14))
            b = {"id": n, "art": b["art"] if b["art"] in ("hilfe", "datei", "bitte") else "hilfe", "text": str(b.get("text", ""))[:500], "name": str(b.get("name", ""))}
            if b["art"] == "datei":
                p = os.path.join(o, sauberer_name(b["name"]))
                b |= {"name": os.path.basename(p), "groesse": os.path.getsize(p), "pfad": os.path.relpath(p, os.path.expanduser("~"))}
            aus.append(b)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    return aus


def antworten(a):
    o = os.path.join(POST, str(int(a["id"])))
    if not os.path.isdir(o):
        return melden(fehler="weg")
    with open(os.path.join(o, "antwort.neu"), "w") as f:
        json.dump({"ja": bool(a["ja"]), "name": a["name"]}, f)
    os.replace(os.path.join(o, "antwort.neu"), os.path.join(o, "antwort.json"))
    for n in os.listdir(o):         # die mitgeschickte Datei hat ihren Zweck erfüllt
        if n not in ("brief.json", "antwort.json"):
            os.unlink(os.path.join(o, n))
    melden(gut=True)
    hinweis(a.get("hinweis"), a["name"])


def main(art, a):
    if art == "briefe":
        return melden(briefe=briefe())
    if art == "antwort":
        return antworten(a)
    if art == "nehmen":
        ordner = downloads()
        if shutil.disk_usage(ordner).free < a["groesse"] + RESERVE:
            return melden(fehler="platz")
        melden(bereit=True)
        name = ablegen(ordner, a["name"], a["groesse"], lambda n: os.read(0, n))
        if name is None:
            return melden(fehler="abgebrochen")
        melden(name=name)
        return hinweis(a.get("hinweis"), name)
    if art == "liste":
        if a.get("frage") and a.get("konto") != pwd.getpwuid(os.getuid()).pw_name and not fragen(*a["frage"]):
            return melden(fehler="abgelehnt")
        p = downloads() if a["pfad"] is None else im_heim(a["pfad"])
        if not p or not os.path.isdir(p):
            return melden(fehler="weg")
        rel = os.path.relpath(p, heim())
        return melden(pfad="" if rel == "." else rel, liste=auflisten(p))
    p = im_heim(a["pfad"])
    if not p or not os.path.isfile(p):
        return melden(fehler="weg")
    with open(p, "rb") as f:
        rest = os.fstat(f.fileno()).st_size
        melden(name=os.path.basename(p), groesse=rest)
        while rest and (daten := f.read(min(STUECK, rest))):
            rest -= len(daten)
            while daten:
                daten = daten[os.write(1, daten):]
    hinweis(a.get("hinweis"), os.path.basename(p))


if __name__ == "__main__":
    try:
        main(sys.argv[1], json.loads(sys.argv[2]))
    except PermissionError:
        melden(fehler="rechte")
    except BrokenPipeError:
        pass
    except OSError as e:
        melden(fehler="platz" if e.errno in (28, 122) else "sonst")
