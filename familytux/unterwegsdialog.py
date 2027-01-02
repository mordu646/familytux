"""Das Fenster „Von unterwegs“: welcher Weg gilt, wer dazugehört und ob er gerade geht. Was dabei passiert, steht in unterwegs.py."""
import time

from gi.repository import Adw, GLib, Gtk

from . import namen
from .i18n import tr
from .nebenbei import im_hintergrund
from .unterwegs import AUS, DIREKT, FRISCH, PORT, SERVER, wie_lange
from .verbindung import Fehler, Server, config_hosts

AUFGABE = 10        # Minuten. Danach ist eher etwas im Weg, als dass es nur dauert.
SUCHT = 400         # Sekunden. So lange kann es dauern, bis sich die Geräte nach einem Netzwechsel wiederfinden.


def _zeile(titel, unter="", **k):
    return Adw.ActionRow(title=titel, subtitle=unter, use_markup=False, subtitle_lines=0, **k)


def _vor(sekunden):
    return tr("gerade eben") if sekunden < 180 else tr("vor {} Minuten").format(sekunden // 60)


class Unterwegsdialog(Adw.Dialog):
    def __init__(self, fenster):
        super().__init__(title=tr("Von unterwegs"), content_width=560, content_height=680)
        self.fenster, self.u = fenster, fenster.unterwegs
        self.meldung = Adw.Banner()
        self.stand = Adw.Banner()
        self.rahmen = Adw.Bin()
        ansicht = Adw.ToolbarView(content=self.rahmen)
        for w in (Adw.HeaderBar(), self.meldung, self.stand):
            ansicht.add_top_bar(w)
        self.set_child(ansicht)
        self.lage, self.prueft, self.laeuft, self.packt_aus, self.geprueft, self.gezeigt = None, False, False, False, 0, None
        self.wahl, self.aendern = self.u.weg(), False
        self._bauen()
        if self.u.weg() != AUS:
            self.pruefen()
        takt = GLib.timeout_add_seconds(2, self._auffrischen)
        self.connect("closed", lambda _d: GLib.source_remove(takt))

    # --- Aufbau ---
    def _bauen(self):
        seite = Adw.PreferencesPage()
        seite.add(self._wahl())
        if self.wahl == SERVER and self.u.weg() != SERVER:
            seite.add(self._eingabe())
        if self.wahl == DIREKT and (self.u.weg() != DIREKT or self.aendern):
            for g in self._eingabe_direkt():
                seite.add(g)
        if self.u.weg() != AUS:
            if self.wahl == AUS:
                seite.add(self._aus())
            seite.add(self._ueberblick())
            if self.u.weg() == DIREKT:
                seite.add(self._protokoll())
        seite.add(self._erklaerung())
        seite.set_sensitive(not self.laeuft)
        self.rahmen.set_child(seite)

    def _wahl(self):
        g = Adw.PreferencesGroup(title=tr("Welcher Weg?"), description=tr("So erreichst du deine PCs, wenn sie oder du nicht zuhause sind. Du kannst jederzeit wechseln. Zuhause geht es immer direkt durchs Heimnetz."))
        erster = None
        for weg, titel, unter in (
                (AUS, tr("Aus"), tr("Nur im Heimnetz. Es gibt keinen Tunnel.")),
                (SERVER, tr("Über meinen Server"), tr("Geht auch, wenn beide in fremden Netzen sind. Du brauchst einen kleinen Linux-Server im Internet.")),
                (DIREKT, tr("Direkt"), tr("Von Gerät zu Gerät, ohne Server. Dafür geht es nicht in jedem Netz, zum Beispiel oft nicht in Hotels."))):
            knopf = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=weg == self.wahl, group=erster)
            erster = erster or knopf
            z = _zeile(titel, unter, activatable_widget=knopf)
            z.add_prefix(knopf)
            if weg == self.u.weg():
                z.add_suffix(Gtk.Label(label=tr("gilt jetzt"), css_classes=["dim-label", "caption"]))
            knopf.connect("toggled", lambda k, weg=weg: k.get_active() and GLib.idle_add(self._gewaehlt, weg))
            g.add(z)
        if AUS not in (self.wahl, self.u.weg()) and self.wahl != self.u.weg():
            z = _zeile(tr("Wechsle am besten zuhause"), tr("PCs, die gerade woanders sind, kommen erst dazu, wenn sie wieder im Heimnetz sind. Bis dahin erreichst du sie nicht."))
            z.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
            g.add(z)
        return g

    def _gewaehlt(self, weg):
        if weg != self.wahl:
            self.wahl, self.aendern = weg, False
            self.meldung.set_revealed(False)
            self._bauen()

    def _eingabe(self):
        alt = self.u.server() or Server("", "")
        g = Adw.PreferencesGroup(title=tr("Dein Server"), description=tr("FamilyTux meldet sich dort per SSH an, installiert WireGuard und stellt es ein. An allem anderen auf dem Server ändert sich nichts."))
        # Was FamilyTux oder SSH schon kennt, muss niemand abtippen.
        bekannt = [b.server for b in self.fenster.beobachter if not self.u.geht(b.server)]
        bekannt += [Server(h, h) for h in config_hosts() if h not in {s.adresse for s in bekannt}]
        adresse = Adw.EntryRow(title=tr("Adresse aus dem Internet (Name oder IP)"), text=alt.adresse)
        benutzer = Adw.EntryRow(title=tr("Benutzer"), text=alt.benutzer)
        sshport = Adw.EntryRow(title=tr("SSH-Port, leer = 22"), text=str(alt.port or ""), input_purpose=Gtk.InputPurpose.DIGITS)
        schluessel = Adw.EntryRow(title=tr("Pfad zum privaten Schlüssel, leer = wie im Terminal"), text=alt.schluessel)
        port = Adw.EntryRow(title=tr("UDP-Port für den Tunnel"), text=str(self.u.d.get("port", PORT)), input_purpose=Gtk.InputPurpose.DIGITS)
        if bekannt:
            wahl = Adw.ComboRow(title=tr("Übernehmen"), model=Gtk.StringList.new([tr("Nichts"), *(s.name for s in bekannt)]))

            def nehmen(w, _p):
                if w.get_selected():
                    s = bekannt[w.get_selected() - 1]
                    for feld, t in ((adresse, s.adresse), (benutzer, s.benutzer), (sshport, str(s.port or "")), (schluessel, s.schluessel)):
                        feld.set_text(t)
            wahl.connect("notify::selected", nehmen)
            g.add(wahl)
        for z in (adresse, benutzer):
            g.add(z)
        mehr = Adw.ExpanderRow(title=tr("Mehr"))
        for z in (sshport, schluessel, port):
            mehr.add_row(z)
        g.add(mehr)
        g.add(_zeile(tr("Einmal von Hand: den UDP-Port freigeben"), tr("Viele Anbieter haben davor noch eine eigene Firewall. Bei Oracle steht sie in der Web-Oberfläche beim Netzwerk unter „Security Lists“. "
                                                                       "Gib dort UDP {} für eingehende Verbindungen frei.").format(self.u.d.get("port", PORT))))
        los = Adw.ButtonRow(title=tr("Einrichten"))
        los.add_css_class("suggested-action")

        def klick(_z):
            try:
                zahlen = [f.get_text().strip() for f in (sshport, port)]
                if any(z and not z.isdecimal() for z in zahlen) or not 0 < int(zahlen[1] or PORT) < 65536:
                    raise ValueError(tr("Der Port muss eine Zahl sein."))
                s = Server(tr("Dein Server"), adresse.get_text().strip(), benutzer.get_text().strip(), int(zahlen[0] or 0), schluessel.get_text().strip())
                s.pruefen()
            except ValueError as e:
                self._warnen(str(e))
                return
            self.einrichten(s, int(zahlen[1] or PORT))
        los.connect("activated", klick)
        g.add(los)
        return g

    def _ueberblick(self):
        """Alles auf einen Blick: jedes Gerät, das am Tunnel hängt, und wie es ihm geht"""
        self.gruppe, self.zeilen = Adw.PreferencesGroup(title=tr("Überblick")), []
        self.pruefknopf = Gtk.Button(label=tr("Jetzt prüfen"), valign=Gtk.Align.CENTER, css_classes=["flat"])
        self.pruefknopf.connect("clicked", lambda _k: self.pruefen(True))
        self.gruppe.set_header_suffix(self.pruefknopf)
        self._fuellen()
        return self.gruppe

    def _protokoll(self):
        g = Adw.PreferencesGroup()
        k = Gtk.Button(label=tr("Kopieren"), valign=Gtk.Align.CENTER, css_classes=["flat"])

        def fertig(text, fehler):
            k.set_sensitive(True)
            if fehler:
                return self._warnen(str(fehler))
            k.get_clipboard().set(text)
            k.set_label(tr("Kopiert."))
            GLib.timeout_add_seconds(3, lambda: k.set_label(tr("Kopieren")))

        def klick(_k):
            k.set_sensitive(False)
            da = [[b.server for b in self._gekoppelt() if (b.status == "online") is an] for an in (True, False)]
            im_hintergrund(lambda: self.u.protokolle(self.fenster.ssh, *da), fertig)
        k.connect("clicked", klick)
        z = _zeile(tr("Protokoll"), tr("Jeder Versuch der letzten Zeit, von diesem Gerät und von allen PCs, die gerade erreichbar sind. Adressen und Schlüssel stehen nicht darin."), activatable_widget=k)
        z.add_suffix(k)
        g.add(z)
        return g

    def _stand(self):
        """Alles, wovon die Zeilen abhängen. Ändert es sich, sind sie neu zu schreiben."""
        f = self.fenster
        return [self.prueft, self.lage, self.u.weg(), self.u.hier_an(), *((b.server.name, b.status, b.weg and b.weg[1], b.meldung, b.vorgang, self.u.fehlt(b.server), self.u.nicht_hier(b.server), self.u.versuch(b.server),
                                                                          f.tunnelfehler.get(b), b in f.tunnel_laeuft) for b in f.beobachter)]

    def _auffrischen(self):
        """Alle zwei Sekunden: Was sich geändert hat, steht gleich da. Der Rest des Fensters bleibt, wie er ist, auch angefangene Eingaben."""
        if self.u.weg() != AUS and not self.laeuft:
            if self.gezeigt != self._stand():
                self._fuellen()
            if not self.prueft and time.monotonic() > self.geprueft + 30:
                self.pruefen(leise=True)
        return True

    def _fuellen(self):
        direkt, g, l = self.u.weg() == DIREKT, self.gruppe, self.lage
        self.gezeigt = self._stand()
        self.pruefknopf.set_sensitive(not self.prueft)
        for z in self.zeilen:
            g.remove(z)
        self.zeilen = []
        offen = tr("Wird geprüft …") if self.prueft else ""
        gut, schlecht = "object-select-symbolic", "dialog-warning-symbolic"

        def dazu(titel, unter, ok=None):
            z = _zeile(titel, unter)
            z.add_prefix(Gtk.Image(icon_name="content-loading-symbolic" if ok is None else gut if ok else schlecht))
            g.add(z)
            self.zeilen.append(z)
            return z
        hier = self.u.hier_an()
        neue = [b.server.name for b in self.fenster.beobachter if self.u.nicht_hier(b.server)]
        text = tr("Hier fehlt der Tunnel noch, zum Beispiel nach einem Umzug.") if not hier else \
            tr("Neu dazugekommen: {}. Zum Fertigstellen braucht Fedora einmal dein Passwort.").format(", ".join(neue)) if neue else tr("Der Tunnel ist an.")
        z = dazu(tr("Dieses Gerät"), text, hier and not neue)
        if not hier or neue:
            k = Gtk.Button(label=tr("Fertigstellen") if neue else tr("Einrichten"), valign=Gtk.Align.CENTER)
            k.connect("clicked", lambda _k: self.nachziehen() if direkt else self.einrichten(self.u.server(), self.u.d["port"]))
            z.add_suffix(k)
        name = "" if direkt else tr("Dein Server ({})").format(self.u.d["host"])
        if direkt:
            self._dns_zeile(dazu, offen)
        elif not l or self.prueft:
            dazu(name, offen)
        elif l["server"]:
            dazu(name, tr("Antwortet durch den Tunnel.") + (" " + l["zugang"] if l["zugang"] else ""), True)
        else:
            dazu(name, tr("Antwortet nicht durch den Tunnel. Ist UDP {} beim Anbieter freigegeben? Manche Netze in Hotels und Schulen sperren UDP auch.").format(self.u.d["port"]), False)
        for b in self.fenster.beobachter:
            s = b.server
            if not self.u.geht(s):
                continue
            if self.u.fehlt(s):
                dazu(s.name, *self._noch_nicht(b, direkt))
                continue
            jetzt = tr("Gerade durch den Tunnel verbunden.") if b.status == "online" and b.weg and b.weg[1] == tr("Unterwegs") else \
                tr("Gerade im Heimnetz verbunden.") if b.status == "online" else tr("Gerade nicht erreichbar.")
            t = (l or {}).get("pcs", {}).get(self.u._wer(s))
            if direkt:
                ok, unter = (None, offen) if self.prueft or not l else self._direkt_lage(b, t, l["namen"].get(self.u._wer(s)), l.get("geht_nicht", {}).get(self.u._wer(s)), self.u._wer(s) in l.get("suche", {}), self.u.versuch(s))
                dazu(s.name, unter or jetzt, ok)
                continue
            zuletzt = "" if t is None else " " + tr("Am Server zuletzt gemeldet: {}.").format(_vor(t))
            dazu(s.name, jetzt + zuletzt, None if self.prueft or not l else t is not None and t < 300)

    def _noch_nicht(self, b, direkt):
        """(Text, Zeichen) für einen PC, der noch keinen Tunnel hat: worauf er wartet"""
        if b in self.fenster.tunnel_laeuft:
            return tr("Wird gerade eingerichtet …"), None
        if direkt and self.u.d["dns"]["art"] != namen.DESEC and not self.u.name(b.server):
            return tr("Für diesen PC fehlt noch ein Name beim DNS-Anbieter. Trag ihn oben über „Ändern …“ ein."), False
        if b.vorgang:
            return tr("Kommt dran, sobald das hier fertig ist: {}").format(b.vorgang), None
        if b in self.fenster.tunnelfehler:
            return self.fenster.tunnelfehler[b], False
        if b.status == "online":
            return tr("Ist online und kommt gleich dran."), None
        if b.status == "verbinde":
            return tr("Wird im Heimnetz gesucht …"), None
        return (b.meldung + " " if b.meldung else "") + tr("Ist er an und im selben Netz wie dieses Gerät? Dann kommt er von selbst dazu."), False

    def _aus(self):
        g = Adw.PreferencesGroup()
        z = Adw.ButtonRow(title=tr("Tunnel überall abbauen"))
        z.add_css_class("destructive-action")
        z.connect("activated", lambda _z: self.ausschalten())
        g.add(z)
        return g

    def _erklaerung(self):
        g = Adw.PreferencesGroup(title=tr("Was läuft durch den Tunnel?"))
        direkt = self.wahl == DIREKT
        for titel, unter in (
                (tr("Nur FamilyTux"), tr("Surfen, Spiele und Videos gehen auf allen Geräten weiter ihren normalen Weg.")),
                (tr("Nur von hier zu deinen PCs"), tr("Die PCs kommen durch den Tunnel weder zu dir noch zueinander.")),
                (tr("Doppelt verschlüsselt"), tr("WireGuard und darin SSH, ohne Umweg von Gerät zu Gerät. Niemand dazwischen kann mitlesen.") if direkt else
                 tr("WireGuard und darin SSH. Der Server sieht, wer wann wie viel überträgt, aber kein Bild, keinen Ton und keine Datei.")),
                (tr("Sichtbar"), tr("Auf einem betreuten PC steht im Fenster von FamilyTux, dass er von unterwegs erreichbar ist."))):
            g.add(_zeile(titel, unter))
        if direkt:
            g.add(_zeile(tr("Was der DNS-Anbieter erfährt"), tr("Nur, unter welcher Internet-Adresse die Geräte gerade stehen. Wer die Namen kennt, kann das auch nachschlagen, also gib sie nicht weiter. "
                                                                 "Ihre eigene Adresse erfragen die Geräte bei deSEC, einem gemeinnützigen Verein in Berlin.")))
        return g

    # --- Direkter Weg ---
    def _dns_zeile(self, dazu, offen):
        dns = self.u.d["dns"]
        name = namen.ANBIETER[dns["art"]][0] or tr("DNS-Anbieter")
        stand = (self.lage or {}).get("dns", "")
        if self.prueft or not self.lage:
            z = dazu(name, offen)
        elif stand == "gut":
            z = dazu(name, tr("Kennt die Adresse dieses Geräts ({}).").format(self.u.name()), True)
        elif stand == "abgelehnt":
            z = dazu(name, tr("Nimmt die Anmeldung für {} nicht an. Stimmen Name, Endung und Passwort oder Token?").format(self.u.name()), False)
        elif stand == "limit":
            z = dazu(name, tr("Hat für heute genug Änderungen angenommen. FamilyTux versucht es jede Stunde wieder."), False)
        else:
            z = dazu(name, tr("Noch nicht gemeldet. FamilyTux versucht es zweimal in der Minute."), None)
        k = Gtk.Button(label=tr("Ändern …"), valign=Gtk.Align.CENTER, css_classes=["flat"])

        def aendern(_k):
            self.wahl, self.aendern = DIREKT, True
            self._bauen()
        k.connect("clicked", aendern)
        z.add_suffix(k)

    @staticmethod
    def _direkt_lage(b, t, bekannt, geht_nicht="", sucht=False, versuch=None):
        """(Zeichen, Text) für einen PC beim direkten Weg"""
        if b.status == "online" and b.weg and b.weg[1] == tr("Unterwegs"):
            return True, tr("Gerade durch den Tunnel verbunden.")
        if b.status == "online":        # Ein Tunnel im Heimnetz sagt nichts darüber, ob es auch von woanders geht
            return None, tr("Gerade im Heimnetz verbunden. Ob der direkte Weg geht, zeigt sich erst, wenn eines der Geräte woanders ist.")
        if t is not None and t < FRISCH:
            return None, tr("Der Tunnel steht, aber der PC antwortet noch nicht. FamilyTux versucht es gleich wieder.")
        if geht_nicht == "udp":
            return False, tr("Dieses Netz lässt den Tunnel nicht durch. Nimm ein anderes Netz, zum Beispiel den Hotspot vom Handy.")
        if geht_nicht == "port":
            return False, tr("Beide Netze ändern die Portnummern, so finden sich die Geräte nicht. Nimm ein anderes Netz oder „Über meinen Server“.")
        if geht_nicht == "alt":
            return False, tr("Dieses Netz ändert die Portnummer. Damit kommt der PC erst zurecht, wenn er einmal zuhause die neue Version von FamilyTux bekommen hat.")
        if versuch:
            minuten, mal, viele = versuch
            t = tr("Sucht den PC, Versuch {}, seit {}.").format(mal, wie_lange(minuten)) + " " + (
                tr("Beide Geräte probieren viele Portnummern durch, bis sich zwei treffen.") if viele else tr("Beide Geräte klopfen gleichzeitig an, mit der Portnummer, die sie einander mitgeteilt haben."))
            if minuten < AUFGABE:
                return None, t + " " + tr("Zweimal in der Minute beginnt ein neuer Versuch.")
            return False, t + " " + tr("So lange dauert es sonst nicht. Entweder ist der PC aus oder offline, oder eines der beiden Netze lässt den direkten Weg nicht zu.")
        if sucht:
            return None, tr("Dieses Netz ändert die Portnummer. Die Geräte suchen trotzdem einen Weg zueinander, das kann ein paar Minuten dauern. Der PC muss dafür an und online sein.")
        if t is not None and t < SUCHT:
            return None, tr("War eben noch verbunden. Nach einem Wechsel des Netzes suchen sich die Geräte neu, das dauert bis zu drei Minuten.")
        if not bekannt:
            return False, tr("Hat sich beim DNS-Anbieter noch nicht gemeldet. Ist der PC an und online?")
        return False, tr("Nicht erreichbar. Entweder ist der PC aus oder offline, oder eines der beiden Netze lässt den direkten Weg nicht zu. "
                         "Dann hilft ein anderes Netz oder „Über meinen Server“.")

    def _gekoppelt(self):
        return [b for b in self.fenster.beobachter if self.u.geht(b.server)]

    def _eingabe_direkt(self):
        alt = self.u.d.get("dns", {})
        arten = list(namen.ANBIETER)
        g = Adw.PreferencesGroup(title=tr("Ein Name für jedes Gerät"), description=tr(
            "Die Internet-Adressen deiner Geräte ändern sich. Damit sie sich trotzdem finden, meldet jedes seine bei einem DNS-Anbieter. Ein kostenloses Konto dort legst du einmal selbst an."))
        hinweis = _zeile(tr("Was du dafür brauchst"))
        wahl = Adw.ComboRow(title=tr("DNS-Anbieter"), model=Gtk.StringList.new([namen.ANBIETER[a][0] or tr("Anderer Anbieter") for a in arten]),
                            selected=arten.index(alt["art"]) if alt.get("art") in arten else 0)
        seite = Adw.ActionRow(title=tr("Konto anlegen"), activatable=True, use_markup=False, subtitle_lines=0)
        seite.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
        mail = Adw.EntryRow(title=tr("E-Mail-Adresse bei deSEC"), input_purpose=Gtk.InputPurpose.EMAIL)
        url = Adw.EntryRow(title=tr("Update-URL vom Anbieter"), text=alt.get("url", "") if alt.get("art") == namen.ANDERER else "")
        nutzer = Adw.EntryRow(title=tr("Benutzer, leer = der Name des Geräts"), text=alt.get("nutzer", ""))
        geheim = Adw.PasswordEntryRow(title="", text="" if alt.get("art") == namen.DESEC else alt.get("geheim", ""))
        for z in (wahl, hinweis, seite, mail, url, nutzer, geheim):
            g.add(z)
        g2 = Adw.PreferencesGroup(title=tr("Namen"), description=tr("Leg beim Anbieter für jedes Gerät einen eigenen Namen an und trag ihn hier ein. Der kurze Name reicht."))
        endung = Adw.EntryRow(title=tr("Endung für kurze Namen"))
        g2.add(endung)
        bisher, felder = alt.get("namen", {}) if alt.get("art") != namen.DESEC else {}, {}
        tokens = {}
        for wer, titel in [("", tr("Dieses Gerät")), *((self.u._wer(b.server), b.server.name) for b in self._gekoppelt())]:
            f = felder[wer] = Adw.EntryRow(title=titel, text=bisher.get(wer, ""))
            dahinter = Gtk.Label(css_classes=["dim-label"])
            f.add_suffix(dahinter)

            def zeigen_endung(*_, f=f, dahinter=dahinter):      # so steht der ganze Name da
                n, e = f.get_text().strip(), endung.get_text().strip().strip(".")
                dahinter.set_label(f".{e}" if n and e and "." not in n.rstrip(".") else "")
            f.connect("changed", zeigen_endung)
            endung.connect("changed", zeigen_endung)
            g2.add(f)
            t = tokens[wer] = Adw.PasswordEntryRow(title=tr("Token für „{}“").format(titel), text=alt.get("je", {}).get(bisher.get(wer, ""), ""))
            g2.add(t)
        art = lambda: arten[wahl.get_selected()]

        def zeigen(*_):
            a = art()
            selbst, link = a != namen.DESEC, namen.ANBIETER[a][1]
            g2.set_visible(selbst)
            mail.set_visible(not selbst)
            url.set_visible(a == namen.ANDERER)
            nutzer.set_visible(selbst and a not in namen.JE_NAME and "{geheim}" not in namen.ANBIETER[a][2])
            geheim.set_visible(a not in namen.JE_NAME)
            for t in tokens.values():
                t.set_visible(a in namen.JE_NAME)
            seite.set_visible(bool(link))
            seite.set_subtitle(link.removeprefix("https://").rstrip("/"))
            geheim.set_title(tr("Passwort bei deSEC, wird nicht gespeichert") if not selbst else tr("Update-Key oder ganze Update-URL") if a == "ddnss" else
                             tr("Token oder ganze Update-URL") if "{geheim}" in namen.ANBIETER[a][2] else tr("Passwort oder Token"))
            hinweis.set_subtitle({
                namen.DESEC: tr("Kostenlos und gemeinnützig. FamilyTux legt dort die Namen selbst an."),
                "spdyn": tr("Erstell dort für jeden Namen ein Update-Token und trag es unten beim Gerät ein."),
                "dynv6": tr("Kopier dort die Update-URL oder das „HTTP Token“."),
                "duckdns": tr("Das Token steht nach der Anmeldung oben auf der Seite."),
                "ddnss": tr("Kostenlos für fünf Namen. Den Update-Key findest du dort unter „Update-Zugangsdaten“."),
                "ipv64": tr("Nach der Anmeldung steht die fertige Update-URL unter ipv64.net/dyndns_helper."),
                "strato": tr("Für Domains, die du dort schon hast. Der Benutzer ist eine davon, dazu kommt dein Passwort für DynDNS."),
                namen.ANDERER: tr("Füg ein, was dein Anbieter als Update-URL nennt. Steht dort eine für die FritzBox, nimm die.")}[a])
            bekannt = bisher.get("", "") if a == alt.get("art") else ""
            endung.set_text(bekannt.partition(".")[2] or namen.ENDUNG.get(a, ""))
        wahl.connect("notify::selected", zeigen)
        wahl.connect("notify::selected", lambda *_: self._warnen(""))
        zeigen()

        def auspacken(feld):
            """Aus einer eingefügten Update-URL liest FamilyTux alles heraus, was darin steht, auch den Anbieter."""
            t = feld.get_text()
            if art() in (namen.DESEC, *namen.JE_NAME) or not (namen.ist_url(t) or feld is url and t.strip()):
                return
            r = namen.einlesen(t, art())
            if r["art"] != art():
                if r["art"] in namen.JE_NAME:
                    raise ValueError(tr("Wähl oben {} aus, dann brauchst du keine Update-URL.").format(namen.ANBIETER[r["art"]][0]))
                wahl.set_selected(arten.index(r["art"]))
            if r["art"] == namen.ANDERER:
                if r["url"]:
                    url.set_text(r["url"])
            else:
                url.set_text("")
            if r["geheim"] or feld is geheim:
                geheim.set_text(r["geheim"])
            for ziel, wert in ((nutzer, r["nutzer"]), (endung, r["endung"])):
                if wert:
                    ziel.set_text(wert)
            if feld is geheim and not r["geheim"] and not r["url"]:
                raise ValueError(tr("In dieser Adresse steht kein Schlüssel. Kopier sie dort, wo „key=“ oder „token=“ darin vorkommt."))

        for feld in (url, geheim):
            def eingefuegt(_f, feld=feld, laenge=[len(feld.get_text())]):
                n = len(feld.get_text())
                if n - laenge[0] > 5 and not self.packt_aus:       # so viel auf einmal tippt niemand
                    def dann():
                        self.packt_aus = True
                        try:
                            auspacken(feld)
                            self._warnen("")
                        except ValueError as f:
                            self._warnen(str(f))
                        self.packt_aus = False
                    GLib.idle_add(dann)
                laenge[0] = n
            feld.connect("changed", eingefuegt)
        seite.connect("activated", lambda _z: Gtk.UriLauncher(uri=namen.ANBIETER[art()][1]).launch(self.fenster, None, None))

        def klick(_z):
            dns = None
            try:
                for feld in (url, geheim):
                    if feld.get_visible():
                        auspacken(feld)
                a = art()
                if a == namen.ANDERER and not url.get_text().strip():
                    raise ValueError(tr("Die Update-URL vom Anbieter fehlt noch."))
                ziel = url.get_text() if a == namen.ANDERER else namen.ANBIETER[a][2]
                if not geheim.get_text() and a not in namen.JE_NAME and (a != namen.ANDERER or "{geheim}" in ziel):
                    raise ValueError(tr("Das Passwort fehlt noch."))
                if a == namen.DESEC:
                    if "@" not in mail.get_text():
                        raise ValueError(tr("Die E-Mail-Adresse fehlt noch."))
                else:
                    ein = {wer: namen.voll(f.get_text(), endung.get_text()) for wer, f in felder.items()}
                    ein = {wer: n for wer, n in ein.items() if n}
                    if "" not in ein:
                        raise ValueError(tr("Der Name für dieses Gerät fehlt noch."))
                    if len(set(ein.values())) < len(ein):
                        raise ValueError(tr("Jedes Gerät braucht seinen eigenen Namen."))
                    je = {n: tokens[wer].get_text().strip() for wer, n in ein.items()} if a in namen.JE_NAME else {}
                    if not all(je.values()):
                        raise ValueError(tr("Für „{}“ fehlt noch das Token.").format(next(n for n, t in je.items() if not t)))
                    dns = {"art": a, "url": ziel, "nutzer": nutzer.get_text().strip() if nutzer.get_visible() else "",
                           "geheim": "" if je else geheim.get_text(), "je": je, "namen": ein}
            except ValueError as e:
                self._warnen(str(e))
                return
            self.direkt(dns or (mail.get_text().strip(), geheim.get_text()))
        g3 = Adw.PreferencesGroup()
        g3.add(_zeile(tr("Gut zu wissen"), tr("Der direkte Weg klappt meistens zwischen zwei Anschlüssen zuhause und am Handy-Hotspot. Hotels und Schulen lassen ihn oft nicht zu, und beide Geräte zugleich am Hotspot geht nicht immer. "
                                              "Dann sagt FamilyTux das hier, und du kannst jederzeit wechseln.")))
        los = Adw.ButtonRow(title=tr("Einrichten"))
        los.add_css_class("suggested-action")
        los.connect("activated", klick)
        g3.add(los)
        return g, g2, g3

    # --- Tun ---
    def _warnen(self, t):
        self.meldung.set_title(GLib.markup_escape_text(t))
        self.meldung.set_revealed(bool(t))

    def _sagen(self, t):
        GLib.idle_add(lambda: (self.stand.set_title(GLib.markup_escape_text(t)), self.stand.set_revealed(bool(t))) and False)

    def _arbeiten(self, arbeit, fertig):
        self.laeuft = True
        self.set_can_close(False)
        self._warnen("")
        self.rahmen.get_child().set_sensitive(False)

        def ende(r, fehler):
            self.laeuft = False
            self.set_can_close(True)
            self._sagen("")
            if fehler:
                self._warnen(str(fehler) if isinstance(fehler, Fehler) else tr("Hat nicht geklappt") + f": {fehler}")
                self.rahmen.get_child().set_sensitive(True)     # die Eingaben bleiben stehen
            else:
                self.wahl, self.aendern = self.u.weg(), False
                self._bauen()
                fertig(r)
        im_hintergrund(arbeit, ende)

    def einrichten(self, server, port):
        ssh = self.fenster.ssh

        def los(passwort=None):
            def arbeit():
                if passwort:
                    ssh.passwort_merken(server, passwort)
                elif ssh.braucht_passwort(server):
                    return "passwort"
                self.u.ueber_server(ssh, server, port, self._sagen)

            def fertig(r):
                if r == "passwort":
                    self.wahl = SERVER
                    self._bauen()
                    passwort_fragen(self, [server.adresse], los, lambda: None)
                    return
                self.fenster.tunnel_ueberall()
                self.pruefen()
            self._arbeiten(arbeit, fertig)
        from .dialoge import passwort_fragen
        los()

    def direkt(self, dns):
        """dns: die Angaben zum Anbieter oder, bei deSEC, E-Mail und Passwort"""
        # Wer gerade nur durch den alten Tunnel da ist, würde mitten im Umstellen die Verbindung verlieren. Er kommt zuhause dran.
        pcs = [b.server for b in self._gekoppelt() if b.status == "online" and not (b.weg and b.weg[1] == tr("Unterwegs"))]

        def arbeit():
            d = dns
            if isinstance(d, tuple):
                self._sagen(tr("Die Namen werden angelegt …"))
                domain, token = self.u.desec(*d)
                d = {"art": namen.DESEC, "url": namen.ANBIETER[namen.DESEC][2], "nutzer": "", "geheim": token, "domain": domain, "namen": {}}
            return self.u.direkt(self.fenster.ssh, d, pcs, self.u.d.get("port", PORT), self._sagen)

        def fertig(offen):
            if offen:
                self._warnen(" · ".join(f"{n}: {t}" for n, t in offen.items()))
            self.fenster.tunnel_ueberall()
            self.pruefen()
        self._arbeiten(arbeit, fertig)

    def nachziehen(self):
        def fertig(_r):
            self.fenster.tunnel_ueberall()
            self.pruefen()
        self._arbeiten(lambda: self.u.nachziehen(self._sagen), fertig)

    def ausschalten(self):
        pcs = [b.server for b in self.fenster.beobachter]

        def fertig(offen):
            self.lage = None
            if offen:
                self._warnen(tr("Nicht erreichbar und darum noch nicht aufgeräumt: {}. PCs räumt FamilyTux auf, sobald sie wieder zuhause sind.").format(", ".join(offen)))
        self._arbeiten(lambda: self.u.ausschalten(self.fenster.ssh, pcs, self._sagen), fertig)

    def pruefen(self, von_hand=False, leise=False):
        """von_hand: Auch PCs, bei denen es vorhin nicht ging, sind sofort wieder dran."""
        if self.prueft:
            return
        self.prueft, self.geprueft = not leise, time.monotonic()
        if von_hand:
            for b in self.fenster.beobachter:
                b.auffrischen()
            self.fenster.tunnel_ueberall()
        pcs = [b.server for b in self.fenster.beobachter]

        def fertig(lage, fehler):
            self.prueft, self.lage = False, self.lage if leise and fehler else lage
            if fehler and not leise:
                self._warnen(str(fehler))
            if not self.laeuft and self.u.weg() != AUS:
                self._fuellen()
        if not leise and not self.laeuft:
            self._fuellen()
        im_hintergrund(lambda: self.u.pruefen(self.fenster.ssh, pcs), fertig)
