"""Das Fenster „Von unterwegs“: welcher Weg gilt, wer dazugehört und ob er gerade geht. Was dabei passiert, steht in unterwegs.py."""
from gi.repository import Adw, GLib, Gtk

from .i18n import tr
from .nebenbei import im_hintergrund
from .unterwegs import AUS, DIREKT, PORT, SERVER
from .verbindung import Fehler, Server, config_hosts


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
        self.lage, self.prueft, self.laeuft = None, False, False
        self.wahl = self.u.weg()
        self._bauen()
        if self.u.weg() != AUS:
            self.pruefen()

    # --- Aufbau ---
    def _bauen(self):
        seite = Adw.PreferencesPage()
        seite.add(self._wahl())
        if self.wahl == SERVER and self.u.weg() != SERVER:
            seite.add(self._eingabe())
        if self.u.weg() != AUS:
            seite.add(self._ueberblick())
            if self.wahl == AUS:
                seite.add(self._aus())
        seite.add(self._erklaerung())
        seite.set_sensitive(not self.laeuft)
        self.rahmen.set_child(seite)

    def _wahl(self):
        g = Adw.PreferencesGroup(title=tr("Welcher Weg?"), description=tr("So erreichst du deine PCs, wenn sie oder du nicht zuhause sind. Du kannst jederzeit wechseln. Zuhause geht es immer direkt durchs Heimnetz."))
        erster = None
        for weg, titel, unter in (
                (AUS, tr("Aus"), tr("Nur im Heimnetz. Es gibt keinen Tunnel.")),
                (SERVER, tr("Über meinen Server"), tr("Geht auch, wenn beide in fremden Netzen sind. Du brauchst einen kleinen Linux-Server im Internet.")),
                (DIREKT, tr("Direkt"), tr("Ohne Server, dafür nicht in jedem Netz. Kommt mit der nächsten Version."))):
            knopf = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=weg == self.wahl, group=erster)
            erster = erster or knopf
            z = _zeile(titel, unter, activatable_widget=knopf, sensitive=weg != DIREKT)
            z.add_prefix(knopf)
            if weg == self.u.weg():
                z.add_suffix(Gtk.Label(label=tr("gilt jetzt"), css_classes=["dim-label", "caption"]))
            knopf.connect("toggled", lambda k, weg=weg: k.get_active() and GLib.idle_add(self._gewaehlt, weg))
            g.add(z)
        return g

    def _gewaehlt(self, weg):
        if weg != self.wahl:
            self.wahl = weg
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
        g, l = Adw.PreferencesGroup(title=tr("Überblick")), self.lage
        knopf = Gtk.Button(label=tr("Jetzt prüfen"), valign=Gtk.Align.CENTER, css_classes=["flat"], sensitive=not self.prueft)
        knopf.connect("clicked", lambda _k: self.pruefen())
        g.set_header_suffix(knopf)
        offen = tr("Wird geprüft …") if self.prueft else ""
        gut, schlecht = "object-select-symbolic", "dialog-warning-symbolic"

        def dazu(titel, unter, ok=None):
            z = _zeile(titel, unter)
            z.add_prefix(Gtk.Image(icon_name="content-loading-symbolic" if ok is None else gut if ok else schlecht))
            g.add(z)
            return z
        hier = self.u.hier_an()
        z = dazu(tr("Dieses Gerät"), tr("Der Tunnel ist an.") if hier else tr("Hier fehlt der Tunnel noch, zum Beispiel nach einem Umzug."), hier)
        if not hier:
            k = Gtk.Button(label=tr("Einrichten"), valign=Gtk.Align.CENTER)
            k.connect("clicked", lambda _k: self.einrichten(self.u.server(), self.u.d["port"]))
            z.add_suffix(k)
        name = tr("Dein Server ({})").format(self.u.d["host"])
        if not l or self.prueft:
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
                fehler = self.fenster.tunnelfehler.get(b)
                dazu(s.name, fehler or tr("Kommt dazu, sobald der PC online ist."), False if fehler else None)
                continue
            jetzt = tr("Gerade durch den Tunnel verbunden.") if b.status == "online" and b.weg and b.weg[1] == tr("Unterwegs") else \
                tr("Gerade im Heimnetz verbunden.") if b.status == "online" else tr("Gerade nicht erreichbar.")
            t = (l or {}).get("pcs", {}).get(self.u._wer(s))
            zuletzt = "" if t is None else " " + tr("Am Server zuletzt gemeldet: {}.").format(_vor(t))
            dazu(s.name, jetzt + zuletzt, None if self.prueft or not l else t is not None and t < 300)
        return g

    def _aus(self):
        g = Adw.PreferencesGroup()
        z = Adw.ButtonRow(title=tr("Tunnel überall abbauen"))
        z.add_css_class("destructive-action")
        z.connect("activated", lambda _z: self.ausschalten())
        g.add(z)
        return g

    def _erklaerung(self):
        g = Adw.PreferencesGroup(title=tr("Was läuft durch den Tunnel?"))
        for titel, unter in (
                (tr("Nur FamilyTux"), tr("Surfen, Spiele und Videos gehen auf allen Geräten weiter ihren normalen Weg.")),
                (tr("Nur von hier zu deinen PCs"), tr("Die PCs kommen durch den Tunnel weder zu dir noch zueinander.")),
                (tr("Doppelt verschlüsselt"), tr("WireGuard und darin SSH. Der Server sieht, wer wann wie viel überträgt, aber kein Bild, keinen Ton und keine Datei.")),
                (tr("Sichtbar"), tr("Auf einem betreuten PC steht im Fenster von FamilyTux, dass er von unterwegs erreichbar ist."))):
            g.add(_zeile(titel, unter))
        return g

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
                self.wahl = self.u.weg()
                fertig(r)
                self._bauen()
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
                    passwort_fragen(self, [server.adresse], los, lambda: None)
                    return
                self.fenster.tunnel_ueberall()
                self.pruefen()
            self._arbeiten(arbeit, fertig)
        from .dialoge import passwort_fragen
        los()

    def ausschalten(self):
        pcs = [b.server for b in self.fenster.beobachter]

        def fertig(offen):
            self.lage = None
            if offen:
                self._warnen(tr("Nicht erreichbar und darum noch nicht aufgeräumt: {}. PCs räumt FamilyTux auf, sobald sie wieder zuhause sind.").format(", ".join(offen)))
        self._arbeiten(lambda: self.u.ausschalten(self.fenster.ssh, pcs, self._sagen), fertig)

    def pruefen(self):
        if self.prueft:
            return
        self.prueft = True
        pcs = [b.server for b in self.fenster.beobachter]

        def fertig(lage, fehler):
            self.prueft, self.lage = False, lage
            if fehler:
                self._warnen(str(fehler))
            if not self.laeuft:
                self._bauen()
        self._bauen()
        im_hintergrund(lambda: self.u.pruefen(self.fenster.ssh, pcs), fertig)
