"""Einen PC einladen: der Dialog am Adminplatz und die Frage auf dem eingeladenen PC."""
import re
import time
from pathlib import Path

from gi.repository import Adw, GLib, Gtk

from . import einladung, koppeln
from .i18n import tr
from .koppeldialog import Betreutdialog, _knopf
from .netzsuche import Anzeige
from .waechter import im_hintergrund


# --- Adminplatz ---
class Einladungsdialog(Adw.Dialog):
    def __init__(self, fenster):
        super().__init__(title=tr("Neuen PC einladen"), content_width=480, content_height=560)
        self.fenster, self.liste = fenster, fenster.einladungen
        self.fehler = Adw.Banner()
        self.ansicht = Adw.ToolbarView()
        self.ansicht.add_top_bar(Adw.HeaderBar())
        self.ansicht.add_top_bar(self.fehler)
        self.set_child(self.ansicht)
        self._anfang()

    def _melden(self, t):
        self.fehler.set_title(t)
        self.fehler.set_revealed(bool(t))

    def _anfang(self):
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr("FamilyTux macht dir eine Installationsdatei für genau einen PC, zum Beispiel auf einem USB-Stick. "
                                                "Dort reicht ein Doppelklick, und er meldet sich nur bei dir."))
        self.name = Adw.EntryRow(title=tr("Name, zum Beispiel Kinder-PC"))
        self.gruppe = Adw.EntryRow(title=tr("Gruppe (freiwillig), zum Beispiel Familie"))
        self.name.connect("changed", lambda _z: self.ok.set_sensitive(bool(self.name.get_text().strip())))
        g.add(self.name)
        g.add(self.gruppe)
        seite.add(g)
        seite.add(Adw.PreferencesGroup(description=tr(
            "Den Namen darfst du dir ausdenken. Er steht nur hier in deiner Liste und muss nicht so lauten wie der PC selbst. "
            "Eine Gruppe brauchst du erst, wenn du viele PCs hast und nach ihnen filtern oder sie gemeinsam aktualisieren willst.")))
        g = Adw.PreferencesGroup()
        self.ok = _knopf(tr("Datei speichern …"), self._speichern)
        self.ok.set_sensitive(False)
        g.add(self.ok)
        seite.add(g)
        offen = self.liste.offen()
        if offen:
            g = Adw.PreferencesGroup(title=tr("Offene Einladungen"))
            for nummer, e in offen.items():
                z = Adw.ActionRow(title=GLib.markup_escape_text(e["name"]), subtitle=tr("Gilt bis {}").format(time.strftime("%d.%m.%Y", time.localtime(e["bis"]))))
                weg = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text=tr("Zurückziehen"), valign=Gtk.Align.CENTER, css_classes=["flat"])
                weg.connect("clicked", lambda _k, n=nummer: (self.liste.weg(n), self.fenster.einladungen_suchen(), self._anfang()))
                z.add_suffix(weg)
                g.add(z)
            seite.add(g)
        self.ansicht.set_content(seite)

    def _speichern(self):
        name = self.name.get_text().strip()
        kurz = re.sub(r"[^A-Za-z0-9-]+", "-", name).strip("-") or "PC"
        if self.fenster.ssh.demo:
            self._bauen("/tmp/demo.rpm")
            return
        d = Gtk.FileDialog(title=tr("Installationsdatei speichern"), initial_name=f"FamilyTux-{kurz}.rpm")

        def gewaehlt(d, r):
            try:
                f = d.save_finish(r)
            except GLib.Error:
                return
            if f.get_path():
                self._bauen(f.get_path())
        d.save(self.fenster, None, gewaehlt)

    def _bauen(self, ziel):
        name, gruppe = self.name.get_text().strip(), self.gruppe.get_text().strip()
        self._melden("")
        self.ansicht.set_content(Adw.StatusPage(title=tr("Einen Moment …"), child=Adw.Spinner(height_request=32), description=tr("Die Installationsdatei wird gebaut.")))
        nummer = self.liste.neu(name, gruppe)

        def arbeit():
            if self.fenster.ssh.demo:
                time.sleep(1.5)
                return
            if not einladung.werkzeug_da():
                einladung.werkzeug_holen()
            einladung.bauen(ziel, nummer, self.liste.alle[nummer], koppeln.eigener_schluessel(), GLib.get_host_name())

        def fertig(_r, fehler):
            if fehler:
                self.liste.weg(nummer)
                self._anfang()
                self.name.set_text(name)
                self.gruppe.set_text(gruppe)
                self._melden(str(fehler))
                return
            self.fenster.einladungen_suchen()
            self._geschafft(name, ziel)
        im_hintergrund(arbeit, fertig)

    def _geschafft(self, name, ziel):
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(title=tr("Die Datei für „{}“ ist fertig").format(GLib.markup_escape_text(name)), description=GLib.markup_escape_text(Path(ziel).name))
        for i, (titel, dazu) in enumerate((
                (tr("Am anderen PC doppelklicken und installieren"), tr("Oder im Terminal: {}").format("sudo dnf install ./" + Path(ziel).name)),
                (tr("FamilyTux dort öffnen und auf „Koppeln“ klicken"), tr("Beide PCs müssen dafür im selben Netz sein.")),
                (tr("Hier die Zahl vergleichen und bestätigen"), tr("Die Frage kommt von allein, solange FamilyTux läuft. Die Datei gilt sieben Tage und nur einmal."))), 1):
            z = Adw.ActionRow(title=titel, subtitle=GLib.markup_escape_text(dazu), subtitle_selectable=i == 1)
            z.add_prefix(Gtk.Label(label=str(i), css_classes=["title-3", "accent"], width_chars=2))
            g.add(z)
        seite.add(g)
        g = Adw.PreferencesGroup()
        g.add(_knopf(tr("Fertig"), self.close))
        seite.add(g)
        self.ansicht.set_content(seite)


def zahl_fragen(fenster, name, zahl, antwort):
    """antwort(True) nur, wenn jemand ausdrücklich Ja sagt"""
    d = Adw.AlertDialog(heading=tr("„{}“ möchte sich koppeln").format(name), body=tr("Steht dort dieselbe Zahl? Dann ist es wirklich der eingeladene PC."),
                        extra_child=Gtk.Label(label=einladung.schoen(zahl), css_classes=["koppelcode"]))
    d.add_response("nein", tr("Nein"))
    d.add_response("ja", tr("Ja, koppeln"))
    d.set_response_appearance("ja", Adw.ResponseAppearance.SUGGESTED)
    d.set_default_response("nein")
    d.set_close_response("nein")
    d.connect("response", lambda _d, r: antwort(r == "ja"))
    d.present(fenster)
    return d


# --- der eingeladene PC ---
def eingeladen():
    """Die Einladung, mit der FamilyTux auf diesen PC kam. Die eigene zählt nicht, falls jemand die Datei am Adminplatz öffnet."""
    e = einladung.am_pc()
    return e if e and not (koppeln.SCHLUESSEL.exists() and koppeln.eigener_schluessel() == e["schluessel"]) else None


class Eingeladen(Betreutdialog):
    """Dieselben Schritte wie mit Code, nur ohne Code: Der Adminplatz steht schon in der Einladung."""
    def __init__(self, e, demo=False):
        self.e = e
        super().__init__(demo)
        self.set_title(tr("Diesen PC koppeln"))

    def _erklaerung(self):
        return (tr("„{}“ möchte diesen PC betreuen").format(self.e["von"]), tr("Koppeln"),
                tr("Von dort aus kommen dann Updates, Software und auf Wunsch die Bildschirmzeit. "
                   "Klick nur auf Koppeln, wenn die Installationsdatei von jemandem kommt, dem du vertraust."))

    def _bereit(self, helfer, fehler):
        if self.zu:
            return
        if fehler:
            self._aufraeumen()
            self._anfang(str(fehler))
            return
        if not self.demo:
            angaben = {"benutzer": helfer.benutzer, "ssh_port": helfer.port, "hostschluessel": helfer.host}
            self.angebot = einladung.Zusage(self.e, angaben, helfer.eintragen, lambda was, wert: GLib.idle_add(lambda: self._gemeldet(was, wert) and False))
            self.anzeige = Anzeige(GLib.get_host_name(), self.angebot.port, einladung.kennzahl(self.e["nummer"]))
        self._warten_zeigen()

    def _warten_zeigen(self, hinweis=""):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.append(_knopf(tr("Noch einmal"), self._neu_melden) if hinweis else Adw.Spinner(height_request=32))
        self._status("system-users-symbolic", tr("Nicht gekoppelt") if hinweis else tr("Suche „{}“ …").format(self.e["von"]),
                     hinweis or tr("Dort muss FamilyTux offen sein, und beide PCs müssen im selben Netz sein. Lass dieses Fenster so lange offen."), box)

    def _neu_melden(self):
        """Der Adminplatz fragt nur, wenn sich ein PC neu im Netz zeigt."""
        self.anzeige.beenden()
        self.anzeige = Anzeige(GLib.get_host_name(), self.angebot.port, einladung.kennzahl(self.e["nummer"]))
        self._warten_zeigen()

    def _gemeldet(self, was, wert):
        if self.zu:
            return
        if was == "zahl":
            self._status("", tr("Vergleiche die Zahl"), tr("Steht auf „{}“ dieselbe Zahl? Dann bestätige sie dort.").format(self.e["von"]),
                         Gtk.Label(label=einladung.schoen(wert), css_classes=["koppelcode"]))
        elif was == "abgelehnt":
            self._warten_zeigen(tr("Am Adminplatz wurde nicht bestätigt."))
        elif was == "gekoppelt":
            super()._gemeldet("gekoppelt")
        else:
            super()._gemeldet(wert)
