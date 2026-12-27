"""PC eintragen, Passwort abfragen, Software suchen und Protokoll einer laufenden Aktion."""
from gi.repository import Adw, GLib, Gtk

from . import auswertung, hintergrund, skripte
from .bausteine import leeren, marke, text
from .i18n import tr
from .verbindung import Server, config_hosts
from .waechter import im_hintergrund


class ServerDialog(Adw.Dialog):
    def __init__(self, server, sichern):
        super().__init__(title=tr("PC bearbeiten") if server else tr("PC hinzufügen"), content_width=460)
        self.sichern = sichern
        s = server or Server("", "")
        kopf = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        ab = Gtk.Button(label=tr("Abbrechen"))
        ab.connect("clicked", lambda _b: self.close())
        ok = Gtk.Button(label=tr("Speichern"), css_classes=["suggested-action"])
        ok.connect("clicked", self._speichern)
        kopf.pack_start(ab)
        kopf.pack_end(ok)

        seite = Adw.PreferencesPage()
        self.fehler = Adw.Banner()
        vorschlaege = config_hosts()
        if vorschlaege and not server:
            g = Adw.PreferencesGroup(title=tr("Aus ~/.ssh/config"))
            wahl = Adw.ComboRow(title=tr("Übernehmen"), model=Gtk.StringList.new([tr("Nichts"), *vorschlaege]))
            wahl.connect("notify::selected", lambda w, _p: self._uebernehmen(w.get_selected_item().get_string()
                                                                            if w.get_selected() else ""))
            g.add(wahl)
            seite.add(g)
        g = Adw.PreferencesGroup()
        self.name = Adw.EntryRow(title=tr("Name"), text=s.name)
        self.adresse = Adw.EntryRow(title=tr("Adresse (Hostname, IP oder Host aus ~/.ssh/config)"), text=s.adresse)
        self.gruppe = Adw.EntryRow(title=tr("Gruppe (freiwillig), zum Beispiel Familie"), text=s.gruppe)
        for z in (self.name, self.adresse, self.gruppe):
            g.add(z)
        seite.add(g)
        g = Adw.PreferencesGroup(description=tr("Leer lassen, dann gilt, was SSH auch im Terminal nimmt."))
        self.benutzer = Adw.EntryRow(title=tr("Benutzer"), text=s.benutzer)
        self.port = Adw.EntryRow(title=tr("Port"), text=str(s.port or ""), input_purpose=Gtk.InputPurpose.DIGITS)
        self.schluessel = Adw.EntryRow(title=tr("Pfad zum privaten Schlüssel"), text=s.schluessel)
        for z in (self.benutzer, self.port, self.schluessel):
            g.add(z)
        seite.add(g)
        ansicht = Adw.ToolbarView(content=seite)
        ansicht.add_top_bar(kopf)
        ansicht.add_top_bar(self.fehler)
        self.set_child(ansicht)
        self.set_default_widget(ok)

    def _uebernehmen(self, host):
        self.name.set_text(host)
        self.adresse.set_text(host)

    def _speichern(self, _b):
        try:
            port = self.port.get_text().strip()
            if port and not port.isdecimal():
                raise ValueError(tr("Der Port muss eine Zahl sein."))
            s = Server(self.name.get_text().strip(), self.adresse.get_text().strip(), self.benutzer.get_text().strip(),
                       int(port or 0), self.schluessel.get_text().strip(), self.gruppe.get_text().strip())
            s.pruefen()
        except ValueError as e:
            self.fehler.set_title(str(e))
            self.fehler.set_revealed(True)
            return
        self.sichern(s)
        self.close()


class Protokoll(Adw.Dialog):
    """Zeigt die Ausgabe von dnf, apt oder flatpak. Schließen beendet den Vorgang nicht."""
    def __init__(self, titel):
        super().__init__(title=titel, content_width=760, content_height=480)
        self.puffer = Gtk.TextBuffer()
        self.feld = Gtk.TextView(buffer=self.puffer, editable=False, monospace=True, cursor_visible=False,
                                 wrap_mode=Gtk.WrapMode.WORD_CHAR, css_classes=["protokoll"])
        self.roll = Gtk.ScrolledWindow(child=self.feld, vexpand=True)
        self.kreisel = Adw.Spinner()
        self.status = text(tr("Läuft …"), wrap=True, hexpand=True)
        fuss = Gtk.Box(spacing=10, margin_start=16, margin_end=16, margin_top=10, margin_bottom=10)
        fuss.append(self.kreisel)
        fuss.append(self.status)
        self.weiter = hintergrund.knopf(self)
        fuss.append(self.weiter)
        ansicht = Adw.ToolbarView(content=self.roll)
        ansicht.add_top_bar(Adw.HeaderBar())
        ansicht.add_bottom_bar(fuss)
        self.set_child(ansicht)

    def zeile(self, z):
        self.puffer.insert(self.puffer.get_end_iter(), z)
        rand = self.roll.get_vadjustment()
        GLib.idle_add(lambda: rand.set_value(rand.get_upper()) and False)

    def fertig(self, meldung):
        self.kreisel.set_visible(False)
        self.weiter.set_visible(False)
        self.status.set_label(meldung)


def passwort_fragen(fenster, namen, ja, nein, fehler=""):
    """Fragt nach dem sudo-Passwort und ruft ja(passwort) oder nein() auf."""
    d = Adw.AlertDialog(heading=tr("Passwort für Verwaltungsaufgaben"), body=(fehler + "\n\n" if fehler else "") + tr(
        "Das Anmeldepasswort deines Benutzers auf: {}. FamilyTux merkt es sich nur, bis du die App schließt.").format(", ".join(namen)))
    feld = Adw.PasswordEntryRow(title=tr("Passwort"), activates_default=True)
    liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
    liste.append(feld)
    d.set_extra_child(liste)
    d.add_response("nein", tr("Abbrechen"))
    d.add_response("ja", tr("Weiter"))
    d.set_response_appearance("ja", Adw.ResponseAppearance.SUGGESTED)
    d.set_response_enabled("ja", False)
    d.set_default_response("ja")
    d.set_close_response("nein")
    feld.connect("changed", lambda f: d.set_response_enabled("ja", bool(f.get_text())))
    d.connect("response", lambda _d, r: ja(feld.get_text()) if r == "ja" else nein())
    d.set_focus(feld)
    d.present(fenster)


class Paketsuche(Adw.Dialog):
    """Software im Katalog eines PCs suchen. waehlen(fund) startet die Installation."""
    def __init__(self, b, installiert, waehlen, begriff=""):
        super().__init__(title=tr("Software hinzufügen: {}").format(b.server.name), content_width=640, content_height=600)
        self.b, self.installiert, self.waehlen, self._nr = b, installiert, waehlen, 0
        feld = Gtk.SearchEntry(placeholder_text=tr("Name oder Stichwort, dann Eingabetaste"), hexpand=True)
        feld.connect("activate", lambda f: self._suchen(f.get_text()))
        kopf = Gtk.Box(margin_start=12, margin_end=12, margin_bottom=10)
        kopf.append(feld)
        self.liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], valign=Gtk.Align.START,
                                 margin_top=6, margin_bottom=18, margin_start=12, margin_end=12)
        self.stapel = Gtk.Stack(vexpand=True)
        self.hinweis = Adw.StatusPage(icon_name="system-search-symbolic", title=tr("Software suchen"), description=tr(
            "Gesucht wird im Katalog dieses PCs: Pakete der Distribution und, falls eingerichtet, Flatpak-Programme."))
        self.stapel.add_named(self.hinweis, "hinweis")
        self.stapel.add_named(Adw.Spinner(), "laden")
        self.stapel.add_named(Gtk.ScrolledWindow(child=self.liste, hscrollbar_policy=Gtk.PolicyType.NEVER), "liste")
        ansicht = Adw.ToolbarView(content=self.stapel)
        ansicht.add_top_bar(Adw.HeaderBar())
        ansicht.add_top_bar(kopf)
        self.set_child(ansicht)
        self.set_focus(feld)
        if begriff:
            feld.set_text(begriff)
            self._suchen(begriff)

    def _melden(self, titel, inhalt=""):
        self.hinweis.set_title(titel)
        self.hinweis.set_description(GLib.markup_escape_text(inhalt))
        self.stapel.set_visible_child_name("hinweis")

    def _suchen(self, begriff):
        worte = [w for w in begriff.split() if not w.startswith("-")]
        if len("".join(worte)) < 2:
            self._melden(tr("Bitte mindestens zwei Zeichen eingeben"))
            return
        self._nr += 1
        nr, b = self._nr, self.b
        self.stapel.set_visible_child_name("laden")

        def fertig(funde, fehler):
            if nr != self._nr:          # inzwischen läuft eine neuere Suche
                return
            if fehler:
                self._melden(tr("Nicht geladen"), str(fehler))
            elif not funde:
                self._melden(tr("Nichts gefunden"), tr("Die Beschreibungen sind meist englisch, zum Beispiel „game“ statt „Spiel“."))
            else:
                self._zeigen(funde, " ".join(worte).lower())
        im_hintergrund(lambda: auswertung.suche(b.ssh.ausfuehren(b.server, skripte.suche(" ".join(worte), b.system.paket), 180)), fertig)

    def _zeigen(self, funde, begriff):
        leeren(self.liste)
        # Genaue Treffer zuerst, dann Namen mit dem Begriff, dann der Rest in der Reihenfolge des Katalogs.
        funde.sort(key=lambda f: (begriff not in (f.name.lower(), f.titel.lower()), begriff not in (f.titel or f.name).lower()))
        for f in funde[:100]:
            z = Adw.ActionRow(title=f.titel or f.name, subtitle=f.text, use_markup=False, subtitle_lines=2)
            if f.art == "flatpak":
                m = marke("Flatpak")
                m.set_valign(Gtk.Align.CENTER)
                z.add_suffix(m)
            if f.name in self.installiert:
                z.add_suffix(text(tr("Installiert"), "dim-label"))
            else:
                k = Gtk.Button(label=tr("Installieren …"), valign=Gtk.Align.CENTER)
                k.connect("clicked", lambda _k, f=f: (self.close(), self.waehlen(f)))
                z.add_suffix(k)
            self.liste.append(z)
        self.stapel.set_visible_child_name("liste")
