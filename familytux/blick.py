"""Auf den Bildschirm eines anderen PCs schauen. Kein GTK, damit es sich testen lässt."""
import contextlib
import json
import queue
import threading

from .i18n import tr
from .verbindung import deuten

ANFANG, SCHLUSS = b"\xff\xd8\xff", b"\xff\xd9"
ZU_GROSS = 20 << 20


def warum(kennung, grund=""):
    if kennung == "strom" and grund:
        return tr("Der Bildschirm ließ sich nicht übertragen. Diese Meldung hilft beim Suchen: {}").format(grund)
    return {"niemand": tr("Gerade ist an diesem PC niemand angemeldet."),
            "gesperrt": tr("Der Bildschirm ist gerade gesperrt."),
            "gnome": tr("Auf diesem PC geht der Blick nicht. Er braucht GNOME, wie in Fedora Workstation."),
            "beendet": tr("Der Blick wurde am PC beendet."),
            "abgelehnt": tr("Am anderen PC wurde das Steuern abgelehnt."),
            "keine_antwort": tr("Am anderen PC hat niemand auf die Frage geantwortet. Ohne ein Ja beginnt das Steuern dort nicht."),
            "pakete": tr("Auf dem PC fehlen Pakete. Fedora: pipewire-gstreamer und gstreamer1-plugins-good. "
                         "Debian und Ubuntu: gstreamer1.0-pipewire, gstreamer1.0-plugins-good und gir1.2-gstreamer-1.0.")
            }.get(kennung, tr("Der Blick hat nicht geklappt."))


def taste(code, zeichen):
    """Für eine gedrückte Taste: ihr Platz auf der Tastatur oder das Zeichen, das sie hier schreibt."""
    # Buchstaben und Satzzeichen gehen als Zeichen, sonst käme bei einer anderen Tastatur am anderen PC etwas anderes heraus.
    if 0x20 < zeichen < 0xfe00 or zeichen >= 0x1000000:
        return "zeichen", zeichen
    return "taste", code - 8        # Pfeile, Strg, Eingabe und so weiter. GTK zählt 8 weiter als der Kernel.


def anteil(x, y, breite, hoehe, bild_breite, bild_hoehe):
    """Rechnet eine Stelle im Fenster in eine Stelle auf dem Bildschirm um, beides von 0 bis 1. Um das Bild herum kann Rand sein."""
    m = min(breite / bild_breite, hoehe / bild_hoehe)
    return tuple(min(max((p - (ganz - b * m) / 2) / (b * m), 0), 1) for p, ganz, b in ((x, breite, bild_breite), (y, hoehe, bild_hoehe)))


class Zerleger:
    """Schneidet den Datenstrom in die Kopfzeile, die einzelnen Bilder und die Schlusszeile."""
    def __init__(self):
        self.rest, self.kopf, self.frage, self.beendet = b"", None, None, False

    def dazu(self, daten):
        """Liefert nur das neueste fertige Bild, ältere sind schon überholt."""
        self.rest += daten
        bild = None
        while self.kopf is None:
            zeile, da, rest = self.rest.partition(b"\n")
            if not da:
                return None
            z, self.rest = json.loads(zeile), rest
            if "frage" in z:        # beim Steuern vorweg: ob dort jetzt jemand gefragt wird
                self.frage = z
            else:
                self.kopf = z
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
    """Ein laufender Blick. kopf(dict), bild(bytes), ende(Text) und frage(Sekunden) kommen aus einem eigenen Thread.
    regel: siehe steuern.regel, damit wird aus dem Blick das Steuern. nein: dort wollte es jemand nicht, für den die Stufe gilt.
    grund: die Kennung, wenn es gar nicht erst losging, siehe warum()"""
    def __init__(self, ssh, server, nummer, kopf, bild, ende, regel="", frage=lambda _s: None):
        self.melden, self.frage = (kopf, bild, ende), frage
        self.zu = self.nein = False
        self.grund = ""
        self.p = ssh.blick(server, nummer, regel)
        self.post = queue.SimpleQueue() if regel else None
        threading.Thread(target=self._lesen, daemon=True).start()

    def senden(self, *was):
        """Maus oder Taste für den anderen PC, siehe blick_helfer.ereignis. Wartet nie auf die Leitung."""
        if self.post:
            self.post.put(was)

    def _schreiben(self):
        while not self.zu and self.p.poll() is None:
            alle = []
            try:
                alle.append(self.post.get(timeout=3))
                while True:
                    neu = self.post.get_nowait()
                    # Von mehreren Wegen der Maus zählt nur der letzte.
                    if neu[0] == "zeig" and alle[-1][0] == "zeig":
                        alle[-1] = neu
                    else:
                        alle.append(neu)
            except queue.Empty:
                pass
            try:
                self.p.stdin.write(b"".join(json.dumps(x).encode() + b"\n" for x in alle or [("da",)]))
                self.p.stdin.flush()
            except (OSError, ValueError):
                break
        with contextlib.suppress(OSError, ValueError):      # der Rest im Puffer hat keinen Empfänger mehr
            self.p.stdin.close()

    def beenden(self):
        self.zu = True
        self.p.terminate()

    def _lesen(self):
        kopf, bild, ende = self.melden
        z, text, fehler, gefragt = Zerleger(), "", [], False
        leser = threading.Thread(target=lambda: fehler.append(self.p.stderr.read(1 << 16)), daemon=True)
        leser.start()
        try:
            while daten := self.p.stdout.read1(1 << 18):
                neu = z.kopf is None
                b = z.dazu(daten)
                if z.frage and not gefragt:
                    gefragt = True
                    self.frage(z.frage["frage"])
                    if self.post:       # erst jetzt hört der Helfer zu
                        threading.Thread(target=self._schreiben, daemon=True).start()
                if neu and z.kopf:
                    if "fehler" in z.kopf:
                        self.nein = z.kopf["fehler"] in ("abgelehnt", "beendet") and bool(z.frage) and not z.frage["anderes"]
                        self.grund = z.kopf["fehler"]
                        text = warum(z.kopf["fehler"], z.kopf.get("grund", ""))
                        break
                    kopf(z.kopf)
                if b:
                    bild(b)
                if z.beendet:
                    self.nein = bool(z.frage) and not z.frage["anderes"]
                    break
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
