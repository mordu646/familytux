"""Auswahl, wer am anderen PC sitzt, wie man dort heißt und ob sich Steuern und Anrufe dort ablehnen lassen."""
from gi.repository import Adw, GLib, Gtk

from . import steuern
from .bausteine import leeren, text
from .i18n import tr
from .kind import anruftitel


class Stufenzeile(Adw.ComboRow):
    """Wie alt ist das Kind? Darunter steht, was die Wahl bedeutet."""
    def __init__(self, stufe=""):
        super().__init__(title=tr("Wie alt ist das Kind?"), model=Gtk.StringList.new([steuern.name(s) for s in steuern.STUFEN]), subtitle_lines=0)
        # Neben der langen Erklärung würde GNOME die Auswahl sonst auf „Unt…“ kürzen.
        ganz = Gtk.SignalListItemFactory()
        ganz.connect("setup", lambda _f, i: i.set_child(Gtk.Label(xalign=1)))
        ganz.connect("bind", lambda _f, i: i.get_child().set_label(i.get_item().get_string()))
        self.set_list_factory(self.get_factory())
        self.set_factory(ganz)
        self.connect("notify::selected", lambda *_: self._zeigen())
        # Leer, solange niemand gewählt hat
        self.set_selected(steuern.STUFEN.index(stufe) if stufe else Gtk.INVALID_LIST_POSITION)
        self._zeigen()

    def _zeigen(self):
        self.set_subtitle(GLib.markup_escape_text(steuern.erklaerung(self.stufe) if self.stufe else tr("Noch nicht gewählt")))

    @property
    def stufe(self):
        i = self.get_selected()
        return steuern.STUFEN[i] if i < len(steuern.STUFEN) else ""


class Namenszeile(Adw.PreferencesGroup):
    """Wie heiße ich am anderen PC? Mit Vorschlägen zum Anklicken und einer Vorschau."""
    def __init__(self, name=""):
        super().__init__()
        self.wer = steuern.KIND
        self.zeile = Adw.EntryRow(title=tr("Wie heißt du dort? (freiwillig)"), text=name, max_length=steuern.LAENGE)
        self.zeile.connect("changed", lambda _z: self._vorschau())
        self.add(self.zeile)
        self.vorschlaege = Adw.WrapBox(child_spacing=6, line_spacing=6, margin_top=8)
        self.add(self.vorschlaege)
        self.dort = text("", "dim-label", "caption", wrap=True, ellipsize=0, margin_top=8)
        self.add(self.dort)
        self.passend(self.wer)

    @property
    def name(self):
        return steuern.sauber(self.zeile.get_text())

    def passend(self, wer):
        if wer != self.wer and self.name in steuern.vorschlaege(self.wer) and self.name not in steuern.vorschlaege(wer):
            self.zeile.set_text("")     # „Papa“ passt nicht mehr, wenn dort die Großeltern sitzen
        self.wer = wer
        leeren(self.vorschlaege)
        for v in dict.fromkeys(steuern.vorschlaege(wer)):      # auf Englisch heißen Freundin und Freund gleich
            k = Gtk.Button(label=v, css_classes=["pill", "vorschlag"])
            k.connect("clicked", lambda _k, v=v: self.zeile.set_text(v))
            self.vorschlaege.append(k)
        self._vorschau()

    def _vorschau(self):
        self.dort.set_label(tr("Am anderen PC steht dann: „{}“").format(anruftitel({"wer": self.wer, "name": steuern.name_dort(self.wer, self.name)})))


def kurz(regeln, server):
    """Eine Zeile dazu, was gerade gewählt ist"""
    stufe, wer, name = regeln.stufe(server), regeln.wer(server), regeln.name(server)
    if not stufe:
        return tr("Noch nicht gewählt")
    teile = [steuern.wer_name(wer)] if wer else []
    if wer in ("", steuern.KIND):
        teile.append(steuern.name(stufe))
    if name:
        teile.append(tr("du heißt dort „{}“").format(name))
    return " · ".join(teile)


def fragen(fenster, server, regeln, gewaehlt, knopf, kind=False):
    """gewaehlt(stufe, wer, name) kommt nur, wenn jemand bestätigt. kind: Mit Bildschirmzeit ist es immer der PC eines Kindes."""
    d = Adw.AlertDialog(heading=tr("Wer benutzt „{}“?").format(server.name), body=tr(
        "Davon hängt ab, was dort steht und ob man ablehnen kann, wenn du steuerst oder anrufst. Zu sehen ist beides dort immer, "
        "und Kamera und Mikrofon gehen dort erst nach „Annehmen“ an."), prefer_wide_layout=True)
    g = Adw.PreferencesGroup()
    wahl = Adw.ComboRow(title=tr("Wer sitzt davor?"), model=Gtk.StringList.new([steuern.wer_name(w) for w in steuern.WER]), visible=not kind)
    da = steuern.KIND if kind else regeln.wer(server)
    wahl.set_selected(steuern.WER.index(da) if da else Gtk.INVALID_LIST_POSITION)
    alter = Stufenzeile(regeln.stufe(server) if da == steuern.KIND else "")
    g.add(wahl)
    g.add(alter)
    name = Namenszeile(regeln.name(server))
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, width_request=400)
    box.append(g)
    box.append(name)
    d.set_extra_child(box)
    d.add_response("nein", tr("Abbrechen"))
    d.add_response("ja", knopf)
    d.set_response_appearance("ja", Adw.ResponseAppearance.SUGGESTED)
    d.set_close_response("nein")

    def wer():
        i = wahl.get_selected()
        return steuern.WER[i] if i < len(steuern.WER) else ""

    def pruefen(*_):
        alter.set_visible(wer() == steuern.KIND)
        name.set_visible(bool(wer()))
        if name.wer != wer() and wer():
            name.passend(wer())
        d.set_response_enabled("ja", bool(wer()) and (wer() != steuern.KIND or bool(alter.stufe)))
    wahl.connect("notify::selected", pruefen)
    alter.connect("notify::selected", pruefen)
    pruefen()
    if da:
        name.passend(da)
    d.connect("response", lambda _d, r: gewaehlt(alter.stufe if wer() == steuern.KIND else steuern.GROSS, wer(), name.name) if r == "ja" else None)
    d.present(fenster)
    return d
