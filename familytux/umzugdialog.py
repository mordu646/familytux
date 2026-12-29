"""Das Fenster „FamilyTux sichern und umziehen“. Was dabei passiert, steht in umzug.py."""
import time

from gi.repository import Adw, GLib, Gtk, Pango

from . import umzug
from .bausteine import text
from .i18n import merken, tr, wert
from .nebenbei import im_hintergrund
from .sicherung import MINDESTLAENGE, Lauf
from .sicherungsseite import Fortschritt, _dialog, _wann, _warnen


class Umzugdialog(Adw.Dialog):
    def __init__(self, fenster):
        super().__init__(title=tr("FamilyTux sichern und umziehen"), content_width=460)
        self.fenster = fenster
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=6, margin_bottom=24, margin_start=18, margin_end=18)
        box.append(text(tr("Geht dieser PC kaputt oder bekommst du einen neuen, holst du damit alles zurück, ohne die anderen PCs neu zu koppeln: "
                           "Geräte, Regeln, Einstellungen, das Protokoll und den Schlüssel zu deinen PCs."), wrap=True, ellipsize=Pango.EllipsizeMode.NONE))
        liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], valign=Gtk.Align.START)
        for symbol, titel, unter, tun in (("document-save-symbolic", tr("Sicherung speichern …"), self._stand(), self.speichern),
                                          ("document-revert-symbolic", tr("Sicherung zurückholen …"), tr("Auf einem neuen PC oder nach einer Neuinstallation"), self.holen)):
            z = Adw.ActionRow(title=titel, subtitle=unter, activatable=True, use_markup=False)
            z.add_prefix(Gtk.Image(icon_name=symbol))
            z.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            z.connect("activated", lambda _z, tun=tun: self._los(tun))
            liste.append(z)
        box.append(liste)
        box.append(text(tr("Leg die Datei nicht nur auf diesen PC, sondern zum Beispiel auf einen USB-Stick."), "dim-label", "caption", wrap=True, ellipsize=Pango.EllipsizeMode.NONE))
        ansicht = Adw.ToolbarView(content=box)
        ansicht.add_top_bar(Adw.HeaderBar())
        self.set_child(ansicht)

    def _pcs(self):
        return [b.server for b in self.fenster.beobachter]

    def _stand(self):
        alt = wert("selbst_gesichert")
        if not isinstance(alt, dict) or not isinstance(alt.get("wann"), (int, float)):
            return tr("Noch nie gesichert")
        t = tr("Zuletzt am {}").format(_wann(alt["wann"]))
        return t if alt.get("pcs") == umzug.kennungen(self._pcs()) else t + " · " + tr("seitdem hat sich die Geräteliste geändert")

    def _los(self, tun):
        f = self.fenster
        if f.ssh.demo:
            f.melden(tr("In der Demo gibt es nichts zu sichern."))
        elif self._frei():
            self.close()
            tun()

    def _frei(self):
        f = self.fenster
        if f.laeufe or f.sammellaeufe or any(b.schreibt or b.vorgang for b in f.beobachter):
            f.melden(tr("Bitte warten, bis der laufende Vorgang fertig ist."))
            return False
        return True

    def zurueckholen(self):
        """Ohne Umweg über die Auswahl, für die leere Startseite."""
        self._los(self.holen)

    # --- Speichern ---
    def speichern(self):
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr("Wer diese Datei und das Passwort hat, kommt mit Administratorrechten auf alle deine PCs. Nimm ein gutes Passwort und schreib es dir auf, "
                                                "denn ohne es ist die Datei wertlos. Es darf dasselbe sein wie bei deinen anderen Sicherungen."))
        eins, zwei = Adw.PasswordEntryRow(title=tr("Passwort"), activates_default=True), Adw.PasswordEntryRow(title=tr("Passwort wiederholen"), activates_default=True)
        g.add(eins)
        g.add(zwei)
        seite.add(g)

        def fertig():
            w = eins.get_text()
            if len(w) < MINDESTLAENGE:
                _warnen(d, tr("Bitte mindestens {} Zeichen verwenden.").format(MINDESTLAENGE))
            elif w != zwei.get_text():
                _warnen(d, tr("Die beiden Eingaben sind verschieden."))
            else:
                self._wohin(w)
                return True
            return False
        d = _dialog(tr("Passwort für die Sicherung"), seite, tr("Weiter"), fertig)
        d.set_content_height(400)       # auch mit einer Warnung oben ganz zu sehen
        d.present(self.fenster)

    def _wohin(self, passwort):
        def gewaehlt(dialog, ergebnis):
            try:
                pfad = dialog.save_finish(ergebnis).get_path()
            except GLib.Error:
                return              # abgebrochen
            if pfad:
                self.schreiben(pfad, passwort)
            else:
                self.fenster.melden(tr("Dieser Ort ist nicht als Ordner eingebunden."))
        Gtk.FileDialog(initial_name=umzug.dateiname()).save(self.fenster, None, gewaehlt)

    def schreiben(self, pfad, passwort):
        liste = self._pcs()

        def fertig(_r, fehler):
            if fehler:
                self.fenster.melden(tr("Nicht gesichert: {}").format(fehler))
            else:
                merken(selbst_gesichert={"wann": int(time.time()), "pcs": umzug.kennungen(liste)})
                self.fenster.melden(tr("FamilyTux ist gesichert und geprüft."))
        self._arbeiten(tr("FamilyTux sichern"), lambda lauf: umzug.schreiben(umzug.sammeln(liste), passwort, pfad, lauf), fertig)

    def _arbeiten(self, titel, tun, fertig):
        lauf = Lauf()
        f = Fortschritt(titel, lauf)
        f.present(self.fenster)

        def ende(r, fehler):
            f.schluss()
            if getattr(fehler, "art", "") != "abbruch":
                fertig(r, fehler)
        im_hintergrund(lambda: tun(lauf), ende)

    # --- Zurückholen ---
    def holen(self):
        def gewaehlt(dialog, ergebnis):
            try:
                pfad = dialog.open_finish(ergebnis).get_path()
            except GLib.Error:
                return
            if pfad:
                self.passwort_fragen(pfad)
        Gtk.FileDialog().open(self.fenster, None, gewaehlt)

    def passwort_fragen(self, pfad, meldung=""):
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr("Mit welchem Passwort hast du FamilyTux gesichert?"))
        feld = Adw.PasswordEntryRow(title=tr("Passwort"), activates_default=True)
        g.add(feld)
        seite.add(g)

        def fertig():
            if not feld.get_text():
                return False
            self.oeffnen(pfad, feld.get_text())
            return True
        d = _dialog(tr("Sicherung zurückholen"), seite, tr("Weiter"), fertig)
        d.set_content_height(280)
        if meldung:
            _warnen(d, meldung)
        d.present(self.fenster)

    def oeffnen(self, pfad, passwort):
        def fertig(inhalt, fehler):
            if getattr(fehler, "art", "") == "passwort":
                self.passwort_fragen(pfad, str(fehler))
            elif fehler:
                self.fenster.melden(str(fehler))
            else:
                self._bestaetigen(inhalt)
        self._arbeiten(tr("Sicherung zurückholen"), lambda lauf: umzug.lesen(pfad, passwort, lauf), fertig)

    def _bestaetigen(self, inhalt):
        liste, hier = umzug.pcs(inhalt), self._pcs()
        t = tr("Darin sind: {}.").format(", ".join(s.name for s in liste)) if liste else tr("In der Sicherung waren keine PCs.")
        if hier:
            t += "\n\n" + tr("Hier eingetragen sind gerade {}. Sie werden durch die aus der Sicherung ersetzt, und das Bisherige wird in einem eigenen Ordner aufgehoben.").format(", ".join(s.name for s in hier))
        t += "\n\n" + tr("FamilyTux startet danach neu.")
        self.fenster._fragen(tr("FamilyTux von hier aus weiterführen?"), t, tr("Zurückholen"), lambda: self._frei() and self.fenster.get_application().umziehen(inhalt), bool(hier))
