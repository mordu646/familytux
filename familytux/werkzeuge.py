"""Die Werkzeugleiste am linken Rand. Was ein Knopf tut, steht im Hinweis, der beim Darüberfahren erscheint."""
from gi.repository import Gtk

from . import i18n, menue
from .bausteine import leeren
from .i18n import tr


def knopf(symbol, hinweis, tun=None, aktion=""):
    """tun() oder der Name einer Aktion wie win.neu, deren Tastenkürzel dann mit im Hinweis steht"""
    if aktion in menue.KUERZEL:
        ok, taste, zusatz = Gtk.accelerator_parse(menue.KUERZEL[aktion][0])
        hinweis += f" ({Gtk.accelerator_get_label(taste, zusatz)})" if ok else ""
    k = Gtk.Button(icon_name=symbol, tooltip_text=hinweis, css_classes=["flat"])
    if aktion:
        k.set_action_name(aktion)
    else:
        k.connect("clicked", lambda _k: tun())
    return k


class Werkzeugleiste(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["werkzeugleiste", i18n.leiste()])
        self.oben = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        unten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for k in (knopf("drive-harddisk-symbolic", tr("Sicherungen"), aktion="win.sicherungen"),
                  knopf("help-browser-symbolic", tr("Anleitung"), aktion="win.hilfe"),
                  knopf("input-keyboard-symbolic", tr("Tastenkürzel"), aktion="win.kuerzel"),
                  Gtk.MenuButton(icon_name="emblem-system-symbolic", menu_model=menue.einstellungen(), direction=Gtk.ArrowType.RIGHT,
                                 tooltip_text=tr("Einstellungen"), css_classes=["flat"], primary=True),
                  knopf("help-about-symbolic", tr("Über FamilyTux"), aktion="win.ueber")):
            unten.append(k)
        # In einem sehr niedrigen Fenster lässt sich die Leiste verschieben, statt dass Knöpfe verschwinden.
        innen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        innen.append(self.oben)
        innen.append(Gtk.Box(vexpand=True))
        innen.append(unten)
        self.append(Gtk.ScrolledWindow(child=innen, hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                                       vexpand=True))

    def groesse(self, name):
        self.set_css_classes(["werkzeugleiste", name])

    def setzen(self, gruppen):
        """gruppen: Listen von Knöpfen, dazwischen kommt ein Strich"""
        leeren(self.oben)
        for i, gruppe in enumerate(gruppen):
            if i:
                self.oben.append(Gtk.Separator(margin_top=4, margin_bottom=4))
            for k in gruppe:
                self.oben.append(k)
