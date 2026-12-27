"""Schließt man den Dialog einer laufenden Aktion, steht sie unten im Fenster und lässt sich dort wieder öffnen."""
from gi.repository import Adw, Gtk

from .bausteine import text
from .i18n import tr


def knopf(dialog):
    k = Gtk.Button(label=tr("Im Hintergrund weiter"), valign=Gtk.Align.CENTER)
    k.connect("clicked", lambda _k: dialog.close())
    return k


class Hintergrundleiste(Gtk.Box):
    def __init__(self, fenster, dialog, titel):
        super().__init__(spacing=12, css_classes=["leiste"], visible=False)
        self.fenster, self.dialog, self.offen = fenster, dialog, True
        self.kreisel = Adw.Spinner(valign=Gtk.Align.CENTER)
        self.symbol = Gtk.Image(icon_name="dialog-error-symbolic", css_classes=["error"], visible=False)
        texte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        self.zeile = text(tr("Läuft …"), "caption", "dim-label")
        texte.append(text(titel, "heading"))
        texte.append(self.zeile)
        zeigen = Gtk.Button(label=tr("Anzeigen"), valign=Gtk.Align.CENTER)
        zeigen.connect("clicked", lambda _k: self._zeigen())
        self.zu = Gtk.Button(icon_name="window-close-symbolic", tooltip_text=tr("Schließen"), valign=Gtk.Align.CENTER, css_classes=["flat"], visible=False)
        self.zu.connect("clicked", lambda _k: self.weg())
        for w in (self.kreisel, self.symbol, texte, zeigen, self.zu):
            self.append(w)
        fenster.hintergrund.append(self)
        self._geschlossen = dialog.connect("closed", lambda _d: self.set_visible(True) if self.offen else self.weg())

    def _zeigen(self):
        self.set_visible(False)
        self.dialog.present(self.fenster)

    def verbergen(self):
        """Die Aktion beginnt gleich hier unten, ohne vorher ein Fenster zu öffnen."""
        self.set_visible(True)

    def weg(self):
        self.dialog.disconnect(self._geschlossen)
        self.fenster.hintergrund.remove(self)

    def stand(self, t):
        if t.strip():
            self.zeile.set_label(t.strip())

    def fertig(self, t, gut):
        """Ein Fehler bleibt stehen, bis man ihn gesehen hat. Klappt es, reicht der kurze Hinweis des Fensters."""
        self.offen = False
        if self.get_visible() and gut:
            self.weg()
            return
        self.kreisel.set_visible(False)
        self.symbol.set_visible(True)
        self.zu.set_visible(True)
        self.zeile.set_label(t)
        self.zeile.set_tooltip_text(t)
