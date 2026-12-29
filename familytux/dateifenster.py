"""Dateien schicken und holen, im Fenster mit dem Bildschirm eines anderen PCs. Die Übertragung selbst steht in dateien.py."""
import os
import time

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from . import protokoll, steuern
from .auswertung import groesse
from .bausteine import text
from .dateien import Uebertragung
from .i18n import tr
from .kind import bei
from .nebenbei import im_hintergrund


def eigene_downloads():
    o = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    if not o or os.path.realpath(o) == os.path.realpath(GLib.get_home_dir()):
        o = os.path.join(GLib.get_home_dir(), "Downloads")
    os.makedirs(o, exist_ok=True)
    return o


class Dateileiste(Gtk.Box):
    """Die Leiste mit dem Fortschritt. schicken und holen sind die Knöpfe für die Kopfzeile."""
    def __init__(self, fenster):
        super().__init__(spacing=12, visible=False, css_classes=["leiste"])
        self.fenster, self.b, self.ssh = fenster, fenster.b, fenster.fenster.ssh
        self.liste, self.jetzt, self.gezeigt, self.erlaubt, self.pannen = [], None, 0, False, []
        self.schicken = Gtk.Button(icon_name="document-send-symbolic", tooltip_text=tr("Datei schicken …"))
        self.schicken.connect("clicked", lambda _k: self._waehlen())
        self.holen = Gtk.Button(icon_name="folder-download-symbolic", tooltip_text=tr("Datei holen …"))
        self.holen.connect("clicked", lambda _k: Holfenster(self).present(fenster))
        mitte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, hexpand=True, valign=Gtk.Align.CENTER)
        self.lage, self.balken = text("", wrap=True, ellipsize=0), Gtk.ProgressBar()
        mitte.append(self.lage)
        mitte.append(self.balken)
        self.append(mitte)
        self.ordner = Gtk.Button(label=tr("Ordner öffnen"), valign=Gtk.Align.CENTER)
        self.ordner.connect("clicked", lambda _k: Gtk.FileLauncher(file=Gio.File.new_for_path(eigene_downloads())).launch(fenster, None, None))
        self.weg = Gtk.Button(valign=Gtk.Align.CENTER)
        self.weg.connect("clicked", lambda _k: self.abbrechen() if self.laeuft() else self.set_visible(False))
        self.append(self.ordner)
        self.append(self.weg)

    # --- Hineinziehen ---
    def ablage(self, inhalt):
        """Legt über das Bild einen Platz, auf den man Dateien ziehen kann. Zu sehen ist er nur währenddessen."""
        self.ziel = Adw.StatusPage(icon_name="document-send-symbolic", title=tr("Hier loslassen"), css_classes=["ablage"], visible=False, can_target=False,
                                   description=tr("Die Datei landet dort in den Downloads."))
        ueber = Gtk.Overlay(child=inhalt)
        ueber.add_overlay(self.ziel)
        fang = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        fang.connect("enter", lambda *_: self.ziel.set_visible(True) or Gdk.DragAction.COPY)
        fang.connect("leave", lambda _f: self.ziel.set_visible(False))
        fang.connect("drop", self._gefallen)
        ueber.add_controller(fang)
        return ueber

    def _gefallen(self, _f, wert, _x, _y):
        self.ziel.set_visible(False)
        self.dazu([d.get_path() for d in wert.get_files()])
        return True

    def _waehlen(self):
        def da(d, r):
            try:
                self.dazu([f.get_path() for f in d.open_multiple_finish(r)])
            except GLib.Error:
                pass                # abgebrochen
        Gtk.FileDialog(title=tr("Dateien schicken")).open_multiple(self.fenster, None, da)

    def dazu(self, pfade):
        gut = [p for p in pfade if p and os.path.isfile(p)]
        self.liste += [("schicken", p, os.path.basename(p)) for p in gut]
        if len(gut) < len(pfade):
            self._sagen(tr("Ordner gehen nicht am Stück. Pack sie vorher in ein Archiv, zum Beispiel mit Rechtsklick und „Komprimieren“."), True)
        self._weiter()

    def holen_dazu(self, pfad, name):
        self.liste.append(("holen", pfad, name))
        self._weiter()

    # --- eine nach der anderen ---
    def laeuft(self):
        return self.jetzt is not None

    def abbrechen(self):
        self.liste.clear()
        if self.jetzt:
            self.jetzt.abbrechen()

    def _wer(self):
        return bei({"wer": "erwachsen", "name": self.fenster.fenster.steuerregeln.name(self.b.server)})

    def frage(self):
        """(Frage an Erwachsene, Konto, für das sie nicht nötig ist). Nur einmal, solange dieses Fenster offen ist"""
        r, plan = self.fenster.fenster.steuerregeln, self.fenster.fenster.zeiten.plan(self.b.server)
        kind = r.stufe(self.b.server) in (steuern.KLEIN, steuern.TEENIE)
        return (None if self.erlaubt or kind and not plan else
                [tr("Dateien von diesem PC holen lassen?"), tr("Gefragt hat: {}. Zu sehen sind dann die Dateien in deinem Ordner. Ohne dein Ja passiert nichts.").format(self._wer()),
                 tr("Zulassen"), tr("Ablehnen"), 60]), plan.konto if kind and plan else ""

    def _weiter(self):
        if self.jetzt or not self.liste:
            return
        art, pfad, name = self.liste.pop(0)
        u = self.jetzt = Uebertragung(self.ssh, self.b.server)
        noch = len(self.liste)
        self.lage.set_label((tr("„{}“ wird geschickt …") if art == "schicken" else tr("„{}“ wird geholt …")).format(name) + (" · " + tr("danach noch {}").format(noch) if noch else ""))
        self.lage.remove_css_class("error")
        self.balken.set_fraction(0)
        self.balken.set_visible(True)
        self.ordner.set_visible(False)
        self.weg.set_label(tr("Abbrechen"))
        self.set_visible(True)
        wer = self._wer()

        def fortschritt(da, ganz):
            if time.monotonic() - self.gezeigt > .1:
                self.gezeigt = time.monotonic()
                GLib.idle_add(lambda: self.balken.set_fraction(da / max(1, ganz)) and False)

        def arbeit():
            if art == "schicken":
                return u.schicken(pfad, [tr("Neue Datei in deinen Downloads"), tr("„{}“ kommt von {}.").format("{}", wer)], fortschritt)
            return u.holen(pfad, eigene_downloads(), [tr("Eine Datei wurde kopiert"), tr("„{}“ ist jetzt auch bei {}.").format("{}", wer)], fortschritt)

        def fertig(neu, fehler):
            self.jetzt = None
            self.fenster.fenster.protokoll.dazu(self.b.server, protokoll.GESCHICKT if art == "schicken" else protokoll.GEHOLT,
                                                datei=name if fehler else neu, lage="panne" if fehler else "da")
            if fehler:
                self._sagen(tr("„{}“ kam nicht an.").format(name) + " " + str(fehler), True)
            else:
                self._sagen(tr("„{}“ liegt dort in den Downloads.").format(neu) if art == "schicken" else tr("„{}“ liegt jetzt in deinen Downloads.").format(neu))
                self.ordner.set_visible(art == "holen")
            self._weiter()
        im_hintergrund(arbeit, fertig)

    def _sagen(self, t, fehler=False):
        if fehler:
            self.pannen.append(t)
        if not self.jetzt and not self.liste:       # Sonst zeigt die Leiste gerade den Fortschritt, und was schiefging, steht am Ende da.
            self.lage.set_label("\n".join([*self.pannen, *([] if fehler else [t])]))
            (self.lage.add_css_class if self.pannen else self.lage.remove_css_class)("error")
            self.pannen.clear()
            self.balken.set_visible(False)
            self.ordner.set_visible(False)
            self.weg.set_label(tr("Schließen"))
            self.set_visible(True)

    def schliessen_fragen(self):
        d = Adw.AlertDialog(heading=tr("Übertragung abbrechen?"), body=tr("Es ist noch eine Datei unterwegs. Schließt du das Fenster, kommt sie nicht an."))
        d.add_response("nein", tr("Weiter übertragen"))
        d.add_response("ja", tr("Abbrechen und schließen"))
        d.set_response_appearance("ja", Adw.ResponseAppearance.DESTRUCTIVE)
        d.set_close_response("nein")

        def antwort(_d, r):
            if r == "ja":
                self.abbrechen()
                self.jetzt = None
                self.fenster.close()
        d.connect("response", antwort)
        d.present(self.fenster)


class Holfenster(Adw.Dialog):
    """Der Ordner des Kontos, das dort gerade angemeldet ist. Ein Klick auf eine Datei holt sie."""
    def __init__(self, leiste):
        super().__init__(title=tr("Datei holen"), content_width=520, content_height=560)
        self.leiste, self.pfad, self.lauf = leiste, "", None
        self.hoch = Gtk.Button(icon_name="go-up-symbolic", tooltip_text=tr("Ein Ordner nach oben"), sensitive=False)
        self.hoch.connect("clicked", lambda _k: self.laden(os.path.dirname(self.pfad)))
        self.titel = Adw.WindowTitle(title=tr("Datei holen"))
        kopf = Adw.HeaderBar(title_widget=self.titel)
        kopf.pack_start(self.hoch)
        self.ansicht = Adw.ToolbarView()
        self.ansicht.add_top_bar(kopf)
        self.set_child(self.ansicht)
        self.connect("closed", lambda _d: self.lauf and self.lauf.abbrechen())
        self.laden(None)

    def laden(self, pfad):
        frage, konto = self.leiste.frage()
        self.hoch.set_sensitive(False)
        self.ansicht.set_content(Adw.StatusPage(title=tr("Einen Moment …"), child=Adw.Spinner(height_request=32), description=tr(
            "Erwachsene werden am anderen PC zuerst gefragt, ob du Dateien holen darfst.") if frage else ""))
        u = self.lauf = Uebertragung(self.leiste.ssh, self.leiste.b.server)

        def fertig(e, fehler):
            if u is not self.lauf or u.zu:
                return
            if fehler:
                self.ansicht.set_content(Adw.StatusPage(icon_name="dialog-warning-symbolic", title=tr("Das ging nicht"), description=GLib.markup_escape_text(str(fehler))))
                self.hoch.set_sensitive(bool(self.pfad))
                return
            self.leiste.erlaubt = True
            self.pfad, liste = e
            self.hoch.set_sensitive(bool(self.pfad))
            self.titel.set_subtitle(self.pfad or tr("Persönlicher Ordner"))
            self._zeigen(liste)
        im_hintergrund(lambda: u.liste(pfad, frage, konto), fertig)

    def _zeigen(self, liste):
        if not liste:
            self.ansicht.set_content(Adw.StatusPage(icon_name="folder-symbolic", title=tr("Hier ist nichts")))
            return
        box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], valign=Gtk.Align.START, margin_top=12, margin_bottom=18, margin_start=12, margin_end=12)
        for name, ordner, gross, wann in liste:
            z = Adw.ActionRow(title=name, use_markup=False, activatable=True, title_lines=2,
                              subtitle="" if ordner else f"{groesse(gross)} · {time.strftime('%d.%m.%Y', time.localtime(wann))}")
            z.add_prefix(Gtk.Image(icon_name="folder-symbolic" if ordner else "text-x-generic-symbolic"))
            z.add_suffix(Gtk.Image(icon_name="go-next-symbolic" if ordner else "folder-download-symbolic"))
            z.connect("activated", lambda _z, n=name, o=ordner: self._geklickt(n, o))
            box.append(z)
        self.ansicht.set_content(Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER))

    def _geklickt(self, name, ordner):
        pfad = os.path.join(self.pfad, name)
        if ordner:
            self.laden(pfad)
        else:
            self.leiste.holen_dazu(pfad, name)
            self.close()
