"""Fenster mit dem Bildschirm eines anderen PCs. Zuerst nur ansehen, nach einem eigenen Klick auch mit Maus und Tastatur."""
from gi.repository import Adw, Gdk, GLib, Gtk

from .bausteine import text
from .blick import Blick, anteil, taste
from .i18n import merken, tr, wert


def oeffnen(fenster, b):
    """Beim ersten Mal kommt die Erklärung, danach geht es gleich los."""
    def los(_gut):
        Blickfenster(fenster, b).present()

    def ja():
        if not fenster.ssh.demo:
            merken(blick_erklaert=True)
        fenster.mit_rechten([b], los)
    if wert("blick_erklaert"):
        ja()
    else:
        fenster._fragen(tr("Auf den Bildschirm schauen?"), tr(
            "Du siehst den Bildschirm von „{}“, solange das Fenster offen ist. Am PC dort leuchtet dann oben rechts ein oranges Zeichen, "
            "und ein Klick darauf beendet den Blick.\n\nErklär deinem Kind vorher einmal, was das Zeichen bedeutet. FamilyTux zeigt es ihm auf seinem PC auch selbst.").format(b.server.name),
            tr("Ansehen"), ja)


KNOEPFE = {1: 0x110, 2: 0x112, 3: 0x111, 8: 0x113, 9: 0x114}      # wie der Kernel sie nennt


def hinweis():
    """Was am anderen PC steht, solange jemand steuert"""
    return (tr("Dieser PC wird gerade ferngesteuert"),
            tr("Jemand aus deiner Familie bewegt gerade Maus und Tastatur, zum Beispiel um dir zu helfen. Willst du das nicht, klick auf „Beenden“."),
            tr("Beenden"))


class Blickfenster(Adw.Window):
    def __init__(self, fenster, b):
        super().__init__(title=tr("Blick auf {}").format(b.server.name), default_width=1000, default_height=640, application=fenster.get_application())
        self.set_size_request(620, 400)
        self.fenster, self.b, self.nummer, self.monitore = fenster, b, 0, 1
        self.blick, self.lauf, self.neu = None, 0, None
        self.steuern, self.unten, self.rad = False, {}, [0, 0]      # unten: was gerade gedrückt ist
        self.bild = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, hexpand=True, vexpand=True, alternative_text=self.get_title())
        self.warten = Adw.StatusPage(title=tr("Verbinde …"), child=Adw.Spinner(height_request=32))
        nochmal = Gtk.Button(label=tr("Noch einmal"), css_classes=["pill", "suggested-action"], halign=Gtk.Align.CENTER)
        nochmal.connect("clicked", lambda _k: self.starten())
        self.aus = Adw.StatusPage(icon_name="view-conceal-symbolic", title=tr("Kein Bild"), child=nochmal)
        self.stapel = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        for name, w in (("warten", self.warten), ("bild", self.bild), ("aus", self.aus)):
            self.stapel.add_named(w, name)
        self.wechseln = Gtk.Button(icon_name="video-display-symbolic", tooltip_text=tr("Nächster Bildschirm"), visible=False)
        self.wechseln.connect("clicked", lambda _k: self._naechster())
        self.gross = Gtk.Button(icon_name="view-fullscreen-symbolic", tooltip_text=tr("Vollbild (F11)"))
        self.gross.connect("clicked", lambda _k: self._vollbild())
        self.titel = Adw.WindowTitle(title=b.server.name, subtitle=tr("Nur ansehen"))
        self.steuerknopf = Gtk.Button(child=Adw.ButtonContent(icon_name="input-mouse-symbolic", label=tr("Steuern")), visible=False,
                                      tooltip_text=tr("Maus und Tastatur übernehmen"))
        self.steuerknopf.connect("clicked", lambda _k: self._umschalten())
        self.suche = Gtk.Button(icon_name="view-app-grid-symbolic", tooltip_text=tr("Übersicht am anderen PC öffnen"), visible=False)
        self.suche.connect("clicked", lambda _k: [self.blick.senden("taste", 125, an) for an in (True, False)] if self.blick else None)
        kopf = Adw.HeaderBar(title_widget=self.titel)
        kopf.pack_start(self.steuerknopf)
        kopf.pack_start(self.suche)
        anrufen = Gtk.Button(icon_name="call-start-symbolic", tooltip_text=tr("Videoanruf starten"))
        anrufen.connect("clicked", lambda _k: fenster.anrufen(b))
        kopf.pack_end(anrufen)
        kopf.pack_end(self.gross)
        kopf.pack_end(self.wechseln)
        self.ansicht = Adw.ToolbarView(content=self.stapel)
        self.ansicht.add_top_bar(kopf)
        self.hinweis = text(tr("Am anderen PC leuchtet gerade das orange Zeichen."), "dim-label", "caption", xalign=.5, margin_top=6, margin_bottom=6)
        self.ansicht.add_bottom_bar(self.hinweis)
        self.set_content(self.ansicht)
        # Beim Steuern gehen die Tasten hinüber, bevor FamilyTux sie als eigene Kürzel versteht.
        tasten = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        tasten.connect("key-pressed", self._taste)
        tasten.connect("key-released", lambda _c, _t, code, _s: self._los(("taste", code)))
        self.add_controller(tasten)
        self._maus()
        self.connect("notify::is-active", lambda *_: self.is_active() or self._alles_los())
        self.connect("close-request", lambda _f: self._stoppen() or False)
        self.starten()

    def _maus(self):
        weg = Gtk.EventControllerMotion()
        weg.connect("motion", lambda _c, x, y: self._zeig(x, y))
        self.bild.add_controller(weg)
        klick = Gtk.EventControllerLegacy()
        klick.connect("event", self._knopf)
        self.bild.add_controller(klick)
        rad = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.BOTH_AXES)
        rad.connect("scroll", self._rad)
        self.bild.add_controller(rad)

    def _zeig(self, x, y):
        t = self.bild.get_paintable()
        if self.steuern and self.blick and t:
            self.blick.senden("zeig", *anteil(x, y, self.bild.get_width(), self.bild.get_height(), t.get_width(), t.get_height()))

    def _knopf(self, c, _e):
        e = c.get_current_event()       # Der mitgelieferte Wert ist in Python leer.
        art = e and e.get_event_type()
        if not self.steuern or art not in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE):
            return False
        nr = KNOEPFE.get(e.get_button())
        if nr and art == Gdk.EventType.BUTTON_PRESS:
            self._runter(("maus", nr), ("maus", nr))
        elif nr:
            self._los(("maus", nr))
        return True

    def _rad(self, c, dx, dy):
        if not self.steuern or not self.blick:
            return False
        if c.get_unit() == Gdk.ScrollUnit.SURFACE:
            self.blick.senden("wisch", dx, dy)
            return True
        # Feine Räder melden Bruchteile, gezählt wird in ganzen Stufen.
        for achse, d in ((0, dy), (1, dx)):
            self.rad[achse] += d
            if ganze := int(self.rad[achse]):
                self.rad[achse] -= ganze
                self.blick.senden("rad", achse, ganze)
        return True

    def _runter(self, wer, was):
        """Merkt sich, was beim Drücken geschickt wurde. Das Loslassen muss dazu passen, auch wenn Umschalt schon oben ist."""
        if wer not in self.unten and self.blick:
            self.unten[wer] = was
            self.blick.senden(*was, True)

    def _los(self, wer):
        was = self.unten.pop(wer, None)
        if was and self.blick:
            self.blick.senden(*was, False)

    def _alles_los(self):
        for wer in list(self.unten):
            self._los(wer)

    def _umschalten(self):
        def an():
            self.steuern = True
            self.starten()
        if self.steuern:
            self.steuern = False
            self.starten()
        elif wert("steuern_erklaert"):
            an()
        else:
            def ja():
                if not self.fenster.ssh.demo:
                    merken(steuern_erklaert=True)
                an()
            d = Adw.AlertDialog(heading=tr("Maus und Tastatur übernehmen?"), body=tr(
                "Was du in diesem Fenster klickst und tippst, passiert dann auf „{}“. Dort steht ein Hinweis, dass der PC ferngesteuert wird. "
                "Mit „Beenden“ kann man das dort jederzeit stoppen.\n\nSag am besten kurz Bescheid, bevor du übernimmst.").format(self.b.server.name))
            d.add_response("nein", tr("Abbrechen"))
            d.add_response("ja", tr("Steuern"))
            d.set_response_appearance("ja", Adw.ResponseAppearance.SUGGESTED)
            d.connect("response", lambda _d, r: ja() if r == "ja" else None)
            d.present(self)

    def _anzeigen(self):
        """Ob gerade gesteuert wird, muss man auf den ersten Blick sehen."""
        an = self.steuern
        self.titel.set_subtitle(tr("Du steuerst diesen PC") if an else tr("Nur ansehen"))
        self.steuerknopf.get_child().set_label(tr("Nur ansehen") if an else tr("Steuern"))
        self.steuerknopf.set_tooltip_text(tr("Maus und Tastatur wieder freigeben") if an else tr("Maus und Tastatur übernehmen"))
        self.hinweis.set_label(tr("Am anderen PC steht, dass er ferngesteuert wird. F11 schaltet das Vollbild um.") if an else
                               tr("Am anderen PC leuchtet gerade das orange Zeichen."))
        (self.add_css_class if an else self.remove_css_class)("steuert")

    def _stoppen(self):
        self.unten.clear()
        self.lauf += 1          # was der alte Blick jetzt noch meldet, zählt nicht mehr
        if self.blick:
            self.blick.beenden()
            self.blick = None

    def starten(self):
        self._stoppen()
        self._anzeigen()
        self.steuerknopf.set_visible(False)
        self.suche.set_visible(False)
        self.stapel.set_visible_child_name("warten")
        self.hinweis.set_visible(False)
        n = self.lauf

        def in_gtk(tun):
            return lambda x: GLib.idle_add(lambda: tun(x) if n == self.lauf else None, priority=GLib.PRIORITY_DEFAULT)

        def bild(daten):
            # Entpacken im Hintergrund. Kommt GTK nicht hinterher, zählt nur das neueste Bild.
            try:
                t = Gdk.Texture.new_from_bytes(GLib.Bytes.new(daten))
            except GLib.Error:
                return
            schon, self.neu = self.neu, t
            if schon is None:
                in_gtk(self._zeigen)(None)
        self.neu = None
        self.blick = Blick(self.fenster.ssh, self.b.server, self.nummer, in_gtk(self._kopf), bild, in_gtk(self._ende), hinweis() if self.steuern else ())

    def _kopf(self, k):
        self.monitore, self.nummer = k.get("monitore", 1), k.get("nummer", 0)
        self.wechseln.set_visible(self.monitore > 1)

    def _zeigen(self, _x):
        t, self.neu = self.neu, None
        if t:
            self.bild.set_paintable(t)
            self.stapel.set_visible_child_name("bild")
            self.hinweis.set_visible(True)
            self.steuerknopf.set_visible(True)
            self.suche.set_visible(self.steuern)

    def _ende(self, t):
        self.blick, self.steuern = None, False      # Ein neuer Versuch schaut wieder nur zu.
        self._anzeigen()
        self.steuerknopf.set_visible(False)
        self.suche.set_visible(False)
        self.bild.set_paintable(None)
        self.aus.set_description(t)
        self.stapel.set_visible_child_name("aus")
        self.hinweis.set_visible(False)
        if self.is_fullscreen():
            self._vollbild()

    def _naechster(self):
        self.nummer = (self.nummer + 1) % self.monitore
        self.starten()

    def _vollbild(self):
        an = not self.is_fullscreen()
        (self.fullscreen if an else self.unfullscreen)()
        self.ansicht.set_reveal_top_bars(not an)
        self.ansicht.set_reveal_bottom_bars(not an)
        (self.add_css_class if an else self.remove_css_class)("blickvoll")

    def _taste(self, _c, zeichen, code, _status):
        if self.steuern and self.blick and self.get_visible_dialog() is None and zeichen != Gdk.KEY_F11:
            self._runter(("taste", code), taste(code, zeichen))
            return True
        if zeichen == Gdk.KEY_F11 or zeichen == Gdk.KEY_Escape and self.is_fullscreen():
            self._vollbild()
        elif zeichen == Gdk.KEY_Escape:
            self.close()
        else:
            return False
        return True
