"""Läuft auf dem anderen PC in der Sitzung des angemeldeten Benutzers und schickt dessen Bildschirm als JPEG-Bilder über SSH.

FamilyTux legt diese Datei dort nicht ab, sondern gibt sie beim Klick auf "Auf den Bildschirm schauen" mit. Sie benutzt die
Schnittstelle, über die GNOME selbst den Bildschirm teilt. Darum zeigt GNOME oben rechts immer sein oranges Zeichen, und ein
Klick darauf beendet den Blick. Zuerst kommt eine Zeile JSON, danach ein Bild nach dem anderen.
"""
import json
import os
import sys

BILDER = 8          # höchstens pro Sekunde
BREITE = 1920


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
        _nr, _monitore, lage, _e = ruf("/org/gnome/Mutter/DisplayConfig", "org.gnome.Mutter.DisplayConfig", "GetCurrentState",
                                      ziel="org.gnome.Mutter.DisplayConfig")
        # Der Hauptbildschirm zuerst, dann von links nach rechts
        an = [m[0] for _x, _y, _s, _t, _haupt, m, _p in sorted(lage, key=lambda x: (not x[4], x[0]))]
        sitzung, = ruf("/org/gnome/Mutter/ScreenCast", name, "CreateSession", GLib.Variant("(a{sv})", ({},)))
        strom, = ruf(sitzung, name + ".Session", "RecordMonitor", GLib.Variant("(sa{sv})", (an[nummer % len(an)][0], {"cursor-mode": GLib.Variant("u", 1)})))
    except (GLib.Error, IndexError):
        return melden(fehler="gnome")
    schleife, ende = GLib.MainLoop(), []

    def los(*signal):
        melden(monitore=len(an), nummer=nummer % len(an))
        # Ist die Leitung langsam, fallen Bilder weg, statt sich zu stauen. Ändert sich nichts, kommt trotzdem jede Sekunde eins.
        p = Gst.parse_launch(f"pipewiresrc path={signal[5].unpack()[0]} do-timestamp=true keepalive-time=1000 "
                             f"! video/x-raw,max-framerate={BILDER}/1 ! queue leaky=downstream max-size-buffers=1 ! videoconvert ! videoscale "
                             f"! video/x-raw,width=[1,{BREITE}],pixel-aspect-ratio=1/1 ! jpegenc quality=70 ! fdsink fd=1 sync=false")
        ende.append(p)
        b = p.get_bus()
        b.add_signal_watch()
        b.connect("message::error", lambda *_: schleife.quit())     # meist: am anderen Ende hört niemand mehr zu
        p.set_state(Gst.State.PLAYING)

    def beendet(*_):
        if ende:
            ende[0].set_state(Gst.State.NULL)
        melden(beendet=True)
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
