"""Der Dialog für Aktionen auf vielen PCs. Was dabei passiert, steht in sammeln.py."""
import re

from gi.repository import Adw, GLib, Gtk

from . import sammeln
from .bausteine import leeren, text
from .hintergrund import Hintergrundleiste, knopf
from .i18n import tr

AKTIONEN = (("listen", "Nach Updates suchen"), ("upgrade", "Updates installieren"), ("installieren", "Programm installieren"),
            ("neustart", "Neu starten"))
SYMBOL = {sammeln.FERTIG: "object-select-symbolic", sammeln.FEHLER: "dialog-error-symbolic", sammeln.AUSGELASSEN: "action-unavailable-symbolic"}
FLATPAK = re.compile(r"[A-Za-z][\w-]*(\.[\w-]+){2,}")      # org.gnome.Chess
PAKETNAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+:~-]*")


def bereit(b):
    return b.status == "online" and b.system is not None and b.system.paket in ("dnf", "apt") and not b.vorgang


def warum_nicht(b):
    if b.status != "online" or not b.system:
        return tr("Nicht erreichbar")
    return b.vorgang or tr("Diese Distribution wird noch nicht unterstützt.")


class Sammeldialog(Adw.Dialog):
    def __init__(self, fenster, liste, alle_updaten=False):
        super().__init__(title=tr("Alle updaten") if alle_updaten else tr("Mehrere PCs auf einmal"), content_width=560, content_height=640)
        self.fenster, self.lauf = fenster, None
        self.wahl = Adw.ComboRow(title=tr("Aktion"), model=Gtk.StringList.new([tr(t) for _n, t in AKTIONEN]))
        self.wahl.set_selected(1 if alle_updaten else 0)
        self.wahl.set_visible(not alle_updaten)
        self.wahl.connect("notify::selected", lambda *_: self._pruefen())
        self.programm = Adw.EntryRow(title=tr("Paketname oder Flatpak-Kennung"))
        self.programm.connect("changed", lambda *_: self._pruefen())
        self.probe = Adw.SwitchRow(title=tr("Erst einer, dann der Rest"), active=True,
                                   subtitle=tr("Klappt es auf dem ersten PC nicht, bleiben die anderen, wie sie sind."))
        self.hinweis = text("", "dim-label", "caption", wrap=True, ellipsize=0)
        g = Adw.PreferencesGroup()
        for z in (self.wahl, self.programm, self.probe):
            g.add(z)
        self.pcs = Adw.PreferencesGroup(title=tr("PCs"))
        self.zeilen = {}
        for b in liste:
            z = Adw.ActionRow(title=b.server.name, use_markup=False)
            haken = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=bereit(b) or alle_updaten and b.status == "offline", sensitive=bereit(b))
            haken.connect("toggled", lambda *_: self._pruefen())
            z.add_prefix(haken)
            z.set_activatable_widget(haken)
            ende = Gtk.Box(valign=Gtk.Align.CENTER)
            z.add_suffix(ende)
            self.pcs.add(z)
            self.zeilen[b] = (z, haken, ende)
        seite = Adw.PreferencesPage()
        seite.add(g)
        h = Adw.PreferencesGroup()
        h.add(self.hinweis)
        self.hinweisgruppe = h
        seite.add(h)
        seite.add(self.pcs)
        self.knopf = Gtk.Button(css_classes=["pill", "suggested-action"], valign=Gtk.Align.CENTER)
        self.knopf.connect("clicked", lambda _k: self._klick())
        ansicht = Adw.ToolbarView(content=seite)
        ansicht.add_top_bar(Adw.HeaderBar())
        self.weiter = knopf(self)
        self.weiter.add_css_class("pill")
        self.weiter.set_visible(False)
        unten = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=10, margin_bottom=14)
        unten.append(self.knopf)
        unten.append(self.weiter)
        ansicht.add_bottom_bar(unten)
        self.set_child(ansicht)
        self._pruefen()

    # --- Auswahl ---
    @property
    def name(self):
        return AKTIONEN[self.wahl.get_selected()][0]

    def _gewaehlt(self):
        return [b for b, (_z, haken, _e) in self.zeilen.items() if haken.get_active() and bereit(b)]

    def _spaeter(self):
        """Ausgeschaltete PCs, deren Updates nachgeholt werden sollen"""
        return [b for b, (_z, haken, _e) in self.zeilen.items() if self.name == "upgrade" and haken.get_active() and b.status == "offline"]

    def _pruefen(self):
        if self.lauf:
            return
        name, n = self.name, len(self._gewaehlt()) + len(self._spaeter())
        self.programm.set_visible(name == "installieren")
        self.probe.set_visible(name != "listen")
        self.hinweis.set_label({
            "upgrade": tr("Installiert alle offenen Updates, ohne vorher jede Liste einzeln zu zeigen. Die Version der Distribution bleibt gleich."),
            "installieren": tr("Auf allen PCs unter demselben Namen. Bei gemischten Distributionen kann er verschieden sein."),
            "neustart": tr("PCs, an denen gerade jemand sitzt oder deren neuem Kernel ein Netzwerktreiber fehlt, werden ausgelassen."),
        }.get(name, ""))
        self.hinweisgruppe.set_visible(bool(self.hinweis.get_label()))
        for b, (z, haken, _e) in self.zeilen.items():
            haken.set_sensitive(bereit(b) or name == "upgrade" and b.status == "offline")
            offen = len(b.system.updates) if b.system else 0
            z.set_subtitle(tr("Nicht erreichbar, wird nachgeholt") if b in self._spaeter() else warum_nicht(b) if not bereit(b) else (tr("{} Update" if offen == 1 else "{} Updates").format(offen) if offen else
                                                              tr("Neustart nötig") if b.system.neustart else
                                                              tr("Updates unklar") if b.system.updates_unklar else tr("Alles aktuell")))
        self.knopf.set_label(tr("Auf {} PC starten" if n == 1 else "Auf {} PCs starten").format(n))
        self.knopf.set_sensitive(n > 0 and (name != "installieren" or bool(PAKETNAME.fullmatch(self.programm.get_text().strip()))))

    # --- Ablauf ---
    def _klick(self):
        if self.lauf:
            self.lauf.anhalten()
            self.knopf.set_sensitive(False)
            return
        gewaehlt, name, spaeter = self._gewaehlt(), self.name, self._spaeter()
        for b in spaeter:
            self.fenster.vormerken(b, True)
        if not gewaehlt:
            self.fenster.melden(tr("Vorgemerkt. Die Updates kommen, sobald die PCs wieder da sind."))
            self.close()
            return
        ohne_root = [b for b in gewaehlt if name == "listen" and b.system.paket == "dnf"]
        self.knopf.set_sensitive(False)
        self.fenster.mit_rechten([b for b in gewaehlt if b not in ohne_root],
                                 lambda gut: self._starten([b for b in gewaehlt if b in gut or b in ohne_root], name), self._pruefen)

    def _starten(self, liste, name):
        liste = [b for b in liste if bereit(b)]
        if not liste:
            self._pruefen()
            return
        ssh, programm = self.fenster.ssh, self.programm.get_text().strip()

        def arbeit(b):
            if name == "neustart":
                GLib.idle_add(lambda: self.fenster.melder.neustart_erwartet(b) and False)
                return sammeln.neustart(ssh, b, pause=.5 if ssh.demo else 5)
            if name == "installieren":
                return sammeln.paketaktion(ssh, b, name, (programm,), "flatpak" if FLATPAK.fullmatch(programm) else "")
            return sammeln.paketaktion(ssh, b, name)
        self.lauf = sammeln.Sammellauf(liste, arbeit, lambda b, stand, t: GLib.idle_add(lambda: self._stand(b, stand, t) and False),
                                       name != "listen" and self.probe.get_active() and len(liste) > 1)
        for w in (self.wahl, self.programm, self.probe):
            w.set_sensitive(False)
        for b, (z, haken, _e) in self.zeilen.items():
            haken.set_sensitive(False)
            z.set_visible(b in liste)
            z.set_subtitle(tr("Wartet"))
        titel = tr(dict(AKTIONEN)[name])
        for b in liste:
            self.fenster.vorgang(b, titel + " …")
        self.fenster.sammellaeufe.add(self.lauf)
        self.leiste = Hintergrundleiste(self.fenster, self, titel)
        self.weiter.set_visible(True)
        self.knopf.set_label(tr("Nach den laufenden anhalten"))
        self.knopf.remove_css_class("suggested-action")
        self.knopf.set_sensitive(True)
        self.lauf.starten(lambda: GLib.idle_add(lambda: self._fertig(titel) and False))

    def _stand(self, b, stand, t):
        z, _h, ende = self.zeilen[b]
        leeren(ende)
        ende.append(Adw.Spinner() if stand == sammeln.LAEUFT else Gtk.Image(icon_name=SYMBOL[stand]))
        z.set_subtitle(t or tr("Läuft …"))
        if stand != sammeln.LAEUFT:
            self.fenster.vorgang(b, "")
            if b.vorgemerkt and self.name == "upgrade" and stand == sammeln.FERTIG:
                self.fenster.vormerken(b, False)
            b.auffrischen()
        alle = list(self.lauf.stand.values())
        self.leiste.stand(tr("{} von {} PCs fertig").format(sum(s not in (sammeln.WARTET, sammeln.LAEUFT) for s in alle), len(alle)))

    def _fertig(self, titel):
        self.fenster.sammellaeufe.discard(self.lauf)
        stand = list(self.lauf.stand.values())
        t = tr("{}: {} von {} geklappt.").format(titel, stand.count(sammeln.FERTIG), len(stand))
        self.fenster.melden(t)
        self.leiste.fertig(t, stand.count(sammeln.FERTIG) == len(stand))
        self.fenster.aktion_zu_ende(titel, t)
        self.weiter.set_visible(False)
        self.hinweis.set_label(t)
        self.hinweisgruppe.set_visible(True)
        self.knopf.set_visible(False)
