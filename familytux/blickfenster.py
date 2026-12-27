"""Fenster mit dem Bildschirm eines anderen PCs. Nur ansehen, und nur solange es offen ist."""
from gi.repository import Adw, Gdk, GLib, Gtk

from .bausteine import text
from .blick import Blick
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


class Blickfenster(Adw.Window):
    def __init__(self, fenster, b):
        super().__init__(title=tr("Blick auf {}").format(b.server.name), default_width=1000, default_height=640, application=fenster.get_application())
        self.set_size_request(360, 300)
        self.fenster, self.b, self.nummer, self.monitore = fenster, b, 0, 1
        self.blick, self.lauf, self.neu = None, 0, None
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
        kopf = Adw.HeaderBar(title_widget=Adw.WindowTitle(title=b.server.name, subtitle=tr("Nur ansehen")))
        kopf.pack_end(self.gross)
        kopf.pack_end(self.wechseln)
        self.ansicht = Adw.ToolbarView(content=self.stapel)
        self.ansicht.add_top_bar(kopf)
        self.hinweis = text(tr("Am anderen PC leuchtet gerade das orange Zeichen."), "dim-label", "caption", xalign=.5, margin_top=6, margin_bottom=6)
        self.ansicht.add_bottom_bar(self.hinweis)
        self.set_content(self.ansicht)
        tasten = Gtk.EventControllerKey()
        tasten.connect("key-pressed", self._taste)
        self.add_controller(tasten)
        self.connect("close-request", lambda _f: self._stoppen() or False)
        self.starten()

    def _stoppen(self):
        self.lauf += 1          # was der alte Blick jetzt noch meldet, zählt nicht mehr
        if self.blick:
            self.blick.beenden()
            self.blick = None

    def starten(self):
        self._stoppen()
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
        self.blick = Blick(self.fenster.ssh, self.b.server, self.nummer, in_gtk(self._kopf), bild, in_gtk(self._ende))

    def _kopf(self, k):
        self.monitore, self.nummer = k.get("monitore", 1), k.get("nummer", 0)
        self.wechseln.set_visible(self.monitore > 1)

    def _zeigen(self, _x):
        t, self.neu = self.neu, None
        if t:
            self.bild.set_paintable(t)
            self.stapel.set_visible_child_name("bild")
            self.hinweis.set_visible(True)

    def _ende(self, t):
        self.blick = None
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

    def _taste(self, _c, taste, _code, _status):
        if taste == Gdk.KEY_F11 or taste == Gdk.KEY_Escape and self.is_fullscreen():
            self._vollbild()
        elif taste == Gdk.KEY_Escape:
            self.close()
        else:
            return False
        return True
