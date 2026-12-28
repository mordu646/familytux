"""Läuft auf dem anderen PC in der Sitzung des angemeldeten Benutzers und schickt dessen Bildschirm als JPEG-Bilder über SSH.

FamilyTux legt diese Datei dort nicht ab, sondern gibt sie beim Klick auf "Auf den Bildschirm schauen" mit. Sie benutzt die
Schnittstelle, über die GNOME selbst den Bildschirm teilt. Darum zeigt GNOME oben rechts immer sein oranges Zeichen, und ein
Klick darauf beendet den Blick. Zuerst kommt eine Zeile JSON, danach ein Bild nach dem anderen.
"""
import json
import os
import sys

# Für den zweiten Weg: OpenGL ohne eigenes Fenster
os.environ.setdefault("GST_GL_PLATFORM", "egl")
os.environ.setdefault("GST_GL_WINDOW", "surfaceless")

BILDER = 8          # höchstens pro Sekunde
BREITE = 1920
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
    os.write(1, json.dumps(was).encode() + b"\n")


def main(nummer):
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
        sitzung, = ruf("/org/gnome/Mutter/ScreenCast", name, "CreateSession", GLib.Variant("(a{sv})", ({},)))
        strom, = ruf(sitzung, name + ".Session", "RecordMonitor", GLib.Variant("(sa{sv})", (schirm[0], {"cursor-mode": GLib.Variant("u", 1)})))
    except (GLib.Error, IndexError, StopIteration):
        return melden(fehler="gnome")
    if drehung % 2:     # hochkant
        breite, hoehe = hoehe, breite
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
            p = Gst.parse_launch(WEGE[lage["weg"]].format(knoten=lage["knoten"], breite=breite, hoehe=hoehe) +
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

    def beendet(*_):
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
        ruf(sitzung, name + ".Session", "Start")
    except GLib.Error:
        return melden(fehler="gnome")
    schleife.run()


if __name__ == "__main__":
    main(int(sys.argv[1]))
