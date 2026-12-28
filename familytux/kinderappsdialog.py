"""Fragt, welche Programme und Spiele das Kind von einem anderen Konto auf seinem PC bekommen soll."""
from gi.repository import Adw, GLib, GObject, Gtk

from .auswertung import groesse
from .i18n import tr
from .kinderapps import SPIELE
from .nebenbei import im_hintergrund


class Kinderappsdialog(Adw.Dialog):
    def __init__(self, fenster, b, kind, angebot):
        super().__init__(title=tr("Programme für {}").format(kind), content_width=500, content_height=600)
        self.fenster, self.b, self.kind = fenster, b, kind
        self.fehler = Adw.Banner()
        spaeter = Gtk.Button(label=tr("Später"))
        spaeter.connect("clicked", lambda _k: self.close())
        self.ok = Gtk.Button(label=tr("Übernehmen"), css_classes=["suggested-action"])
        self.ok.connect("clicked", lambda _k: self._los())
        kopf = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        kopf.pack_start(spaeter)
        kopf.pack_end(self.ok)
        self.ansicht = Adw.ToolbarView()
        self.ansicht.add_top_bar(kopf)
        self.ansicht.add_top_bar(self.fehler)
        self.set_child(self.ansicht)
        self._zeigen(*angebot)

    def _zeigen(self, eigene, daten):
        seite = Adw.PreferencesPage()
        seite.add(Adw.PreferencesGroup(description=tr(
            "Alles, was auf dem PC für alle installiert ist, hat {} schon, zum Beispiel Firefox, dort noch ohne Lesezeichen und Passwörter. Hier geht es um den Rest.").format(GLib.markup_escape_text(self.kind))))
        self.programme, self.spiele = [], []
        if eigene:
            g = Adw.PreferencesGroup(title=tr("Bisher nur für ein Konto installiert"), description=tr("Angehakte Programme installiert FamilyTux für alle Konten dieses PCs, auch für das Kind."))
            for e in eigene:
                z = Adw.SwitchRow(title=GLib.markup_escape_text(e.name), subtitle=tr("bisher nur für {}").format(GLib.markup_escape_text(e.konto)))
                self.programme.append((z, e.kennung))
                g.add(z)
            seite.add(g)
        if daten:
            g = Adw.PreferencesGroup(title=tr("Spiele und Spielstände"), description=tr("Es wird kopiert, das alte Konto behält alles."))
            for d in daten:
                name, _ordner, _dateien, geht = SPIELE[d.art]
                z = Adw.SwitchRow(title=name, subtitle=tr("von {}, {}").format(GLib.markup_escape_text(d.konto), groesse(d.kb * 1024)) + "\n" + (
                    tr("Das Kind meldet sich in Steam selbst an, am besten mit einem eigenen Konto in eurer Steam-Familie.") if d.art == "steam" else
                    tr("Welten und Einstellungen kommen mit, anmelden muss sich das Kind selbst.")))
                mit = Adw.SwitchRow(title=tr("{}: auch die Anmeldung").format(name), subtitle=tr("Achtung: Das Kind spielt dann mit dem Konto von {} und kann es benutzen wie du.").format(GLib.markup_escape_text(d.konto)))
                mit.set_visible(False)
                if geht:
                    z.bind_property("active", mit, "visible", GObject.BindingFlags.DEFAULT)
                self.spiele.append((z, mit, d))
                g.add(z)
                g.add(mit)
            seite.add(g)
        for z, *_rest in self.programme + self.spiele:
            z.connect("notify::active", lambda *_: self._pruefen())
        for z, _mit, d in self.spiele:
            z.connect("notify::active", self._nur_eins, d)
        self._pruefen()
        self.ansicht.set_content(seite)

    def _nur_eins(self, zeile, _p, d):
        """Dasselbe Spiel kann nur aus einem Konto kommen."""
        for z, _mit, anderes in self.spiele:
            if zeile.get_active() and z is not zeile and anderes.ordner == d.ordner:
                z.set_active(False)

    def _pruefen(self):
        self.ok.set_sensitive(any(z.get_active() for z, *_rest in self.programme + self.spiele))

    def _los(self):
        programme = [k for z, k in self.programme if z.get_active()]
        spiele = [(d, mit.get_visible() and mit.get_active()) for z, mit, d in self.spiele if z.get_active()]
        fenster, b, kind = self.fenster, self.b, self.kind
        self.close()
        fenster.vorgang(b, tr("Programme für {} …").format(kind))

        def fertig(_r, fehler):
            fenster.vorgang(b, "")
            fenster.melden(str(fehler) if fehler else tr("{} hat jetzt die ausgewählten Programme und Spiele.").format(kind))
            b.auffrischen()
        im_hintergrund(lambda: fenster.kinderapps.geben(b.server, kind, programme, spiele), fertig)


def anbieten(fenster, b, kind, leise=False):
    """leise: gleich nach dem Einrichten. Gibt es nichts zu übernehmen, kommt dann auch kein Dialog."""
    def los(_gut):
        im_hintergrund(lambda: fenster.kinderapps.angebot(b.server, kind), da)

    def da(angebot, fehler):
        if fehler:
            fenster.melden(str(fehler))
        elif any(angebot):
            Kinderappsdialog(fenster, b, kind, angebot).present(fenster)
        elif not leise:
            fenster.melden(tr("Es gibt nichts zu übernehmen. Was für alle installiert ist, hat {} schon.").format(kind))
    if not b.vorgang:
        fenster.mit_rechten([b], los)
