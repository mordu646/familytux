"""Einen PC per Code dazunehmen, der Dialog am Adminplatz."""
import time

from gi.repository import Adw, GLib, Gtk

from . import angebot, koppeln
from .bausteine import pille
from .i18n import tr
from .nebenbei import im_hintergrund
from .netzsuche import Suche, adresse_lesen
from .verbindung import Server


class Koppeldialog(Adw.Dialog):
    def __init__(self, dazu, von_hand, einladen, demo=False):
        """dazu(Server) übernimmt den gekoppelten PC, von_hand() öffnet das Formular ohne Code, einladen() macht eine Installationsdatei"""
        super().__init__(title=tr("PC hinzufügen"), content_width=480, content_height=660)
        self.dazu, self.demo = dazu, demo
        self.funde, self.auswahl, self.laeuft = {}, None, False     # Name: (Host, IP, Port, Zeile, Haken)
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr("Am einfachsten: eine Installationsdatei, die genau zu dir gehört. Der andere PC braucht nur einen Doppelklick."))
        g.add(pille(tr("Neuen PC einladen …"), lambda: (self.close(), einladen())))
        seite.add(g)
        seite.add(self._schritte())

        self.netz = Adw.PreferencesGroup(title=tr("PCs in deinem Netz"))
        self.wartet = Adw.ActionRow(title=tr("Suche PCs, die gerade einen Code zeigen …"))
        self.wartet.add_prefix(Adw.Spinner())
        self.netz.add(self.wartet)
        self.gruppe = Gtk.CheckButton()     # unsichtbar, hält die Auswahlknöpfe zusammen
        seite.add(self.netz)
        g = Adw.PreferencesGroup()
        self.adresse = Adw.EntryRow(title=tr("Nicht dabei? Adresse, die am anderen PC steht"))
        self.adresse.connect("changed", self._adresse_getippt)
        g.add(self.adresse)
        seite.add(g)

        g = Adw.PreferencesGroup()
        self.code = Adw.EntryRow(title=tr("Code vom anderen PC"))
        self.name = Adw.EntryRow(title=tr("Name, zum Beispiel Kinder-PC"))
        self.familie = Adw.EntryRow(title=tr("Gruppe (freiwillig), zum Beispiel Familie"))
        for z in (self.code, self.name, self.familie):
            z.connect("changed", lambda _z: self._pruefen())
            z.connect("entry-activated", lambda _z: self.ok.get_sensitive() and self._verbinden())
            g.add(z)
        seite.add(g)
        g = Adw.PreferencesGroup()
        hand = Adw.ButtonRow(title=tr("Ohne Code eintragen …"), end_icon_name="go-next-symbolic")
        hand.connect("activated", lambda _z: (self.close(), von_hand()))
        g.add(hand)
        seite.add(g)

        self.fehler = Adw.Banner()
        self.ok = Gtk.Button(label=tr("Verbinden"), css_classes=["suggested-action"], sensitive=False)
        self.ok.connect("clicked", lambda _k: self._verbinden())
        self.kreisel = Adw.Spinner(visible=False)
        ab = Gtk.Button(label=tr("Abbrechen"))
        ab.connect("clicked", lambda _k: self.close())
        kopf = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        kopf.pack_start(ab)
        kopf.pack_end(self.ok)
        kopf.pack_end(self.kreisel)
        a = Adw.ToolbarView(content=seite)
        a.add_top_bar(kopf)
        a.add_top_bar(self.fehler)
        self.set_child(a)

        if demo:
            self.suche = None
            GLib.timeout_add(1500, lambda: self._gefunden("Laptop", "laptop.local", "192.168.1.23", angebot.PORT) and False)
        else:
            self.suche = Suche(self._gefunden, self._weg)
        self.connect("closed", lambda _d: self.suche and self.suche.beenden())

    def _schritte(self):
        g = Adw.PreferencesGroup(title=tr("Oder mit einem Code"), description=tr("Wenn FamilyTux am anderen PC schon installiert ist:"))
        for i, (titel, dazu) in enumerate((
                (tr("FamilyTux dort öffnen"), ""),
                (tr("Auf „Diesen PC betreuen lassen“ klicken"), tr("Das steht auch links unten in den Einstellungen.")),
                (tr("Den Code hier eintippen"), "")), 1):
            z = Adw.ActionRow(title=titel, subtitle=dazu)
            z.add_prefix(Gtk.Label(label=str(i), css_classes=["title-3", "accent"], width_chars=2))
            g.add(z)
        return g

    def _gefunden(self, name, host, ip, port):
        self._weg(name)
        haken = Gtk.CheckButton(group=self.gruppe, valign=Gtk.Align.CENTER)
        z = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=GLib.markup_escape_text(ip), activatable_widget=haken)
        z.add_prefix(haken)
        self.funde[name] = (host, ip, port, z, haken)
        haken.connect("toggled", lambda h: h.get_active() and self._gewaehlt(name))
        self.netz.add(z)
        self.wartet.set_visible(False)
        if len(self.funde) == 1 and not self.adresse.get_text():
            haken.set_active(True)

    def _weg(self, name):
        if name in self.funde:
            self.netz.remove(self.funde.pop(name)[3])
            if self.auswahl == name:
                self.auswahl = None
            self.wartet.set_visible(not self.funde)
            self._pruefen()

    def _gewaehlt(self, name):
        if self.name.get_text() in ("", self.auswahl):
            self.name.set_text(name)
        self.auswahl = name
        self.adresse.set_text("")
        self._pruefen()

    def _adresse_getippt(self, _z):
        if self.adresse.get_text() and self.auswahl:
            self.funde[self.auswahl][4].set_active(False)
            self.auswahl = None
        self._pruefen()

    def _pruefen(self):
        self.ok.set_sensitive(not self.laeuft and bool(self.auswahl or self.adresse.get_text().strip()) and bool(self.name.get_text().strip())
                              and angebot.lesen(self.code.get_text()) is not None)

    def _verbinden(self):
        if self.auswahl:
            host, ziel, port, *_ = self.funde[self.auswahl]
        else:
            host, (ziel, port) = "", adresse_lesen(self.adresse.get_text())
        code, name, gruppe = angebot.lesen(self.code.get_text()), self.name.get_text().strip(), self.familie.get_text().strip()

        def arbeit():
            if self.demo:
                time.sleep(2)
                return Server(name, host or ziel, "familie", 0, "", gruppe)
            a = koppeln.koppeln(ziel, port, code, angebot.eigener_schluessel(), GLib.get_host_name())
            return koppeln.eintragen(name, gruppe, host, a)

        def fertig(server, fehler):
            self._beschaeftigt(False)
            if fehler:
                self.fehler.set_title(str(fehler))
                self.fehler.set_revealed(True)
                return
            self.dazu(server)
            self.close()
        self.fehler.set_revealed(False)
        self._beschaeftigt(True)
        im_hintergrund(arbeit, fertig)

    def _beschaeftigt(self, ja):
        self.laeuft = ja
        self.kreisel.set_visible(ja)
        self._pruefen()
