"""Auswahl, wer am anderen PC sitzt und ob sich Steuern und Anrufe dort ablehnen lassen."""
from gi.repository import Adw, GLib, Gtk

from . import steuern
from .i18n import tr


class Stufenzeile(Adw.ComboRow):
    """Eine Zeile zum Auswählen, darunter steht, was die Wahl bedeutet."""
    def __init__(self, stufe=""):
        super().__init__(title=tr("Wer sitzt an diesem PC?"), model=Gtk.StringList.new([steuern.name(s) for s in steuern.STUFEN]), subtitle_lines=0)
        self.connect("notify::selected", lambda *_: self._zeigen())
        self.setzen(stufe)
        self._zeigen()

    def setzen(self, stufe):
        """Leer, solange niemand gewählt hat"""
        self.set_selected(steuern.STUFEN.index(stufe) if stufe else Gtk.INVALID_LIST_POSITION)

    def _zeigen(self):
        self.set_subtitle(GLib.markup_escape_text(steuern.erklaerung(self.stufe) if self.stufe else tr("Noch nicht gewählt")))

    @property
    def stufe(self):
        i = self.get_selected()
        return steuern.STUFEN[i] if i < len(steuern.STUFEN) else ""


def fragen(fenster, name, stufe, gewaehlt, knopf):
    """gewaehlt(stufe) kommt nur, wenn jemand bestätigt."""
    d = Adw.AlertDialog(heading=tr("Wer sitzt an „{}“?").format(name), body=tr(
        "Davon hängt ab, ob man dort ablehnen kann, wenn du Maus und Tastatur übernimmst oder anrufst. Zu sehen ist beides am anderen PC immer, "
        "und Kamera und Mikrofon gehen dort in jedem Fall erst nach „Annehmen“ an."))
    liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
    haken = {}
    for s in steuern.STUFEN:
        k = haken[s] = Gtk.CheckButton(group=next(iter(haken.values()), None), valign=Gtk.Align.CENTER, active=s == stufe)
        z = Adw.ActionRow(title=steuern.name(s), subtitle=steuern.erklaerung(s), activatable_widget=k, subtitle_lines=0, title_lines=0)
        z.add_prefix(k)
        k.connect("toggled", lambda _k: d.set_response_enabled("ja", True))
        liste.append(z)
    d.set_extra_child(liste)
    d.add_response("nein", tr("Abbrechen"))
    d.add_response("ja", knopf)
    d.set_response_appearance("ja", Adw.ResponseAppearance.SUGGESTED)
    d.set_response_enabled("ja", bool(stufe))
    d.set_close_response("nein")
    d.connect("response", lambda _d, r: gewaehlt(next(s for s, k in haken.items() if k.get_active())) if r == "ja" else None)
    d.present(fenster)
