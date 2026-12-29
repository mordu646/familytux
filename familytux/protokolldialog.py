"""Das Protokoll ansehen und als Datei speichern"""
import time
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from . import protokoll as p
from .bausteine import leeren, text
from .i18n import tr

SEITE = 100
SYMBOLE = {p.HILFE: "dialog-warning-symbolic", p.BITTE: "folder-download-symbolic", p.ANGEBOT: "document-send-symbolic", p.GESCHICKT: "document-send-symbolic", p.ABLAGE_HIN: "edit-paste-symbolic", p.ABLAGE_HER: "edit-paste-symbolic",
           p.GEHOLT: "folder-download-symbolic", p.ZEIT: "alarm-symbolic", p.ANRUF: "call-start-symbolic", p.ALARM: "security-medium-symbolic"}


class Protokolldialog(Adw.Dialog):
    """Mit server nur die Einträge dieses PCs"""
    def __init__(self, fenster, server=None):
        super().__init__(title=tr("Protokoll"), content_width=640, content_height=640)
        self.fenster, self.protokoll, self.server, self.tag, self.da = fenster, fenster.protokoll, server, "", 0
        kopf = Adw.HeaderBar(title_widget=Adw.WindowTitle(title=tr("Protokoll"), subtitle=server.name if server else tr("Alle PCs")))
        self.speichern = Gtk.Button(icon_name="document-save-symbolic", tooltip_text=tr("Als Tabelle speichern …"))
        self.speichern.connect("clicked", lambda _k: self._speichern())
        self.loeschen = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text=tr("Protokoll leeren …"))
        self.loeschen.connect("clicked", lambda _k: self._leeren())
        kopf.pack_start(self.speichern)
        kopf.pack_start(self.loeschen)
        self.auswahl = Adw.ToggleGroup(halign=Gtk.Align.CENTER, margin_top=6, margin_bottom=6)
        for name, t in (("alles", tr("Alles")), ("nachrichten", tr("Nachrichten")), ("dateien", tr("Dateien")), ("alarme", tr("Auffälliges"))):
            self.auswahl.add(Adw.Toggle(name=name, label=t))
        self.auswahl.set_active_name("alles")
        self.auswahl.connect("notify::active-name", lambda *_: self.zeigen())
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12, margin_bottom=24, margin_start=18, margin_end=18)
        self.stapel = Gtk.Stack()
        self.stapel.add_named(Gtk.ScrolledWindow(child=Adw.Clamp(child=self.box, maximum_size=640), hscrollbar_policy=Gtk.PolicyType.NEVER), "liste")
        self.stapel.add_named(Adw.StatusPage(icon_name="document-open-recent-symbolic", title=tr("Noch keine Einträge"), description=tr(
            "Hier stehen Hilferufe, Bitten, Dateien, Anrufe und Auffälliges. Die Dateien selbst werden nicht aufgehoben.")), "leer")
        ansicht = Adw.ToolbarView(content=self.stapel)
        ansicht.add_top_bar(kopf)
        ansicht.add_top_bar(self.auswahl)
        self.set_child(ansicht)
        self.zeigen()

    def _gruppe(self):
        g = self.auswahl.get_active_name()
        return "" if g == "alles" else g

    def zeigen(self):
        leeren(self.box)
        self.tag, self.da, self.liste = "", 0, None
        self._mehr()
        self.stapel.set_visible_child_name("liste" if self.da else "leer")
        self.speichern.set_sensitive(self.da > 0)
        self.loeschen.set_sensitive(bool(self.protokoll.lesen(self.server, anzahl=1)))

    def _mehr(self, knopf=None):
        if knopf:
            self.box.remove(knopf)
        neue = self.protokoll.lesen(self.server, self._gruppe(), self.da, SEITE + 1)
        for e in neue[:SEITE]:
            self._zeile(e)
        self.da += len(neue[:SEITE])
        if len(neue) > SEITE:
            k = Gtk.Button(label=tr("Ältere zeigen"), halign=Gtk.Align.CENTER, css_classes=["pill"])
            k.connect("clicked", self._mehr)
            self.box.append(k)

    def _zeile(self, e):
        tag = time.strftime("%d.%m.%Y", time.localtime(e.zeit))
        if tag != self.tag:
            self.tag = tag
            heute, gestern = (time.strftime("%d.%m.%Y", time.localtime(time.time() - t)) for t in (0, 86400))
            g = Adw.PreferencesGroup(title={heute: tr("Heute"), gestern: tr("Gestern")}.get(tag, tag))
            self.liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
            g.add(self.liste)
            self.box.append(g)
        unter = " · ".join(t for t in (time.strftime("%H:%M", time.localtime(e.zeit)), e.pc if not self.server else "", p.inhalt(e)) if t)
        z = Adw.ActionRow(title=p.titel(e), subtitle=unter, use_markup=False, title_lines=2, subtitle_lines=0, subtitle_selectable=True)
        z.add_prefix(Gtk.Image(icon_name=SYMBOLE[e.art], css_classes=["warning"] if e.art in (p.HILFE, p.ALARM) else ["dim-label"]))
        if p.ergebnis(e):
            z.add_suffix(text(p.ergebnis(e), "caption", *(["dim-label"] if e.lage else [])))
        self.liste.append(z)

    def _speichern(self):
        eintraege = self.protokoll.lesen(self.server, self._gruppe())

        def gewaehlt(d, r):
            try:
                ziel = d.save_finish(r).get_path()
            except GLib.Error:      # abgebrochen
                return
            self.schreiben(ziel, eintraege)
        name = "FamilyTux " + tr("Protokoll") + (f" {self.server.name}" if self.server else "") + time.strftime(" %Y-%m-%d") + ".csv"
        Gtk.FileDialog(initial_name=name.replace("/", "_")).save(self.fenster, None, gewaehlt)

    def schreiben(self, ziel, eintraege):
        try:
            Path(ziel).write_text(p.als_tabelle(eintraege), encoding="utf-8-sig", newline="")       # so erkennen auch andere Programme die Umlaute
        except (OSError, TypeError) as e:
            self.fenster.melden(tr("Speichern fehlgeschlagen: {}").format(e))
            return
        t = Adw.Toast(title=tr("Protokoll gespeichert"), button_label=tr("Öffnen"), timeout=10)
        t.connect("button-clicked", lambda _t: Gtk.FileLauncher(file=Gio.File.new_for_path(ziel)).launch(self.fenster, None, None))
        self.fenster.hinweise.add_toast(t)
        self.close()

    def _leeren(self):
        d = Adw.AlertDialog(heading=tr("Protokoll leeren?"), body=(tr("Alle Einträge von „{}“ verschwinden.").format(self.server.name) if self.server
                                                                   else tr("Die Einträge aller PCs verschwinden.")) + " " + tr("Das lässt sich nicht rückgängig machen."))
        d.add_response("nein", tr("Abbrechen"))
        d.add_response("ja", tr("Leeren"))
        d.set_response_appearance("ja", Adw.ResponseAppearance.DESTRUCTIVE)
        d.set_close_response("nein")
        d.connect("response", lambda _d, r: (self.protokoll.leeren(self.server), self.zeigen()) if r == "ja" else None)
        d.present(self)
