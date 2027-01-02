"""Das Fenster auf einem PC, der betreut wird: klein, hell und mit Erklärungen statt der ganzen Verwaltung.

Kinder sehen stattdessen kindfenster.py, die Erklärungen darunter kommen auch dort von hier.
"""
import os
import time
from pathlib import Path

from gi.repository import Adw, GLib, Gtk

from .anruf import KLINGELN, Klingel
from .bausteine import pille, text
from .briefkasten import Briefkasten
from .betreutdialog import Betreutdialog, Eingeladen, eingeladen
from .i18n import tr
from .kind import RUFEN, anrufen, anruftitel, bei, betreut, erwachsen, steuerregel
from .nebenbei import im_hintergrund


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


def _selbst_anrufen(regel):
    return tr("Wie rufe ich an?"), tr("Klick auf „{}“. Dann klingelt es auf dem anderen Computer. Sobald dort jemand annimmt, könnt ihr euch sehen und hören.").format(
        anruftitel(regel)), None


def _anruf(stufe):
    """Was gilt, wenn hier jemand anruft"""
    return {"klein": tr("Dann geht ein großes Fenster auf, und du siehst und hörst, wer anruft."),
            "teenie": tr("Dann klingelt es im ganzen Bildschirm. Zweimal am Tag kannst du ablehnen, beim dritten Mal geht der Anruf trotzdem auf.")}.get(
        stufe, tr("Dann klingelt es im ganzen Bildschirm, und du entscheidest, ob du annimmst.")) + " " + \
        tr("Deine Kamera und dein Mikrofon gehen immer erst an, wenn du auf „Annehmen“ klickst, und mit dem Ende des Anrufs wieder aus.")


def _unterwegs():
    """Der Tunnel, über den der Adminplatz diesen PC auch außerhalb des Heimnetzes erreicht, siehe tunnel.sh"""
    return Path("/sys/class/net/familytux").exists()


def fuer_kinder(regel, gesperrt=False, gemeldet=False):
    """regel: aus kind.steuerregel, damit hier genau steht, was gilt. gesperrt: Es gibt Webseiten oder Programme, die hier nicht offen sind.
    gemeldet: Der Adminplatz bekommt Bescheid, wenn etwas auffällt, siehe alarme.py."""
    stufe, wer = regel.get("stufe", ""), bei(regel)
    return (
        ("help-about-symbolic", tr("Was ist das hier?"), tr("Hier siehst du, wie lange du heute noch an den Computer darfst. Der Ring wird kleiner, je mehr Zeit vorbei ist. "
                                                            "Grün heißt: noch viel Zeit. Gelb: bald ist Schluss. Rot: jetzt speichern!"), None),
        ("alarm-symbolic", tr("Ich brauche mehr Zeit"), tr("Klick auf „Noch 15 Minuten bitte“. Dann kommt bei {} eine Frage an, und du bekommst ein Ja oder ein Nein zurück. "
                                                           "Mit der PIN geht es auch gleich hier. Die kennen nur die Erwachsenen.").format(wer), None),
        ("document-save-symbolic", tr("Was passiert, wenn die Zeit um ist?"), tr("Vorher kommen Warnungen: fünf Minuten und eine Minute vor dem Ende. Speichere dann dein Spiel oder dein Bild. "
                                                                                 "Danach meldet dich der Computer ab. Morgen hast du wieder neue Zeit."), None),
        ("screen-shared-symbolic", tr("Schaut mir jemand zu?"), tr("Nur wenn du oben rechts dieses orange Zeichen siehst. Dann schaut jemand kurz auf deinen Bildschirm, zum Beispiel um dir zu helfen. "
                                                                   "Klickst du darauf, ist der Blick vorbei."), orange),
        ("input-mouse-symbolic", tr("Die Maus bewegt sich von allein"), tr("Dann hilft dir gerade jemand aus deiner Familie von einem anderen Computer aus.") + " " + _steuern(stufe), None),
        ("call-start-symbolic", *_selbst_anrufen(regel)),
        ("call-incoming-symbolic", tr("Was passiert, wenn mich jemand anruft?"), _anruf(stufe), None),
        ("system-software-install-symbolic", tr("Ich möchte ein neues Programm"), tr("Sag {} Bescheid. Es lässt sich von dort aus für dich installieren, du musst nichts tun.").format(wer), None),
        *([("network-vpn-symbolic", tr("Geht das auch, wenn ich nicht zuhause bin?"), tr("Ja. Du bekommst auch Hilfe, wenn du mit dem Computer woanders bist. "
                                                                                         "Es gilt dasselbe wie zuhause: Schaut jemand auf deinen Bildschirm, siehst du das orange Zeichen."), None)] if _unterwegs() else []),
        *([("changes-prevent-symbolic", tr("Eine Seite oder ein Programm geht nicht auf"), tr(
            "Manches ist hier noch nicht für dich offen. Dann kommt oben eine Nachricht, und die Seite oder das Programm geht wieder zu. Du hast nichts falsch gemacht. "
            "Brauchst du es, frag bei {} nach. Dort ist zu sehen, welche gesperrte Seite oder welches gesperrte Programm du öffnen wolltest. Welche anderen Seiten du besuchst, meldet der Computer nicht.").format(wer), None)] if gesperrt else []),
        *([("dialog-information-symbolic", tr("Was erfährt {}?").format(regel["name"]) if regel.get("name") else tr("Was erfahren meine Eltern?"), tr(
            "Der Computer sagt Bescheid, wenn jemand etwas Gesperrtes immer wieder öffnet, mehrmals eine falsche PIN eingibt, ein VPN oder Tor benutzt oder den Schutz abschaltet. "
            "Bei Webseiten mit bestimmten Wörtern im Namen sagt er gleich Bescheid. Was du schreibst, was du tippst und was auf deinem Bildschirm steht, meldet er nicht. Deine Nachrichten, Bitten und Anrufe stehen dort in einer Liste."), None)] if gemeldet else []),
        ("dialog-warning-symbolic", tr("Etwas macht mir Angst"), tr("Klick auf „Ich brauche Hilfe“. Bescheid sagen ist richtig, auch wenn du etwas Verbotenes angeklickt hast. "
                                                                    "Geschickt wird nur, was du schreibst, kein Bild von deinem Bildschirm."), None),
        ("dialog-question-symbolic", tr("Etwas klappt nicht"), tr("Du kannst hier nichts kaputt machen. Sag {} Bescheid oder starte den Computer einmal neu.").format(wer), None))


def fuer_grosse(regel):
    stufe, allein = regel.get("stufe", ""), erwachsen(regel)      # allein: Hier gibt es kein Kind und keine Bildschirmzeit.
    return (
        ("help-about-symbolic", tr("Was heißt das?"), tr("Jemand hält diesen PC für dich von einem anderen aus in Ordnung: Updates, Programme und Aufräumen. "
                                                         "Du musst dafür nichts tun und kannst den PC benutzen wie immer."), None),
        ("screen-shared-symbolic", tr("Schaut mir jemand zu?"), tr("Nur wenn oben rechts dieses orange Zeichen steht. Dann ist dein Bildschirm auf dem anderen PC zu sehen, zum Beispiel wenn du Hilfe brauchst. "
                                                                   "Ein Klick darauf beendet das sofort."), orange),
        ("input-mouse-symbolic", tr("Kann jemand meinen PC steuern?"), tr("Ja, wer diesen PC betreut, zum Beispiel um dir zu helfen.") + " " + _steuern(stufe), None),
        ("call-start-symbolic", tr("Was passiert bei einem Videoanruf?"), _anruf(stufe), None),
        *([("call-outgoing-symbolic", *_selbst_anrufen(regel))] if allein else
          [("alarm-symbolic", tr("Für wen gilt die Bildschirmzeit?"), tr("Nur für das Konto des Kindes. Dein eigenes Konto hat keine Zeitgrenze. Meldet sich das Kind an, sieht es hier seine Restzeit."), None)]),
        ("software-update-available-symbolic", tr("Updates und neue Programme"), tr("Die kommen vom anderen PC aus. Selbst installieren kannst du trotzdem, mit dem Passwort eines Administrators."), None),
        ("channel-secure-symbolic", tr("Was hat sich auf diesem PC geändert?"), tr("Der Fernzugang (SSH) ist an, und es gibt ein eigenes Konto namens „familytux“. Es steht nicht im Anmeldebildschirm und hat kein Passwort, "
                                                                                   "nur der Schlüssel des anderen PCs passt."), None),
        *([("network-vpn-symbolic", tr("Ist dieser PC auch von unterwegs erreichbar?"), tr("Ja, für den PC, der ihn betreut, und für niemanden sonst. Dafür gibt es einen verschlüsselten Tunnel (WireGuard). "
                                                                                          "Durch ihn läuft nur FamilyTux, alles andere auf diesem PC geht seinen normalen Weg."), None)] if _unterwegs() else []),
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


class Anrufer:
    """Der Knopf, mit dem man von hier aus selbst anruft, für das Kind und für Erwachsene gleich."""
    def _anrufknopf(self):
        self.klingelt = None
        self.anruf = Gtk.Button(child=Adw.ButtonContent(icon_name="call-start-symbolic", label=anruftitel(self.regel)), css_classes=["pill"], halign=Gtk.Align.CENTER)
        self.anruf.connect("clicked", lambda _k: self.anrufen())

    def anrufen(self):
        """Klingelt am Adminplatz. Nimmt dort jemand an, öffnet sich das Fenster für den Anruf von selbst."""
        rufen = (lambda was: {"at": "demo"} if was == "start" else {}) if self.demo else anrufen
        wer = bei(self.regel)
        self.anruf.set_sensitive(False)

        def schluss(titel, inhalt):
            self.klingelt = None
            self.anruf.set_sensitive(True)
            d = Adw.AlertDialog(heading=titel, body=inhalt)
            d.add_response("ok", tr("Verstanden"))
            d.present(self)

        def gestartet(a, fehler):
            if fehler or not a:
                schluss(tr("Anrufen geht gerade nicht"), tr("Sag {} Bescheid. Vielleicht braucht FamilyTux auf dem anderen Computer ein Update.").format(wer))
                return
            klang = Klingel("phone-outgoing-calling")
            d = self.klingelt = Adw.AlertDialog(heading=tr("Es klingelt bei {} …").format(wer), body=tr(
                "Sobald dort jemand annimmt, öffnet sich ein Fenster, und deine Kamera und dein Mikrofon gehen an. Bis dahin sind sie aus."))
            d.add_response("aus", tr("Auflegen"))
            d.set_response_appearance("aus", Adw.ResponseAppearance.DESTRUCTIVE)
            lage = {"zu": False, "bis": time.monotonic() + KLINGELN}

            def zu(antwort):
                if lage["zu"]:
                    return
                lage["zu"] = True
                klang.stopp()
                d.force_close()
                self.klingelt = None
                self.anruf.set_sensitive(True)
                if antwort == "no":
                    schluss(tr("Gerade geht es nicht"), tr("Bei {} passt es gerade nicht. Versuch es später noch einmal.").format(wer))
                elif antwort == "keiner":
                    schluss(tr("Es geht niemand ran"), tr("Vielleicht ist der Computer bei {} aus. Versuch es später noch einmal.").format(wer))
                if antwort in ("aus", "keiner"):
                    im_hintergrund(lambda: rufen("stop"), lambda *_: None)

            def nachsehen():
                if lage["zu"]:
                    return False
                if time.monotonic() > lage["bis"]:
                    zu("keiner")
                    return False

                def gesehen(a, fehler):
                    if not fehler and (not a or a.get("answer")):
                        zu(a.get("answer", "yes"))      # Leer heißt: angenommen, und das Fenster für den Anruf hat übernommen.
                if not self.demo:
                    im_hintergrund(lambda: rufen(""), gesehen)
                return True
            d.connect("response", lambda *_: zu("aus"))
            d.present(self)
            GLib.timeout_add(700, nachsehen)
        im_hintergrund(lambda: rufen("start"), gestartet)


class Betreutfenster(Anrufer, Adw.ApplicationWindow):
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
        uhr = GLib.timeout_add_seconds(4, lambda: self._lage() == self.lage or self.get_visible_dialog() or self.zeigen() or True)
        self.connect("destroy", lambda _f: GLib.source_remove(uhr))

    def _lage(self):
        """Am Adminplatz lässt sich ändern, wer hier sitzt und wie man dort heißt. Dann soll es auch in einem offenen Fenster stimmen."""
        return (True, None, {}, False) if self.demo else (betreut(), None if betreut() else eingeladen(), steuerregel(), os.path.isdir(RUFEN))

    def zeigen(self):
        self.lage = self._lage()
        ja, e, r, klingel = self.lage
        self.regel = regel = {} if r.get("konto") else r        # mit Konto gilt sie nur für das Kind, hier sitzt dann jemand anderes
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=6, margin_bottom=24, margin_start=18, margin_end=18)
        box.append(Gtk.Image(icon_name="bid.mordulab.FamilyTux", pixel_size=96))
        if e:
            titel, lage = tr("„{}“ möchte diesen PC betreuen").format(e["von"]), tr("Beide PCs müssen dafür im selben Netz sein, und am anderen muss FamilyTux offen sein.")
        elif not ja:
            titel, lage = tr("Dieser PC wird noch nicht betreut"), tr("Wer ihn betreuen will, braucht FamilyTux auf seinem eigenen PC und den Code von hier. Mit einer Einladung geht es ohne Code.")
        else:
            titel, lage = tr("Dieser PC wird betreut"), tr("Alles ist eingerichtet. Du kannst dieses Fenster schließen.")
        box.append(text(titel, "title-2", xalign=.5, wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER))
        box.append(text(lage, "dim-label", xalign=.5, wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER))
        if not ja:
            k = pille(tr("Koppeln …") if e else tr("Diesen PC betreuen lassen"), lambda: self._koppeln(e))
            box.append(k)
        if not e and erwachsen(regel) and klingel:
            self._anrufknopf()
            box.append(self.anruf)
        if ja:
            box.append(Briefkasten(self))
        box.append(erklaerungen(tr("Gut zu wissen"), fuer_grosse(regel)))
        if self.verwaltung:
            k = Gtk.Button(label=tr("Von hier aus andere PCs betreuen …"), css_classes=["flat"], halign=Gtk.Align.CENTER)
            k.connect("clicked", lambda _k: self.verwaltung(self))
            box.append(k)
        self.ansicht.set_content(Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=520), hscrollbar_policy=Gtk.PolicyType.NEVER))

    def _koppeln(self, e):
        d = Eingeladen(e) if e else Betreutdialog()
        d.connect("closed", lambda _d: GLib.idle_add(lambda: self.zeigen() and False))
        d.present(self)
