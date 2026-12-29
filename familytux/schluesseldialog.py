"""Die Fenster zur Passphrase des Schlüssels. Was dabei passiert, steht in tresor.py."""
from gi.repository import Adw

from .i18n import tr
from .nebenbei import im_hintergrund
from .sicherungsseite import _dialog, _warnen, passwort_laden, passwort_merken, passwort_vergessen

ZWECK = "schluessel"
MINDESTENS = 6      # ssh-keygen selbst verlangt fünf


def _merken(fenster, wort, an):
    """Im Hintergrund aufrufen: Der Schlüsselbund kann selbst nach seinem Passwort fragen."""
    if not an:
        passwort_vergessen(ZWECK)
        return ""
    return "" if passwort_merken(wort, ZWECK) else tr("Die Passphrase ließ sich nicht im Schlüsselbund speichern.")


def _merkzeile(an):
    return Adw.SwitchRow(title=tr("Im Schlüsselbund merken"), subtitle=tr("Dann fragt FamilyTux nicht jedes Mal nach"), active=an)


def _feld(titel):
    return Adw.PasswordEntryRow(title=titel, activates_default=True)


def _arbeiten(d, arbeit, fertig):
    """Sperrt den Dialog, solange arbeit() läuft. Bei einem Fehler bleibt er offen und zeigt ihn."""
    d.ok.set_sensitive(False)
    d.set_can_close(False)

    def ende(r, fehler):
        d.ok.set_sensitive(True)
        d.set_can_close(True)
        if fehler:
            _warnen(d, str(fehler))
        else:
            d.close()
            fertig(r)
    im_hintergrund(arbeit, ende)


def schuetzen(fenster):
    """Passphrase setzen, ändern oder wieder entfernen, je nachdem, ob es schon eine gibt."""
    tresor = None if fenster.ssh.demo else fenster.ssh.tresor
    schon = bool(tresor and tresor.geschuetzt())
    seite = Adw.PreferencesPage()
    g = Adw.PreferencesGroup(description=tr("Mit diesem Schlüssel öffnet FamilyTux alle gekoppelten PCs. Eine Passphrase schützt ihn, falls jemand die Datei kopiert.") + "\n\n" + (
        tr("Dein Schlüssel ist geschützt. Hier änderst du die Passphrase.") if schon else
        tr("Schreib sie dir auf. Vergisst du sie, musst du alle PCs neu koppeln.")) + "\n\n" +
        tr("Mindestens {} Zeichen. Empfehlung: drei oder vier zufällige Wörter. Das ist leicht zu merken und schwer zu erraten.").format(MINDESTENS))
    alt = _feld(tr("Bisherige Passphrase"))
    neu, noch = _feld(tr("Neue Passphrase") if schon else tr("Passphrase")), _feld(tr("Wiederholen"))
    merken = _merkzeile(True)
    for z in ([alt] if schon else []) + [neu, noch, merken]:
        g.add(z)
    seite.add(g)

    def umstellen(wort, an, meldung):
        def arbeit():
            tresor.umschluesseln(alt.get_text(), wort)
            return _merken(fenster, wort, an)

        def fertig(hinweis):
            fenster.melden(hinweis or meldung)
            fenster.alle_auffrischen_nach_schluessel()
        _arbeiten(d, arbeit, fertig)

    def frei():
        if tresor is None:
            d.close()
            fenster.melden(tr("In der Demo gibt es keinen Schlüssel."))
        return tresor is not None

    def fertig():
        w = neu.get_text()
        if schon and not alt.get_text():
            _warnen(d, tr("Bitte zuerst die bisherige Passphrase eingeben."))
        elif len(w) < MINDESTENS:
            _warnen(d, tr("Bitte mindestens {} Zeichen verwenden.").format(MINDESTENS))
        elif w != noch.get_text():
            _warnen(d, tr("Die beiden Eingaben sind verschieden."))
        elif frei():
            _warnen(d, "")
            umstellen(w, merken.get_active(), tr("Die Passphrase ist geändert.") if schon else tr("Dein Schlüssel ist jetzt geschützt."))
        return False

    def ohne(_z):
        if not alt.get_text():
            _warnen(d, tr("Bitte zuerst die bisherige Passphrase eingeben."))
        else:
            _warnen(d, "")
            umstellen("", False, tr("Dein Schlüssel hat keine Passphrase mehr."))
    d = _dialog(tr("Schlüssel schützen"), seite, tr("Ändern") if schon else tr("Schützen"), fertig)
    if schon:
        g = Adw.PreferencesGroup()
        weg = Adw.ButtonRow(title=tr("Schutz entfernen"))
        weg.add_css_class("destructive-action")
        weg.connect("activated", ohne)
        g.add(weg)
        seite.add(g)
    d.set_content_height(620 if schon else 500)
    d.present(fenster)


def entsperren(fenster, dann=lambda: None):
    """Fragt nach der Passphrase, wenn sie nicht im Schlüsselbund liegt oder dort nicht mehr stimmt."""
    tresor = fenster.ssh.tresor
    seite = Adw.PreferencesPage()
    g = Adw.PreferencesGroup(description=tr("Gib die Passphrase ein, mit der du den Schlüssel zu deinen PCs geschützt hast. Vorher kommt FamilyTux nicht an sie heran."))
    feld, merken = _feld(tr("Passphrase")), _merkzeile(False)
    g.add(feld)
    g.add(merken)
    seite.add(g)

    def fertig():
        w, an = feld.get_text(), merken.get_active()
        if w:
            def arbeit():
                tresor.oeffnen(w)
                return _merken(fenster, w, True) if an else ""

            def offen(hinweis):
                if hinweis:
                    fenster.melden(hinweis)
                dann()
            _warnen(d, "")
            _arbeiten(d, arbeit, offen)
        return False
    d = _dialog(tr("Schlüssel entsperren"), seite, tr("Entsperren"), fertig)
    d.set_content_height(340)
    d.connect("map", lambda _d: feld.grab_focus() and None)
    d.present(fenster)
    return d


def von_selbst(tresor):
    """Im Hintergrund: mit der Passphrase aus dem Schlüsselbund öffnen. True, wenn der Schlüssel danach offen ist"""
    try:
        wort = passwort_laden(ZWECK)
        if wort:
            tresor.oeffnen(wort)
    finally:
        tresor.versucht()
    return not tresor.zu()
