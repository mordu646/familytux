"""Kamera, Mikrofon, Lautsprecher und das Bild von drüben während eines Anrufs, jedes in einem eigenen Prozess.

anruf.Medien startet diese Datei einmal für jede Aufgabe. Manche Treiber lassen ein Gerät nicht mehr los oder antworten nie. Ein
Prozess lässt sich dann einfach beenden, und mit ihm gehen Kamera und Mikrofon sicher aus. Das Fenster merkt davon nichts.

Aufruf: geraete.py film|ton|schirm versuch. Ein- und Ausgabe sind Rahmen wie im Anruf selbst.
"""
import os
import struct
import sys
import threading
import time

KOPF = struct.Struct(">cI")
MASSE = struct.Struct(">HH")
BILD, TON = b"V", b"A"
FERTIG, GANZ, LAEUFT = b"F", b"G", b"L"     # ein Bild zum Malen, "schick ein vollständiges Bild", "das Gerät liefert"
NICHTS_MEHR, FEHLER, PAKETE = 3, 4, 5       # so endet der Prozess: kein weiterer Weg, dieser Weg geht nicht, GStreamer fehlt

BREITE, HOEHE, BILDER = 640, 480, 15
TONART = "audio/x-raw,format=S16LE,rate=48000,channels=1,layout=interleaved"
SCHLOSS = threading.Lock()


def rahmen(art, daten):
    return KOPF.pack(art, len(daten)) + daten


def raus(art, daten=b""):
    alles = memoryview(rahmen(art, daten))
    try:
        with SCHLOSS:
            while alles:
                alles = alles[os.write(1, alles):]
    except OSError:
        os._exit(0)


def lesen(empfang):
    """Ist die andere Seite weg, endet auch dieser Prozess, selbst wenn gerade ein Gerät klemmt."""
    ein = os.fdopen(0, "rb")
    try:
        while len(kopf := ein.read(KOPF.size)) == KOPF.size:
            art, laenge = KOPF.unpack(kopf)
            empfang(art, ein.read(laenge))
    finally:
        os._exit(0)


def abholen(Gst, p, name, tun):
    def neu(senke):
        s = senke.emit("pull-sample")
        if s:
            b = s.get_buffer()
            tun(s, b, b.extract_dup(0, b.get_size()))
        return Gst.FlowReturn.OK
    senke = p.get_by_name(name)
    senke.set_property("emit-signals", True)
    senke.connect("new-sample", neu)


def malbild(s, _b, daten):
    c = s.get_caps().get_structure(0)
    raus(FERTIG, MASSE.pack(c.get_value("width"), c.get_value("height")) + daten)


def geraete(Gst, klasse):
    m = Gst.DeviceMonitor()
    m.add_filter(klasse, None)
    m.start()
    da = [g for g in m.get_devices() or () if "monitor" not in ((g.get_properties() and g.get_properties().get_string("device.class")) or "")]
    m.stop()
    return da


def kamerawege(da):
    """[(Gerät oder Datei, was es liefert)] in der Reihenfolge, in der sie versucht werden.

    Zuerst teilt PipeWire die Kamera. Ohne festes Format davor hält es den Anruf nicht für Video und findet die Kamera nicht.
    """
    wege, direkt = [], []
    for g in da:
        kann = g.get_caps().to_string() if g.get_caps() else ""
        arten = [a for a in ("video/x-raw", "image/jpeg") if a in kann] or ["video/x-raw"]
        wege += [(g, a) for a in arten]
        e = g.get_properties()
        datei = e and (e.get_string("api.v4l2.path") or e.get_string("device.path"))
        if datei:
            direkt += [(datei, a) for a in arten]
    return wege + direkt


def film(Gst, versuch):
    wege = kamerawege(geraete(Gst, "Video/Source"))
    if versuch >= len(wege):
        os._exit(NICHTS_MEHR)
    woher, art = wege[versuch]
    p = Gst.parse_launch(
        f"capsfilter name=ein caps={art} ! " + ("jpegdec ! " if art == "image/jpeg" else "") + "videoconvert ! videoscale add-borders=true ! "
        f"video/x-raw,width={BREITE},height={HOEHE},pixel-aspect-ratio=1/1 ! tee name=t "
        "t. ! queue leaky=downstream max-size-buffers=2 ! videoconvert ! vp8enc name=enc deadline=1 cpu-used=8 threads=2 target-bitrate=900000 "
        f"end-usage=cbr keyframe-max-dist={BILDER * 4} error-resilient=default ! appsink name=raus sync=false "
        "t. ! queue leaky=downstream max-size-buffers=1 ! videoscale ! videoconvert ! "        # das eigene Bild wie im Spiegel
        "video/x-raw,format=RGBx,width=320,height=240 ! videoflip method=horizontal-flip ! appsink name=eigen sync=false max-buffers=1 drop=true")
    if isinstance(woher, str):
        quelle = Gst.ElementFactory.make("v4l2src")
        quelle.set_property("device", woher)
    else:
        quelle = woher.create_element(None)
    p.add(quelle)
    ein = p.get_by_name("ein")
    quelle.link(ein)
    letztes = [0]

    def drosseln(_pad, _info):      # Manche Kameras liefern 30 Bilder oder mehr, das braucht hier niemand.
        jetzt = time.monotonic()
        if jetzt - letztes[0] < .8 / BILDER:
            return Gst.PadProbeReturn.DROP
        letztes[0] = jetzt
        return Gst.PadProbeReturn.OK
    ein.get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, drosseln)
    abholen(Gst, p, "raus", lambda _s, b, d: raus(BILD, (b"\0" if b.has_flags(Gst.BufferFlags.DELTA_UNIT) else b"\1") + d))
    abholen(Gst, p, "eigen", malbild)

    def empfang(art, _daten):
        if art == GANZ:
            p.get_by_name("raus").send_event(Gst.Event.new_custom(
                Gst.EventType.CUSTOM_UPSTREAM, Gst.Structure.new_from_string("GstForceKeyUnit, all-headers=(boolean)true")))
    return p, empfang


def ton(Gst, stufe):
    """Stufe 0 mit Echounterdrückung, 1 ohne, 2 nur zuhören"""
    if stufe > 2:
        os._exit(NICHTS_MEHR)
    if stufe < 2 and not geraete(Gst, "Audio/Source"):
        os._exit(FEHLER)
    text = ("appsrc name=rein is-live=true format=time do-timestamp=true caps=audio/x-opus,channel-mapping-family=0,channels=1,rate=48000 ! "
            f"opusdec ! audioconvert ! audioresample ! {TONART} ! " + ("webrtcechoprobe name=familytux_echo ! " if stufe == 0 else "") +
            "queue leaky=downstream max-size-time=250000000 max-size-buffers=0 max-size-bytes=0 ! audioconvert ! audioresample ! autoaudiosink sync=false ")
    if stufe < 2:
        text += (f"autoaudiosrc ! audioconvert ! audioresample ! {TONART} ! " + ("webrtcdsp probe=familytux_echo ! " if stufe == 0 else "") +
                 "queue leaky=downstream max-size-time=200000000 ! opusenc bitrate=32000 frame-size=20 audio-type=voice ! appsink name=raus sync=false async=false")
    p = Gst.parse_launch(text)
    # Ohne das wartet das Mikrofon, bis drüben der erste Ton kommt, und drüben genauso.
    p.connect("deep-element-added", lambda _p, _b, e: e.set_property("async", False) if e.find_property("async") else None)
    if stufe < 2:
        abholen(Gst, p, "raus", lambda _s, _b, d: raus(TON, d))
    return p, lambda art, d: art == TON and p.get_by_name("rein").emit("push-buffer", Gst.Buffer.new_wrapped(d))


def schirm(Gst, _versuch):
    p = Gst.parse_launch("appsrc name=rein is-live=true format=time do-timestamp=true caps=video/x-vp8 ! queue ! vp8dec ! videoconvert ! "
                         "video/x-raw,format=RGBx ! appsink name=raus sync=false max-buffers=1 drop=true")
    abholen(Gst, p, "raus", malbild)
    return p, lambda art, d: art == BILD and p.get_by_name("rein").emit("push-buffer", Gst.Buffer.new_wrapped(d[1:]))


def main():
    was, versuch = sys.argv[1], int(sys.argv[2])
    try:
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import GLib, Gst
        Gst.init(None)
    except (ImportError, ValueError):
        os._exit(PAKETE)
    if not all(Gst.ElementFactory.find(n) for n in ("appsrc", "opusenc", "vp8enc", "videoscale", "autoaudiosink")):
        os._exit(PAKETE)
    try:
        p, empfang = {"film": film, "ton": ton, "schirm": schirm}[was](Gst, versuch)
    except GLib.Error as e:
        print(was, versuch, e.message, file=sys.stderr, flush=True)
        os._exit(FEHLER)
    threading.Thread(target=lesen, args=(empfang,), daemon=True).start()
    p.set_state(Gst.State.PLAYING)
    if was == "ton" and versuch == 2 or was == "schirm":
        raus(LAEUFT)                # Hier meldet sich sonst nichts von selbst.
    n = p.get_bus().timed_pop_filtered(Gst.CLOCK_TIME_NONE, Gst.MessageType.ERROR | Gst.MessageType.EOS)
    if n.type == Gst.MessageType.ERROR:
        print(was, versuch, n.parse_error()[0].message, file=sys.stderr, flush=True)
    os._exit(FEHLER)


if __name__ == "__main__":
    main()
