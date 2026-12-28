"""Videoanruf zwischen zwei PCs der Familie. Kein GTK, damit es sich testen lässt.

Bild, Ton und Zeichen wie "angenommen" laufen in beide Richtungen über dieselbe SSH-Verbindung, es gibt keinen fremden Dienst dazwischen.
Kamera und Mikrofon öffnet erst Medien, und das entsteht erst, wenn beide Seiten zugestimmt haben.
"""
import json
import struct
import threading
import time
from collections import deque

from .i18n import tr

ZEICHEN, BILD, TON, STAND = b"J", b"V", b"A", b"Q"
KOPF = struct.Struct(">cI")
ZU_GROSS = 4 << 20
STAU_BILD, STAU_TON = 150_000, 300_000      # Bytes, die drüben noch nicht angekommen sind
STILLE = 12             # Sekunden ohne Lebenszeichen, dann gilt die Verbindung als abgerissen
GEDULD = 6              # Sekunden bis zum ersten Bild der Kamera
KLINGELN = 45           # Sekunden, bis "Niemand geht ran" kommt

BREITE, HOEHE, BILDER = 640, 480, 15
TONART = "audio/x-raw,format=S16LE,rate=48000,channels=1,layout=interleaved"


def rahmen(art, daten):
    return KOPF.pack(art, len(daten)) + daten


def zeichen(art, **mehr):
    return rahmen(ZEICHEN, json.dumps({"art": art} | mehr).encode())


def warum(grund):
    """Text zu einem Zeichen, das den Anruf beendet"""
    return {"niemand": tr("Gerade ist an diesem PC niemand angemeldet."),
            "fehlt": tr("Auf dem anderen PC fehlt das kleine Programm von FamilyTux. Unter Fedora kommt es von selbst dorthin, sobald der PC ein paar Minuten online ist."),
            "ablehnen": tr("Der Anruf wurde abgelehnt."),
            "auflegen": tr("Der Anruf ist beendet."),
            "verpasst": tr("Du hast den Anruf verpasst. Ruf einfach zurück."),
            "keiner": tr("Es ist niemand rangegangen."),
            "fenster": tr("Am anderen PC ließ sich kein Fenster öffnen.")}.get(grund, tr("Die Verbindung ist abgerissen."))


class Leitung:
    """Schickt und empfängt Rahmen. empfang(art, daten) und ende(grund) kommen aus einem eigenen Thread.

    Ein Anruf darf nie hinterherhinken. Darum meldet jede Seite laufend, wie viel angekommen ist, und wenn zu viel unterwegs ist,
    fallen Bilder weg statt sich zu stauen.
    """
    def __init__(self, ein, aus, empfang, ende):
        self.ein, self.aus, self.empfang, self.ende = ein, aus, empfang, ende
        self.post, self.neu = deque(), threading.Condition()
        self.geschickt = self.bestaetigt = self.bekommen = 0
        self.zu, self.grund, self.auf_ganzes = False, "", False
        self.zuletzt = time.monotonic()
        self.brauche_ganzes = lambda: None      # bestellt ein vollständiges Bild
        self.danach = lambda: None              # wenn das letzte Zeichen geschickt ist
        self.schreiber = None
        threading.Thread(target=self._lesen, daemon=True).start()

    def senden(self, art, daten):
        with self.neu:
            if self.zu:
                return
            unterwegs = self.geschickt - self.bestaetigt + sum(len(d) for d in self.post)
            if art == TON and unterwegs > STAU_TON:
                return
            if art == BILD:
                ganz = daten[:1] == b"\1"
                if unterwegs > STAU_BILD or self.auf_ganzes and not ganz:
                    bestellen, self.auf_ganzes = unterwegs <= STAU_BILD, True
                else:
                    bestellen, self.auf_ganzes = None, False
            else:
                bestellen = None
            if bestellen is None:
                self.post.append(rahmen(art, daten))
                self.neu.notify()
        if bestellen:           # Die Bilder dazwischen bauen auf dem fehlenden auf und wären nur Matsch.
            self.brauche_ganzes()

    def melden(self, art, **mehr):
        with self.neu:
            self.post.append(zeichen(art, **mehr))
            self.neu.notify()

    def _schreiben(self):
        gemeldet = 0
        while True:
            with self.neu:
                if not self.post:
                    if self.zu:
                        break
                    self.neu.wait(.25)
                alles = b"".join(self.post)
                self.post.clear()
                self.geschickt += len(alles)
            jetzt = time.monotonic()
            if jetzt - gemeldet > .2:
                gemeldet = jetzt
                alles += rahmen(STAND, struct.pack(">Q", self.bekommen))
                self.geschickt += KOPF.size + 8
                if jetzt - self.zuletzt > STILLE:
                    self.schliessen("abgerissen")
                    break
            try:
                self.aus.write(alles)
                self.aus.flush()
            except (OSError, ValueError):
                break
        try:
            self.aus.close()
        except (OSError, ValueError):
            pass
        self.danach()

    def _lesen(self):
        erst = True
        try:
            while len(kopf := self.ein.read(KOPF.size)) == KOPF.size:
                art, laenge = KOPF.unpack(kopf)
                if laenge > ZU_GROSS or art not in (ZEICHEN, BILD, TON, STAND) or len(daten := self.ein.read(laenge)) < laenge:
                    break
                self.bekommen += KOPF.size + laenge
                self.zuletzt = time.monotonic()
                if erst:        # Vorher liest drüben noch die Shell mit.
                    erst = False
                    self.antworten()
                if art == STAND:
                    self.bestaetigt = struct.unpack(">Q", daten)[0]
                elif art == ZEICHEN:
                    z = json.loads(daten)
                    if z["art"] in ("auflegen", "ablehnen", "niemand", "fehlt", "fenster"):
                        self.grund = self.grund or z["art"]
                        break
                    self.empfang(art, z)
                else:
                    self.empfang(art, daten)
        except (OSError, ValueError, KeyError, TypeError, struct.error):
            pass
        self.schliessen("abgerissen")
        self.ende(self.grund)

    def antworten(self):
        """Ab jetzt wird auch geschrieben. Die angerufene Seite beginnt damit, die anrufende erst nach dem ersten Rahmen."""
        if not self.schreiber:
            self.schreiber = threading.Thread(target=self._schreiben, daemon=True)
            self.schreiber.start()

    def schliessen(self, grund):
        with self.neu:
            self.grund = self.grund or grund
            self.zu = True
            self.neu.notify()


class Medien:
    """Kamera, Mikrofon, Lautsprecher und das Bild von drüben. Gibt es nur während eines angenommenen Anrufs.

    senden(art, daten), fern(breite, hoehe, daten) und eigen(breite, hoehe, daten) kommen aus Threads von GStreamer, geaendert() auch.
    """
    def __init__(self, senden, fern, eigen, geaendert):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)
        self.Gst, self.senden, self.fern, self.eigen, self.geaendert = Gst, senden, fern, eigen, geaendert
        self.schloss = threading.RLock()
        self.kamera_da = self.mikro_da = self.kamera_an = self.mikro_an = False
        self.film = self.ton = self.schirm = None
        self._schirm()
        self._ton()
        self.kamera(True)

    # --- Geräte ---
    def _geraete(self, klasse):
        m = self.Gst.DeviceMonitor()
        m.add_filter(klasse, None)
        m.start()
        try:
            return [g for g in m.get_devices() or () if "monitor" not in ((g.get_properties() and g.get_properties().get_string("device.class")) or "")]
        finally:
            m.stop()

    def _da(self, name):
        return self.Gst.ElementFactory.find(name) is not None

    def _bauen(self, text, fehler):
        p = self.Gst.parse_launch(text)
        p.get_bus().set_sync_handler(lambda _b, n: self._nachricht(n, fehler))
        return p

    def _nachricht(self, n, fehler):
        if n.type == self.Gst.MessageType.ERROR:
            threading.Thread(target=fehler, daemon=True).start()        # aus seinem eigenen Thread lässt sich ein Weg nicht anhalten
        return self.Gst.BusSyncReply.DROP

    def _abholen(self, p, name, tun):
        def neu(senke):
            s = senke.emit("pull-sample")
            if s:
                tun(s)
            return self.Gst.FlowReturn.OK
        senke = p.get_by_name(name)
        senke.set_property("emit-signals", True)
        senke.connect("new-sample", neu)

    def _aus(self, p):
        if p:
            p.set_state(self.Gst.State.NULL)

    def _bild(self, tun):
        def neu(s):
            c, b = s.get_caps().get_structure(0), s.get_buffer()
            tun(c.get_value("width"), c.get_value("height"), b.extract_dup(0, b.get_size()))
        return neu

    # --- Bild von drüben ---
    def _schirm(self):
        self.schirm = self._bauen("appsrc name=rein is-live=true format=time do-timestamp=true caps=video/x-vp8 ! queue ! vp8dec ! videoconvert ! "
                                  "video/x-raw,format=RGBx ! appsink name=raus sync=false max-buffers=1 drop=true", self._schirm_neu)
        self._abholen(self.schirm, "raus", self._bild(self.fern))
        self.schirm.set_state(self.Gst.State.PLAYING)

    def _schirm_neu(self):
        with self.schloss:
            if self.schirm:
                self._aus(self.schirm)
                self._schirm()

    # --- Kamera ---
    def kamera(self, an):
        with self.schloss:
            self._aus(self.film)        # Danach ist die Kamera frei und ihr Licht aus.
            self.film, self.kamera_an = None, False
            if an:
                geraete = self._geraete("Video/Source")
                self.kamera_da = bool(geraete)
                if geraete:
                    self._film(geraete)
        self.geaendert()

    def _film(self, geraete):
        g, *weitere = geraete

        def fehler():
            with self.schloss:
                if self.film is not p:
                    return
                self._aus(p)
                self.film, self.kamera_an = None, False
                if weitere:
                    self._film(weitere)
                else:
                    self.kamera_da = False
            self.geaendert()
        p = self._bauen(
            "decodebin name=ein ! videoconvert ! videoscale add-borders=true ! "
            f"video/x-raw,width={BREITE},height={HOEHE},pixel-aspect-ratio=1/1 ! tee name=t "
            "t. ! queue leaky=downstream max-size-buffers=2 ! videoconvert ! vp8enc name=enc deadline=1 cpu-used=8 threads=2 target-bitrate=900000 "
            f"end-usage=cbr keyframe-max-dist={BILDER * 4} error-resilient=default ! appsink name=raus sync=false "
            "t. ! queue leaky=downstream max-size-buffers=1 ! videoscale ! videoconvert ! "        # das eigene Bild wie im Spiegel
            "video/x-raw,format=RGBx,width=320,height=240 ! videoflip method=horizontal-flip ! appsink name=eigen sync=false max-buffers=1 drop=true", fehler)
        quelle = g.create_element(None)
        p.add(quelle)
        quelle.link(p.get_by_name("ein"))
        letztes = [0]

        def fertig(s):
            b = s.get_buffer()
            ganz = not b.has_flags(self.Gst.BufferFlags.DELTA_UNIT)
            self.senden(BILD, (b"\1" if ganz else b"\0") + b.extract_dup(0, b.get_size()))
        # Manche Kameras liefern 30 Bilder oder mehr, das braucht hier niemand.

        def drosseln(_pad, info):
            jetzt = time.monotonic()
            if jetzt - letztes[0] < .8 / BILDER:
                return self.Gst.PadProbeReturn.DROP
            letztes[0] = jetzt
            return self.Gst.PadProbeReturn.OK
        p.get_by_name("t").get_static_pad("sink").add_probe(self.Gst.PadProbeType.BUFFER, drosseln)
        self._abholen(p, "raus", fertig)
        self._abholen(p, "eigen", self._bild(self.eigen))
        self.film, self.kamera_an = p, True
        p.set_state(self.Gst.State.PLAYING)
        # Manche Kameras melden sich, liefern aber nie ein Bild, etwa weil der Treiber nicht passt.
        wache = threading.Timer(GEDULD, lambda: letztes[0] or fehler())
        wache.daemon = True
        wache.start()

    def ganzes_bild(self):
        f = self.film               # ohne Schloss, der Ruf kommt aus dem Thread der Kamera selbst
        if f:
            f.get_by_name("raus").send_event(self.Gst.Event.new_custom(
                self.Gst.EventType.CUSTOM_UPSTREAM, self.Gst.Structure.new_from_string("GstForceKeyUnit, all-headers=(boolean)true")))

    # --- Ton ---
    def _ton(self, stufe=0):
        """Stufe 0 mit Echounterdrückung, 1 ohne, 2 nur zuhören"""
        with self.schloss:
            if stufe == 0 and not self._da("webrtcdsp"):
                stufe = 1
            if stufe < 2 and not self._geraete("Audio/Source"):
                stufe = 2
            self._aus(self.ton)
            self.ton, self.mikro_da = None, stufe < 2
            if stufe > 2:
                return              # auch kein Lautsprecher
            text = (f"appsrc name=rein is-live=true format=time do-timestamp=true caps=audio/x-opus,channel-mapping-family=0,channels=1,rate=48000 ! "
                    f"opusdec ! audioconvert ! audioresample ! {TONART} ! " + ("webrtcechoprobe name=familytux_echo ! " if stufe == 0 else "") +
                    "queue leaky=downstream max-size-time=250000000 max-size-buffers=0 max-size-bytes=0 ! audioconvert ! audioresample ! autoaudiosink sync=false ")
            if stufe < 2:
                text += (f"autoaudiosrc ! audioconvert ! audioresample ! {TONART} ! " + ("webrtcdsp probe=familytux_echo ! " if stufe == 0 else "") +
                         "queue leaky=downstream max-size-time=200000000 ! opusenc bitrate=32000 frame-size=20 audio-type=voice ! appsink name=raus sync=false async=false")

            def fehler():
                with self.schloss:
                    if self.ton is p:
                        self._ton(stufe + 1)
                self.geaendert()
            p = self.ton = self._bauen(text, fehler)
            # Ohne das wartet das Mikrofon, bis drüben der erste Ton kommt, und drüben genauso.
            p.connect("deep-element-added", lambda _p, _b, e: e.set_property("async", False) if e.find_property("async") else None)
            if stufe < 2:
                self.mikro_an = True

                def fertig(s):
                    if self.mikro_an:
                        b = s.get_buffer()
                        self.senden(TON, b.extract_dup(0, b.get_size()))
                self._abholen(p, "raus", fertig)
            p.set_state(self.Gst.State.PLAYING)

    def mikro(self, an):
        self.mikro_an = an
        self.geaendert()

    # --- von drüben ---
    def empfangen(self, art, daten):
        with self.schloss:
            p = self.schirm if art == BILD else self.ton
            if p:
                p.get_by_name("rein").emit("push-buffer", self.Gst.Buffer.new_wrapped(daten[1:] if art == BILD else daten))

    def schliessen(self):
        with self.schloss:
            alle, self.film, self.ton, self.schirm = (self.film, self.ton, self.schirm), None, None, None
            self.kamera_an = self.mikro_an = False
        for p in alle:
            self._aus(p)


class Klingel:
    """Spielt einen Klang aus dem System immer wieder, bis jemand reagiert."""
    def __init__(self, name, pause=1.5):
        self.aus = threading.Event()
        threading.Thread(target=self._spielen, args=(f"/usr/share/sounds/freedesktop/stereo/{name}.oga", pause), daemon=True).start()

    def _spielen(self, datei, pause):
        try:
            import gi
            gi.require_version("Gst", "1.0")
            from gi.repository import GLib, Gst
            Gst.init(None)
            while not self.aus.is_set():
                p = Gst.parse_launch(f'filesrc location="{datei}" ! decodebin ! audioconvert ! audioresample ! autoaudiosink')
                p.set_state(Gst.State.PLAYING)
                bis = time.monotonic() + 8
                while not self.aus.is_set() and time.monotonic() < bis and not p.get_bus().timed_pop_filtered(
                        100 * Gst.MSECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR):
                    pass
                p.set_state(Gst.State.NULL)
                self.aus.wait(pause)
        except (ImportError, ValueError, GLib.Error):
            pass                    # Dann klingelt es eben nur zu sehen.

    def stopp(self):
        self.aus.set()
