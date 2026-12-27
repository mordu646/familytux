"""Gruppen anlegen, umbenennen und auflösen. Ein PC gehört höchstens zu einer, eine Gruppe ohne PC gibt es nicht."""
from gi.repository import Adw, GLib, Gtk

from .i18n import tr
from .verbindung import gruppen, zuordnen


class Gruppendialog(Adw.Dialog):
    def __init__(self, holen, setzen):
        """holen() liefert die PCs, setzen(Liste) speichert die Gruppe jedes PCs in derselben Reihenfolge"""
        super().__init__(title=tr("Gruppen"), content_width=460, content_height=520)
        self.holen, self.setzen = holen, setzen
        self.nav = Adw.NavigationView()
        self.set_child(self.nav)
        self._liste()

    def _liste(self):
        seite = Adw.PreferencesPage()
        da = gruppen(self.holen())
        g = Adw.PreferencesGroup(description=tr("Nach Gruppen kannst du die Übersicht filtern und Sammelaktionen starten."))
        for name, pcs in da.items():
            z = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=GLib.markup_escape_text(", ".join(s.name for s in pcs)), activatable=True)
            z.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            z.connect("activated", lambda _z, n=name: self._bearbeiten(n))
            g.add(z)
        if da:
            seite.add(g)
            g = Adw.PreferencesGroup()
        neu = Adw.ButtonRow(title=tr("Neue Gruppe …"), start_icon_name="list-add-symbolic")
        neu.connect("activated", lambda _z: self._bearbeiten(""))
        g.add(neu)
        seite.add(g)
        ansicht = Adw.ToolbarView(content=seite)
        ansicht.add_top_bar(Adw.HeaderBar())
        self.nav.replace([Adw.NavigationPage(title=tr("Gruppen"), child=ansicht)])

    def _bearbeiten(self, alt):
        server = self.holen()
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup()
        name = Adw.EntryRow(title=tr("Name, zum Beispiel Familie"), text=alt)
        g.add(name)
        seite.add(g)
        g = Adw.PreferencesGroup(title=tr("PCs"), description="" if server else tr("Trag zuerst einen PC ein."))
        haken = []
        for s in server:
            h = Gtk.CheckButton(active=bool(alt) and s.gruppe == alt, valign=Gtk.Align.CENTER)
            z = Adw.ActionRow(title=GLib.markup_escape_text(s.name), activatable_widget=h)
            if s.gruppe and s.gruppe != alt:
                z.set_subtitle(GLib.markup_escape_text(tr("Bisher in „{}“").format(s.gruppe)))
            z.add_prefix(h)
            g.add(z)
            haken.append(h)
        seite.add(g)
        ok = Gtk.Button(label=tr("Speichern"), css_classes=["suggested-action"])

        def fertig(neu, drin):
            self.setzen(zuordnen(server, alt, neu, drin))
            self._liste()

        def pruefen(*_):
            ok.set_sensitive(bool(name.get_text().strip()) and any(h.get_active() for h in haken))
        name.connect("changed", pruefen)
        name.connect("entry-activated", lambda _z: ok.get_sensitive() and ok.emit("clicked"))
        for h in haken:
            h.connect("toggled", pruefen)
        ok.connect("clicked", lambda _k: fertig(name.get_text().strip(), [h.get_active() for h in haken]))
        pruefen()
        if alt:
            g = Adw.PreferencesGroup()
            weg = Adw.ButtonRow(title=tr("Gruppe auflösen, die PCs bleiben"))
            weg.add_css_class("destructive-action")
            weg.connect("activated", lambda _z: fertig("", [False] * len(server)))
            g.add(weg)
            seite.add(g)
        kopf = Adw.HeaderBar(show_end_title_buttons=False)
        kopf.pack_end(ok)
        ansicht = Adw.ToolbarView(content=seite)
        ansicht.add_top_bar(kopf)
        self.nav.push(Adw.NavigationPage(title=alt or tr("Neue Gruppe"), child=ansicht))
        name.grab_focus()
