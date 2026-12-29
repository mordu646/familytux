"""Am betreuten PC: um Hilfe rufen, eine Datei schicken oder um eine bitten, und sehen, was daraus wurde. Die Nachrichten selbst stehen in post.py."""
from gi.repository import Adw, Gio, GLib, Gtk

from . import post
from .bausteine import leeren, text
from .i18n import tr
from .kind import bei, erwachsen
from .nebenbei import im_hintergrund

TAKT = 3
ZEIGEN = 5
SYMBOLE = {post.HILFE: "dialog-warning-symbolic", post.DATEI: "document-send-symbolic", post.BITTE: "folder-download-symbolic"}


def anlaesse():
    """Zum Anklicken, denn manches schreibt man nicht gern selbst auf."""
    return (tr("Jemand ist gemein zu mir"), tr("Jemand schreibt mir komische Sachen"), tr("Ich habe etwas gesehen, das mir Angst macht"), tr("Jemand will Fotos von mir oder mich treffen"),
            tr("Am Computer klappt etwas nicht"))


def lage(b, wer):
    """Was aus einer Nachricht geworden ist, in einem Satz"""
    a = b["antwort"]
    if not a:
        return tr("Unterwegs zu {}. Sie kommt an, sobald FamilyTux dort offen ist.").format(wer)
    if b["art"] == post.HILFE:
        return tr("Angekommen bei {}.").format(wer)
    if not a.get("ja"):
        return tr("Diesmal kam von {} ein Nein.").format(wer)
    return tr("Angekommen bei {}.").format(wer) if b["art"] == post.DATEI else tr("„{}“ liegt jetzt in deinen Downloads.").format(a.get("name", ""))


class Schreiben(Adw.Dialog):
    """Ein Fenster für alle drei Arten. fertig(art, text, pfad) schickt ab."""
    def __init__(self, art, regel, fertig, pfad=None):
        wer, gross = bei(regel), erwachsen(regel)
        titel = {post.HILFE: tr("Ich brauche Hilfe"), post.DATEI: tr("Datei schicken"), post.BITTE: tr("Um eine Datei bitten")}[art]
        super().__init__(title=titel, content_width=420)
        self.art, self.pfad, self.fertig = art, pfad, fertig
        ansicht = Adw.ToolbarView()
        kopf = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        ab, self.los = Gtk.Button(label=tr("Abbrechen")), Gtk.Button(label=tr("Schicken"), css_classes=["suggested-action"])
        ab.connect("clicked", lambda _k: self.close())
        self.los.connect("clicked", lambda _k: self._los())
        kopf.pack_start(ab)
        kopf.pack_end(self.los)
        ansicht.add_top_bar(kopf)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=6, margin_bottom=18, margin_start=18, margin_end=18)
        oben = {post.HILFE: tr("Schreib {} kurz, was los ist. Du musst nichts schreiben, es reicht auch „Schicken“.").format(wer) if gross else
                tr("Gut, dass du Bescheid sagst, auch wenn du etwas Verbotenes angeklickt hast. Du musst nichts schreiben, es reicht auch „Schicken“.")}.get(
            art, tr("Schreib dazu, was {} damit machen soll.").format(wer) if art == post.DATEI else tr("Schreib, welche Datei du brauchst."))
        box.append(text(oben, wrap=True, ellipsize=0))
        if pfad:
            z = Adw.ActionRow(title=pfad.rsplit("/", 1)[-1], use_markup=False)
            z.add_prefix(Gtk.Image(icon_name="text-x-generic-symbolic"))
            liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
            liste.append(z)
            box.append(liste)
        self.feld = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, top_margin=8, bottom_margin=8, left_margin=8, right_margin=8)
        self.feld.update_property([Gtk.AccessibleProperty.LABEL], [tr("Deine Nachricht")])
        if art == post.HILFE and not gross:
            wahl = Adw.WrapBox(child_spacing=6, line_spacing=6)
            for t in anlaesse():
                k = Gtk.Button(label=t, css_classes=["pill", "vorschlag"])
                k.connect("clicked", lambda _k, t=t: self.feld.get_buffer().set_text(t + ". "))
                wahl.append(k)
            box.append(wahl)
        rolle = Gtk.ScrolledWindow(child=self.feld, height_request=90, hscrollbar_policy=Gtk.PolicyType.NEVER, css_classes=["card"])
        box.append(rolle)
        self.feld.get_buffer().connect("changed", lambda _p: self._pruefen())
        if art == post.HILFE:
            box.append(text(tr("Es wird nur dein Text geschickt, kein Bild von deinem Bildschirm."), "dim-label", "caption", wrap=True, ellipsize=0))
            if not gross:
                box.append(text(tr("Lieber mit jemand anderem reden? Die Nummer gegen Kummer ist kostenlos und anonym: 116 111, Montag bis Samstag von 14 bis 20 Uhr. Bist du in Gefahr, ruf die 110 an."), "dim-label", "caption", wrap=True, ellipsize=0))
        ansicht.set_content(Gtk.ScrolledWindow(child=box, propagate_natural_height=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.set_child(ansicht)
        self.set_focus(self.feld)
        self._pruefen()

    def _text(self):
        p = self.feld.get_buffer()
        return p.get_text(p.get_start_iter(), p.get_end_iter(), False).strip()

    def _pruefen(self):
        n = len(self._text())
        self.los.set_sensitive(n <= post.TEXT and (n > 0 or self.art != post.BITTE))

    def _los(self):
        self.fertig(self.art, self._text(), self.pfad)
        self.close()


class Briefkasten(Adw.PreferencesGroup):
    """Die drei Knöpfe und darunter, was gerade unterwegs ist. fenster hat regel und demo."""
    def __init__(self, fenster):
        super().__init__()
        self.fenster, self.demo, self.da = fenster, [], None
        self.zeilen = {}
        for art, titel, unter, tun in (
                (post.HILFE, tr("Ich brauche Hilfe"), tr("Sagt Bescheid, auch ohne Worte"), lambda: self._schreiben(post.HILFE)),
                (post.DATEI, tr("Datei schicken …"), tr("Zum Beispiel zum Ausdrucken"), self._waehlen),
                (post.BITTE, tr("Um eine Datei bitten …"), tr("Sie kommt dann in deine Downloads"), lambda: self._schreiben(post.BITTE))):
            z = Adw.ActionRow(title=titel, subtitle=unter, activatable=True)
            z.add_prefix(Gtk.Image(icon_name=SYMBOLE[art]))
            z.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            z.connect("activated", lambda _z, tun=tun: tun())
            self.zeilen[art] = z
            self.add(z)
        self.liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], margin_top=12, visible=False)
        self.add(self.liste)
        self.uhr = 0
        self.connect("map", lambda _g: self._an(True))
        self.connect("unmap", lambda _g: self._an(False))
        self.benennen()

    def benennen(self):
        """Der Name kann sich am Adminplatz ändern."""
        self.set_title(tr("Nachricht an {}").format(self.fenster.regel["name"]) if self.fenster.regel.get("name") else tr("Bescheid sagen"))
        self.da = None
        self.zeigen()

    def _an(self, an):
        if self.uhr:
            GLib.source_remove(self.uhr)
        self.uhr = GLib.timeout_add_seconds(TAKT, lambda: self.zeigen() or True) if an else 0
        if an:
            self.zeigen()

    def _waehlen(self):
        def da(d, r):
            try:
                pfad = d.open_finish(r).get_path()
            except GLib.Error:
                return              # abgebrochen
            if pfad:
                self._schreiben(post.DATEI, pfad)
        Gtk.FileDialog(title=tr("Welche Datei?")).open(self.fenster, None, da)

    def _schreiben(self, art, pfad=None):
        Schreiben(art, self.fenster.regel, self._schicken, pfad).present(self.fenster)

    def _schicken(self, art, t, pfad):
        if self.fenster.demo:
            self.demo.insert(0, {"id": str(len(self.demo)), "art": art, "text": t, "name": (pfad or "").rsplit("/", 1)[-1], "antwort": {}})
            self.zeigen()
            return

        def fertig(_nr, fehler):
            if fehler:
                d = Adw.AlertDialog(heading=tr("Das hat nicht geklappt"), body=tr("Es warten schon zu viele Nachrichten, oder auf der Festplatte ist kein Platz mehr.") if isinstance(fehler, post.Voll) else str(fehler))
                d.add_response("ok", tr("Verstanden"))
                d.present(self.fenster)
            self.zeigen()
        im_hintergrund(lambda: post.schreiben(art, t, pfad), fertig)

    def _weg(self, b):
        if self.fenster.demo:
            self.demo.remove(b)
        else:
            post.weg(b["id"])
        self.zeigen()

    def zeigen(self):
        neu = [dict(b) for b in (self.demo if self.fenster.demo else post.briefe())]
        if neu == self.da:
            return
        self.da = neu
        leeren(self.liste)
        wer = bei(self.fenster.regel)
        for b in neu[:ZEIGEN]:
            z = Adw.ActionRow(title=b["name"] or b["text"] or tr("Ich brauche Hilfe"), subtitle=lage(b, wer), use_markup=False, title_lines=2, subtitle_lines=0)
            z.add_prefix(Gtk.Image(icon_name="object-select-symbolic" if b["antwort"].get("ja") else SYMBOLE.get(b["art"], "mail-unread-symbolic")))
            if b["art"] == post.BITTE and b["antwort"].get("ja"):
                o = Gtk.Button(icon_name="folder-open-symbolic", css_classes=["flat"], valign=Gtk.Align.CENTER, tooltip_text=tr("Ordner öffnen"))
                o.connect("clicked", lambda _k: Gtk.FileLauncher(file=Gio.File.new_for_path(
                    GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir())).launch(self.fenster, None, None))
                z.add_suffix(o)
            k = Gtk.Button(icon_name="window-close-symbolic", css_classes=["flat"], valign=Gtk.Align.CENTER, tooltip_text=tr("Wegräumen") if b["antwort"] else tr("Doch nicht"))
            k.connect("clicked", lambda _k, b=b: self._weg(b))
            z.add_suffix(k)
            self.liste.append(z)
        self.liste.set_visible(bool(neu))
