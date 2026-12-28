"""Der Dialog, in dem man für ein Konto anhakt, welche persönlichen Ordner gesichert werden."""
import re

from gi.repository import Adw, Gio, GLib, GObject, Gtk

from . import ordnerwahl, sicherung
from .auswertung import groesse
from .bausteine import text
from .i18n import tr
from .nebenbei import im_hintergrund


class Knoten(GObject.Object):
    def __init__(self, pfad, art="", leer=False):
        super().__init__()
        self.pfad, self.art, self.leer = pfad, art, leer


class Ordnerbaum(Adw.Dialog):
    """fertig(auswahl) kommt nach „Übernehmen“."""
    def __init__(self, ssh, server, konto, auswahl, fertig):
        super().__init__(title=tr("Ordner von {}").format(konto.titel), content_width=520, content_height=640)
        self.ssh, self.server, self.konto, self.wahl = ssh, server, konto, auswahl
        self.kinder, self.gebunden, self._malt, self._spaeter, self._frage = {konto.ort: konto.ordner}, {}, False, 0, 0
        ab, ok = Gtk.Button(label=tr("Abbrechen")), Gtk.Button(label=tr("Übernehmen"), css_classes=["suggested-action"])
        ab.connect("clicked", lambda _k: self.close())
        ok.connect("clicked", lambda _k: (fertig(self.wahl), self.close()))
        kopf = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        kopf.pack_start(ab)
        kopf.pack_end(ok)

        self.wurzel = Gio.ListStore(item_type=Knoten)
        self.baum = Gtk.TreeListModel.new(self.wurzel, False, False, self._unter)
        fabrik = Gtk.SignalListItemFactory()
        fabrik.connect("setup", self._bauen)
        fabrik.connect("bind", self._binden)
        fabrik.connect("unbind", lambda _f, i: self.gebunden.pop(i, None))
        liste = Gtk.ListView(model=Gtk.NoSelection(model=self.baum), factory=fabrik, single_click_activate=True, css_classes=["navigation-sidebar"])
        liste.connect("activate", lambda _l, i: self._aufklappen(self.baum.get_item(i)))
        self.versteckt = Gtk.CheckButton(label=tr("Auch versteckte Ordner zeigen, zum Beispiel Einstellungen und Spielstände"),
                                         active=any(ordnerwahl.versteckt(p) for o in [*auswahl.ordner, *auswahl.ohne] for p in self._weg(o)))
        self.versteckt.get_last_child().set_wrap(True)
        self.versteckt.connect("toggled", lambda _k: self._wurzel_fuellen())
        self.summe = text("", "dim-label", wrap=True, ellipsize=0)
        unten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10, margin_bottom=12, margin_start=16, margin_end=16)
        unten.append(self.versteckt)
        unten.append(self.summe)
        oben = text(tr("Ein Haken sichert den Ordner mit allem darin, auch was später dazukommt. Mit dem Pfeil siehst du hinein und kannst einzelne Ordner weglassen."),
                    "dim-label", wrap=True, ellipsize=0, margin_top=6, margin_bottom=6, margin_start=16, margin_end=16)
        mitte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        mitte.append(oben)
        mitte.append(Gtk.ScrolledWindow(child=liste, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        ansicht = Adw.ToolbarView(content=mitte, bottom_bar_style=Adw.ToolbarStyle.RAISED_BORDER)
        ansicht.add_top_bar(kopf)
        ansicht.add_bottom_bar(unten)
        self.set_child(ansicht)
        self.connect("closed", lambda _d: self._zu())
        self._wurzel_fuellen()
        self._rechnen()

    def _zu(self):
        self._frage += 1
        if self._spaeter:
            GLib.source_remove(self._spaeter)
            self._spaeter = 0

    def _weg(self, p):
        """Alle Ordner vom persönlichen Ordner bis hierher"""
        t = p[len(self.konto.ort) + 1:].split("/")
        return [self.konto.ort + "/" + "/".join(t[:i]) for i in range(1, len(t) + 1)]

    # --- Baum ---
    def _wurzel_fuellen(self):
        zeigen = self.versteckt.get_active()
        self.wurzel.splice(0, self.wurzel.get_n_items(), [Knoten(p, self.konto.arten.get(p, "")) for p in self.konto.ordner if zeigen or not ordnerwahl.versteckt(p)])

    def _unter(self, k):
        if k.leer:
            return None
        lager = Gio.ListStore(item_type=Knoten)
        zeigen = self.versteckt.get_active()

        def fuellen(ordner):
            da = [Knoten(p) for p in ordner if zeigen or not ordnerwahl.versteckt(p)]
            lager.splice(0, lager.get_n_items(), da or [Knoten(tr("Keine Ordner darin"), leer=True)])

        def geholt(t, fehler):
            if fehler:
                lager.splice(0, lager.get_n_items(), [Knoten(str(fehler), leer=True)])
                return
            self.kinder[k.pfad] = ordnerwahl.ordner_lesen(t.splitlines(), k.pfad)
            fuellen(self.kinder[k.pfad])
        if k.pfad in self.kinder:
            fuellen(self.kinder[k.pfad])
        else:
            lager.append(Knoten(tr("Einen Moment …"), leer=True))
            im_hintergrund(lambda: self.ssh.ausfuehren(self.server, ordnerwahl.skript_unterordner(k.pfad), 60), geholt)
        return lager

    @staticmethod
    def _aufklappen(zeile):
        zeile.set_expanded(not zeile.get_expanded())

    def _bauen(self, _f, i):
        box = Gtk.Box(spacing=10, margin_top=4, margin_bottom=4)
        box.haken = Gtk.CheckButton()
        box.haken.connect("toggled", self._geklickt, i)
        box.bild, box.name = Gtk.Image(), text("", hexpand=True)
        for w in (box.haken, box.bild, box.name):
            box.append(w)
        pfeil = Gtk.TreeExpander(child=box)
        pfeil.box = box
        i.set_child(pfeil)

    def _binden(self, _f, i):
        zeile, pfeil = i.get_item(), i.get_child()
        k = zeile.get_item()
        pfeil.set_list_row(zeile)
        b = pfeil.box
        b.name.set_label(k.pfad if k.leer else ordnerwahl.name(k.pfad))
        (b.name.add_css_class if k.leer else b.name.remove_css_class)("dim-label")
        b.haken.set_visible(not k.leer)
        b.haken.update_property([Gtk.AccessibleProperty.LABEL], [ordnerwahl.name(k.pfad)])
        b.bild.set_visible(not k.leer)
        b.bild.set_from_icon_name(ordnerwahl.ARTEN[k.art][0] if k.art else "folder-symbolic")
        self.gebunden[i] = k, b.haken
        self._haken()

    def _haken(self):
        self._malt = True
        for k, haken in self.gebunden.values():
            if not k.leer:
                z = self.wahl.zustand(k.pfad)
                haken.set_inconsistent(z is None)
                haken.set_active(bool(z))
        self._malt = False

    def _geklickt(self, _h, i):
        if self._malt or i not in self.gebunden:
            return
        k = self.gebunden[i][0]
        # Nur zum Teil dabei: Ein Klick nimmt alles.
        self.wahl.setzen(k.pfad, self.wahl.zustand(k.pfad) is not True, lambda p: self.kinder.get(p, ()))
        self._haken()
        self._rechnen()

    # --- Größe ---
    def _rechnen(self):
        self._zu()
        if not self.wahl.ordner:
            self.summe.set_label(tr("Noch nichts ausgewählt"))
            return
        self.summe.set_label(tr("Rechne die Größe aus …"))
        self._spaeter = GLib.timeout_add(600, self._fragen)

    def _fragen(self):
        self._spaeter, nr = 0, self._frage

        def da(t, fehler):
            if nr == self._frage:
                m = None if fehler else re.search(r": (\d+) \(", t)
                self.summe.set_label(tr("Ausgewählt: {}").format(groesse(int(m[1]))) if m else tr("Die Größe ließ sich nicht ausrechnen."))
        im_hintergrund(lambda: self.ssh.ausfuehren(self.server, sicherung.skript_groesse(self.wahl.ordner, self.wahl.ohne), 300), da)
        return False
