"""Der PC, der betreut werden soll: mit Code oder mit einer Einladung koppeln."""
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

from . import angebot, zusage
from .bausteine import pille, text
from .i18n import tr
from .nebenbei import im_hintergrund
from .netzsuche import Anzeige

HELFER = Path(__file__).resolve().parent / "einrichten.sh"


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
            if pwd.getpwnam(n).pw_uid >= 1000 and re.fullmatch(angebot.BENUTZER, n):
                da.append(n)
        except KeyError:
            pass
    ich = pwd.getpwuid(os.getuid()).pw_name
    return sorted(da, key=lambda n: n != ich)


class Helfer:
    """Das Skript, das als root läuft. Das Passwortfenster dafür zeigt der Desktop."""
    BENUTZER = "familytux"
    FEHLER = {"vergeben": "Auf diesem PC gibt es schon ein anderes Konto oder einen Ordner mit dem Namen familytux.", "sudo": "Auf diesem PC fehlt das Programm sudo.",
              "konto": "Das Konto für FamilyTux ließ sich nicht anlegen.", "laden": "Der SSH-Dienst ließ sich nicht installieren.",
              "dienst": "Der SSH-Dienst ließ sich nicht starten.", "schluessel": "Der Schlüssel ließ sich nicht eintragen."}

    def __init__(self):
        self.benutzer, self.port, self.host = self.BENUTZER, 22, []
        self.p = subprocess.Popen(["pkexec", str(HELFER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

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
                raise angebot.Fehler(tr(self.FEHLER.get(t[1], "Das hat nicht geklappt.")))
        raise angebot.Fehler(tr("Ohne Administratorrechte geht es nicht.") if self.p.wait() in (126, 127) else tr("Das hat nicht geklappt."))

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
        self.connect("closed", lambda _d: self._aufraeumen(True))
        self._anfang()

    def _status(self, symbol, titel, inhalt, kind=None):
        s = Adw.StatusPage(icon_name=symbol, title=titel, description=GLib.markup_escape_text(inhalt), child=kind)
        s.add_css_class("compact")
        a = Adw.ToolbarView(content=s)
        a.add_top_bar(Adw.HeaderBar())
        self.set_child(a)

    def _anfang(self, fehler=""):
        if not self.demo and not verwalter():
            self._status("dialog-warning-symbolic", tr("Kein Administratorkonto"),
                         tr("Auf diesem PC hat kein Konto Administratorrechte. Leg in den Systemeinstellungen unter „Benutzer“ zuerst eins an."))
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        if fehler:
            box.append(text(fehler, "error", wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER, xalign=.5))
        titel, knopf, inhalt = self._erklaerung()
        box.append(pille(knopf, self._vorbereiten))
        self._status("system-users-symbolic", titel, inhalt, box)

    def _erklaerung(self):
        return tr("Diesen PC betreuen lassen"), tr("Code anzeigen"), tr(
            "Wer den Code eingibt, kann diesen PC danach aus der Ferne pflegen: Updates, Software, Neustart und Sicherungen. "
            "Gib ihn also nur jemandem, dem du vertraust.")

    def _vorbereiten(self):
        self._status("system-users-symbolic", tr("Einen Moment …"), tr("Gleich fragt der PC nach dem Passwort eines Administrators."),
                     Adw.Spinner(height_request=32))
        if self.demo:
            GLib.timeout_add(800, lambda: self._bereit(None, None) and False)
            return
        try:
            self.helfer = Helfer()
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
            self.angebot = angebot.Angebot(self.helfer.eintragen, lambda was: GLib.idle_add(lambda: self._gemeldet(was) and False))
            self.anzeige = Anzeige(GLib.get_host_name(), self.angebot.port)
        self._code_zeigen()

    def _code_zeigen(self, hinweis=""):
        self.bis = time.monotonic() + angebot.GUELTIG
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        code = angebot.schoen(self.angebot.code if self.angebot else "TUX2TUX2")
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
        return ip if not self.angebot or self.angebot.port == angebot.PORT else f"{ip}:{self.angebot.port}"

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
                         pille(tr("Fertig"), self.close))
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


def eingeladen():
    """Die Einladung, mit der FamilyTux auf diesen PC kam. Die eigene zählt nicht, falls jemand die Datei am Adminplatz öffnet."""
    e = zusage.am_pc()
    return e if e and not (angebot.SCHLUESSEL.exists() and angebot.eigener_schluessel() == e["schluessel"]) else None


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
            self.angebot = zusage.Zusage(self.e, angaben, helfer.eintragen, lambda was, wert: GLib.idle_add(lambda: self._gemeldet(was, wert) and False))
            self.anzeige = Anzeige(GLib.get_host_name(), self.angebot.port, zusage.kennzahl(self.e["nummer"]))
        self._warten_zeigen()

    def _warten_zeigen(self, hinweis=""):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.append(pille(tr("Noch einmal"), self._neu_melden) if hinweis else Adw.Spinner(height_request=32))
        self._status("system-users-symbolic", tr("Nicht gekoppelt") if hinweis else tr("Suche „{}“ …").format(self.e["von"]),
                     hinweis or tr("Dort muss FamilyTux offen sein, und beide PCs müssen im selben Netz sein. Lass dieses Fenster so lange offen."), box)

    def _neu_melden(self):
        """Der Adminplatz fragt nur, wenn sich ein PC neu im Netz zeigt."""
        self.anzeige.beenden()
        self.anzeige = Anzeige(GLib.get_host_name(), self.angebot.port, zusage.kennzahl(self.e["nummer"]))
        self._warten_zeigen()

    def _gemeldet(self, was, wert):
        if self.zu:
            return
        if was == "zahl":
            self._status("", tr("Vergleiche die Zahl"), tr("Steht auf „{}“ dieselbe Zahl? Dann bestätige sie dort.").format(self.e["von"]),
                         Gtk.Label(label=zusage.schoen(wert), css_classes=["koppelcode"]))
        elif was == "abgelehnt":
            self._warten_zeigen(tr("Am Adminplatz wurde nicht bestätigt."))
        elif was == "gekoppelt":
            super()._gemeldet("gekoppelt")
        else:
            super()._gemeldet(wert)
