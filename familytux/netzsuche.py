"""PCs im Heimnetz finden, die gerade einen Code anzeigen. Das macht Avahi, der Suchdienst des Systems."""
import secrets

from gi.repository import Gio, GLib

from .angebot import PORT

ART = "_familytux._tcp"
AVAHI = "org.freedesktop.Avahi"
SERVER = (AVAHI, "/", AVAHI + ".Server")


def _bus():
    return Gio.bus_get_sync(Gio.BusType.SYSTEM, None)


class Anzeige:
    """Macht diesen PC im Heimnetz sichtbar, bis beenden() kommt."""
    def __init__(self, name, port, einladung=""):
        """einladung: kennzahl() der Einladung, mit der dieser PC sich meldet"""
        zusatz = [f"einladung={einladung}".encode()] if einladung else []
        self.gruppe = None
        try:
            self.bus = _bus()
            self.gruppe, = self.bus.call_sync(*SERVER, "EntryGroupNew", None, None, 0, 3000, None).unpack()
            neu = f"{name} {secrets.token_hex(2)}"
            # Der Name kann im Netz schon vergeben sein. Mit Einladung immer ein neuer, sonst übersieht Avahi eine zweite Anmeldung kurz nach der ersten.
            for n in (neu,) if einladung else (name, neu):
                try:
                    self._rufen("AddService", GLib.Variant("(iiussssqaay)", (-1, -1, 0, n, ART, "", "", port, zusatz)))
                    break
                except GLib.Error:
                    continue
            self._rufen("Commit")
        except GLib.Error:
            self.gruppe = None      # ohne Avahi bleibt die Adresse zum Abtippen

    def _rufen(self, was, werte=None):
        self.bus.call_sync(AVAHI, self.gruppe, AVAHI + ".EntryGroup", was, werte, None, 0, 3000, None)

    def beenden(self):
        if self.gruppe:
            try:
                self._rufen("Free")
            except GLib.Error:
                pass
            self.gruppe = None


class Suche:
    """gefunden(name, host, ip, port) und weg(name) kommen im Hauptprogramm an.

    Eingeladene PCs meldet nur eingeladen(kennzahl, host, ip, port), sie zeigen ja keinen Code.
    """
    def __init__(self, gefunden, weg, eingeladen=lambda *_: None):
        self.eingeladen = eingeladen
        self.gefunden, self.weg, self.pfad, self.abo, self.frueh = gefunden, weg, None, 0, []
        try:
            self.bus = _bus()
            # Erst abonnieren: Avahi meldet die ersten Funde, noch bevor es den Pfad der Suche nennt.
            self.abo = self.bus.signal_subscribe(AVAHI, AVAHI + ".ServiceBrowser", None, None, None, 0, self._signal)
            self.bus.call(*SERVER, "ServiceBrowserNew", GLib.Variant("(iissu)", (-1, 0, ART, "local", 0)), None, 0, 3000, None, self._offen)
        except GLib.Error:
            pass

    def _offen(self, bus, r):
        try:
            self.pfad, = bus.call_finish(r).unpack()
        except GLib.Error:
            return
        for a in self.frueh:
            self._signal(*a)
        self.frueh = []

    def _signal(self, bus, wer, pfad, schnitt, name, werte, *_):
        if self.pfad is None:
            self.frueh.append((bus, wer, pfad, schnitt, name, werte))
        elif pfad == self.pfad and name == "ItemNew":
            karte, ip, n, art, wo, _f = werte.unpack()
            bus.call(*SERVER, "ResolveService", GLib.Variant("(iisssiu)", (karte, ip, n, art, wo, 0, 0)), None, 0, 6000, None, self._geloest)
        elif pfad == self.pfad and name == "ItemRemove":
            self.weg(werte.unpack()[2])

    def _geloest(self, bus, r):
        try:
            w = bus.call_finish(r).unpack()
        except GLib.Error:
            return
        if self.abo:
            zusatz = [bytes(z).decode(errors="replace").partition("=") for z in w[9]]
            kennung = next((wert for name, _, wert in zusatz if name == "einladung"), "")
            if kennung:
                self.eingeladen(kennung, w[5], w[7], w[8])
            else:
                self.gefunden(w[2], w[5], w[7], w[8])

    def beenden(self):
        if self.abo:
            self.bus.signal_unsubscribe(self.abo)
            self.abo = 0
        if self.pfad:
            self.bus.call(AVAHI, self.pfad, AVAHI + ".ServiceBrowser", "Free", None, None, 0, 3000, None, None)


def adresse_lesen(eingabe):
    """„192.168.1.20“ oder „192.168.1.20:4711“ als (Adresse, Port)"""
    a, _, p = eingabe.strip().partition(":")
    return a, int(p) if p.isdecimal() and 0 < int(p) < 65536 else PORT
