"""Läuft auf dem anderen PC als der Benutzer, der dort gerade angemeldet ist, und nimmt Dateien an oder gibt welche heraus.

FamilyTux legt diese Datei dort nicht ab, sondern gibt sie beim Übertragen mit. Weil sie als dieser Benutzer läuft, gehören ihm neue
Dateien von Anfang an, und lesen lässt sich nur, was er selbst lesen darf. Am PC erscheint jedes Mal ein Hinweis.

Die Ausgabe beginnt mit einer Zeile JSON. Beim Annehmen folgt danach die Datei auf der Eingabe, beim Herausgeben auf der Ausgabe.
Ein Ordner geht als Folge von Einträgen, jeder mit einer Zeile JSON davor. Ebenso läuft die Zwischenablage über diesen Helfer.
Das Ablegen ohne zu überschreiben braucht auch der Adminplatz, darum benutzt dateien.py die ersten Funktionen von hier mit.
"""
import json
import os
import pwd
import re
import select
import shutil
import stat
import subprocess
import sys
import time
import urllib.parse

STUECK = 1 << 18
RESERVE = 200 << 20     # so viel soll auf der Platte frei bleiben
HOECHSTENS = 2000       # Einträge je Ordner
POST = os.path.expanduser("~/.local/state/familytux/post")
MELDUNGEN = "org.freedesktop.Notifications"
FERN = "org.gnome.Mutter.RemoteDesktop"
TEXTARTEN = ("text/plain;charset=utf-8", "UTF8_STRING", "text/plain")
ABLAGE_HOECHSTENS = 30 << 20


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


# --- Ordner ---
def sammeln(wurzel):
    """([(Pfad darin, Größe oder None für einen Ordner)], Summe, wie viele Einträge fehlen). Verknüpfungen und Sonderdateien bleiben weg."""
    liste, summe, fehlt = [], 0, []
    for o, unter, dateien in os.walk(wurzel, onerror=fehlt.append):
        rel = os.path.relpath(o, wurzel)
        for n in sorted(unter):
            if os.path.islink(os.path.join(o, n)):
                fehlt.append(n)
            else:
                liste.append((os.path.normpath(os.path.join(rel, n)), None))
        for n in sorted(dateien):
            try:
                s = os.lstat(os.path.join(o, n))
            except OSError:
                s = None
            if s and stat.S_ISREG(s.st_mode):
                liste.append((os.path.normpath(os.path.join(rel, n)), s.st_size))
                summe += s.st_size
            else:
                fehlt.append(n)
    return liste, summe, len(fehlt)


def ausgeben(wurzel, liste, schreiben, fortschritt=lambda _n: None):
    """Schreibt die Einträge einen nach dem anderen. Was sich nicht lesen lässt, wird nur genannt."""
    da = 0
    for pfad, groesse in liste:
        if groesse is None:
            schreiben(json.dumps({"ordner": os.fsencode(pfad).hex()}).encode() + b"\n")
            continue
        try:
            fd = os.open(os.path.join(wurzel, pfad), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError:
            schreiben(b'{"fehlt": 1}\n')
            continue
        with os.fdopen(fd, "rb") as f:
            rest = os.fstat(fd).st_size
            schreiben(json.dumps({"datei": os.fsencode(pfad).hex(), "groesse": rest}).encode() + b"\n")
            while rest:
                daten = f.read(min(STUECK, rest))
                if not daten:       # wurde gerade kürzer
                    raise EOFError
                schreiben(daten)
                rest -= len(daten)
                da += len(daten)
                fortschritt(da)
    schreiben(b'{"ende": 1}\n')


def _teile(roh):
    """Der Pfad eines Eintrags in Teilen. Er kommt vom anderen PC und darf nicht aus dem Ordner hinausführen."""
    teile = os.fsdecode(bytes.fromhex(roh)).split("/")
    if not teile or any(t in ("", ".", "..") or "\0" in t for t in teile):
        raise ValueError
    return teile


def ordner_ablegen(ordner, name, groesse, f, fortschritt=lambda _n: None):
    """Gegenstück zu ausgeben. f: gepufferter Strom. Liefert (Name, wie viele Dateien fehlen) oder None, dann bleibt nichts liegen."""
    name = sauberer_name(name)
    teil = os.path.join(ordner, f".{name[:60]}.{os.getpid()}.teil")
    os.mkdir(teil, 0o755)
    try:
        da = fehlt = 0
        while True:
            z = json.loads(f.readline(1 << 16))
            if "ende" in z:
                break
            if "fehlt" in z:
                fehlt += 1
                continue
            ziel = os.path.join(teil, *_teile(z.get("ordner") or z["datei"]))
            if "ordner" in z:
                os.makedirs(ziel, 0o755, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(ziel), 0o755, exist_ok=True)
            rest = int(z["groesse"])
            if rest < 0 or da + rest > groesse + RESERVE // 2:      # mehr als angekündigt
                raise ValueError
            with os.fdopen(os.open(ziel, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644), "wb") as aus:
                while rest:
                    daten = f.read1(min(STUECK, rest))
                    if not daten:
                        raise EOFError
                    aus.write(daten)
                    rest -= len(daten)
                    da += len(daten)
                    fortschritt(da)
        os.sync()
        for i in range(10000):
            neu = f"{name} ({i})" if i else name
            try:
                os.mkdir(os.path.join(ordner, neu))     # hält den Namen frei, ein leerer Ordner lässt sich ersetzen
            except FileExistsError:
                continue
            os.rename(teil, os.path.join(ordner, neu))
            return neu, fehlt
        return None
    except (ValueError, KeyError, TypeError, EOFError):
        return None
    finally:
        shutil.rmtree(teil, ignore_errors=True)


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


# --- Zwischenablage ---
def _ablage(gibt_es, tun):
    """Öffnet für einen Moment die Zwischenablage der Sitzung, über dieselbe Schnittstelle von GNOME wie das Steuern.
    gibt_es(Typen): was gerade darin liegt. tun(ruf, warten, lesen_fd) macht die Arbeit und liefert das Ergebnis."""
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def ruf(pfad, was, werte=None, art=FERN + ".Session"):
        return bus.call_sync(FERN, pfad, art, was, werte, None, 0, 5000, None).unpack()

    def fd_ruf(was, werte):
        antwort, fds = bus.call_with_unix_fd_list_sync(FERN, sitzung, FERN + ".Session", was, werte, None, 0, 5000, None, None)
        return fds.get(antwort.unpack()[0])

    def warten(fertig, sekunden):
        ende, schleife = time.monotonic() + sekunden, GLib.MainContext.default()
        wecker = GLib.timeout_add(50, lambda: True)
        while not fertig() and time.monotonic() < ende:
            schleife.iteration(True)
        GLib.source_remove(wecker)
        return fertig()
    try:
        sitzung, = ruf("/org/gnome/Mutter/RemoteDesktop", "CreateSession", art=FERN)
        bus.signal_subscribe(FERN, FERN + ".Session", None, sitzung, None, 0, lambda *s: gibt_es(s[4], s[5].unpack()))
        ruf(sitzung, "Start")
    except GLib.Error:
        return {"fehler": "gesperrt"}
    try:
        ruf(sitzung, "EnableClipboard", GLib.Variant("(a{sv})", ({},)))
        return tun(ruf, fd_ruf, warten, sitzung, GLib)
    except GLib.Error:
        return {"fehler": "ablage"}
    finally:
        try:
            ruf(sitzung, "Stop")
        except GLib.Error:
            pass


def kopierte_dateien(daten):
    """Aus einer Liste kopierter Dateien: [Pfad vom eigenen Ordner aus, ist ein Ordner]. None, wenn es Links ins Netz sind"""
    zeilen = [z.strip() for z in daten.decode(errors="replace").splitlines() if z.strip() and not z.startswith("#")]
    if not all(z.startswith("file://") for z in zeilen):
        return None
    aus = []
    for z in zeilen[:200]:
        p = im_heim(os.fsdecode(urllib.parse.unquote_to_bytes(urllib.parse.urlsplit(z).path)))
        if p and p != heim() and (os.path.isfile(p) or os.path.isdir(p)):
            aus.append([os.path.relpath(p, heim()), os.path.isdir(p)])
    return aus


def ablage_lesen():
    """{"art": "text" oder "bild", "daten"}, {"dateien"} oder {"fehler"}"""
    da = []

    def tun(_ruf, fd_ruf, warten, _sitzung, GLib):
        warten(lambda: da, 2)
        typen = da[-1] if da else []
        if not typen:
            return {"fehler": "leer"}
        if any("passwordManagerHint" in t for t in typen):      # so kennzeichnen Passwortmanager, was niemand mitlesen soll
            return {"fehler": "geheim"}
        if "text/uri-list" in typen:
            e = lesen(fd_ruf, GLib, "text/uri-list")
            liste = kopierte_dateien(e["daten"]) if "daten" in e else None
            if liste is not None:
                return {"dateien": liste} if liste else {"fehler": "draussen"}
        typ = next((t for t in (*TEXTARTEN, "image/png", "text/uri-list") if t in typen), None)
        if not typ:
            return {"fehler": "art"}
        return lesen(fd_ruf, GLib, typ)

    def lesen(fd_ruf, GLib, typ):
        fd, daten, ende = fd_ruf("SelectionRead", GLib.Variant("(s)", (typ,))), b"", time.monotonic() + 15
        try:
            while True:
                if time.monotonic() > ende or not select.select([fd], [], [], 5)[0]:
                    return {"fehler": "ablage"}
                stueck = os.read(fd, STUECK)
                if not stueck:
                    break
                daten += stueck
                if len(daten) > ABLAGE_HOECHSTENS:
                    return {"fehler": "gross"}
        finally:
            os.close(fd)
        return {"art": "bild" if typ == "image/png" else "text", "daten": daten} if daten else {"fehler": "leer"}

    def gibt_es(was, werte):
        if was == "SelectionOwnerChanged":
            typen = werte[0].get("mime-types", [])
            da.append(list(typen[0]) if typen and isinstance(typen[0], (list, tuple)) else list(typen))
    return _ablage(gibt_es, tun)


def ablage_schreiben(art, daten):
    """Legt daten in die Zwischenablage. GNOME hebt sie auf, sobald es sie abgeholt hat, dann kann der Helfer gehen."""
    anfragen, geliefert = [], []

    def tun(ruf, fd_ruf, warten, sitzung, GLib):
        typen = ["image/png"] if art == "bild" else list(TEXTARTEN)
        ruf(sitzung, "SetSelection", GLib.Variant("(a{sv})", ({"mime-types": GLib.Variant("as", typen)},)))
        ende = time.monotonic() + 6
        while time.monotonic() < ende and warten(lambda: anfragen, 1.5 if geliefert else 4):
            nr = GLib.Variant("(u)", (anfragen.pop(0),))
            fd = fd_ruf("SelectionWrite", nr)
            gut = True
            try:
                rest = memoryview(daten)
                while rest and gut:
                    gut = bool(select.select([], [fd], [], 5)[1])
                    if gut:
                        rest = rest[os.write(fd, rest[:STUECK]):]
            except OSError:
                gut = False
            finally:
                os.close(fd)
            ruf(sitzung, "SelectionWriteDone", GLib.Variant("(ub)", (nr.unpack()[0], gut)))
            if gut:
                geliefert.append(1)
        return {"gut": True} if geliefert else {"fehler": "ablage"}
    return _ablage(lambda was, werte: anfragen.append(werte[1]) if was == "SelectionTransfer" else None, tun)


def ablage(art, a):
    if art == "ablage_nehmen":
        melden(bereit=True)
        daten = b""
        while len(daten) < min(a["groesse"], ABLAGE_HOECHSTENS) and (stueck := os.read(0, STUECK)):
            daten += stueck
        if len(daten) != a["groesse"]:
            return melden(fehler="abgebrochen")
        e = ablage_schreiben(a["art"], daten)
        melden(**e)
        return hinweis(a.get("hinweis")) if "gut" in e else None
    if a.get("frage") and a.get("konto") != pwd.getpwuid(os.getuid()).pw_name and not fragen(*a["frage"]):
        return melden(fehler="abgelehnt")
    e = ablage_lesen()
    if "fehler" in e:
        return melden(**e)
    if "dateien" in e:          # die holt der Adminplatz danach einzeln
        return melden(art="dateien", dateien=e["dateien"])
    melden(art=e["art"], groesse=len(e["daten"]))
    _alles(e["daten"])
    return hinweis(a.get("hinweis"))


def _alles(daten):
    daten = memoryview(daten)
    while daten:
        daten = daten[os.write(1, daten):]


def main(art, a):
    if art.startswith("ablage"):
        return ablage(art, a)
    if art == "ordner_nehmen":
        ordner = downloads()
        if shutil.disk_usage(ordner).free < a["groesse"] + RESERVE:
            return melden(fehler="platz")
        melden(bereit=True)
        e = ordner_ablegen(ordner, a["name"], a["groesse"], os.fdopen(0, "rb"))
        if e is None:
            return melden(fehler="abgebrochen")
        melden(name=e[0], fehlt=e[1])
        return hinweis(a.get("hinweis"), e[0])
    if art == "ordner_geben":
        p = im_heim(a["pfad"])
        if not p or p == heim() or not os.path.isdir(p):
            return melden(fehler="weg")
        os.listdir(p)           # sagt gleich, wenn das Recht fehlt
        liste, summe, fehlt = sammeln(p)
        melden(name=os.path.basename(p), groesse=summe, fehlt=fehlt)
        ausgeben(p, liste, _alles)
        return hinweis(a.get("hinweis"), os.path.basename(p))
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
            _alles(daten)
    hinweis(a.get("hinweis"), os.path.basename(p))


if __name__ == "__main__":
    try:
        main(sys.argv[1], json.loads(sys.argv[2]))
    except PermissionError:
        melden(fehler="rechte")
    except (BrokenPipeError, EOFError):
        pass
    except OSError as e:
        melden(fehler="platz" if e.errno in (28, 122) else "sonst")
