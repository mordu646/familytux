"""Das Fenster für einen Videoanruf, am Adminplatz und am anderen PC dasselbe.

Solange es klingelt, sind Kamera und Mikrofon aus. Sie gehen erst an, wenn beide Seiten zugestimmt haben, und mit dem Fenster wieder aus.
"""
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, anruf, kind  # noqa: E402
from .bausteine import CSS, text  # noqa: E402
from .i18n import tr  # noqa: E402


def mein_name():
    n = GLib.get_real_name()
    return n if n and n != "Unknown" else tr("Deine Familie")


class Meldung:
    """Hinweis von GNOME mit Knöpfen. Er bleibt stehen und ist auch über einem Spiel im Vollbild zu sehen."""
    ZIEL = "org.freedesktop.Notifications"

    def __init__(self, titel, inhalt, knoepfe):
        self.nr, self.abo = 0, 0
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            self.abo = self.bus.signal_subscribe(self.ZIEL, self.ZIEL, "ActionInvoked", None, None, 0, lambda *s: self._gedrueckt(*s[5].unpack()))
            self.knoepfe = {str(i): tun for i, (_t, tun) in enumerate(knoepfe)}
            self.nr, = self._ruf("Notify", GLib.Variant("(susssasa{sv}i)", (
                "FamilyTux", 0, APP_ID, titel, inhalt, [x for i, (t, _tun) in enumerate(knoepfe) for x in (str(i), t)],
                {"urgency": GLib.Variant("y", 2), "transient": GLib.Variant("b", True), "desktop-entry": GLib.Variant("s", APP_ID)}, 0)))
        except GLib.Error:
            pass                    # Dann gibt es nur das Fenster.

    def _ruf(self, was, werte):
        return self.bus.call_sync(self.ZIEL, "/org/freedesktop/Notifications", self.ZIEL, was, werte, None, 0, 3000, None).unpack()

    def _gedrueckt(self, nr, was):
        if nr == self.nr and was in self.knoepfe:
            self.knoepfe[was]()

    def weg(self):
        if self.abo:
            self.bus.signal_unsubscribe(self.abo)
            self.abo = 0
        if self.nr:
            try:
                self._ruf("CloseNotification", GLib.Variant("(u)", (self.nr,)))
            except GLib.Error:
                pass
            self.nr = 0


def rund(symbol, hinweis, tun, *klassen):
    k = Gtk.Button(icon_name=symbol, tooltip_text=hinweis, css_classes=["circular", "anrufknopf", *klassen], valign=Gtk.Align.CENTER)
    k.connect("clicked", lambda _k: tun())
    return k


class Anruffenster(Adw.ApplicationWindow):
    """art: "raus" ruft an, "rein" klingelt hier, "gleich" ist schon angenommen.

    verbinden(fenster) baut bei "raus" die Leitung auf, bei "rein" erst nach dem Annehmen. Ohne verbinden steht die Leitung schon.
    abgelehnt() sagt der Gegenseite Bescheid, falls es noch keine Leitung gibt.
    """
    def __init__(self, app, name, art, verbinden=None, abgelehnt=None, medien=anruf.Medien):
        super().__init__(application=app, title=tr("Videoanruf mit {}").format(name), default_width=720, default_height=600)
        self.set_size_request(440, 420)
        self.name, self.art, self.verbinden, self.abgelehnt, self.Medien = name, art, verbinden, abgelehnt, medien
        self.leitung = self.medien = self.meldung = self.klingel = None
        self.fertig, self.neu, self.seit, self.wecker, self.uhr = False, {}, 0, 0, 0
        self.stapel = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stapel.add_named(self._klingelseite(), "klingeln")
        self.stapel.add_named(self._gespraech(), "gespraech")
        self.ende = Adw.StatusPage(icon_name="call-stop-symbolic", title=tr("Anruf beendet"))
        zu = Gtk.Button(label=tr("Schließen"), css_classes=["pill"], halign=Gtk.Align.CENTER)
        zu.connect("clicked", lambda _k: self.close())
        self.ende.set_child(zu)
        self.stapel.add_named(self.ende, "ende")
        ansicht = Adw.ToolbarView(content=self.stapel)
        self.titel = Adw.WindowTitle(title=name, subtitle=tr("Videoanruf"))
        ansicht.add_top_bar(Adw.HeaderBar(title_widget=self.titel))
        self.set_content(ansicht)
        self.connect("close-request", lambda _f: self._schliessen())
        if art == "rein":
            self.klingel = anruf.Klingel("phone-incoming-call")
            self.wecker = GLib.timeout_add_seconds(anruf.KLINGELN + 15, lambda: self._abgelaufen("verpasst"))
            self.meldung = Meldung(tr("{} ruft an").format(name), tr("Kamera und Mikrofon gehen erst an, wenn du annimmst."),
                                   ((tr("Annehmen"), self.annehmen), (tr("Ablehnen"), self.ablehnen)))
        elif art == "raus":
            self.klingel = anruf.Klingel("phone-outgoing-calling")
            self.wecker = GLib.timeout_add_seconds(anruf.KLINGELN, lambda: self._abgelaufen("keiner"))
            verbinden(self)

    # --- Aufbau ---
    def _klingelseite(self):
        rein = self.art == "rein"
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER, margin_start=24, margin_end=24, margin_top=24, margin_bottom=24)
        box.append(Adw.Avatar(size=128, text=self.name, show_initials=True, halign=Gtk.Align.CENTER))
        mitte = {"xalign": .5, "wrap": True, "ellipsize": 0, "justify": Gtk.Justification.CENTER}
        box.append(text(self.name, "title-1", **mitte))
        self.lage = text(tr("ruft dich an") if rein else tr("Verbinde …"), "title-4", **mitte)
        box.append(self.lage)
        box.append(text(tr("Kamera und Mikrofon sind noch aus. Sie gehen erst an, wenn du annimmst.") if rein else
                        tr("Kamera und Mikrofon sind noch aus. Sie gehen erst an, wenn drüben jemand annimmt."), "dim-label", **mitte))
        knoepfe = Gtk.Box(spacing=48, halign=Gtk.Align.CENTER, margin_top=12)

        def mit_text(k, t):
            b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            k.set_halign(Gtk.Align.CENTER)
            b.append(k)
            b.append(text(t, xalign=.5))
            knoepfe.append(b)
        if rein:
            self.ja = rund("call-start-symbolic", tr("Annehmen"), self.annehmen, "annehmen")
            mit_text(self.ja, tr("Annehmen"))
            mit_text(rund("call-stop-symbolic", tr("Ablehnen"), self.ablehnen, "auflegen"), tr("Ablehnen"))
        else:
            mit_text(rund("call-stop-symbolic", tr("Auflegen"), lambda: self.beenden("auflegen"), "auflegen"), tr("Auflegen"))
        box.append(knoepfe)
        return box

    def _gespraech(self):
        self.fern = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, hexpand=True, vexpand=True, alternative_text=self.name)
        self.ohne = Adw.StatusPage(icon_name="camera-disabled-symbolic", title=self.name, description=tr("Noch kein Bild"))
        self.gross = Gtk.Stack()
        self.gross.add_named(self.ohne, "ohne")
        self.gross.add_named(self.fern, "bild")
        self.eigen = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, alternative_text=tr("Dein eigenes Bild"))
        # Ein Bild will immer so groß sein wie seine Pixel, die Klammer hält es klein.
        self.ecke = Adw.Clamp(child=self.eigen, maximum_size=160, tightening_threshold=160, css_classes=["eigenbild"], overflow=Gtk.Overflow.HIDDEN,
                              halign=Gtk.Align.END, valign=Gtk.Align.END, margin_end=12, margin_bottom=12)
        lage = Gtk.Overlay(child=self.gross, css_classes=["anrufbild"], vexpand=True)
        lage.add_overlay(self.ecke)
        self.laeuft = Gtk.Box(spacing=8, halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=12, margin_top=12, css_classes=["anzeichen"])
        self.laeuft_bilder = [Gtk.Image(icon_name=n) for n in ("camera-web-symbolic", "audio-input-microphone-symbolic")]
        self.laeuft_text = text("", wrap=True, ellipsize=0)
        for w in (*self.laeuft_bilder, self.laeuft_text):
            self.laeuft.append(w)
        lage.add_overlay(self.laeuft)
        self.mikro = rund("audio-input-microphone-symbolic", "", lambda: self.medien.mikro(not self.medien.mikro_an))
        self.kamera = rund("camera-web-symbolic", "", self._kamera)
        leiste = Gtk.Box(spacing=18, halign=Gtk.Align.CENTER, margin_top=12, margin_bottom=12)
        for k in (self.mikro, self.kamera, rund("call-stop-symbolic", tr("Auflegen"), lambda: self.beenden("auflegen"), "auflegen")):
            leiste.append(k)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(lage)
        box.append(leiste)
        return box

    # --- Ablauf ---
    def stecken(self, ein, aus, anfangen=False, danach=lambda: None):
        """Die Leitung steht. anfangen: diese Seite schreibt zuerst, danach: aufräumen, wenn alles vorbei ist"""
        def in_gtk(tun):
            return lambda *x: GLib.idle_add(lambda: tun(*x) and False, priority=GLib.PRIORITY_DEFAULT)
        zeichen, ende = in_gtk(self._zeichen), in_gtk(self.beendet)

        def empfang(art, daten):
            if art == anruf.ZEICHEN:
                zeichen(daten)
            elif m := self.medien:
                m.empfangen(art, daten)
        self.leitung = anruf.Leitung(ein, aus, empfang, ende)
        self.leitung.danach = danach
        if self.fertig:             # inzwischen aufgelegt
            self.leitung.schliessen("auflegen")
            self.leitung.antworten()
            return
        if anfangen:
            self.leitung.antworten()

    def _zeichen(self, z):
        if self.fertig:
            return
        if z["art"] == "klingelt" and self.art == "raus":
            self.lage.set_label(tr("Es klingelt …"))
        elif z["art"] == "annehmen" and self.art in ("raus", "gleich"):
            self._los()
        elif z["art"] == "geraete":
            self.ohne.set_description(tr("Hat gerade keine Kamera an") if not z.get("kamera") else tr("Noch kein Bild"))
            if not z.get("kamera"):
                self.gross.set_visible_child_name("ohne")
            self.titel.set_subtitle(tr("Videoanruf") if z.get("mikro") else tr("Mikrofon drüben ist aus"))

    def annehmen(self):
        """Erst dieser Klick macht Kamera und Mikrofon hier an."""
        if self.fertig or self.medien or self.art != "rein":
            return
        self._ruhe()
        self.ja.set_sensitive(False)
        if self.leitung:
            self.leitung.melden("annehmen")
            self._los()
        else:
            self.art = "gleich"
            self.lage.set_label(tr("Verbinde …"))
            self.wecker = GLib.timeout_add_seconds(20, lambda: self._abgelaufen("abgerissen"))
            self.verbinden(self)

    def ablehnen(self):
        if self.abgelehnt and not self.leitung:
            self.abgelehnt()
        self.beenden("ablehnen")
        self.close()

    def _abgelaufen(self, grund):
        self.wecker = 0
        self.beenden(grund)
        return False

    def _ruhe(self):
        """Klingeln und Hinweis aus"""
        if self.klingel:
            self.klingel.stopp()
        if self.meldung:
            self.meldung.weg()
        if self.wecker:
            GLib.source_remove(self.wecker)
        self.klingel, self.meldung, self.wecker = None, None, 0

    def _los(self):
        if self.medien or self.fertig:
            return
        self._ruhe()
        self.stapel.set_visible_child_name("gespraech")
        self.seit = time.monotonic()
        try:
            self.medien = self.Medien(self.leitung.senden, lambda *b: self._bild("fern", *b), lambda *b: self._bild("eigen", *b),
                                      lambda: GLib.idle_add(lambda: self._geraete() and False))
        except (ImportError, ValueError, GLib.Error):
            self.beenden("auflegen")
            self.ende.set_description(tr("Auf diesem PC fehlen Pakete für Bild und Ton: gstreamer1-plugins-good und gstreamer1-plugins-base."))
            return
        self.leitung.brauche_ganzes = self.medien.ganzes_bild
        self._geraete()

    def _kamera(self):
        self.kamera.set_sensitive(False)
        m = self.medien
        an = not m.kamera_an
        from .nebenbei import im_hintergrund
        im_hintergrund(lambda: m.kamera(an), lambda *_: self.kamera.set_sensitive(True))

    def _geraete(self):
        """Zeigt, was hier gerade läuft, und sagt es der anderen Seite."""
        m = self.medien
        if not m or self.fertig:
            return
        mikro = m.mikro_da and m.mikro_an
        for bild, an in zip(self.laeuft_bilder, (m.kamera_an, mikro)):
            bild.set_visible(an)
        self.laeuft_text.set_label(tr("Deine Kamera und dein Mikrofon sind an") if m.kamera_an and mikro else tr("Deine Kamera ist an") if m.kamera_an else
                                   tr("Dein Mikrofon ist an") if mikro else tr("Kamera und Mikrofon sind aus"))
        (self.laeuft.add_css_class if m.kamera_an or mikro else self.laeuft.remove_css_class)("anzeichen")
        (self.laeuft.remove_css_class if m.kamera_an or mikro else self.laeuft.add_css_class)("ruhezeichen")
        self.ecke.set_visible(m.kamera_an)
        for k, da, an, namen, texte in (
                (self.mikro, m.mikro_da, mikro, ("audio-input-microphone-symbolic", "microphone-disabled-symbolic"),
                 (tr("Mikrofon ausschalten"), tr("Mikrofon einschalten"), tr("Dieser PC hat kein Mikrofon."))),
                (self.kamera, m.kamera_da, m.kamera_an, ("camera-web-symbolic", "camera-disabled-symbolic"),
                 (tr("Kamera ausschalten"), tr("Kamera einschalten"), tr("Dieser PC hat keine Kamera.")))):
            k.set_icon_name(namen[not an])
            k.set_tooltip_text(texte[0 if an else 1 if da else 2])
            k.set_sensitive(da or k is self.kamera)
        self.leitung.melden("geraete", kamera=m.kamera_an, mikro=mikro)

    def _bild(self, wohin, breite, hoehe, daten):
        """Kommt aus einem Thread. Schafft GTK nicht alle, zählt nur das neueste."""
        schon, self.neu[wohin] = self.neu.get(wohin), (breite, hoehe, daten)
        if schon is None:
            GLib.idle_add(lambda: self._malen(wohin) and False, priority=GLib.PRIORITY_DEFAULT)

    def _malen(self, wohin):
        b, self.neu[wohin] = self.neu.get(wohin), None
        if b and not self.fertig:
            breite, hoehe, daten = b
            t = Gdk.MemoryTexture.new(breite, hoehe, Gdk.MemoryFormat.R8G8B8X8, GLib.Bytes.new(daten), breite * 4)
            (self.fern if wohin == "fern" else self.eigen).set_paintable(t)
            if wohin == "fern":
                self.gross.set_visible_child_name("bild")

    def beenden(self, grund):
        """Hier wurde aufgelegt oder abgelehnt."""
        if self.fertig:
            return
        if self.leitung:
            self.leitung.melden("ablehnen" if grund == "ablehnen" else "auflegen")
        self.beendet(grund)

    def beendet(self, grund):
        if self.fertig:
            return
        self.fertig = True
        if self.art == "rein" and not self.medien and grund != "ablehnen":
            grund = "verpasst"
        self._ruhe()
        if self.medien:             # Als Erstes gehen Kamera und Mikrofon aus.
            self.medien.schliessen()
        if self.leitung:
            self.leitung.schliessen(grund)
        self.eigen.set_paintable(None)
        self.fern.set_paintable(None)
        self.ende.set_description(anruf.warum(grund) + (" " + tr("Kamera und Mikrofon sind wieder aus.") if self.medien else ""))
        self.stapel.set_visible_child_name("ende")

    def _schliessen(self):
        if self.art == "rein" and not self.fertig and not self.leitung and self.abgelehnt:
            self.abgelehnt()
        self.beenden("ablehnen" if self.art == "rein" and not self.medien else "auflegen")
        return False


def css_laden():
    css = Gtk.CssProvider()
    css.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def angerufen(ein, aus, art, name):
    """Am angerufenen PC, siehe gegenstelle.py"""
    if not Gtk.init_check():
        aus.write(anruf.zeichen("fenster"))
        return
    app = Adw.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def auf(a):
        css_laden()
        Gtk.Window.set_default_icon_name(APP_ID)
        # Ohne eigenes Annehmen geht es nur los, wenn an diesem PC gerade jemand selbst angerufen hat. Das weiß der Dienst hier, nicht der Anrufer.
        selbst = False
        if art == "rueckruf":
            try:
                selbst = kind.zugang() and kind.anrufen().get("answer") == "yes"
                kind.anrufen("stop")
            except (OSError, ValueError):
                pass
        f = Anruffenster(a, name, "gleich" if selbst else "rein")
        f.stecken(ein, aus, anfangen=True)
        f.leitung.melden("annehmen" if selbst else "klingelt")
        f.present()
        if selbst:
            f._los()
        offen.append(f)
    offen = []
    app.connect("activate", auf)
    app.run([])
    for f in offen:                 # Das letzte Zeichen soll noch ankommen.
        f.leitung.schreiber.join(2)
