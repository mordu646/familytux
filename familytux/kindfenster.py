"""Kleines Fenster für das Kind: wie viel Zeit noch da ist und ein Knopf für "noch 15 Minuten"."""
import math
import time
from datetime import datetime, timedelta, timezone

from gi.repository import Adw, GLib, Gtk

from . import kind
from .anruf import KLINGELN, Klingel
from .betreutfenster import erklaerungen, fuer_kinder, hell, orange
from .bausteine import text
from .i18n import merken, tr, wert
from .nebenbei import im_hintergrund

TAKT = 15
MEHR = 15
FARBEN = ((300, (.88, .11, .14)), (900, (.90, .60, .0)), (float("inf"), (.15, .64, .41)))     # rot, gelb, grün


class DemoDienst:
    def __init__(self):
        self.stand = {"rules": True, "remaining": 42 * 60, "used": 48 * 60, "allowed": 90 * 60, "until": "20:00", "pin": True}

    def fragen(self, minuten=0, pin="", stand=""):
        if pin:
            if pin != "1234":
                return self.stand | {"error": "pin"}
            for k in ("remaining", "allowed"):
                self.stand[k] += 15 * 60
            return dict(self.stand)
        jetzt, f = datetime.now(timezone.utc), self.stand.get("ask")
        if minuten:
            self.stand["ask"] = {"at": jetzt.isoformat(), "minutes": minuten}
            self.stand["ask_from"] = (jetzt + timedelta(minutes=10)).isoformat()
        elif f and not f.get("answer") and (jetzt - datetime.fromisoformat(f["at"])).total_seconds() > 6:
            f["answer"] = "yes"
            self.stand["remaining"] += minuten or f["minutes"] * 60
            self.stand["allowed"] += f["minutes"] * 60
        return dict(self.stand)


class Kindfenster(Adw.ApplicationWindow):
    def __init__(self, app, demo=False):
        super().__init__(application=app, title=tr("Meine Zeit"), default_width=400, default_height=680)
        self.set_size_request(300, 440)
        hell()
        self.fragen = DemoDienst().fragen if demo else kind.fragen
        self.stand, self.laeuft, self.wartet, self.gemahnt = {}, False, False, 0
        self.pindialog = None
        self.ring = Gtk.DrawingArea(content_width=210, content_height=210, halign=Gtk.Align.CENTER)
        self.ring.set_draw_func(self._malen)
        self.zahl = text("", "restzahl", xalign=.5)
        self.einheit = text("", "dim-label", xalign=.5)
        mitte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        mitte.append(self.zahl)
        mitte.append(self.einheit)
        lage = Gtk.Overlay(child=self.ring)
        lage.add_overlay(mitte)
        self.heute = text("", xalign=.5, wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER)
        self.antwort = text("", xalign=.5, wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER)
        self.knopf = Gtk.Button(label=tr("Noch {} Minuten bitte").format(MEHR), css_classes=["pill", "suggested-action"], halign=Gtk.Align.CENTER)
        self.knopf.connect("clicked", lambda _k: self.holen(MEHR))
        self.pin = Gtk.Button(label=tr("Mit PIN verlängern …"), css_classes=["pill"], halign=Gtk.Align.CENTER, visible=False)
        self.pin.connect("clicked", lambda _k: self.pin_fragen())
        self.anruf = Gtk.Button(child=Adw.ButtonContent(icon_name="call-start-symbolic", label=tr("Eltern anrufen")), css_classes=["pill"], halign=Gtk.Align.CENTER)
        self.anruf.connect("clicked", lambda _k: self.anrufen())
        self.klingelt = None
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=6, margin_start=18, margin_end=18, margin_bottom=24)
        for w in (lage, self.heute, self.knopf, self.pin, self.antwort, self.anruf):
            box.append(w)
        self.box, self.hilfe, self.stufe = box, None, None
        self._hilfe()
        ansicht = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=520), hscrollbar_policy=Gtk.PolicyType.NEVER))
        ansicht.add_top_bar(Adw.HeaderBar())
        self.set_content(ansicht)
        self.demo = demo
        self.connect("map", lambda _f: GLib.idle_add(self._erklaeren))
        self.holen()
        uhr = GLib.timeout_add_seconds(5 if demo else TAKT, lambda: self.wartet or self.holen() or True)
        self.connect("close-request", lambda _f: self._schliessen())
        self.connect("destroy", lambda _f: GLib.source_remove(uhr))

    def _hilfe(self):
        """Die Eltern können ändern, wer das Steuern ablehnen darf. Dann stimmt auch die Erklärung wieder."""
        stufe = kind.steuerregel().get("stufe", "")
        if stufe != self.stufe:
            if self.hilfe:
                self.box.remove(self.hilfe)
            self.stufe, self.hilfe = stufe, erklaerungen(tr("Fragen und Antworten"), fuer_kinder(stufe))
            self.box.append(self.hilfe)

    def _erklaeren(self):
        """Einmal: was das orange Zeichen von GNOME bedeutet."""
        if wert("zeichen_erklaert"):
            return
        d = Adw.AlertDialog(heading=tr("Gut zu wissen"), extra_child=orange(), body=tr(
            "Manchmal schauen deine Eltern kurz auf deinen Bildschirm, zum Beispiel um dir zu helfen. Dann siehst du oben rechts dieses orange Zeichen. "
            "Ohne das Zeichen schaut niemand zu. Wenn du darauf klickst, ist der Blick vorbei."))
        d.add_response("ok", tr("Verstanden"))
        d.connect("response", lambda *_: None if self.demo else merken(zeichen_erklaert=True))
        d.present(self)

    def _schliessen(self):
        """Mit PIN bleibt das Fenster im Hintergrund, damit es kurz vor dem Ende von selbst wiederkommt."""
        if not self.stand.get("pin") or self.demo:
            return False
        self.set_visible(False)
        return True

    def pin_fragen(self, fehler=""):
        if self.pindialog:
            return
        d = self.pindialog = Adw.AlertDialog(heading=tr("15 Minuten mehr"), body=fehler or tr("Für Eltern: Gib die PIN ein."))
        feld = Gtk.Entry(visibility=False, activates_default=True, input_purpose=Gtk.InputPurpose.PIN)
        d.set_extra_child(feld)
        d.add_response("nein", tr("Abbrechen"))
        d.add_response("ja", tr("Verlängern"))
        d.set_response_appearance("ja", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("ja")
        d.set_close_response("nein")
        d.set_response_enabled("ja", False)
        feld.connect("changed", lambda _f: d.set_response_enabled("ja", len(feld.get_text()) >= 4))

        def antwort(_d, r):
            self.pindialog = None
            if r != "ja":
                return
            pin = feld.get_text()

            def fertig(stand, fehler):
                self.stand = {} if fehler else stand
                self._zeigen()
                text = tr("Mit PIN geht es gerade nicht.") if fehler else kind.pin_fehler(stand)
                if text:
                    self.pin_fragen(text)
            im_hintergrund(lambda: self.fragen(0, pin), fertig)
        d.connect("response", antwort)
        d.set_focus(feld)
        d.present(self)

    def anrufen(self):
        """Klingelt am Adminplatz. Nimmt dort jemand an, öffnet sich das Fenster für den Anruf von selbst."""
        rufen = (lambda was: {"at": "demo"} if was == "start" else {}) if self.demo else kind.anrufen
        self.anruf.set_sensitive(False)

        def schluss(titel, inhalt):
            self.klingelt = None
            self.anruf.set_sensitive(True)
            d = Adw.AlertDialog(heading=titel, body=inhalt)
            d.add_response("ok", tr("Verstanden"))
            d.present(self)

        def gestartet(a, fehler):
            if fehler or not a:
                schluss(tr("Anrufen geht gerade nicht"), tr("Sag deinen Eltern Bescheid. Vielleicht braucht FamilyTux auf ihrem Computer ein Update."))
                return
            klang = Klingel("phone-outgoing-calling")
            d = self.klingelt = Adw.AlertDialog(heading=tr("Es klingelt bei deinen Eltern …"), body=tr(
                "Wenn sie annehmen, öffnet sich ein Fenster, und deine Kamera und dein Mikrofon gehen an. Bis dahin sind sie aus."))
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
                    schluss(tr("Gerade geht es nicht"), tr("Deine Eltern können gerade nicht sprechen. Versuch es später noch einmal."))
                elif antwort == "keiner":
                    schluss(tr("Es geht niemand ran"), tr("Vielleicht ist der Computer deiner Eltern aus. Versuch es später noch einmal."))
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

    def _mahnen(self):
        """Fünf Minuten vor dem Ende und wenn die Zeit um ist nach vorn, solange noch jemand die PIN eingeben kann."""
        s = self.stand
        if not s.get("rules") or not s.get("pin"):
            return
        stufe = 2 if s.get("logout") else 1 if s.get("remaining", 0) <= 300 else 0
        if stufe > self.gemahnt:
            self.present()
            if stufe == 2:
                self.pin_fragen()
        self.gemahnt = stufe

    def holen(self, minuten=0):
        if self.laeuft and not minuten:
            return
        self.laeuft = True
        self.knopf.set_sensitive(False)

        def fertig(stand, fehler):
            self.laeuft = False
            self.stand = {} if fehler else stand
            self._zeigen()
            self._warten()
        im_hintergrund(lambda: self.fragen(minuten), fertig)

    def _warten(self):
        """Der Dienst antwortet, sobald sich etwas ändert. So sieht das Kind ein Ja oder neue Minuten sofort."""
        if self.wartet or not self.stand.get("rev"):
            return
        self.wartet, bekannt = True, self.stand["rev"]

        def fertig(stand, fehler):
            self.wartet = False
            if fehler:
                return              # gleich fragt die Uhr wieder nach
            if not self.laeuft:
                self.stand = stand
                self._zeigen()
            self._warten()
        im_hintergrund(lambda: self.fragen(0, stand=bekannt), fertig)

    def _zeigen(self):
        s = self.stand
        regeln = bool(s.get("rules"))
        m = (s.get("remaining", 0) + 59) // 60
        self.zahl.set_label(str(m) if regeln else "…" if not s else "∞")
        self.einheit.set_label((tr("Minute übrig") if m == 1 else tr("Minuten übrig")) if regeln else "")
        t = tr("Heute verbraucht: {} Min.").format(s.get("used", 0) // 60) if regeln else \
            tr("Gerade gilt keine Zeitgrenze.") if s else tr("Deine Zeit wird gleich angezeigt.")
        if regeln and s.get("until"):
            t += " " + tr("Um {} ist Schluss.").format(s["until"])
        if regeln and s.get("logout"):
            t = tr("Die Zeit ist um. Um {} wirst du abgemeldet.").format(kind.uhrzeit(s["logout"]))
        self.heute.set_label(t)
        antwort, darf = kind.bitte(s, datetime.now(timezone.utc)) if regeln else ("", False)
        self.antwort.set_label(antwort)
        self.antwort.set_visible(bool(antwort))
        self.knopf.set_visible(regeln)
        self.knopf.set_sensitive(darf)
        self.pin.set_visible(regeln and bool(s.get("pin")))
        self._hilfe()
        self._mahnen()
        self.ring.queue_draw()
        self.ring.update_property([Gtk.AccessibleProperty.LABEL], [f"{self.zahl.get_label()} {self.einheit.get_label()}"])

    def _malen(self, _w, cr, b, h):
        r = min(b, h) / 2 - 10
        rest, ganz = self.stand.get("remaining", 0), self.stand.get("allowed", 0)
        cr.set_line_width(14)
        cr.set_source_rgba(.5, .5, .5, .2)
        cr.arc(b / 2, h / 2, r, 0, 2 * math.pi)
        cr.stroke()
        if self.stand.get("rules") and rest and ganz:
            cr.set_line_cap(1)      # rund
            cr.set_source_rgb(*next(f for grenze, f in FARBEN if rest <= grenze))
            cr.arc(b / 2, h / 2, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * min(1, rest / ganz))
            cr.stroke()
