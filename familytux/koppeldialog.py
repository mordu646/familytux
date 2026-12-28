"""Einen PC per Code dazunehmen: der Dialog am Adminplatz und der auf dem PC, der betreut werden soll."""
import grp
import os
import pwd
import re
import socket
import subprocess
import threading
import time
from pathlib import Path

from gi.repository import Adw, GLib, Gtk

from . import koppeln
from .bausteine import text
from .i18n import tr
from .netzsuche import Anzeige, Suche, adresse_lesen
from .verbindung import Server
from .waechter import im_hintergrund

HELFER = Path(__file__).resolve().parent / "einrichten.sh"


def _knopf(titel, tun):
    k = Gtk.Button(label=titel, css_classes=["pill", "suggested-action"], halign=Gtk.Align.CENTER)
    k.connect("clicked", lambda _k: tun())
    return k


# --- Adminplatz ---
class Koppeldialog(Adw.Dialog):
    def __init__(self, dazu, von_hand, einladen, demo=False):
        """dazu(Server) übernimmt den gekoppelten PC, von_hand() öffnet das Formular ohne Code, einladen() macht eine Installationsdatei"""
        super().__init__(title=tr("PC hinzufügen"), content_width=480, content_height=660)
        self.dazu, self.demo = dazu, demo
        self.funde, self.auswahl, self.laeuft = {}, None, False     # Name: (Host, IP, Port, Zeile, Haken)
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr("Am einfachsten: eine Installationsdatei, die genau zu dir gehört. Der andere PC braucht nur einen Doppelklick."))
        g.add(_knopf(tr("Neuen PC einladen …"), lambda: (self.close(), einladen())))
        seite.add(g)
        seite.add(self._schritte())

        self.netz = Adw.PreferencesGroup(title=tr("PCs in deinem Netz"))
        self.wartet = Adw.ActionRow(title=tr("Suche PCs, die gerade einen Code zeigen …"))
        self.wartet.add_prefix(Adw.Spinner())
        self.netz.add(self.wartet)
        self.gruppe = Gtk.CheckButton()     # unsichtbar, hält die Auswahlknöpfe zusammen
        seite.add(self.netz)
        g = Adw.PreferencesGroup()
        self.adresse = Adw.EntryRow(title=tr("Nicht dabei? Adresse, die am anderen PC steht"))
        self.adresse.connect("changed", self._adresse_getippt)
        g.add(self.adresse)
        seite.add(g)

        g = Adw.PreferencesGroup()
        self.code = Adw.EntryRow(title=tr("Code vom anderen PC"))
        self.name = Adw.EntryRow(title=tr("Name, zum Beispiel Kinder-PC"))
        self.familie = Adw.EntryRow(title=tr("Gruppe (freiwillig), zum Beispiel Familie"))
        for z in (self.code, self.name, self.familie):
            z.connect("changed", lambda _z: self._pruefen())
            z.connect("entry-activated", lambda _z: self.ok.get_sensitive() and self._verbinden())
            g.add(z)
        seite.add(g)
        g = Adw.PreferencesGroup()
        hand = Adw.ButtonRow(title=tr("Ohne Code eintragen …"), end_icon_name="go-next-symbolic")
        hand.connect("activated", lambda _z: (self.close(), von_hand()))
        g.add(hand)
        seite.add(g)

        self.fehler = Adw.Banner()
        self.ok = Gtk.Button(label=tr("Verbinden"), css_classes=["suggested-action"], sensitive=False)
        self.ok.connect("clicked", lambda _k: self._verbinden())
        self.kreisel = Adw.Spinner(visible=False)
        ab = Gtk.Button(label=tr("Abbrechen"))
        ab.connect("clicked", lambda _k: self.close())
        kopf = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        kopf.pack_start(ab)
        kopf.pack_end(self.ok)
        kopf.pack_end(self.kreisel)
        a = Adw.ToolbarView(content=seite)
        a.add_top_bar(kopf)
        a.add_top_bar(self.fehler)
        self.set_child(a)

        if demo:
            self.suche = None
            GLib.timeout_add(1500, lambda: self._gefunden("Laptop", "laptop.local", "192.168.1.23", koppeln.PORT) and False)
        else:
            self.suche = Suche(self._gefunden, self._weg)
        self.connect("closed", lambda _d: self.suche and self.suche.beenden())

    def _schritte(self):
        g = Adw.PreferencesGroup(title=tr("Oder mit einem Code"), description=tr("Wenn FamilyTux am anderen PC schon installiert ist:"))
        for i, (titel, dazu) in enumerate((
                (tr("FamilyTux dort öffnen"), ""),
                (tr("Auf „Diesen PC betreuen lassen“ klicken"), tr("Das steht auch links unten in den Einstellungen.")),
                (tr("Den Code hier eintippen"), "")), 1):
            z = Adw.ActionRow(title=titel, subtitle=dazu)
            z.add_prefix(Gtk.Label(label=str(i), css_classes=["title-3", "accent"], width_chars=2))
            g.add(z)
        return g

    def _gefunden(self, name, host, ip, port):
        self._weg(name)
        haken = Gtk.CheckButton(group=self.gruppe, valign=Gtk.Align.CENTER)
        z = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=GLib.markup_escape_text(ip), activatable_widget=haken)
        z.add_prefix(haken)
        self.funde[name] = (host, ip, port, z, haken)
        haken.connect("toggled", lambda h: h.get_active() and self._gewaehlt(name))
        self.netz.add(z)
        self.wartet.set_visible(False)
        if len(self.funde) == 1 and not self.adresse.get_text():
            haken.set_active(True)

    def _weg(self, name):
        if name in self.funde:
            self.netz.remove(self.funde.pop(name)[3])
            if self.auswahl == name:
                self.auswahl = None
            self.wartet.set_visible(not self.funde)
            self._pruefen()

    def _gewaehlt(self, name):
        if self.name.get_text() in ("", self.auswahl):
            self.name.set_text(name)
        self.auswahl = name
        self.adresse.set_text("")
        self._pruefen()

    def _adresse_getippt(self, _z):
        if self.adresse.get_text() and self.auswahl:
            self.funde[self.auswahl][4].set_active(False)
            self.auswahl = None
        self._pruefen()

    def _pruefen(self):
        self.ok.set_sensitive(not self.laeuft and bool(self.auswahl or self.adresse.get_text().strip()) and bool(self.name.get_text().strip())
                              and koppeln.lesen(self.code.get_text()) is not None)

    def _verbinden(self):
        if self.auswahl:
            host, ziel, port, *_ = self.funde[self.auswahl]
        else:
            host, (ziel, port) = "", adresse_lesen(self.adresse.get_text())
        code, name, gruppe = koppeln.lesen(self.code.get_text()), self.name.get_text().strip(), self.familie.get_text().strip()

        def arbeit():
            if self.demo:
                time.sleep(2)
                return Server(name, host or ziel, "familie", 0, "", gruppe)
            a = koppeln.koppeln(ziel, port, code, koppeln.eigener_schluessel(), GLib.get_host_name())
            return koppeln.eintragen(name, gruppe, host, a)

        def fertig(server, fehler):
            self._beschaeftigt(False)
            if fehler:
                self.fehler.set_title(str(fehler))
                self.fehler.set_revealed(True)
                return
            self.dazu(server)
            self.close()
        self.fehler.set_revealed(False)
        self._beschaeftigt(True)
        im_hintergrund(arbeit, fertig)

    def _beschaeftigt(self, ja):
        self.laeuft = ja
        self.kreisel.set_visible(ja)
        self._pruefen()


# --- der betreute PC ---
def verwalter():
    """Konten auf diesem PC, die Administratorrechte haben. Das eigene steht vorn."""
    namen = set()
    for g in ("wheel", "sudo", "admin"):
        try:
            namen |= set(grp.getgrnam(g).gr_mem)
        except KeyError:
            pass
    da = []
    for n in sorted(namen):
        try:
            if pwd.getpwnam(n).pw_uid >= 1000 and re.fullmatch(koppeln.BENUTZER, n):
                da.append(n)
        except KeyError:
            pass
    ich = pwd.getpwuid(os.getuid()).pw_name
    return sorted(da, key=lambda n: n != ich)


class Helfer:
    """Das Skript, das als root läuft. Das Passwortfenster dafür zeigt der Desktop."""
    FEHLER = {"benutzer": "Das gewählte Konto hat keine Administratorrechte.", "laden": "Der SSH-Dienst ließ sich nicht installieren.",
              "dienst": "Der SSH-Dienst ließ sich nicht starten.", "schluessel": "Der Schlüssel ließ sich nicht eintragen."}

    def __init__(self, benutzer):
        self.benutzer, self.port, self.host = benutzer, 22, []
        self.p = subprocess.Popen(["pkexec", str(HELFER), benutzer], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def _bis(self, ziel):
        for z in self.p.stdout:
            t = z.split()
            if t[:1] == [ziel]:
                return
            if t[:1] == ["@@host"]:
                self.host.append(" ".join(t[1:]))
            elif t[:1] == ["@@port"]:
                self.port = int(t[1])
            elif t[:1] == ["@@fehler"]:
                raise koppeln.Fehler(tr(self.FEHLER.get(t[1], "Das hat nicht geklappt.")))
        raise koppeln.Fehler(tr("Ohne Administratorrechte geht es nicht.") if self.p.wait() in (126, 127) else tr("Das hat nicht geklappt."))

    def bereit(self):
        self._bis("@@bereit")
        return self

    def eintragen(self, schluessel, _name):
        self.p.stdin.write(schluessel + "\n")
        self.p.stdin.flush()
        self._bis("@@fertig")
        return {"benutzer": self.benutzer, "ssh_port": self.port, "hostschluessel": self.host}

    def beenden(self):
        try:
            self.p.stdin.close()        # Das Skript räumt dann selbst auf
        except OSError:
            pass
        threading.Thread(target=self.p.wait, daemon=True).start()


class Betreutdialog(Adw.Dialog):
    def __init__(self, demo=False):
        super().__init__(title=tr("Diesen PC betreuen lassen"), content_width=460, content_height=560)
        self.demo, self.helfer, self.angebot, self.anzeige, self.uhr, self.zu = demo, None, None, None, 0, False
        self.konten = ["familie"] if demo else verwalter()
        self.connect("closed", lambda _d: self._aufraeumen(True))
        self._anfang()

    def _status(self, symbol, titel, inhalt, kind=None):
        s = Adw.StatusPage(icon_name=symbol, title=titel, description=GLib.markup_escape_text(inhalt), child=kind)
        s.add_css_class("compact")
        a = Adw.ToolbarView(content=s)
        a.add_top_bar(Adw.HeaderBar())
        self.set_child(a)

    def _anfang(self, fehler=""):
        if not self.konten:
            self._status("dialog-warning-symbolic", tr("Kein Administratorkonto"),
                         tr("Auf diesem PC hat kein Konto Administratorrechte. Leg in den Systemeinstellungen unter „Benutzer“ zuerst eins an."))
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        if fehler:
            box.append(text(fehler, "error", wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER, xalign=.5))
        wahl = Adw.ComboRow(title=tr("Verwalten über das Konto"), model=Gtk.StringList.new(self.konten))
        if len(self.konten) > 1:
            liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
            liste.append(wahl)
            box.append(liste)
        titel, knopf, inhalt = self._erklaerung()
        box.append(_knopf(knopf, lambda: self._vorbereiten(self.konten[wahl.get_selected()])))
        self._status("system-users-symbolic", titel, inhalt, box)

    def _erklaerung(self):
        return tr("Diesen PC betreuen lassen"), tr("Code anzeigen"), tr(
            "Wer den Code eingibt, kann diesen PC danach aus der Ferne pflegen: Updates, Software, Neustart und Sicherungen. "
            "Gib ihn also nur jemandem, dem du vertraust.")

    def _vorbereiten(self, konto):
        self._status("system-users-symbolic", tr("Einen Moment …"), tr("Gleich fragt der PC nach dem Passwort eines Administrators."),
                     Adw.Spinner(height_request=32))
        if self.demo:
            GLib.timeout_add(800, lambda: self._bereit(None, None) and False)
            return
        try:
            self.helfer = Helfer(konto)
        except OSError:
            self._anfang(tr("Das hat nicht geklappt."))
            return
        im_hintergrund(self.helfer.bereit, self._bereit)

    def _bereit(self, _helfer, fehler):
        if self.zu:
            return
        if fehler:
            self._aufraeumen()
            self._anfang(str(fehler))
            return
        # Ohne Helfer (Demo) horcht niemand, der Code ist dann nur zum Ansehen da.
        if not self.demo:
            self.angebot = koppeln.Angebot(self.helfer.eintragen, lambda was: GLib.idle_add(lambda: self._gemeldet(was) and False))
            self.anzeige = Anzeige(GLib.get_host_name(), self.angebot.port)
        self._code_zeigen()

    def _code_zeigen(self, hinweis=""):
        self.bis = time.monotonic() + koppeln.GUELTIG
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        code = koppeln.schoen(self.angebot.code if self.angebot else "TUX2TUX2")
        box.append(Gtk.Label(label=code, css_classes=["koppelcode"], selectable=True))
        self.rest = text("", "dim-label", xalign=.5)
        box.append(self.rest)
        self.hinweis = text(hinweis, "error", wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER, xalign=.5, visible=bool(hinweis))
        box.append(self.hinweis)
        liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        for titel, wert in ((tr("Dieser PC heißt"), GLib.get_host_name()), (tr("Adresse, falls er nicht gefunden wird"), self._adresse())):
            liste.append(Adw.ActionRow(title=titel, subtitle=GLib.markup_escape_text(wert), css_classes=["property"], subtitle_selectable=True))
        box.append(liste)
        self._status("", tr("Dein Code"), tr("Tipp ihn am anderen PC in FamilyTux unter „PC hinzufügen“ ein. Lass dieses Fenster so lange offen."), box)
        self._ticken()
        if not self.uhr:
            self.uhr = GLib.timeout_add(1000, self._ticken)

    def _adresse(self):
        ip = "192.168.1.23" if self.demo else eigene_ip()
        return ip if not self.angebot or self.angebot.port == koppeln.PORT else f"{ip}:{self.angebot.port}"

    def _ticken(self):
        rest = int(self.bis - time.monotonic())
        if rest <= 0:
            if self.angebot:
                self.angebot.erneuern()
            self._code_zeigen()
            return True
        self.rest.set_label(tr("Gilt noch {} Minuten").format(f"{rest // 60}:{rest % 60:02d}"))
        return True

    def _gemeldet(self, was):
        if self.zu:
            return
        if was == "falsch":
            self.hinweis.set_label(tr("Gerade hat jemand einen falschen Code eingegeben."))
            self.hinweis.set_visible(True)
        elif was == "verbraucht":
            self.angebot.erneuern()
            self._code_zeigen(tr("Der Code wurde zu oft falsch eingegeben. Das hier ist ein neuer."))
        elif was == "gekoppelt":
            self._aufraeumen()
            self._status("object-select-symbolic", tr("Verbunden"), tr("Dieser PC wird jetzt betreut. FamilyTux kannst du hier schließen."),
                         _knopf(tr("Fertig"), self.close))
        else:
            self._aufraeumen()
            self._anfang(str(was))

    def _aufraeumen(self, zu=False):
        self.zu = self.zu or zu
        if self.uhr:
            GLib.source_remove(self.uhr)
        for x in (self.anzeige, self.angebot, self.helfer):
            if x:
                x.beenden()
        self.uhr, self.anzeige, self.angebot, self.helfer = 0, None, None, None


def eigene_ip():
    """Die IP, mit der dieser PC im Heimnetz unterwegs ist. Dafür wird nichts gesendet."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return tr("kein Netz")
