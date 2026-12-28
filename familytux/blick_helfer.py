"""Läuft auf dem anderen PC in der Sitzung des angemeldeten Benutzers und schickt dessen Bildschirm als JPEG-Bilder über SSH.

FamilyTux legt diese Datei dort nicht ab, sondern gibt sie beim Klick auf "Auf den Bildschirm schauen" mit. Sie benutzt die
Schnittstelle, über die GNOME selbst den Bildschirm teilt. Darum zeigt GNOME oben rechts immer sein oranges Zeichen, und ein
Klick darauf beendet den Blick. Zuerst kommt eine Zeile JSON, danach ein Bild nach dem anderen.

Beim Steuern kommen über die Standardeingabe Maus und Tasten an, je Zeile ein Ereignis als JSON. Dann steht am PC zusätzlich ein
Hinweis mit einem Knopf zum Beenden. Bleibt die Leitung stumm, hört der Helfer von selbst auf.
"""
import json
import os
import select
import signal
import sys
import threading

# Für den zweiten Weg: OpenGL ohne eigenes Fenster
os.environ.setdefault("GST_GL_PLATFORM", "egl")
os.environ.setdefault("GST_GL_WINDOW", "surfaceless")

BILDER = 8          # höchstens pro Sekunde
BREITE = 1920
STILLE = 15         # Sekunden ohne Lebenszeichen, dann endet das Steuern
FERN = "org.gnome.Mutter.RemoteDesktop"
GEDULD = 4000       # so lange darf das erste Bild auf sich warten lassen (Millisekunden)

# Ist die Leitung langsam, fallen Bilder weg, statt sich zu stauen. Ändert sich nichts, kommt trotzdem jede Sekunde eins.
_QUELLE = "pipewiresrc path={knoten} do-timestamp=true keepalive-time=1000 "
_WANDELN = "queue leaky=downstream max-size-buffers=1 ! videoconvert"
# Die Größe steht fest im Weg. Überlässt man GStreamer das Ausrechnen, scheitert es bei Bildschirmen über 1920 Pixeln Breite.
_KLEINER = _WANDELN + " ! videoscale ! video/x-raw,width={breite},height={hoehe}"
WEGE = (
    # über den Arbeitsspeicher
    _QUELLE + f"! video/x-raw,max-framerate={BILDER}/1 ! " + _KLEINER,
    # die Bilder bleiben auf der Grafikkarte und werden dort zurückgelesen
    _QUELLE + f"! video/x-raw(memory:DMABuf),max-framerate={BILDER}/1 ! glupload ! glcolorconvert ! gldownload ! " + _KLEINER,
    # ohne jeden Wunsch und in voller Größe
    f"pipewiresrc path={{knoten}} do-timestamp=true ! videorate drop-only=true max-rate={BILDER} ! " + _WANDELN,
)


def melden(**was):
    try:
        os.write(1, json.dumps(was).encode() + b"\n")
    except OSError:     # am Adminplatz ist das Fenster schon zu
        pass


def ereignis(was, breite, hoehe, strom):
    """Übersetzt eine Zeile vom Adminplatz in einen Aufruf von GNOME: Name, Typen und Werte."""
    art, *w = was
    if art == "zeig":       # Anteile von 0 bis 1, damit die Bildgröße keine Rolle spielt
        x, y = (min(max(float(v), 0), 1) for v in w)
        return "NotifyPointerMotionAbsolute", "(sdd)", (strom, x * (breite - 1), y * (hoehe - 1))
    if art == "maus":
        return "NotifyPointerButton", "(ib)", (int(w[0]), bool(w[1]))
    if art == "rad":        # ganze Stufen: 0 senkrecht, 1 waagerecht
        return "NotifyPointerAxisDiscrete", "(ui)", (int(w[0]), int(w[1]))
    if art == "wisch":
        return "NotifyPointerAxis", "(ddu)", (float(w[0]), float(w[1]), 4)
    if art == "taste":      # die Taste an ihrem Platz, zum Beispiel Pfeile und Strg
        return "NotifyKeyboardKeycode", "(ub)", (int(w[0]), bool(w[1]))
    if art == "zeichen":    # was darauf steht, auch wenn beide PCs verschiedene Tastaturen haben
        return "NotifyKeyboardKeysym", "(ub)", (int(w[0]), bool(w[1]))
    raise ValueError


def zuhoeren(tun, ende):
    """Liest die Ereignisse, bis die Leitung zu ist oder zu lange nichts mehr kommt."""
    rest = b""
    while select.select([0], [], [], STILLE)[0] and (daten := os.read(0, 65536)):
        *zeilen, rest = (rest + daten).split(b"\n")
        for z in zeilen:
            try:
                was = json.loads(z)
                if was != ["da"]:
                    tun(was)
            except (ValueError, TypeError, IndexError, OverflowError):
                pass
    ende()


def main(nummer, hinweis=()):
    try:
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gio, GLib, Gst
        Gst.init(None)
        if not all(Gst.ElementFactory.find(n) for n in ("pipewiresrc", "videoconvert", "videoscale", "jpegenc")):
            raise ImportError
    except (ImportError, ValueError):
        return melden(fehler="pakete")
    bus, name = Gio.bus_get_sync(Gio.BusType.SESSION), "org.gnome.Mutter.ScreenCast"

    def ruf(pfad, art, was, werte=None, ziel=name):
        return bus.call_sync(ziel, pfad, art, was, werte, None, 0, 5000, None).unpack()
    try:
        _nr, monitore, lage, _e = ruf("/org/gnome/Mutter/DisplayConfig", "org.gnome.Mutter.DisplayConfig", "GetCurrentState",
                                      ziel="org.gnome.Mutter.DisplayConfig")
        # Der Hauptbildschirm zuerst, dann von links nach rechts
        an = [(m[0], drehung) for _x, _y, _s, drehung, _haupt, m, _p in sorted(lage, key=lambda x: (not x[4], x[0]))]
        schirm, drehung = an[nummer % len(an)]
        breite, hoehe = next(m[1:3] for m in next(modi for wer, modi, _p in monitore if wer[0] == schirm[0]) if m[6].get("is-current"))
        wahl = {}
        if hinweis:
            steuerung, = ruf("/org/gnome/Mutter/RemoteDesktop", FERN, "CreateSession", ziel=FERN)
            kennung, = ruf(steuerung, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (FERN + ".Session", "SessionId")), ziel=FERN)
            wahl = {"remote-desktop-session-id": GLib.Variant("s", kennung)}
        sitzung, = ruf("/org/gnome/Mutter/ScreenCast", name, "CreateSession", GLib.Variant("(a{sv})", (wahl,)))
        strom, = ruf(sitzung, name + ".Session", "RecordMonitor", GLib.Variant("(sa{sv})", (schirm[0], {"cursor-mode": GLib.Variant("u", 1)})))
    except (GLib.Error, IndexError, StopIteration):
        return melden(fehler="gnome")
    if drehung % 2:     # hochkant
        breite, hoehe = hoehe, breite
    echt = breite, hoehe
    if breite > BREITE:
        breite, hoehe = BREITE, round(hoehe * BREITE / breite)
    schleife = GLib.MainLoop()
    lage = {"weg": 0, "leitung": None, "da": False, "gruende": [], "wecker": 0, "neustarts": 0}

    def los(*signal):
        lage["knoten"] = signal[5].unpack()[0]
        starten()

    def starten():
        """Welcher Weg geht, hängt von Grafikkarte und Treiber ab. Wie GNOMEs eigene Aufnahme probiert der Helfer sie nacheinander."""
        if lage["leitung"]:
            lage["leitung"].set_state(Gst.State.NULL)
            lage["leitung"] = None
        if lage["weg"] >= len(WEGE):
            melden(fehler="strom", grund=" | ".join(lage["gruende"])[:900])
            schleife.quit()
            return
        try:
            p = Gst.parse_launch(WEGE[lage["weg"]].replace(f"rate={BILDER}", f"rate={BILDER * (2 if hinweis else 1)}").format(knoten=lage["knoten"], breite=breite, hoehe=hoehe) +
                                 " ! jpegenc quality=70 ! fdsink name=raus fd=1 sync=false")
        except GLib.Error as e:
            weiter(e.message)
            return
        lage["leitung"] = p
        p.get_by_name("raus").get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, erstes_bild)
        b = p.get_bus()
        b.add_signal_watch()
        b.connect("message::error", fehler, p)
        p.set_state(Gst.State.PLAYING)
        lage["wecker"] = GLib.timeout_add(GEDULD, lambda: weiter("kein Bild") and False)

    def erstes_bild(*_):
        # Die Kopfzeile kommt erst mit dem ersten Bild. Bis dahin kann der Helfer noch sagen, woran es liegt.
        if not lage["da"]:
            lage["da"] = True
            melden(monitore=len(an), nummer=nummer % len(an), weg=lage["weg"])
        GLib.idle_add(wecker_aus)
        return Gst.PadProbeReturn.REMOVE

    def wecker_aus():
        if lage["wecker"]:
            GLib.source_remove(lage["wecker"])
            lage["wecker"] = 0
        return False

    def fehler(_bus, nachricht, p):
        if p is not lage["leitung"]:
            return
        e, mehr = nachricht.parse_error()
        if nachricht.src.get_name() == "raus":      # am anderen Ende hört niemand mehr zu
            schleife.quit()
        else:
            weiter(f"{nachricht.src.get_name()}: {e.message} {(mehr or '').splitlines()[-1] if mehr else ''}")

    def weiter(grund):
        wecker_aus()
        lage["gruende"].append(f"{lage['weg'] + 1}: {grund}")
        if lage["da"]:      # Es lief schon, zum Beispiel hat sich die Auflösung geändert. Dann noch einmal von vorn.
            lage["neustarts"] += 1
            if lage["neustarts"] > 5:
                melden(beendet=True)
                schleife.quit()
                return
        else:
            lage["weg"] += 1
        starten()

    def tun(was):
        art, typen, werte = ereignis(was, *echt, strom)
        bus.call(FERN, steuerung, FERN + ".Session", art, GLib.Variant(typen, werte), None, 0, -1, None, None)

    def zeigen():
        """Bleibt stehen, bis es jemand wegklickt oder der Helfer endet."""
        n = "org.freedesktop.Notifications"
        titel, inhalt, knopf = hinweis
        try:
            nr, = ruf("/org/freedesktop/Notifications", n, "Notify", GLib.Variant("(susssasa{sv}i)", (
                "FamilyTux", 0, "io.github.mordu646.FamilyTux", titel, inhalt, ["ende", knopf], {"urgency": GLib.Variant("y", 2), "transient": GLib.Variant("b", True)}, 0)), ziel=n)
        except GLib.Error:
            return
        lage["hinweis"] = nr
        bus.signal_subscribe(n, n, "ActionInvoked", None, None, 0, lambda *s: beendet() if s[5].unpack() == (nr, "ende") else None)

    def beendet(*_):
        if nr := lage.pop("hinweis", 0):        # GNOME räumt ihn nicht von selbst weg
            try:
                ruf("/org/freedesktop/Notifications", "org.freedesktop.Notifications", "CloseNotification", GLib.Variant("(u)", (nr,)),
                    ziel="org.freedesktop.Notifications")
            except GLib.Error:
                pass
        if lage["leitung"]:
            lage["leitung"].set_state(Gst.State.NULL)
        if lage["da"]:
            melden(beendet=True)
        else:
            melden(fehler="beendet")
        schleife.quit()
    bus.signal_subscribe(name, name + ".Stream", "PipeWireStreamAdded", strom, None, 0, los)
    bus.signal_subscribe(name, name + ".Session", "Closed", sitzung, None, 0, beendet)
    try:
        if hinweis:
            ruf(steuerung, FERN + ".Session", "Start", ziel=FERN)
            zeigen()
            for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                GLib.unix_signal_add(0, s, beendet)
            threading.Thread(target=zuhoeren, args=(tun, lambda: GLib.idle_add(beendet)), daemon=True).start()
        else:
            ruf(sitzung, name + ".Session", "Start")
    except GLib.Error:
        return melden(fehler="gnome")
    schleife.run()


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2:5])
