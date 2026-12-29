"""Der Reiter "Regeln" auf der Seite eines PCs: Restzeit, Bonus, Regeln und die Einrichtung des Dienstes."""
from datetime import datetime, timedelta

from gi.repository import Adw, GLib, Gtk

from . import alarme, sperrliste, sperrseite, steuern, zeiten
from .bausteine import leeren, text
from .i18n import tr
from .kinderappsdialog import anbieten
from .nebenbei import im_hintergrund
from .stufenwahl import Namenszeile, Stufenzeile, kurz

WOCHENTAGE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


def spanne(sekunden):
    m = max(0, int(sekunden) + 59) // 60 if sekunden else 0
    return tr("{} Min.").format(m) if m < 60 else tr("{} Std. {} Min.").format(m // 60, m % 60) if m % 60 else tr("{} Std.").format(m // 60)


class Zeitseite(Gtk.Stack):
    def __init__(self, b, fenster):
        super().__init__(vexpand=True)
        self.b, self.fenster, self.zeiten = b, fenster, fenster.zeiten
        self.fuellt, self.fehler, self._spaeter = False, "", 0

        neu = Gtk.Button(label=tr("Bildschirmzeit einrichten …"), css_classes=["pill", "suggested-action"], halign=Gtk.Align.CENTER)
        neu.connect("clicked", lambda _k: self.einrichten())
        self.neu = neu
        self.add_named(Adw.StatusPage(icon_name="alarm-symbolic", title=tr("Bildschirmzeit"), child=neu, description=tr(
            "Lege fest, wie lange und wann ein Kind an diesem PC sein darf. Dafür kommt der kleine Dienst von Hearthguard auf den PC. "
            "Er zählt auch weiter, wenn dieses Gerät aus ist.")), "leer")

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=24, margin_start=18, margin_end=18)
        self.meldung = text("", "warning", wrap=True, ellipsize=0)
        box.append(self.meldung)
        self.frage = Gtk.Box(spacing=12, css_classes=["card", "karte"])
        self.fragetext = text("", "heading", wrap=True, ellipsize=0, hexpand=True)
        nein, ja = self._knopf(tr("Nein"), lambda: fenster.zeit_antworten(b, False)), self._knopf(tr("Ja"), lambda: fenster.zeit_antworten(b, True))
        ja.add_css_class("suggested-action")
        for w in (self.fragetext, nein, ja):
            w.set_valign(Gtk.Align.CENTER)
            self.frage.append(w)
        box.append(self.frage)
        self.auffaellig = Adw.PreferencesGroup(title=tr("Aufgefallen"))
        weg = Gtk.Button(label=tr("Gelesen"), css_classes=["flat"], valign=Gtk.Align.CENTER)
        weg.connect("clicked", lambda _k: (self.zeiten.alarme_leeren(b.server), self.zeigen()))
        self.auffaellig.set_header_suffix(weg)
        self.alarmliste, self._alarme_da = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"]), None
        self.auffaellig.add(self.alarmliste)
        box.append(self.auffaellig)
        karte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["card", "karte"])
        self.rest = text("", "title-1", xalign=.5)
        self.lage = text("", "dim-label", xalign=.5, wrap=True, ellipsize=0, justify=Gtk.Justification.CENTER)
        self.balken = Gtk.ProgressBar()
        karte.append(self.rest)
        karte.append(self.lage)
        karte.append(self.balken)
        reihe = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, halign=Gtk.Align.CENTER, max_children_per_line=6, column_spacing=6, row_spacing=6, margin_top=8)
        for m in (15, 30, 60):
            reihe.append(self._knopf(tr("+{} Min.").format(m), lambda m=m: self._tun(lambda: self.zeiten.bonus(b.server, m))))
        self.weniger = self._knopf(tr("−15 Min."), lambda: self._tun(lambda: self.zeiten.bonus(b.server, -15)))
        reihe.append(self.weniger)
        self.sperre = self._knopf("", self._sperren)
        reihe.append(self.sperre)
        karte.append(reihe)
        box.append(karte)

        g = Adw.PreferencesGroup(title=tr("Regeln für jeden Tag"))
        self.limit = Adw.SpinRow.new_with_range(0, 1440, 5)
        self.limit.set_title(tr("Minuten am Tag"))
        self.grenze = Adw.SwitchRow(title=tr("Nur zu bestimmten Uhrzeiten"))
        self.von, self.bis = (Adw.ComboRow(title=t, model=Gtk.StringList.new([f"{i // 2:02d}:{i % 2 * 30:02d}" for i in range(48)])) for t in (tr("Ab"), tr("Bis")))
        for z in (self.limit, self.grenze, self.von, self.bis):
            g.add(z)
        self.limit.connect("notify::value", self._geaendert)
        self.grenze.connect("notify::active", self._geaendert)
        self.von.connect("notify::selected", self._geaendert)
        self.bis.connect("notify::selected", self._geaendert)
        box.append(g)

        self.sperren = Adw.PreferencesGroup(title=tr("Webseiten und Programme"))
        self.seiten, self.programme = (Adw.ActionRow(title=t, activatable=True, use_markup=False, subtitle_lines=0) for t in (tr("Webseiten"), tr("Programme")))
        for z, art in ((self.seiten, sperrseite.Webseiten), (self.programme, sperrseite.Programme)):
            z.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            z.connect("activated", lambda _z, art=art: self._sperren_oeffnen(art))
            self.sperren.add(z)
        self.alarme = Adw.SwitchRow(title=tr("Bescheid geben, wenn etwas auffällt"), subtitle_lines=0, subtitle=tr(
            "Mehrmals Gesperrtes oder eine falsche PIN, ein VPN, Tor oder abgeschalteter Schutz. Das Kind sieht in seinem Fenster, dass es so ist. Nachrichten und Tasten liest FamilyTux nie."))
        self.alarme.connect("notify::active", lambda *_: None if self.fuellt else self._tun(lambda an=self.alarme.get_active(): self.zeiten.aendern(b.server, alarme=an)))
        self.sperren.add(self.alarme)
        self.sperrdialog = None
        box.append(self.sperren)

        g = Adw.PreferencesGroup(title=tr("Verlängern am PC des Kindes"), description=tr(
            "Mit einer PIN kann ein Elternteil dort um 15 Minuten verlängern, auch wenn dein Gerät aus ist. Das Kind braucht dafür FamilyTux auf seinem PC."))
        self.pin = Adw.ActionRow(title=tr("PIN"))
        self.pin_neu, self.pin_weg = self._knopf("", self._pin_fragen), self._knopf(tr("Löschen"), lambda: self._tun(lambda: self.zeiten.pin_setzen(b.server, "")))
        for k in (self.pin_weg, self.pin_neu):
            k.set_valign(Gtk.Align.CENTER)
            self.pin.add_suffix(k)
        g.add(self.pin)
        box.append(g)

        self.heute = Adw.PreferencesGroup(title=tr("Heute gespielt"), description=tr("Erkannt werden Spiele, die über Steam laufen."))
        self.spiele = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.heute.add(self.spiele)
        box.append(self.heute)
        g = Adw.PreferencesGroup(title=tr("Die letzten sieben Tage in Minuten"))
        self.woche = Gtk.Box(spacing=12, homogeneous=True, css_classes=["card", "karte"])
        g.add(self.woche)
        box.append(g)

        g = Adw.PreferencesGroup(title=tr("Dieser PC"))
        self.aus = Adw.ActionRow(title=tr("Ausschalten"))
        self.aus_knoepfe = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        for titel, m in ((tr("Jetzt"), 0), (tr("In {} Min.").format(15), 15), (tr("In {} Min.").format(30), 30)):
            k = self._knopf(titel, lambda m=m: self._ausschalten(m))
            k.set_valign(Gtk.Align.CENTER)
            self.aus_knoepfe.append(k)
        self.aus_doch_nicht = self._knopf(tr("Doch nicht"), lambda: self._tun(lambda: self.zeiten.ausschalten(b.server, None)))
        self.aus_doch_nicht.set_valign(Gtk.Align.CENTER)
        self.aus.add_suffix(self.aus_knoepfe)
        self.aus.add_suffix(self.aus_doch_nicht)
        self.wer = Adw.ActionRow(title=tr("Wer benutzt diesen PC?"), activatable=True, use_markup=False, subtitle_lines=0)
        self.wer.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.wer.connect("activated", lambda _z: fenster.stufe_waehlen(b, fenster))
        self.neuer = Adw.ButtonRow(title=tr("Dienst auf diesem PC erneuern"))
        self.neuer.connect("activated", lambda _z: self._einspielen(self.zeiten.plan(b.server).abgeriegelt))
        self.riegel = Adw.SwitchRow(title=tr("Abriegeln"), subtitle=tr("Software installieren und Systemeinstellungen ändern geht nur noch mit dem Passwort eines Administrators."))
        self.riegel.connect("notify::active", self._riegeln)
        self.not_aus = Adw.SwitchRow(title=tr("Not-Aus"), subtitle=tr("Hebt alle Sperren auf, bis du ihn wieder ausschaltest. Am PC selbst geht das auch: im App-Menü unter „Hearthguard“."))
        self.not_aus.connect("notify::active", self._not_aus)
        weg = Adw.ButtonRow(title=tr("Bildschirmzeit von diesem PC entfernen …"))
        weg.add_css_class("destructive-action")
        weg.connect("activated", lambda _z: self._entfernen())
        self.apps = Adw.ButtonRow(title=tr("Programme und Spiele fürs Kind …"))
        self.apps.connect("activated", lambda _z: anbieten(fenster, b, self.zeiten.plan(b.server).konto))
        ganz = Adw.ButtonRow(title=tr("Diesen PC ganz entkoppeln …"))
        ganz.add_css_class("destructive-action")
        ganz.connect("activated", lambda _z: fenster.entfernen(b))
        for z in (self.aus, self.wer, self.apps, self.riegel, self.not_aus, self.neuer, weg, ganz):
            g.add(z)
        box.append(g)
        self.add_named(Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=700), hscrollbar_policy=Gtk.PolicyType.NEVER), "da")
        self.zeigen()

    def _knopf(self, titel, tun):
        k = Gtk.Button(label=titel)
        k.connect("clicked", lambda _k: tun())
        return k

    # --- Anzeige ---
    def zeigen(self):
        """Kommt bei jeder Messung vorbei, darum nur aus dem, was schon da ist."""
        z, a = self.zeiten.plan(self.b.server), self.zeiten.lage(self.b.server) or {}
        self.set_visible_child_name("da" if z else "leer")
        self.neu.set_sensitive(self.b.status == "online" and not self.b.vorgang)
        if not z:
            return
        jetzt = datetime.now()
        heute, rest = zeiten.tag(jetzt), zeiten.rest(z, jetzt)
        gebraucht, darf = z.zeiten.get(heute, 0), zeiten.erlaubt(z, heute)
        gesperrt, aus = z.gesperrt == heute, bool(a.get("emergency_off"))
        self.rest.set_label(tr("Not-Aus ist an") if aus else tr("Gesperrt") if gesperrt else tr("Noch {}").format(spanne(rest)) if rest else
                            tr("Jetzt keine Zeit") if zeiten.fenster_rest(z.von, z.bis, jetzt) == 0 else tr("Zeit ist um"))
        t = [tr("{} von {} verbraucht").format(spanne(gebraucht), spanne(darf))]
        if z.bonus.get(heute):
            t.append((tr("heute {} mehr") if z.bonus[heute] > 0 else tr("heute {} weniger")).format(spanne(abs(z.bonus[heute]))))
        if z.pin_bonus.get(heute):
            t.append(tr("Per PIN heute: {} Min.").format(f"{z.pin_bonus[heute] // 60:+d}"))
        if zeiten.fenster_rest(z.von, z.bis, jetzt) == 0:
            t.append(tr("Erlaubt von {} bis {}").format(z.von, z.bis))
        if a.get("active"):
            t.append(tr("{} ist gerade angemeldet").format(z.konto))
        self.lage.set_label(" · ".join(t))
        self.balken.set_fraction(min(1, gebraucht / darf) if darf > 0 else 1)
        self.sperre.set_label(tr("Sperre aufheben") if gesperrt else tr("Jetzt sperren"))
        self.sperre.set_css_classes([] if gesperrt else ["destructive-action"])
        self.weniger.set_sensitive(zeiten.budget(z, heute) > 0)
        m = tr("Das Konto {} hat Administratorrechte. Für Administratoren gilt keine Regel.").format(z.konto) if a.get("child_is_admin") else \
            tr("Noch nicht auf dem PC angekommen. FamilyTux schickt es, sobald er erreichbar ist.") if z.offen else self.fehler or self.b.zeitfehler or \
            (tr("Webseiten lassen sich auf diesem PC gerade nicht sperren: {}").format(a["filter_error"]) if a.get("filter_error") and (z.seiten_art or z.woerter) else "")
        self.meldung.set_label(m)
        self.meldung.set_visible(bool(m))

        self.frage.set_visible(bool(z.frage))
        if z.frage:
            wann = datetime.fromisoformat(z.frage["at"]).astimezone().strftime("%H:%M")
            self.fragetext.set_label(tr("{} möchte noch {} Minuten").format(z.konto, z.frage["minutes"]) + " · " + tr("gefragt um {}").format(wann))
        self.pin.set_subtitle(self._pin_lage(z))
        self.pin_neu.set_label(tr("Ändern …") if z.pin else tr("Festlegen …"))
        self.pin_weg.set_visible(bool(z.pin))
        self.neuer.set_visible(bool(z.version) and z.version != zeiten.DIENST)

        stufe = self.fenster.steuerregeln.stufe(self.b.server)
        self.sperren.set_description(tr("Ab 18 gibt es hier keine Sperren.") if stufe == steuern.GROSS else "")
        for zeile, t in ((self.seiten, sperrseite.kurz_seiten(z)), (self.programme, sperrseite.kurz_programme(z))):
            zeile.set_visible(stufe != steuern.GROSS)
            zeile.set_subtitle(t if stufe else tr("Dafür fehlt noch, wie alt das Kind ist"))
        self.alarme.set_visible(sperrliste.gilt(stufe))
        if self.sperrdialog:
            self.sperrdialog.zeigen()
        self._alarme(z)

        self.fuellt = True
        self.wer.set_subtitle(kurz(self.fenster.steuerregeln, self.b.server))
        if not self._spaeter:       # sonst tippt gerade jemand
            self.limit.set_value(z.limit)
            self.grenze.set_active(bool(z.von))
            for zeile, wert, sonst in ((self.von, z.von, "08:00"), (self.bis, z.bis, "20:00")):
                h, m = (wert or sonst).split(":")
                zeile.set_selected(int(h) * 2 + (int(m) >= 30))
        self.riegel.set_active(z.abgeriegelt)
        self.not_aus.set_active(aus)
        self.alarme.set_active(z.alarme)
        self.fuellt = False
        self.von.set_visible(self.grenze.get_active())
        self.bis.set_visible(self.grenze.get_active())
        self.aus_knoepfe.set_visible(not z.aus_um)
        self.aus_doch_nicht.set_visible(bool(z.aus_um))
        self.aus.set_subtitle(tr("Geplant um {}").format(datetime.fromisoformat(z.aus_um).strftime("%H:%M")) if z.aus_um else "")
        self._listen(z, a, jetzt)

    def _alarme(self, z):
        if z.auffaellig == self._alarme_da:
            return
        self._alarme_da = list(z.auffaellig)
        leeren(self.alarmliste)
        for a in self._alarme_da[:8]:
            t, dazu = alarme.satz(a)
            zeile = Adw.ActionRow(title=t, subtitle=f"{alarme.wann(a)} · {dazu}", use_markup=False, title_lines=0, subtitle_lines=0)
            zeile.add_prefix(Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["warning"]))
            self.alarmliste.append(zeile)
        self.auffaellig.set_visible(bool(self._alarme_da))

    def _listen(self, z, a, jetzt):
        neu = (dict(z.spiele.get(zeiten.tag(jetzt), {})), a.get("game_app_id"), dict(z.zeiten), z.limit, dict(self.zeiten.namen))
        if neu == getattr(self, "_gezeigt", None):
            return
        self._gezeigt = neu
        leeren(self.spiele)
        for n, s in sorted(neu[0].items(), key=lambda x: -x[1]):
            zeile = Adw.ActionRow(title=GLib.markup_escape_text(self.zeiten.namen.get(n) or tr("Spiel {}").format(n)), subtitle=tr("Läuft gerade") if n == neu[1] else "")
            zeile.add_suffix(text(spanne(s), "dim-label"))
            self.spiele.append(zeile)
        self.heute.set_visible(bool(neu[0]))
        leeren(self.woche)
        tage = [jetzt - timedelta(days=i) for i in range(6, -1, -1)]
        werte = [z.zeiten.get(zeiten.tag(t), 0) for t in tage]
        spitze = max([*werte, 1800])
        for t, w in zip(tage, werte):
            s = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            s.append(text(f"{w // 60}", "caption", "numeric", xalign=.5))
            saeule = Gtk.Box(css_classes=["saeule"], halign=Gtk.Align.CENTER, valign=Gtk.Align.END, vexpand=True, height_request=max(2, round(60 * w / spitze)), width_request=22)
            halter = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, height_request=62)
            halter.append(saeule)
            s.append(halter)
            s.append(text(tr(WOCHENTAGE[t.weekday()]), "caption", "dim-label", xalign=.5))
            s.set_tooltip_text(spanne(w))
            self.woche.append(s)

    @staticmethod
    def _pin_lage(z):
        if not z.pin:
            return tr("Noch auf dem PC, sie wird beim nächsten Kontakt gelöscht.") if z.pin_da else tr("Nicht festgelegt")
        if z.offen:
            return tr("Noch nicht auf dem PC angekommen")
        if not z.pin_da:
            return tr("Der Dienst auf dem PC ist zu alt dafür. Erneuere ihn weiter unten.")
        t = [tr("Auf dem PC angekommen")]
        if z.pin_benutzt:
            t.append(tr("zuletzt benutzt am {}").format(datetime.fromisoformat(z.pin_benutzt[-1]).astimezone().strftime("%d.%m., %H:%M")))
        if z.pin_falsch:
            t.append(tr("falsche Versuche: {}").format(z.pin_falsch))
        return " · ".join(t)

    # --- Ändern ---
    def _sperren_oeffnen(self, art):
        def los():
            if sperrliste.gilt(self.fenster.steuerregeln.stufe(self.b.server)):
                self.sperrdialog = art(self)
                self.sperrdialog.connect("closed", lambda _d: setattr(self, "sperrdialog", None))
                self.sperrdialog.present(self.fenster)
        self.fenster.mit_stufe(self.b, self.fenster, los, tr("Weiter"))

    def _pin_fragen(self):
        d = Adw.AlertDialog(heading=tr("PIN zum Verlängern"), body=tr("4 bis 8 Ziffern. Gib sie nur Erwachsenen weiter. Nach drei falschen Versuchen gibt es am PC eine Pause, die immer länger wird."))
        feld = Gtk.Entry(visibility=False, activates_default=True, input_purpose=Gtk.InputPurpose.PIN)
        d.set_extra_child(feld)
        d.add_response("nein", tr("Abbrechen"))
        d.add_response("ja", tr("Speichern"))
        d.set_response_appearance("ja", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("ja")
        d.set_close_response("nein")
        d.set_response_enabled("ja", False)
        feld.connect("changed", lambda _f: d.set_response_enabled("ja", zeiten.pin_gut(feld.get_text())))
        d.connect("response", lambda _d, r: self._tun(lambda pin=feld.get_text(): self.zeiten.pin_setzen(self.b.server, pin)) if r == "ja" else None)
        d.set_focus(feld)
        d.present(self.fenster)

    def _tun(self, arbeit, danach=None):

        def alles():
            r = arbeit()
            z = self.zeiten.plan(self.b.server)
            for n in z.spiele.get(zeiten.tag(datetime.now()), {}) if z else ():
                self.zeiten.spielname(n)
            return r

        def fertig(_r, fehler):
            self.fehler, self.b.zeitfehler = str(fehler) if fehler else "", ""
            if fehler:
                self.fenster.melden(str(fehler))
            elif danach:
                danach()
            self.zeigen()
        im_hintergrund(alles, fertig)

    def _sperren(self):
        z = self.zeiten.plan(self.b.server)
        if z.gesperrt == zeiten.tag(datetime.now()):
            self._tun(lambda: self.zeiten.sperren(self.b.server, False))
        else:
            self.fenster._fragen(tr("Jetzt sperren?"), tr("Das Kind wird sofort abgemeldet, nicht gespeicherte Arbeit geht verloren. Die Sperre gilt bis Mitternacht."),
                                 tr("Sperren"), lambda: self._tun(lambda: self.zeiten.sperren(self.b.server, True)), True)

    def _geaendert(self, *_):
        """Regeln erst schicken, wenn zwei Sekunden nichts mehr verstellt wurde."""
        if self.fuellt:
            return
        self.von.set_visible(self.grenze.get_active())
        self.bis.set_visible(self.grenze.get_active())
        if self._spaeter:
            GLib.source_remove(self._spaeter)
        self._spaeter = GLib.timeout_add(2000, self._regeln_schicken)

    def _regeln_schicken(self):
        self._spaeter = 0
        von, bis = ((z.get_selected_item().get_string() if self.grenze.get_active() else "") for z in (self.von, self.bis))
        limit = int(self.limit.get_value())
        self._tun(lambda: self.zeiten.aendern(self.b.server, limit=limit, von=von, bis=bis))
        return False

    def _ausschalten(self, minuten):
        def los():
            self._tun(lambda: self.zeiten.ausschalten(self.b.server, minuten))
        if minuten:
            los()
        else:
            self.fenster._fragen(tr("{} jetzt ausschalten?").format(self.b.server.name), tr("Nicht gespeicherte Arbeit geht verloren."), tr("Ausschalten"), los, True)

    def _not_aus(self, *_):
        if not self.fuellt:
            an = self.not_aus.get_active()
            self._tun(lambda: self.zeiten.not_aus(self.b.server, an))

    def _riegeln(self, *_):
        if not self.fuellt:
            self._einspielen(self.riegel.get_active())

    def _einspielen(self, abriegeln):
        """Bringt den Dienst noch einmal auf den PC, in der aktuellen Fassung."""
        z = self.zeiten.plan(self.b.server)

        def los(gut):
            def arbeit():
                arch, _konten = self.zeiten.konten(self.b.server)
                self.zeiten.einrichten(self.b.server, arch, z.konto, abriegeln)
            self._tun(arbeit)
        self.fenster.mit_rechten([self.b], los, self.zeigen)

    def _entfernen(self):
        def ja():
            self._tun(lambda: self.zeiten.entfernen(self.b.server), danach=lambda: self.fenster.melden(tr("Die Bildschirmzeit ist von diesem PC entfernt.")))
        self.fenster._fragen(tr("Bildschirmzeit entfernen?"), tr("Alle Sperren werden aufgehoben, und der Dienst löscht sich vom PC. Die gezählten Zeiten sind dann weg. Der PC bleibt gekoppelt."),
                             tr("Entfernen"), ja, True)

    def einrichten(self):
        Einrichten(self).present(self.fenster)


class Einrichten(Adw.Dialog):
    def __init__(self, seite):
        super().__init__(title=tr("Bildschirmzeit einrichten"), content_width=480, content_height=520)
        self.seite, self.b, self.arch, self.konten = seite, seite.b, "", []
        self.fehler = Adw.Banner()
        self.ok = Gtk.Button(label=tr("Einrichten"), css_classes=["suggested-action"], sensitive=False)
        self.ok.connect("clicked", lambda _k: self._los())
        ab = Gtk.Button(label=tr("Abbrechen"))
        ab.connect("clicked", lambda _k: self.close())
        kopf = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        kopf.pack_start(ab)
        kopf.pack_end(self.ok)
        self.ansicht = Adw.ToolbarView(content=Adw.Spinner(height_request=32, valign=Gtk.Align.CENTER))
        self.ansicht.add_top_bar(kopf)
        self.ansicht.add_top_bar(self.fehler)
        self.set_child(self.ansicht)
        im_hintergrund(lambda: seite.zeiten.konten(self.b.server), self._konten_da)

    def _melden(self, t):
        self.fehler.set_title(t)
        self.fehler.set_revealed(bool(t))

    def _konten_da(self, ergebnis, fehler):
        if fehler:
            self.ansicht.set_content(Gtk.Box())
            self._melden(str(fehler))
            return
        self.arch, konten = ergebnis
        self.konten = sorted(konten, key=lambda k: k[2])        # Konten ohne Administratorrechte zuerst
        seite = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr(
            "Gemeint ist das Konto, mit dem sich das Kind an diesem PC anmeldet, nicht deins. Nur dafür gelten die Zeiten. "
            "Hat das Kind noch kein eigenes, wähle „Neues Konto anlegen“. Dein Konto bleibt, wie es ist, und wird nie gesperrt."))
        self.wahl = Adw.ComboRow(title=tr("Konto des Kindes"), model=Gtk.StringList.new(
            [n if n == k else f"{n} ({k})" for k, n, _a in self.konten] + [tr("Neues Konto anlegen")]))
        if all(k[2] for k in self.konten):      # nur Administratoren, also fehlt dem Kind noch eins
            self.wahl.set_selected(len(self.konten))
        self.wahl.connect("notify::selected", lambda *_: self._gewaehlt())
        self.kindname = Adw.EntryRow(title=tr("Name des Kindes"))
        self.passwort = Adw.PasswordEntryRow(title=tr("Neues Passwort fürs Kind, mindestens 4 Zeichen"))
        for z in (self.kindname, self.passwort):
            z.connect("changed", lambda _z: self._gewaehlt())
        self.weg = Adw.SwitchRow(title=tr("Administratorrechte entziehen"), subtitle=tr("Dieses Konto hat welche. Mit ihnen gilt keine Regel, und das Kind könnte alles abschalten."), active=True)
        self.riegel = Adw.SwitchRow(title=tr("Abriegeln"), active=True, subtitle=tr("Software installieren und Systemeinstellungen ändern geht nur noch mit dem Passwort eines Administrators."))
        regeln = self.seite.fenster.steuerregeln
        self.stufe = Stufenzeile(regeln.stufe(self.b.server) or steuern.KLEIN)
        self.name = Namenszeile(regeln.name(self.b.server))
        for z in (self.wahl, self.kindname, self.passwort, self.stufe, self.weg, self.riegel):
            g.add(z)
        seite.add(g)
        seite.add(self.name)
        self.ansicht.set_content(seite)
        self._gewaehlt()

    def _gewaehlt(self):
        i = self.wahl.get_selected()
        neu = i >= len(self.konten)
        self.kindname.set_visible(neu)
        self.passwort.set_visible(neu)
        self.weg.set_visible(not neu and self.konten[i][2])
        self.ok.set_sensitive(not neu or bool(zeiten.kontoname(self.kindname.get_text(), ())) and len(self.passwort.get_text()) >= 4)

    def _los(self):
        i = self.wahl.get_selected()
        konto, _name, admin = self.konten[i] if i < len(self.konten) else ("", "", False)
        name, passwort = self.kindname.get_text(), self.passwort.get_text()
        stufe, wie = self.stufe.stufe, self.name.name
        weg, riegel = admin and self.weg.get_active(), self.riegel.get_active()
        self.ok.set_sensitive(False)
        self._melden("")

        def fertig(_r, fehler):
            if fehler:
                # Das Konto kann schon da sein, darum die Liste neu holen.
                self.ansicht.set_content(Adw.Spinner(height_request=32, valign=Gtk.Align.CENTER))
                im_hintergrund(lambda: self.seite.zeiten.konten(self.b.server), lambda e, f: (self._konten_da(e, f), self._melden(str(fehler))))
                return
            self.close()
            self.seite.fenster.stufe_setzen(self.b, stufe, steuern.KIND, wie)
            self.seite.zeigen()
            self.seite.fenster.melden(tr("Die Bildschirmzeit ist eingerichtet. Erlaubt sind erst einmal 90 Minuten am Tag."))
            anbieten(self.seite.fenster, self.b, self.seite.zeiten.plan(self.b.server).konto, leise=True)

        def arbeit():
            z, s = self.seite.zeiten, self.b.server
            z.einrichten(s, self.arch, konto or z.konto_anlegen(s, name, passwort), riegel, weg)

        def los(_gut):
            self.ansicht.set_content(Adw.StatusPage(title=tr("Einen Moment …"), child=Adw.Spinner(height_request=32), description=tr("Der Dienst wird auf den PC gebracht.")))
            im_hintergrund(arbeit, fertig)
        self.seite.fenster.mit_rechten([self.b], los, lambda: self.ok.set_sensitive(True))
