"""Auf den Bildschirm eines anderen PCs schauen. Kein GTK, damit es sich testen lässt."""
import json
import threading

from .i18n import tr
from .verbindung import deuten

ANFANG, SCHLUSS = b"\xff\xd8\xff", b"\xff\xd9"
ZU_GROSS = 20 << 20


def warum(kennung, grund=""):
    if kennung == "strom" and grund:
        return tr("Der Bildschirm ließ sich nicht übertragen. Diese Meldung hilft beim Suchen: {}").format(grund)
    return {"niemand": tr("Gerade ist an diesem PC niemand angemeldet."),
            "gnome": tr("Auf diesem PC geht der Blick nicht. Er braucht GNOME, wie in Fedora Workstation."),
            "beendet": tr("Der Blick wurde am PC beendet."),
            "pakete": tr("Auf dem PC fehlen Pakete. Fedora: pipewire-gstreamer und gstreamer1-plugins-good. "
                         "Debian und Ubuntu: gstreamer1.0-pipewire, gstreamer1.0-plugins-good und gir1.2-gstreamer-1.0.")
            }.get(kennung, tr("Der Blick hat nicht geklappt."))


class Zerleger:
    """Schneidet den Datenstrom in die Kopfzeile, die einzelnen Bilder und die Schlusszeile."""
    def __init__(self):
        self.rest, self.kopf, self.beendet = b"", None, False

    def dazu(self, daten):
        """Liefert nur das neueste fertige Bild, ältere sind schon überholt."""
        self.rest += daten
        bild = None
        if self.kopf is None:
            zeile, da, rest = self.rest.partition(b"\n")
            if not da:
                return None
            self.kopf, self.rest = json.loads(zeile), rest
        while True:
            a = self.rest.find(ANFANG)
            # Im Inneren eines Bildes kommt die Schlussmarke nicht vor, JPEG verändert dort jedes FF.
            e = self.rest.find(SCHLUSS, a) if a >= 0 else -1
            if e < 0:
                break
            bild, self.rest = self.rest[a:e + 2], self.rest[e + 2:]
        if b'{"beendet": true}' in self.rest:
            self.beendet = True
        if len(self.rest) > ZU_GROSS:
            raise ValueError
        return bild


class Blick:
    """Ein laufender Blick. kopf(dict), bild(bytes) und ende(Text) kommen aus einem eigenen Thread."""
    def __init__(self, ssh, server, nummer, kopf, bild, ende):
        self.melden = kopf, bild, ende
        self.zu = False
        self.p = ssh.blick(server, nummer)
        threading.Thread(target=self._lesen, daemon=True).start()

    def beenden(self):
        self.zu = True
        self.p.terminate()

    def _lesen(self):
        kopf, bild, ende = self.melden
        z, text, fehler = Zerleger(), "", []
        leser = threading.Thread(target=lambda: fehler.append(self.p.stderr.read(1 << 16)), daemon=True)
        leser.start()
        try:
            while daten := self.p.stdout.read1(1 << 18):
                neu = z.kopf is None
                b = z.dazu(daten)
                if neu and z.kopf:
                    if "fehler" in z.kopf:
                        text = warum(z.kopf["fehler"], z.kopf.get("grund", ""))
                        break
                    kopf(z.kopf)
                if b:
                    bild(b)
        except (ValueError, OSError):
            text = tr("Der Blick hat nicht geklappt.")
        self.p.terminate()
        self.p.wait()
        leser.join(2)
        if self.zu:
            return
        if not text:
            text = tr("Der Blick wurde am PC beendet.") if z.beendet else tr("Die Verbindung ist abgerissen.") if z.kopf else \
                str(deuten(b"".join(fehler).decode(errors="replace")))
        ende(text)
