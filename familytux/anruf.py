"""Videoanruf zwischen zwei PCs der Familie. Kein GTK, damit es sich testen lässt.

Bild, Ton und Zeichen wie "angenommen" laufen in beide Richtungen über dieselbe SSH-Verbindung, es gibt keinen fremden Dienst dazwischen.
Kamera und Mikrofon öffnet erst Medien (in eigenen Prozessen, siehe geraete.py), und das entsteht erst, wenn beide Seiten zugestimmt haben.
"""
import json
import struct
import subprocess
import sys
import threading
import time
from collections import deque

from . import geraete
from .geraete import BILD, FERTIG, GANZ, KOPF, MASSE, TON, rahmen
from .i18n import tr

ZEICHEN, STAND = b"J", b"Q"
ZU_GROSS = 4 << 20
STAU_BILD, STAU_TON = 150_000, 300_000      # Bytes, die drüben noch nicht angekommen sind
STILLE = 12             # Sekunden ohne Lebenszeichen, dann gilt die Verbindung als abgerissen
GEDULD = 6              # Sekunden, bis Kamera oder Mikrofon etwas liefern müssen
KLINGELN = 45           # Sekunden, bis "Niemand geht ran" kommt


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
        self.schluss_info = {}          # das abschließende Zeichen, etwa ob ein Nein mitzählt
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
                        self.schluss_info = z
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


class Geraet:
    """Ein Prozess von geraete.py. Nichts hier wartet auf ihn, auch wenn er klemmt.

    empfang(art, daten) und ende(code) kommen aus einem eigenen Thread, ende nur, wenn er von selbst aufhört oder nichts mehr liefert.
    stetig: er muss laufend liefern, nicht nur am Anfang
    """
    def __init__(self, was, versuch, empfang, ende, stetig=False, befehl=None):
        self.empfang, self.ende, self.stetig = empfang, ende, stetig
        self.anfang = self.zuletzt = time.monotonic()
        self.lief = self.weg = False
        self.post, self.neu = deque(), threading.Condition()
        self.p = subprocess.Popen(befehl or [sys.executable, "-I", "-B", geraete.__file__, was, str(versuch)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.schluss = threading.Event()
        for tun in (self._lesen, self._schreiben, self._wachen):
            threading.Thread(target=tun, daemon=True).start()

    def _wachen(self):
        while not self.schluss.wait(1):
            if time.monotonic() - self.zuletzt > GEDULD and (self.stetig or not self.lief):
                self.p.kill()

    def bewaehrt(self):
        """Lief eine Weile, also lohnt sich derselbe Weg noch einmal."""
        return self.lief and time.monotonic() - self.anfang > 3 * GEDULD

    def _lesen(self):
        ein = self.p.stdout
        while len(kopf := ein.read(KOPF.size)) == KOPF.size:
            art, laenge = KOPF.unpack(kopf)
            daten = ein.read(laenge)
            if len(daten) < laenge or self.weg:
                break
            self.lief, self.zuletzt = True, time.monotonic()
            self.empfang(art, daten)
        ein.close()
        code = self.p.wait()
        schon = self.weg
        self.stopp()
        if not schon:
            self.ende(code)

    def senden(self, art, daten=b""):
        with self.neu:
            if self.weg:
                return
            if len(self.post) > 100:        # Er kommt nicht hinterher. Nach dem nächsten vollständigen Bild stimmt es wieder.
                self.post.clear()
            self.post.append(rahmen(art, daten))
            self.neu.notify()

    def _schreiben(self):
        try:
            while True:
                with self.neu:
                    while not self.post and not self.weg:
                        self.neu.wait()
                    if self.weg:
                        break
                    alles = b"".join(self.post)
                    self.post.clear()
                self.p.stdin.write(alles)
                self.p.stdin.flush()
        except OSError:
            pass
        try:
            self.p.stdin.close()
        except OSError:
            pass

    def stopp(self):
        """Danach ist das Gerät frei und das Licht der Kamera aus."""
        with self.neu:
            self.weg = True
            self.neu.notify()
        self.schluss.set()
        self.p.kill()


class Medien:
    """Kamera, Mikrofon, Lautsprecher und das Bild von drüben. Gibt es nur während eines angenommenen Anrufs.

    senden(art, daten), fern(breite, hoehe, daten), eigen(breite, hoehe, daten) und geaendert() kommen aus Threads.
    """
    def __init__(self, senden, fern, eigen, geaendert, empfangend=False):
        """empfangend: nur Bild und Ton von drüben, die eigene Kamera und das eigene Mikrofon bleiben aus, bis annehmen() kommt.
        So sieht und hört ein Kind die Eltern sofort, gibt aber erst nach dem Annehmen selbst etwas her."""
        self.senden, self.fern, self.eigen, self.geaendert = senden, fern, eigen, geaendert
        self.schloss = threading.RLock()
        self.film = self.ton = self.schirm = None
        self.zu = self.fehlt = False        # fehlt: GStreamer ist nicht da
        self.empfangend = empfangend
        self.kamera_da = self.mikro_da = True
        self.kamera_an = self.mikro_an = not empfangend
        self.weg_zur_kamera = 0             # der Versuch, der zuletzt geklappt hat
        with self.schloss:
            self._schirm(0)
            self._ton(2 if empfangend else 0)
            if not empfangend:
                self._film(0)

    def annehmen(self):
        """Das Kind nimmt an: ab jetzt gehen auch die eigene Kamera und das eigene Mikrofon an."""
        with self.schloss:
            if not self.empfangend or self.zu:
                return
            self.empfangend, self.mikro_an = False, True
            if self.ton:
                self.ton.stopp()
            self.ton = None
            self._ton(0)
            self.kamera_an = True
            self._film(self.weg_zur_kamera)
        self.geaendert()

    def _bild(self, tun, daten):
        tun(*MASSE.unpack_from(daten), daten[MASSE.size:])

    # --- Bild von drüben ---
    def _schirm(self, versuch):
        def ende(code):
            with self.schloss:
                if self.zu:
                    return
                self.schirm, self.fehlt = None, code == geraete.PAKETE
                if versuch < 5 and not self.fehlt:
                    self._schirm(versuch + 1)
            self.geaendert()
        self.schirm = Geraet("schirm", versuch, lambda art, d: art == FERTIG and self._bild(self.fern, d), ende)

    # --- Kamera ---
    def kamera(self, an):
        with self.schloss:
            if self.film:
                self.film.stopp()
            self.film, self.kamera_an = None, False
            if an and not self.zu:
                self.kamera_an = True
                self._film(self.weg_zur_kamera)
        self.geaendert()

    def _film(self, versuch):
        def empfang(art, daten):
            self.weg_zur_kamera, self.kamera_da = versuch, True
            if art == BILD:
                self.senden(BILD, daten)
            elif art == FERTIG:
                self._bild(self.eigen, daten)

        def ende(code):
            with self.schloss:
                if self.film is not g or self.zu:
                    return
                self.film = None
                if code not in (geraete.NICHTS_MEHR, geraete.PAKETE):
                    self._film(versuch if g.bewaehrt() else versuch + 1)
                    return
                self.kamera_an = self.kamera_da = False
                self.weg_zur_kamera = 0
            self.geaendert()
        g = self.film = Geraet("film", versuch, empfang, ende, stetig=True)

    def ganzes_bild(self):
        f = self.film
        if f:
            f.senden(GANZ)

    # --- Ton ---
    def _ton(self, stufe):
        def empfang(art, daten):
            if art == TON and self.mikro_an:
                self.senden(TON, daten)

        def ende(code):
            with self.schloss:
                if self.ton is not g or self.zu:
                    return
                self.ton, self.mikro_da = None, False
                if code not in (geraete.NICHTS_MEHR, geraete.PAKETE):
                    self._ton(stufe if g.bewaehrt() else stufe + 1)
            self.geaendert()
        self.mikro_da = stufe < 2
        g = self.ton = Geraet("ton", stufe, empfang, ende, stetig=stufe < 2)

    def mikro(self, an):
        self.mikro_an = an
        self.geaendert()

    # --- von drüben ---
    def empfangen(self, art, daten):
        g = self.schirm if art == BILD else self.ton
        if g:
            g.senden(art, daten)

    def schliessen(self):
        with self.schloss:
            self.zu = True
            alle, self.film, self.ton, self.schirm = (self.film, self.ton, self.schirm), None, None, None
            self.kamera_an = self.mikro_an = False
        for g in alle:
            if g:
                g.stopp()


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
