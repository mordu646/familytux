"""Das Fenster auf einem PC, der betreut wird: klein, hell und mit Erklärungen statt der ganzen Verwaltung.

Kinder sehen stattdessen kindfenster.py, die Erklärungen darunter kommen auch dort von hier.
"""
from gi.repository import Adw, GLib, Gtk

from .bausteine import pille, text
from .betreutdialog import Betreutdialog, Eingeladen, eingeladen
from .i18n import tr
from .kind import betreut, steuerregel


def hell():
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)


def orange():
    """So sieht das Zeichen aus, das GNOME während eines Blicks oben rechts zeigt."""
    zeichen = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER, css_classes=["blickzeichen"])
    for bild in ("screen-shared-symbolic", "media-playback-stop-symbolic"):
        zeichen.append(Gtk.Image(icon_name=bild))
    return zeichen


def _steuern(stufe):
    """Was gilt, wenn jemand Maus und Tastatur übernimmt, siehe steuern.py"""
    return {"klein": tr("Das geht sofort los, ohne vorher zu fragen. Oben steht dabei immer ein Hinweis, und gleich bist du wieder dran."),
            "teenie": tr("Vorher wirst du gefragt. Zweimal am Tag kannst du ablehnen oder auf „Beenden“ klicken, beim dritten Mal geht es trotzdem los. Oben steht dabei immer ein Hinweis.")}.get(
        stufe, tr("Vorher wirst du gefragt, und ohne dein Ja passiert nichts. Oben steht dabei immer ein Hinweis, und mit „Beenden“ ist sofort Schluss."))


def _anruf(stufe):
    """Was gilt, wenn hier jemand anruft"""
    return {"klein": tr("Dann geht ein großes Fenster auf, und du siehst und hörst, wer anruft."),
            "teenie": tr("Dann klingelt es im ganzen Bildschirm. Zweimal am Tag kannst du ablehnen, beim dritten Mal geht der Anruf trotzdem auf.")}.get(
        stufe, tr("Dann klingelt es im ganzen Bildschirm, und du entscheidest, ob du annimmst.")) + " " + \
        tr("Deine Kamera und dein Mikrofon gehen immer erst an, wenn du auf „Annehmen“ klickst, und mit dem Ende des Anrufs wieder aus.")


def fuer_kinder(stufe=""):
    """stufe: aus kind.steuerregel, damit hier genau die Regel steht, die gilt."""
    return (
        ("help-about-symbolic", tr("Was ist das hier?"), tr("Hier siehst du, wie lange du heute noch an den Computer darfst. Der Ring wird kleiner, je mehr Zeit vorbei ist. "
                                                            "Grün heißt: noch viel Zeit. Gelb: bald ist Schluss. Rot: jetzt speichern!"), None),
        ("alarm-symbolic", tr("Ich brauche mehr Zeit"), tr("Klick auf „Noch 15 Minuten bitte“. Deine Eltern bekommen dann eine Nachricht und sagen Ja oder Nein. "
                                                           "Sind sie gerade bei dir, können sie auch ihre PIN eintippen."), None),
        ("document-save-symbolic", tr("Was passiert, wenn die Zeit um ist?"), tr("Vorher kommen Warnungen: fünf Minuten und eine Minute vor dem Ende. Speichere dann dein Spiel oder dein Bild. "
                                                                                 "Danach meldet dich der Computer ab. Morgen hast du wieder neue Zeit."), None),
        ("screen-shared-symbolic", tr("Schaut mir jemand zu?"), tr("Nur wenn du oben rechts dieses orange Zeichen siehst. Dann schaut jemand kurz auf deinen Bildschirm, zum Beispiel um dir zu helfen. "
                                                                   "Klickst du darauf, ist der Blick vorbei."), orange),
        ("input-mouse-symbolic", tr("Die Maus bewegt sich von allein"), tr("Dann hilft dir gerade jemand aus deiner Familie von einem anderen Computer aus.") + " " + _steuern(stufe), None),
        ("call-start-symbolic", tr("Wie rufe ich meine Eltern an?"), tr("Klick auf „Eltern anrufen“. Dann klingelt es auf ihrem Computer. Wenn sie annehmen, könnt ihr euch sehen und hören."), None),
        ("call-incoming-symbolic", tr("Was passiert, wenn mich jemand anruft?"), _anruf(stufe), None),
        ("system-software-install-symbolic", tr("Ich möchte ein neues Programm"), tr("Frag deine Eltern. Sie können es von ihrem Computer aus für dich installieren, du musst nichts tun."), None),
        ("dialog-question-symbolic", tr("Etwas klappt nicht"), tr("Du kannst hier nichts kaputt machen. Hol deine Eltern oder starte den Computer einmal neu."), None))


def fuer_grosse(stufe=""):
    return (
        ("help-about-symbolic", tr("Was heißt das?"), tr("Jemand aus der Familie hält diesen PC von seinem eigenen aus in Ordnung: Updates, Programme, Aufräumen und auf Wunsch die Bildschirmzeit eines Kindes. "
                                                         "Du musst dafür nichts tun und kannst den PC benutzen wie immer."), None),
        ("screen-shared-symbolic", tr("Schaut mir jemand zu?"), tr("Nur wenn oben rechts dieses orange Zeichen steht. Dann ist dein Bildschirm auf dem anderen PC zu sehen, zum Beispiel wenn du Hilfe brauchst. "
                                                                   "Ein Klick darauf beendet das sofort."), orange),
        ("input-mouse-symbolic", tr("Kann jemand meinen PC steuern?"), tr("Ja, jemand aus deiner Familie, zum Beispiel um dir zu helfen.") + " " + _steuern(stufe), None),
        ("call-start-symbolic", tr("Was passiert bei einem Videoanruf?"), _anruf(stufe), None),
        ("alarm-symbolic", tr("Für wen gilt die Bildschirmzeit?"), tr("Nur für das Konto des Kindes. Dein eigenes Konto hat keine Zeitgrenze. Meldet sich das Kind an, sieht es hier seine Restzeit."), None),
        ("software-update-available-symbolic", tr("Updates und neue Programme"), tr("Die kommen vom anderen PC aus. Selbst installieren kannst du trotzdem, mit dem Passwort eines Administrators."), None),
        ("channel-secure-symbolic", tr("Was hat sich auf diesem PC geändert?"), tr("Der Fernzugang (SSH) ist an, und es gibt ein eigenes Konto namens „familytux“. Es steht nicht im Anmeldebildschirm und hat kein Passwort, "
                                                                                   "nur der Schlüssel des anderen PCs passt."), None),
        ("application-exit-symbolic", tr("Wie beende ich die Betreuung?"), tr("Am anderen PC in FamilyTux die Seite dieses PCs öffnen, ihn dort entfernen und „Entkoppeln“ wählen. "
                                                                              "Dabei verschwinden Konto, Schlüssel und dieses Programm von diesem PC, deine Dateien bleiben."), None))


def erklaerungen(titel, eintraege):
    """Eine Liste zum Aufklappen. Es ist immer nur eine Antwort offen, sonst wird es unübersichtlich."""
    g, zeilen = Adw.PreferencesGroup(title=titel), []

    def auf(zeile, _p):
        if zeile.get_expanded():
            for z in zeilen:
                if z is not zeile:
                    z.set_expanded(False)
    for symbol, frage, antwort, bild in eintraege:
        z = Adw.ExpanderRow(title=frage)
        z.add_prefix(Gtk.Image(icon_name=symbol))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        box.append(text(antwort, wrap=True, ellipsize=0))
        if bild:
            box.append(bild())
        z.add_row(Gtk.ListBoxRow(child=box, activatable=False, selectable=False))
        z.connect("notify::expanded", auf)
        zeilen.append(z)
        g.add(z)
    return g


class Betreutfenster(Adw.ApplicationWindow):
    def __init__(self, app, demo=False, verwaltung=None):
        """verwaltung() öffnet das große Fenster, falls jemand von hier aus selbst PCs betreuen will."""
        super().__init__(application=app, title="FamilyTux", default_width=460, default_height=640)
        self.set_size_request(320, 420)
        self.demo, self.verwaltung = demo, verwaltung
        hell()
        self.ansicht = Adw.ToolbarView()
        self.ansicht.add_top_bar(Adw.HeaderBar())
        self.set_content(self.ansicht)
        self.zeigen()

    def zeigen(self):
        e = None if self.demo or betreut() else eingeladen()
        regel = {} if self.demo else steuerregel()      # mit Konto gilt sie nur für das Kind, hier sitzt dann jemand anderes
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=6, margin_bottom=24, margin_start=18, margin_end=18)
        box.append(Gtk.Image(icon_name="bid.mordulab.FamilyTux", pixel_size=96))
        if e:
            titel, lage = tr("„{}“ möchte diesen PC betreuen").format(e["von"]), tr("Beide PCs müssen dafür im selben Netz sein, und am anderen muss FamilyTux offen sein.")
        elif not self.demo and not betreut():
            titel, lage = tr("Dieser PC wird noch nicht betreut"), tr("Wer ihn betreuen will, braucht FamilyTux auf seinem eigenen PC und den Code von hier. Mit einer Einladung geht es ohne Code.")
        else:
            titel, lage = tr("Dieser PC wird betreut"), tr("Alles ist eingerichtet. Du kannst dieses Fenster schließen.")
        box.append(text(titel, "title-2", xalign=.5, wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER))
        box.append(text(lage, "dim-label", xalign=.5, wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER))
        if e or not self.demo and not betreut():
            k = pille(tr("Koppeln …") if e else tr("Diesen PC betreuen lassen"), lambda: self._koppeln(e))
            box.append(k)
        box.append(erklaerungen(tr("Gut zu wissen"), fuer_grosse("" if regel.get("konto") else regel.get("stufe", ""))))
        if self.verwaltung:
            k = Gtk.Button(label=tr("Von hier aus andere PCs betreuen …"), css_classes=["flat"], halign=Gtk.Align.CENTER)
            k.connect("clicked", lambda _k: self.verwaltung(self))
            box.append(k)
        self.ansicht.set_content(Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=520), hscrollbar_policy=Gtk.PolicyType.NEVER))

    def _koppeln(self, e):
        d = Eingeladen(e) if e else Betreutdialog()
        d.connect("closed", lambda _d: GLib.idle_add(lambda: self.zeigen() and False))
        d.present(self)
