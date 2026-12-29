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
        self.kopiert = None         # was gerade über die Zwischenablage kommt
        auch = Gio.Menu()
        auch.append(tr("Ordner schicken …"), "dateien.ordner")
        self.schicken = Adw.SplitButton(icon_name="document-send-symbolic", tooltip_text=tr("Datei schicken …"), dropdown_tooltip=tr("Mehr"), menu_model=auch)
        self.schicken.connect("clicked", lambda _k: self._waehlen())
        self.holen = Gtk.Button(icon_name="folder-download-symbolic", tooltip_text=tr("Datei holen …"))
        self.holen.connect("clicked", lambda _k: Holfenster(self).present(fenster))
        ablage = Gio.Menu()
        ablage.append(tr("Meine Zwischenablage hinüberschicken"), "dateien.ablage_hin")
        ablage.append(tr("Zwischenablage von dort holen"), "dateien.ablage_her")
        self.ablageknopf = Gtk.MenuButton(icon_name="edit-paste-symbolic", tooltip_text=tr("Zwischenablage"), menu_model=ablage)
        gruppe = Gio.SimpleActionGroup()
        for name, tun in (("ordner", self._ordner_waehlen), ("ablage_hin", self.ablage_hin), ("ablage_her", self.ablage_her)):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda _a, _w, tun=tun: tun())
            gruppe.add_action(a)
        fenster.insert_action_group("dateien", gruppe)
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
                                   description=tr("Es landet dort in den Downloads, auch ganze Ordner."))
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

    def _ordner_waehlen(self):
        def da(d, r):
            try:
                self.dazu([f.get_path() for f in d.select_multiple_folders_finish(r)])
            except GLib.Error:
                pass                # abgebrochen
        Gtk.FileDialog(title=tr("Ordner schicken")).select_multiple_folders(self.fenster, None, da)

    def dazu(self, pfade):
        pfade = [p and os.path.normpath(p) for p in pfade]
        gut = [p for p in pfade if p and (os.path.isfile(p) or os.path.isdir(p))]
        self.liste += [("ordner_schicken" if os.path.isdir(p) else "schicken", p, os.path.basename(p) or p) for p in gut]
        if len(gut) < len(pfade):
            self._sagen(tr("Nicht alles davon ist eine Datei oder ein Ordner auf diesem PC."), True)
        self._weiter()

    def holen_dazu(self, pfad, name, ordner=False):
        self.liste.append(("ordner_holen" if ordner else "holen", pfad, name))
        self._weiter()

    # --- Zwischenablage ---
    def ablage_hin(self):
        clip = self.get_clipboard()
        arten = clip.get_formats()

        def los(art, daten):
            if daten:
                self.liste.append(("ablage_hin", (art, daten), ""))
                self._weiter()
            else:
                self._sagen(tr("In deiner Zwischenablage liegt nichts."), True)

        def dateien_da(c, r):
            try:
                pfade = [d.get_path() for d in c.read_value_finish(r).get_files()]
                if any(pfade):
                    self.dazu(pfade)
                else:           # Links ins Netz
                    c.read_text_async(None, text_da)
            except GLib.Error as e:
                self._sagen(e.message, True)

        def text_da(c, r):
            try:
                los("text", (c.read_text_finish(r) or "").encode())
            except GLib.Error as e:
                self._sagen(e.message, True)

        def bild_da(c, r):
            try:
                t = c.read_texture_finish(r)
                los("bild", t.save_to_png_bytes().get_data() if t else b"")
            except GLib.Error as e:
                self._sagen(e.message, True)
        if arten.contain_mime_type("text/uri-list"):      # kopierte Dateien gehen als Dateien
            clip.read_value_async(Gdk.FileList, GLib.PRIORITY_DEFAULT, None, dateien_da)
        elif any(arten.contain_mime_type(t) for t in ("text/plain;charset=utf-8", "text/plain", "UTF8_STRING")) or arten.contain_gtype(str):
            clip.read_text_async(None, text_da)
        elif any(t.startswith("image/") for t in arten.get_mime_types() or ()) or arten.contain_gtype(Gdk.Texture):
            clip.read_texture_async(None, bild_da)
        elif arten.get_mime_types():
            self._sagen(tr("In deiner Zwischenablage liegt etwas, das weder Text noch ein Bild ist."), True)
        else:
            los("", b"")

    def ablage_her(self):
        self.liste.append(("ablage_her", None, ""))
        self._weiter()

    def _einlegen(self, art, daten):
        """Was von dort kam, in die eigene Zwischenablage. Liefert den Satz dazu."""
        if art == "dateien":            # kommen gleich einzeln und liegen danach auch hier zum Einfügen bereit
            self.kopiert = []
            self.liste[:0] = [("ordner_holen" if ordner else "holen", pfad, os.path.basename(pfad)) for pfad, ordner in daten]
            self.liste.insert(len(daten), ("einfuegen", None, ""))
            return ""
        if art == "bild":
            roh = GLib.Bytes.new(daten)
            Gdk.Texture.new_from_bytes(roh)         # wirft einen Fehler, wenn es gar kein Bild ist
            self.get_clipboard().set_content(Gdk.ContentProvider.new_for_bytes("image/png", roh))
            return tr("Das Bild von dort liegt jetzt in deiner Zwischenablage. Mit Strg+V fügst du es ein.")
        self.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(daten.decode(errors="replace").replace("\0", "")))
        return tr("Der Text von dort liegt jetzt in deiner Zwischenablage. Mit Strg+V fügst du ihn ein.")

    # --- eine nach der anderen ---
    def laeuft(self):
        return self.jetzt is not None

    def abbrechen(self):
        self.liste.clear()
        self.kopiert = None
        if self.jetzt:
            self.jetzt.abbrechen()

    def _wer(self):
        return bei({"wer": "erwachsen", "name": self.fenster.fenster.steuerregeln.name(self.b.server)})

    def frage(self):
        """(Frage an Erwachsene, Konto, für das sie nicht nötig ist). Nur einmal, solange dieses Fenster offen ist"""
        return self._erlaubnis(self.erlaubt, tr("Dateien von diesem PC holen lassen?"),
                               tr("Gefragt hat: {}. Zu sehen sind dann die Dateien in deinem Ordner. Ohne dein Ja passiert nichts.").format(self._wer()))

    def _erlaubnis(self, schon, titel, inhalt):
        r, plan = self.fenster.fenster.steuerregeln, self.fenster.fenster.zeiten.plan(self.b.server)
        kind = r.stufe(self.b.server) in (steuern.KLEIN, steuern.TEENIE)
        return None if schon or kind and not plan else [titel, inhalt, tr("Zulassen"), tr("Ablehnen"), 60], plan.konto if kind and plan else ""

    def _weiter(self):
        if self.jetzt or not self.liste:
            return
        art, pfad, name = self.liste.pop(0)
        if art == "einfuegen":
            if self.kopiert:
                self.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(Gdk.FileList.new_from_list([Gio.File.new_for_path(p) for p in self.kopiert])))
                self._sagen(tr("Die kopierten Dateien liegen in deinen Downloads. Mit Strg+V fügst du sie auch woanders ein."))
                self.ordner.set_visible(not self.liste)
            elif self.pannen:       # keine davon kam an
                self._sagen(self.pannen.pop(), True)
            self.kopiert = None
            return self._weiter()
        u = self.jetzt = Uebertragung(self.ssh, self.b.server)
        noch = sum(x[0] != "einfuegen" for x in self.liste)
        hin = art in ("schicken", "ordner_schicken", "ablage_hin")
        ablage = art.startswith("ablage")
        frage = self._erlaubnis(False, tr("Zwischenablage weitergeben?"), tr("Gefragt hat: {}. Weitergegeben wird, was du zuletzt kopiert hast. Ohne dein Ja passiert nichts.").format(self._wer())) if art == "ablage_her" else None
        self.lage.set_label((tr("Die Zwischenablage wird geschickt …") if hin else tr("Erwachsene werden am anderen PC zuerst gefragt …") if frage[0] else tr("Die Zwischenablage wird geholt …")) if ablage else
                            (tr("„{}“ wird geschickt …") if hin else tr("„{}“ wird geholt …")).format(name) + (" · " + tr("danach noch {}").format(noch) if noch else ""))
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
            if art == "ordner_schicken":
                return u.ordner_schicken(pfad, [tr("Neuer Ordner in deinen Downloads"), tr("„{}“ kommt von {}.").format("{}", wer)], fortschritt)
            if art == "ordner_holen":
                return u.ordner_holen(pfad, eigene_downloads(), [tr("Ein Ordner wurde kopiert"), tr("„{}“ ist jetzt auch bei {}.").format("{}", wer)], fortschritt)
            if art == "ablage_hin":
                return u.ablage_schicken(*pfad, [tr("Etwas zum Einfügen"), tr("Es kommt von {} und liegt in deiner Zwischenablage. Mit Strg+V fügst du es ein.").format(wer)])
            if art == "ablage_her":
                return u.ablage_holen(*frage, [tr("Die Zwischenablage wurde kopiert"), tr("Was du zuletzt kopiert hast, ist jetzt auch bei {}.").format(wer)])
            return u.holen(pfad, eigene_downloads(), [tr("Eine Datei wurde kopiert"), tr("„{}“ ist jetzt auch bei {}.").format("{}", wer)], fortschritt)

        def fertig(neu, fehler):
            self.jetzt = None
            satz, fehlt = "", 0
            if art == "ablage_her" and not fehler:
                try:
                    satz = self._einlegen(*neu)
                except GLib.Error as e:
                    fehler = e.message
            if art.startswith("ordner") and not fehler:
                neu, fehlt = neu
            if self.kopiert is not None and not hin and not ablage and not fehler:
                self.kopiert.append(os.path.join(eigene_downloads(), neu))
            datei = "" if ablage else name if fehler else neu
            self.fenster.fenster.protokoll.dazu(self.b.server, (protokoll.ABLAGE_HIN if hin else protokoll.ABLAGE_HER) if ablage else protokoll.GESCHICKT if hin else protokoll.GEHOLT,
                                                datei=tr("{} (Ordner)").format(datei) if art.startswith("ordner") else datei, lage="panne" if fehler else "da")
            if fehler:
                self._sagen(str(fehler) if ablage else tr("„{}“ kam nicht an.").format(name) + " " + str(fehler), True)
            elif ablage:
                self._sagen(satz or tr("Es liegt jetzt dort in der Zwischenablage. Mit Strg+V wird es eingefügt."))
            else:
                self._sagen((tr("„{}“ liegt dort in den Downloads.") if hin else tr("„{}“ liegt jetzt in deinen Downloads.")).format(neu) +
                            (" " + tr("Verknüpfungen und Dateien, die sich nicht lesen ließen, fehlen darin: {}").format(fehlt) if fehlt else ""))
                self.ordner.set_visible(not hin and not self.jetzt and not self.liste)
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
    """Der Ordner des Kontos, das dort gerade angemeldet ist. Ein Klick auf eine Datei holt sie, der Knopf an einem Ordner den ganzen Ordner."""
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
            if ordner:
                k = Gtk.Button(icon_name="folder-download-symbolic", tooltip_text=tr("Ganzen Ordner holen"), valign=Gtk.Align.CENTER, css_classes=["flat"])
                k.connect("clicked", lambda _k, n=name: self._ganz(n))
                z.add_suffix(k)
            z.add_suffix(Gtk.Image(icon_name="go-next-symbolic" if ordner else "folder-download-symbolic"))
            z.connect("activated", lambda _z, n=name, o=ordner: self._geklickt(n, o))
            box.append(z)
        self.ansicht.set_content(Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER))

    def _ganz(self, name):
        self.leiste.holen_dazu(os.path.join(self.pfad, name), name, True)
        self.close()

    def _geklickt(self, name, ordner):
        pfad = os.path.join(self.pfad, name)
        if ordner:
            self.laden(pfad)
        else:
            self.leiste.holen_dazu(pfad, name)
            self.close()
