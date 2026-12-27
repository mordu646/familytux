"""Die Werkzeugleiste am linken Rand. Was ein Knopf tut, steht im Hinweis, der beim Darüberfahren erscheint."""
from gi.repository import Gtk

from . import i18n, menue
from .bausteine import leeren
from .i18n import tr

RAND = 16       # Innenabstand oben und unten, siehe .werkzeugleiste in bausteine.py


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
        self.innen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.innen.append(self.oben)
        self.innen.append(Gtk.Box(vexpand=True))
        self.innen.append(unten)
        # Reicht die Höhe nicht, lässt sich die Leiste verschieben. Die Pfeile zeigen, dass es noch weitergeht.
        rollen = Gtk.ScrolledWindow(child=self.innen, hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                                    vexpand=True)
        self.lage = rollen.get_vadjustment()
        self.hoch = self._pfeil("pan-up-symbolic", tr("Weiter oben"), Gtk.Align.START, -1)
        self.runter = self._pfeil("pan-down-symbolic", tr("Weiter unten"), Gtk.Align.END, 1)
        darueber = Gtk.Overlay(child=rollen)
        darueber.add_overlay(self.hoch)
        darueber.add_overlay(self.runter)
        self.append(darueber)
        for signal in ("changed", "value-changed"):
            self.lage.connect(signal, lambda _l: self._pfeile())

    def _pfeil(self, symbol, hinweis, wo, richtung):
        k = Gtk.Button(icon_name=symbol, tooltip_text=hinweis, valign=wo, visible=False, css_classes=["flat", "pfeil"])
        k.connect("clicked", lambda _k: self.lage.set_value(self.lage.get_value() + richtung * self.lage.get_page_size() / 2))
        return k

    def _pfeile(self):
        lage, rest = self.lage.get_value(), self.lage.get_upper() - self.lage.get_page_size()
        self.hoch.set_visible(lage > 1)
        self.runter.set_visible(lage < rest - 1)

    def hoehe(self):
        """So hoch muss das Fenster sein, damit alle Knöpfe zu sehen sind."""
        return self.innen.measure(Gtk.Orientation.VERTICAL, -1).natural + RAND

    def groesse(self, name):
        self.set_css_classes(["werkzeugleiste", name])

    def setzen(self, gruppen):
        """gruppen: Listen von Knöpfen, dazwischen kommt ein Strich"""
        leeren(self.oben)
        for i, gruppe in enumerate(gruppen):
            if i:
                self.oben.append(Gtk.Separator(margin_top=3, margin_bottom=3))
            for k in gruppe:
                self.oben.append(k)
