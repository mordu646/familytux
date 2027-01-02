"""Fenster und Aktionen."""
import subprocess
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import alarme, appkatalog, auswertung, betreuung, i18n, kind, koppeln, menue, protokoll, sammeln, schluesseldialog, sicherung, skripte, steuern, stufenwahl, umzug, verbindung, ziele  # noqa: E402
from .ansichten import Karte, ServerSeite, kopfbreite  # noqa: E402
from .bausteine import leeren, text  # noqa: E402
from .archiv import Archiv, DemoArchiv  # noqa: E402
from .demo import SERVER, Demo, DemoKinderapps, DemoUnterwegs, DemoZeiten, DemoZiel, demo_protokoll, demo_sichern  # noqa: E402
from .dialoge import Paketsuche, Protokoll, ServerDialog, passwort_fragen  # noqa: E402
from .i18n import tr  # noqa: E402
from .einladung import Anfrage, Einladungen  # noqa: E402
from .angebot import eigener_schluessel  # noqa: E402
from .betreutdialog import Betreutdialog, Eingeladen, Helfer, eingeladen  # noqa: E402
from .einladungsdialog import Einladungsdialog, zahl_fragen  # noqa: E402
from .netzsuche import Suche  # noqa: E402
from .verbindung import Server  # noqa: E402
from .melder import Melder  # noqa: E402
from .sammeldialog import Sammeldialog  # noqa: E402
from .hintergrund import Hintergrundleiste  # noqa: E402
from .koppeldialog import Koppeldialog  # noqa: E402
from .nachholen import Nachholliste  # noqa: E402
from .gruppendialog import Gruppendialog  # noqa: E402
from .sicherungsseite import einstellungen  # noqa: E402
from .werkzeuge import Werkzeugleiste, knopf  # noqa: E402
from .nebenbei import im_hintergrund  # noqa: E402
from .postfach import Postfach  # noqa: E402
from .protokolldialog import Protokolldialog  # noqa: E402
from .umzugdialog import Umzugdialog  # noqa: E402
from .unterwegs import Unterwegs  # noqa: E402
from .unterwegsdialog import Unterwegsdialog  # noqa: E402
from .waechter import Beobachter  # noqa: E402
from .kinderapps import Kinderapps  # noqa: E402
from .betreutfenster import Betreutfenster  # noqa: E402
from .klient import Klient, starten  # noqa: E402
from .anruffenster import Anruffenster, mein_name  # noqa: E402
from .zeiten import DIENST, Zeiten  # noqa: E402

FARBEN = {"auto": Adw.ColorScheme.DEFAULT, "hell": Adw.ColorScheme.FORCE_LIGHT, "dunkel": Adw.ColorScheme.FORCE_DARK}
TITEL = skripte.TITEL
BREITESTENS = 1280  # so weit wächst das Fenster von selbst, danach wandern die Reiter nach unten
OBEN = 40           # Platz für die Leiste des Desktops
ZEIT_TAKT = 60      # Sekunden zwischen zwei Abgleichen der Bildschirmzeit
STUMM = 4           # So oft hintereinander darf der Dienst schweigen, bevor es auffällt
SPAETER = 3600      # und bis zum nächsten Versuch, einem PC das kleine Programm zu bringen
NOCHMAL = 300       # Sekunden bis zum nächsten Versuch, Updates nachzuholen
# Ohne diese Pakete käme FamilyTux nicht mehr auf den PC.
UNENTBEHRLICH = {"openssh-server", "openssh", "sudo"}


class Fenster(Adw.ApplicationWindow):
    def __init__(self, app, demo):
        super().__init__(application=app, title="FamilyTux", default_width=1060, default_height=760)
        self.set_size_request(430, 420)
        self.ssh = Demo() if demo else verbindung.SSH()
        self.unterwegs = DemoUnterwegs() if demo else Unterwegs()
        self.ssh.tunnel = self.unterwegs.adresse
        self.tunnel_laeuft, self._tunnel_steht = set(), set()
        self.tunnelfehler, self._tunnel_wann = {}, {}   # Beobachter: warum sein Tunnel noch fehlt, nächster Versuch
        self.kinderapps = DemoKinderapps(self.ssh) if demo else Kinderapps(self.ssh)
        self.zeiten = DemoZeiten(self.ssh) if demo else Zeiten(self.ssh, schluessel=eigener_schluessel)
        self.einladungen = Einladungen(None) if demo else Einladungen()
        self._einladungssuche, self._koppelt, self._naechste = None, False, {}
        self._wartet, self._erneuert = set(), set()     # Beobachter: Anfrage läuft, Dienst schon erneuert
        self._letzter_ruf = {}
        self._anrufe, self._geklingelt = {}, set()      # Beobachter: offenes Fenster, schon gemeldete Anrufe
        self._zeit_wann, self._fragen_da = {}, {}       # Beobachter: nächster Abgleich, (Zeitpunkt, Hinweis) einer offenen Frage
        self._klient_wann = {}      # (Beobachter, Kinder-PC?): nächste Prüfung des kleinen Programms
        self.archiv = DemoArchiv() if demo else Archiv()
        self.protokoll = demo_protokoll() if demo else protokoll.Protokoll()
        self.melder = Melder(self._benachrichtigen, app.withdraw_notification, Gio.NetworkMonitor.get_default().get_network_available)
        self.connect("destroy", lambda _f: self.archiv.sichern())
        horcher = GLib.timeout_add_seconds(3, lambda: self._tunnel_horchen())
        self.connect("destroy", lambda _f: GLib.source_remove(horcher))
        self.connect("close-request", self._schliessen)
        self.merkzettel = sicherung.Merkzettel(None) if demo else sicherung.Merkzettel()
        self.sicherer = demo_sichern if demo else sicherung.sichern
        self._wach, self._schluss = 0, False
        self.benutzt = set()        # Archive, aus denen gerade wiederhergestellt wird
        self.sammellaeufe = set()
        self.nachholliste = Nachholliste(None) if demo else Nachholliste()
        self.steuerregeln = steuern.Steuerregeln(None) if demo else steuern.Steuerregeln()
        if demo:
            self.steuerregeln.setzen(SERVER[1], steuern.KLEIN, steuern.KIND, tr("Papa"))
        self.zeiten.regeln = self.steuerregeln          # Sperrlisten gelten nur unter 18
        self.postfach = Postfach(self)
        self._stumm = {}            # Beobachter: So oft hintereinander hat der Dienst dort nicht geantwortet
        self._rufe, self._ruf_wartet = {}, set()       # Klingeln an PCs ohne Bildschirmzeit, siehe _ruf_warten
        self._stufe_laeuft = set()  # Beobachter, deren Regel gerade auf den PC geschrieben wird
        self._gefragt = {}          # vorgemerkte PCs, die schon dran waren, mit dem Hinweis auf das fehlende Passwort
        self.gruppe = ""            # Filter der Übersicht, leer = alle
        self.laeufe = set()         # laufende Sicherungen und Wiederherstellungen
        if demo:
            self.demoziele = {"onedrive": DemoZiel("OneDrive"), "ordner": DemoZiel("/run/media/backup", False)}
            self.merkzettel.ziel_dazu({"art": "onedrive"})
            self.merkzettel.ziel_dazu({"art": "ordner", "pfad": "/run/media/backup"})
            self.merkzettel.ordner_setzen(SERVER[0], ["/etc", *(f"/home/familie/{o}" for o in (tr("Dokumente"), tr("Bilder")))])
            self.merkzettel.gesichert(SERVER[0], self.demoziele["onedrive"].liste()[0].zeit)
        else:
            im_hintergrund(sicherung.aufraeumen, lambda *_: None)
            im_hintergrund(appkatalog.aufraeumen, lambda *_: None)
        self.nav = Adw.NavigationView()
        self.hinweise = Adw.ToastOverlay(child=self.nav)
        self.hinweise.set_vexpand(True)
        self.leisten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.hintergrund = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        rechts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        rechts.append(self.hinweise)
        rechts.append(self.hintergrund)
        rechts.append(self.leisten)
        self.werkzeuge = Werkzeugleiste()
        alles = Gtk.Box()
        alles.append(self.werkzeuge)
        alles.append(rechts)
        self.set_content(alles)

        kopf = Adw.HeaderBar(title_widget=Adw.WindowTitle(title="FamilyTux", subtitle=tr("Demo, keine echten PCs") if demo else ""))
        self.sammelknopf = knopf("view-grid-symbolic", tr("Mehrere PCs auf einmal"), aktion="win.sammeln")
        self.gruppenknopf = knopf("system-users-symbolic", tr("Gruppen"), aktion="win.gruppen")
        self.updateknopf = knopf("software-update-available-symbolic", tr("Alle updaten"), aktion="win.updaten")
        self.startknoepfe = [
            [knopf("list-add-symbolic", tr("PC hinzufügen"), aktion="win.neu"), self.gruppenknopf, self.sammelknopf],
            [knopf("system-search-symbolic", tr("Überall nach Updates suchen"), aktion="win.suchen"),
             self.updateknopf,
             knopf("view-refresh-symbolic", tr("Alle neu abfragen"), aktion="win.auffrischen")],
            [knopf("document-open-symbolic", tr("Geräteliste importieren …"), aktion="win.importieren"),
             knopf("document-save-symbolic", tr("Geräteliste exportieren …"), aktion="win.exportieren"),
             knopf("drive-removable-media-symbolic", tr("FamilyTux sichern und umziehen …"), aktion="win.umzug"),
             knopf("dialog-password-symbolic", tr("Schlüssel schützen …"), aktion="win.schluessel"),
             knopf("network-vpn-symbolic", tr("Von unterwegs …"), aktion="win.unterwegs"),
             knopf("document-open-recent-symbolic", tr("Protokoll aller PCs"), aktion="win.protokoll")]]

        self.karten = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=6, row_spacing=6,
                                  max_children_per_line=4, valign=Gtk.Align.START, margin_top=12, margin_bottom=18,
                                  margin_start=12, margin_end=12)
        leer = Adw.StatusPage(icon_name="network-server-symbolic", title=tr("Noch keine PCs"),
                              description=tr("Willst du von hier aus andere PCs pflegen, oder soll dieser PC betreut werden?"))
        dazu = Gtk.Button(label=tr("PC hinzufügen"), css_classes=["pill", "suggested-action"], halign=Gtk.Align.CENTER)
        dazu.connect("clicked", lambda _b: self.hinzufuegen())
        betreut = Gtk.Button(label=tr("Diesen PC betreuen lassen"), css_classes=["pill"], halign=Gtk.Align.CENTER, action_name="win.betreut")
        beide = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        beide.append(dazu)
        beide.append(betreut)
        umzug_knopf = Gtk.Button(label=tr("Von einer Sicherung zurückholen …"), css_classes=["pill"], halign=Gtk.Align.CENTER, action_name="win.umzug-holen")
        beide.append(umzug_knopf)
        leer.set_child(beide)
        self.stapel = Gtk.Stack()
        self.stapel.add_named(leer, "leer")
        self.gruppenleiste = Gtk.Box(halign=Gtk.Align.CENTER, margin_top=12)
        inhalt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        inhalt.append(self.gruppenleiste)
        inhalt.append(self.karten)
        self.stapel.add_named(Gtk.ScrolledWindow(child=inhalt, hscrollbar_policy=Gtk.PolicyType.NEVER), "karten")
        ansicht = Adw.ToolbarView(content=self.stapel)
        ansicht.add_top_bar(kopf)
        self.nav.add(Adw.NavigationPage(child=ansicht, title="FamilyTux", tag="start"))

        zu = not demo and self.ssh.tresor.zu()
        if zu:
            self.ssh.tresor.erst_versuchen()
        self.beobachter = [self._beobachten(s) for s in (SERVER if demo else verbindung.laden())]
        self._karten_bauen()
        self._aktionen()
        self.nav.connect("notify::visible-page", lambda *_: self._werkzeuge_zeigen())
        self._werkzeuge_zeigen()
        # Von Anfang an breit genug für jede Seite, damit das Fenster später nicht springt.
        seite = max([b for b in kopfbreite([""] + [b.server.name for b in self.beobachter]) if self._leistenbreite() + b <= BREITESTENS])
        self.startbreite, hoehe = self._hoechstens(max(1060, self._leistenbreite() + seite), max(760, self.werkzeuge.hoehe()))
        self.set_default_size(self.startbreite, hoehe)
        self.einladungen_suchen()
        if self._eingeladen_von():
            GLib.idle_add(self.betreuen_lassen)
        if umzug.MELDUNG and not demo:
            GLib.idle_add(self._umgezogen, *umzug.MELDUNG.pop())
        self._entsperrdialog = None
        if zu:
            im_hintergrund(lambda: schluesseldialog.von_selbst(self.ssh.tresor), lambda offen, _f: None if offen else self.entsperren())

    def entsperren(self):
        """Nach der Passphrase des Schlüssels fragen. Danach geht es bei allen PCs weiter."""
        if self._entsperrdialog or not self.ssh.tresor.zu():
            return
        self._entsperrdialog = d = schluesseldialog.entsperren(self, self.alle_auffrischen_nach_schluessel)
        d.connect("closed", lambda _d: setattr(self, "_entsperrdialog", None))

    def alle_auffrischen_nach_schluessel(self):
        for b in self.beobachter:
            if b.status != "online":
                b.auffrischen()

    def ssh_nur_schluessel(self, b, an):
        """Der Schalter in der Übersicht eines PCs. Klappt es nicht, springt er zurück."""
        def fertig(lage, fehler):
            self.vorgang(b, "")
            if getattr(fehler, "art", "") in ("sudo", "passwort"):
                self.ssh.rechte_vergessen(b.server)
            if fehler:
                self.melden(str(fehler))
            else:
                b.ssh_lage = lage
            b.emit("neu")

        def los(_gut):
            if b.vorgang:
                b.emit("neu")
                return
            self.vorgang(b, tr("Stellt SSH um …"))
            im_hintergrund(lambda: betreuung.ssh_umstellen(self.ssh, b.server, an), fertig)
        self.mit_rechten([b], los, lambda: b.emit("neu"))

    def _umgezogen(self, titel, inhalt):
        d = Adw.AlertDialog(heading=titel, body=inhalt)
        d.add_response("ok", tr("OK"))
        d.present(self)

    def _eingeladen_von(self):
        return None if self.ssh.demo else eingeladen()

    def betreuen_lassen(self):
        e = self._eingeladen_von()
        (Eingeladen(e) if e else Betreutdialog(self.ssh.demo)).present(self)

    # --- Tunnel für unterwegs ---
    def tunnel_ueberall(self):
        """Gerade eingeschaltet: Alle PCs, die online sind, bekommen den Tunnel jetzt, die anderen später."""
        self._tunnel_wann.clear()
        for b in self.beobachter:
            self._tunnel_pruefen(b)

    def _tunnel_horchen(self):
        """Steht der Tunnel zu einem PC wieder, fragt FamilyTux ihn sofort und nicht erst beim nächsten Takt."""
        steht = {b for b in self.beobachter if b.status == "offline" and self.unterwegs.steht(b.server)}
        for b in steht - self._tunnel_steht:
            b.auffrischen()
        self._tunnel_steht = steht
        return True

    def _tunnel_pruefen(self, b):
        """Jeder gekoppelte PC bekommt den Tunnel von selbst, auch ein ganz neuer. Ist er abgeschaltet, räumt FamilyTux ihn genauso weg."""
        u = self.unterwegs
        fehlt, alt = u.fehlt(b.server), u.veraltet(b.server)
        if self.ssh.demo or b in self.tunnel_laeuft or b.status != "online" or b.vorgang or not (fehlt or alt or u.uebrig(b.server)) or time.monotonic() < self._tunnel_wann.get(b, 0):
            return
        self._tunnel_wann[b] = time.monotonic() + NOCHMAL
        self.tunnel_laeuft.add(b)

        def fertig(_r, fehler):
            self.tunnel_laeuft.discard(b)
            if alt and not fehlt:       # geht still nebenher, der Tunnel läuft ja
                return
            if fehler:
                self.tunnelfehler[b] = str(fehler)
            else:
                self.tunnelfehler.pop(b, None)
                if u.nicht_hier(b.server):
                    self.melden(tr("„{}“ ist neu dabei. Öffne „Von unterwegs“ und klick auf „Fertigstellen“.").format(b.server.name))
                elif fehlt:
                    self.melden(tr("„{}“ ist jetzt auch von unterwegs erreichbar.").format(b.server.name))
        im_hintergrund(lambda: u.pc_dazu(self.ssh, b.server) if fehlt else u.erneuern(self.ssh, b.server) if alt else u.aufraeumen(self.ssh, b.server), fertig)

    def _hoechstens(self, breite, hoehe):
        """Nicht größer als der Bildschirm, auf dem das Fenster steht. Vor dem Öffnen zählt der kleinste."""
        anzeige, flaeche = self.get_display(), self.get_surface()
        schirm = anzeige.get_monitor_at_surface(flaeche) if flaeche else None
        schirme = [s.get_geometry() for s in ([schirm] if schirm else anzeige.get_monitors())]
        return min([breite, BREITESTENS] + [s.width for s in schirme]), min([hoehe] + [s.height - OBEN for s in schirme])

    def _leistenbreite(self):
        return self.werkzeuge.measure(Gtk.Orientation.HORIZONTAL, -1)[1]

    def mitwachsen(self, breite=0):
        """Das Fenster so weit vergrößern, dass die ganze Leiste und eine so breite Seite hineinpassen. Kleiner wird es nie.

        Hat es jemand selbst schmaler gezogen, bleibt es so, dann stehen die Reiter unten.
        """
        flaeche = self.get_surface()
        if self.is_maximized() or self.is_fullscreen() or flaeche and flaeche.get_state() & Gdk.ToplevelState.TILED:
            return
        gewollt = self._leistenbreite() + (breite or getattr(self.nav.get_visible_page(), "breite", 0))
        breite, hoehe = self._hoechstens(gewollt, self.werkzeuge.hoehe())
        if breite < gewollt or self.get_width() < self.startbreite:
            breite = 0
        if breite > self.get_width() or hoehe > self.get_height():
            self.set_default_size(max(breite, self.get_width()), max(hoehe, self.get_height()))

    def _werkzeuge_zeigen(self):
        seite = self.nav.get_visible_page()
        self.werkzeuge.setzen(seite.werkzeuge if isinstance(seite, ServerSeite) else self.startknoepfe)

    def _beobachten(self, server):
        b = Beobachter(server, self.ssh, self.archiv)
        b.sicherung_alter = lambda: self.merkzettel.tage_her(server)
        # Erst melden, wenn das Fenster steht: beobachter wird im Aufbau noch gefüllt.
        b.vorgemerkt = server in self.nachholliste
        b.connect("neu", self._nachholen_pruefen)
        b.connect("neu", self._zeit_abgleichen)
        b.connect("neu", self._klient_pruefen)
        b.connect("neu", self._tunnel_pruefen)
        b.connect("neu", self._steuerregel_pruefen)
        b.connect("neu", self._ruf_warten)
        b.connect("neu", self._post_pruefen)
        b.connect("neu", self._schlange_pruefen)
        b.connect("neu", lambda b: self.melder.pruefen(b, self.beobachter) if b in getattr(self, "beobachter", ()) else None)
        return b

    def ziel_oeffnen(self, z):
        return self.demoziele.get(z["art"]) if self.ssh.demo and z else ziele.oeffnen(z)

    def ziel(self, server):
        return self.ziel_oeffnen(self.merkzettel.ziel(server))

    def wach_halten(self, an):
        """Solange eine Sicherung läuft, geht das Gerät nicht von selbst in Bereitschaft, und GNOME fragt vor dem Abmelden nach."""
        app = self.get_application()
        if an and not self._wach:
            self._wach = app.inhibit(self, Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.LOGOUT,
                                     tr("Eine Sicherung läuft"))
        elif not an and self._wach:
            app.uninhibit(self._wach)
            self._wach = 0

    def sicherungen(self):
        def geaendert():
            seite = self.nav.get_visible_page()
            if isinstance(seite, ServerSeite):
                seite.sicherung.ziele_zeigen()
        einstellungen(self, geaendert)

    def _schliessen(self, _f):
        self.archiv.sichern()
        if any(b.schreibt for b in self.beobachter):
            self.melden(tr("Gerade wird auf einen PC geschrieben. Bitte warten, bis das fertig ist."))
            return True
        if self.sammellaeufe and not self._schluss:
            def trotzdem():
                for lauf in self.sammellaeufe:
                    lauf.anhalten()
                self._schluss = True
                self.close()
            self._fragen(tr("Trotzdem schließen?"), tr("Eine Aktion auf mehreren PCs läuft noch. Was schon begonnen hat, läuft dort zu Ende, "
                         "die übrigen PCs kommen nicht mehr dran."), tr("Schließen"), trotzdem, True, tr("Weiterlaufen lassen"))
            return True
        if not self.laeufe:
            return False
        titel = [k.titel for k in self._leisten() if k.offen]

        def ja():
            if any(b.schreibt for b in self.beobachter):
                self.melden(tr("Gerade wird auf einen PC geschrieben. Bitte warten, bis das fertig ist."))
                return
            # Erst schließen, wenn die Vorgänge ihre Zwischendateien aufgeräumt haben.
            self._schluss = True
            for k in self._leisten():
                if k.offen:
                    k.abbrechen()
            if not self.laeufe:
                self.destroy()
        self._fragen(tr("Trotzdem schließen?"), tr("Das läuft noch: {}. Beim Schließen wird es abgebrochen, und es bleibt keine Sicherung zurück.").format(
            ", ".join(titel)), tr("Abbrechen und schließen"), ja, True, tr("Weiterlaufen lassen"))
        return True

    # --- Laufende Vorgänge ---
    def _leisten(self):
        k = self.leisten.get_first_child()
        while k:
            danach = k.get_next_sibling()
            yield k
            k = danach

    def leiste_dazu(self, neu):
        for k in self._leisten():
            if not k.offen and k.server == neu.server:
                k.weg()
        self.leisten.append(neu)

    def lauf_zu_ende(self, b):
        if self._schluss:
            if not self.laeufe:
                self.destroy()
            return
        seite = self.nav.get_visible_page()
        if isinstance(seite, ServerSeite) and seite.b is b:
            seite.sicherung.archive_laden()

    def bescheid(self, server, titel, inhalt):
        """Meldung über GNOME, aber nur wenn das Fenster gerade nicht vorn ist."""
        if not self.is_active() and not self._schluss:
            self._benachrichtigen("sicherung-" + sicherung.schluessel(server), titel, inhalt)

    def aktion_zu_ende(self, titel, inhalt):
        if not self.is_active() and not self._schluss:
            self._benachrichtigen("aktion-" + titel, titel, inhalt)

    def _benachrichtigen(self, kennung, titel, inhalt, knoepfe=()):
        if self.ssh.demo or not i18n.melden():
            return
        n = Gio.Notification.new(titel)
        if inhalt:
            n.set_body(inhalt)
        n.set_default_action("app.zeigen")
        for beschriftung, aktion, ziel in knoepfe:
            n.add_button_with_target(beschriftung, aktion, ziel)
        self.get_application().send_notification(kennung, n)

    # --- Menü ---
    def _aktionen(self):
        for name, tun in (
                ("neu", self.hinzufuegen), ("betreut", self.betreuen_lassen), ("auffrischen", self.auffrischen), ("suchen", self.ueberall_suchen), ("sammeln", self.sammeln), ("updaten", self.alle_updaten),
                ("exportieren", self.exportieren), ("importieren", self.importieren), ("schluessel", lambda: self.entsperren() if not self.ssh.demo and self.ssh.tresor.zu() else schluesseldialog.schuetzen(self)), ("umzug", lambda: Umzugdialog(self).present(self)), ("umzug-holen", lambda: Umzugdialog(self).zurueckholen()),
                ("unterwegs", lambda: Unterwegsdialog(self).present(self)), ("zurueck", self.nav.pop),
                ("hilfe", lambda: menue.anleitung().present(self)), ("kuerzel", lambda: menue.kuerzel().present(self)),
                ("ueber", lambda: menue.ueber().present(self)), ("sicherungen", self.sicherungen), ("gruppen", self.gruppen_verwalten),
                ("protokoll", lambda: Protokolldialog(self).present(self))):
            a = Gio.SimpleAction(name=name)
            a.connect("activate", lambda _a, _p, tun=tun: tun())
            self.add_action(a)
        a = Gio.SimpleAction(name="melden", parameter_type=GLib.VariantType("s"))
        a.connect("activate", lambda _a, p: self.melden(p.get_string()))
        self.add_action(a)
        a = Gio.SimpleAction.new_stateful("benachrichtigen", None, GLib.Variant("b", i18n.melden()))
        a.connect("change-state", lambda a, w: (a.set_state(w), i18n.merken(melden=w.get_boolean())))
        self.add_action(a)
        for name, wert, tun in (("farbe", i18n.farbe(), self._farbe), ("leiste", i18n.leiste(), self._leiste), ("sprache", i18n.sprache(), self._sprache)):
            a = Gio.SimpleAction.new_stateful(name, GLib.VariantType("s"), GLib.Variant("s", wert))
            a.connect("activate", tun)
            self.add_action(a)

    def _leiste(self, aktion, wert):
        aktion.set_state(wert)
        i18n.merken(leiste=wert.get_string())
        self.werkzeuge.groesse(wert.get_string())
        # Die neue Größe der Knöpfe steht erst fest, wenn GTK sie einmal gezeichnet hat.
        GLib.timeout_add(100, lambda: self.mitwachsen() or False)

    def _farbe(self, aktion, wert):
        aktion.set_state(wert)
        i18n.merken(farbe=wert.get_string())
        Adw.StyleManager.get_default().set_color_scheme(FARBEN[wert.get_string()])

    def _sprache(self, _aktion, wert):
        if wert.get_string() == i18n.sprache():
            return
        if any(b.vorgang for b in self.beobachter):
            self.melden(tr("Bitte warten, bis der laufende Vorgang fertig ist."))
            return
        i18n.merken(sprache=wert.get_string())
        for b in self.beobachter:
            b.beenden()
        Fenster(self.get_application(), self.ssh.demo).present()
        self.destroy()

    def auffrischen(self):
        seite = self.nav.get_visible_page()
        if isinstance(seite, ServerSeite):
            seite.auffrischen()
        else:
            for b in self.beobachter:
                b.auffrischen()

    def sichtbare(self):
        return [b for b in self.beobachter if self.gruppe in ("", b.server.gruppe)]

    def sammeln(self):
        if self.beobachter:
            Sammeldialog(self, self.sichtbare()).present(self)

    def alle_updaten(self):
        if self.beobachter:
            Sammeldialog(self, self.beobachter, True).present(self)

    # --- Rechte ---
    def mit_rechten(self, liste, dann, abbruch=lambda: None):
        """Holt fehlende sudo-Passwörter und ruft dann(PCs, auf denen es geht) auf. Ein Dialog für alle zusammen."""
        def pruefen():
            offen, gut, weg = [], [], []
            for b in liste:
                try:
                    (offen if self.ssh.braucht_passwort(b.server) else gut).append(b)
                except verbindung.Fehler as f:
                    weg.append(f"{b.server.name}: {f}")
            return offen, gut, weg

        def geprueft(ergebnis, f):
            if f:
                self.melden(str(f))
                abbruch()
                return
            offen, gut, weg = ergebnis
            if weg:
                self.melden("\n".join(weg))
            if offen:
                self._passwort_holen(offen, gut, dann, abbruch)
            elif gut or not liste:
                dann(gut)
            else:
                abbruch()
        im_hintergrund(pruefen, geprueft)

    def _passwort_holen(self, offen, gut, dann, abbruch, fehler=""):
        def probieren(passwort):
            def arbeit():
                noch, weg, meldung = [], [], ""
                for b in offen:
                    try:
                        self.ssh.passwort_merken(b.server, passwort)
                        gut.append(b)
                    except verbindung.Fehler as f:
                        if f.art == "passwort":
                            noch.append(b)
                            meldung = str(f)
                        else:
                            weg.append(f"{b.server.name}: {f}")
                return noch, weg, meldung

            def fertig(ergebnis, f):
                noch, weg, meldung = ergebnis or ([], [str(f)], "")
                if weg:
                    self.melden("\n".join(weg))
                if noch:
                    self._passwort_holen(noch, gut, dann, abbruch, meldung)
                elif gut:
                    dann(gut)
                else:
                    abbruch()
            im_hintergrund(arbeit, fertig)
        passwort_fragen(self, [b.server.name for b in offen], probieren, abbruch, fehler)

    def ueberall_suchen(self):
        """Paketlisten auf allen erreichbaren PCs neu laden, ohne Protokollfenster."""
        offen = [b for b in self.beobachter if b.status == "online" and not b.vorgang and b.system and b.system.paket in skripte.BEFEHLE]
        if not offen:
            self.melden(tr("Gerade ist kein PC bereit."))
            return
        frei = [b for b in offen if b.system.paket == "dnf"]
        self.mit_rechten([b for b in offen if b not in frei], lambda gut: self._ueberall_suchen(frei + gut), lambda: self._ueberall_suchen(frei))

    def _ueberall_suchen(self, offen):
        offen = [b for b in offen if not b.vorgang]
        rest, schlecht = len(offen), []

        def fertig(b, rc, fehler):
            nonlocal rest
            rest -= 1
            if fehler or rc:
                schlecht.append(b.server.name)
            self.vorgang(b, "")
            b.auffrischen()
            if not rest:
                self.melden(tr("Suche nach Updates fehlgeschlagen bei: {}").format(", ".join(schlecht)) if schlecht
                            else tr("Suche nach Updates abgeschlossen."))
        for b in offen:
            self.vorgang(b, tr("Sucht Updates …"))
            im_hintergrund(lambda b=b: self.ssh.verfolgen(b.server, skripte.aktion("listen", b.system.paket), lambda _z: None),
                           lambda rc, fehler, b=b: fertig(b, rc, fehler))

    def exportieren(self):
        def gewaehlt(dialog, ergebnis):
            try:
                ziel = dialog.save_finish(ergebnis)
            except GLib.Error:      # abgebrochen
                return
            try:
                Path(ziel.get_path()).write_text(verbindung.als_text([b.server for b in self.beobachter]))
                self.melden(tr("Geräteliste exportiert. Sie enthält Adressen, aber keine Schlüssel."))
            except (OSError, TypeError) as e:
                self.melden(tr("Export fehlgeschlagen: {}").format(e))
        Gtk.FileDialog(initial_name="familytux-server.json").save(self, None, gewaehlt)

    def importieren(self):
        if self.ssh.demo:
            self.melden(tr("In der Demo bleibt die Geräteliste, wie sie ist."))
            return

        def gewaehlt(dialog, ergebnis):
            try:
                quelle = dialog.open_finish(ergebnis)
            except GLib.Error:
                return
            try:
                self.uebernehmen(verbindung.aus_text(Path(quelle.get_path()).read_text()))
            except (OSError, ValueError, TypeError) as e:
                self.melden(tr("Import fehlgeschlagen: {}").format(e))
        Gtk.FileDialog().open(self, None, gewaehlt)

    def uebernehmen(self, liste):
        da = {(b.server.adresse, b.server.port, b.server.benutzer) for b in self.beobachter}
        neu = [s for s in liste if (s.adresse, s.port, s.benutzer) not in da]
        self.beobachter += [self._beobachten(s) for s in neu]
        self._sichern()
        self.melden(tr("{} PCs übernommen, {} schon vorhanden.").format(len(neu), len(liste) - len(neu)))

    def _karten_bauen(self):
        namen = list(verbindung.gruppen([b.server for b in self.beobachter]))
        if self.gruppe not in namen:
            self.gruppe = ""
        leeren(self.gruppenleiste)
        if namen:
            schalter = Adw.ToggleGroup()
            schalter.add(Adw.Toggle(name="alle", label=tr("Alle")))
            for i, g in enumerate(namen):
                schalter.add(Adw.Toggle(name=str(i), label=g))
            schalter.set_active_name(str(namen.index(self.gruppe)) if self.gruppe else "alle")
            schalter.connect("notify::active-name", lambda s, _p: self._gruppe_waehlen(
                "" if s.get_active_name() == "alle" else namen[int(s.get_active_name())]))
            self.gruppenleiste.append(schalter)
        self.gruppenleiste.set_visible(bool(namen))
        self.sammelknopf.set_visible(len(self.beobachter) > 1)
        self._karten_fuellen()

    def gruppen_verwalten(self):
        def setzen(neu):
            for b, g in zip(self.beobachter, neu):
                b.server.gruppe = g         # nur ein Etikett, die Verbindung läuft weiter
            self._sichern()
        Gruppendialog(lambda: [b.server for b in self.beobachter], setzen).present(self)

    def _gruppe_waehlen(self, gruppe):
        self.gruppe = gruppe
        self._karten_fuellen()

    def _karten_fuellen(self):
        k = self.karten.get_first_child()
        while k:
            k.get_child().loesen()
            k = k.get_next_sibling()
        leeren(self.karten)
        for b in self.sichtbare():
            kind = Gtk.FlowBoxChild(child=Karte(b, self.oeffnen, self.unterwegs.versuch), focusable=False)
            self.karten.append(kind)
        self.stapel.set_visible_child_name("karten" if self.beobachter else "leer")

    def oeffnen(self, b, reiter="uebersicht"):
        seite = self.nav.get_visible_page()
        if getattr(seite, "b", None) is not b:
            seite = ServerSeite(b, self)
            self.nav.push(seite)
        seite.reiter.set_visible_child_name(reiter if reiter != "zeit" or seite.zeit_reiter.get_visible() else "uebersicht")

    def melden(self, t):
        self.hinweise.add_toast(Adw.Toast(title=GLib.markup_escape_text(t), timeout=6))

    # --- Geräteliste ---
    def _sichern(self):
        if not self.ssh.demo:
            verbindung.speichern([b.server for b in self.beobachter])
            self.nachholliste.behalten([b.server for b in self.beobachter])
            self.steuerregeln.behalten([b.server for b in self.beobachter])
        self._karten_bauen()

    def _dazu(self):
        """Übernimmt einen frisch gekoppelten PC."""
        def dazu(s):
            alt = next((b for b in self.beobachter if b.server.adresse == s.adresse), None)
            if alt:         # neu gekoppelt, der bisherige Eintrag bekommt den neuen Zugang
                alt.beenden()
                self.melder.vergessen(alt)
                self._zeit_vergessen(alt)
                self.steuerregeln.umziehen(alt.server, s)
                self.protokoll.umziehen(alt.server, s)
                self.beobachter[self.beobachter.index(alt)] = self._beobachten(s)
            else:
                self.beobachter.append(self._beobachten(s))
            self._sichern()
            self.melden(tr("{} ist verbunden.").format(s.name))
            if not self.zeiten.plan(s):
                b = next(b for b in self.beobachter if b.server is s)
                self.stufe_waehlen(b, self, lambda: None if self.steuerregeln.erwachsen(s) else self._kinder_pc(s), tr("Weiter"))
        return dazu

    def hinzufuegen(self):
        Koppeldialog(self._dazu(), lambda: self.bearbeiten(None), lambda: Einladungsdialog(self).present(self), self.ssh.demo).present(self)

    # --- Einladungen ---
    def einladungen_suchen(self):
        """Hält im Netz Ausschau, solange eine Einladung offen ist. Das macht Avahi, FamilyTux selbst wartet nur."""
        if self._einladungssuche:
            self._einladungssuche.beenden()
            self._einladungssuche = None
        offen = self.einladungen.offen()
        if self.ssh.demo and offen:
            GLib.timeout_add(6000, lambda: self._zahl_zeigen(next(iter(offen)), "laptop.local", None) and False)
        elif offen:
            self._einladungssuche = Suche(lambda *_: None, lambda _n: None, self._eingeladener)

    def _eingeladener(self, kennung, host, ip, port):
        nummer = self.einladungen.zu(kennung)
        if not nummer or ":" in ip:
            return
        if self._koppelt:       # eine Frage nach der anderen
            self._naechste[kennung] = (host, ip, port)
            return
        self._koppelt = True

        def da(anfrage, fehler):
            if fehler:
                self.melden(str(fehler))
                self._koppeln_frei()
            else:
                self._zahl_zeigen(nummer, host, anfrage)
        im_hintergrund(lambda: Anfrage(ip, port, nummer, eigener_schluessel()), da)

    def _koppeln_frei(self):
        self._koppelt = False
        if self._naechste:
            kennung = next(iter(self._naechste))
            self._eingeladener(kennung, *self._naechste.pop(kennung))

    def _zahl_zeigen(self, nummer, host, anfrage):
        e = self.einladungen.offen().get(nummer)
        if not e:       # gerade zurückgezogen
            self._koppeln_frei()
            return
        titel = tr("„{}“ möchte sich koppeln").format(e["name"])
        self._benachrichtigen("einladung", titel, tr("Vergleiche die Zahl in FamilyTux."))

        def antwort(ja):
            self.get_application().withdraw_notification("einladung")
            if not ja:
                if anfrage:
                    im_hintergrund(anfrage.nein, lambda *_: None)
                self._koppeln_frei()
                return
            im_hintergrund(arbeit, fertig)

        def arbeit():
            if not anfrage:
                return Server(e["name"], host, "familie", 0, "", e["gruppe"])
            return koppeln.eintragen(e["name"], e["gruppe"], host, anfrage.ja())

        def fertig(server, fehler):
            if fehler:
                self.melden(str(fehler))
            else:
                self.einladungen.weg(nummer)
                self._dazu()(server)
                self.einladungen_suchen()
            self._koppeln_frei()
        zahl_fragen(self, e["name"], anfrage.zahl if anfrage else "274815", antwort)
        self.present()

    def _kinder_pc(self, server):
        for b in self.beobachter:
            if b.server is server:
                self.oeffnen(b, "zeit")
                self.nav.get_visible_page().zeit.einrichten()

    def bearbeiten(self, b):
        def sichern(s):
            neu = self._beobachten(s)
            if b:
                b.beenden()
                self.melder.vergessen(b)
                self._zeit_vergessen(b)
                self.zeiten.umziehen(b.server, s)
                self.steuerregeln.umziehen(b.server, s)
                self.protokoll.umziehen(b.server, s)
                self.unterwegs.umziehen(b.server, s)
                self.beobachter[self.beobachter.index(b)] = neu
                self.nav.pop_to_tag("start")
            else:
                self.beobachter.append(neu)
            self._sichern()
        if b and b.vorgang:
            self.melden(tr("Bitte warten, bis der laufende Vorgang fertig ist."))
            return
        ServerDialog(b.server if b else None, sichern).present(self)

    def entfernen(self, b):
        if b.vorgang:
            self.melden(tr("Bitte warten, bis der laufende Vorgang fertig ist."))
            return

        def weg():
            b.beenden()
            self.melder.vergessen(b)
            self._zeit_vergessen(b)
            self.beobachter.remove(b)
            self.nav.pop_to_tag("start")
            self._sichern()
        if b.server.benutzer == Helfer.BENUTZER and b.status == "online":
            self._entkoppeln(b, weg)
            return
        self._fragen(tr("„{}“ entfernen?").format(b.server.name), tr("Der PC ist gerade nicht erreichbar. Der Eintrag verschwindet nur hier, aufgeräumt wird dort nichts. Schalte ihn zum Entkoppeln besser erst ein.")
                     if b.server.benutzer == Helfer.BENUTZER else tr("Der Eintrag verschwindet nur aus FamilyTux. Am PC ändert sich nichts."),
                     tr("Entfernen"), weg, True)

    def _entkoppeln(self, b, weg):
        """Räumt auch auf dem PC auf: Bildschirmzeit, Programm, Schlüssel und Konto. Danach steht da, was weg ist und was blieb."""
        z = self.zeiten.plan(b.server)
        haken = Gtk.CheckButton(label=tr("Auch das Konto „{}“ löschen, mit allen Dateien darin. Das lässt sich nicht rückgängig machen.").format(z.konto)) if z else None

        def arbeit(kinderkonto):
            if self.ssh.demo:
                time.sleep(1.5)
                return [tr("Das Programm FamilyTux")], [], []
            if z:
                self.zeiten.entfernen(b.server)
            lage = betreuung.entkoppeln(self.ssh, b.server, eigener_schluessel(), bool(z), kinderkonto)
            # Die offene Verbindung gehört noch dem alten Konto. Nach einem neuen Koppeln wäre sie die falsche.
            self.ssh.neu_anmelden(b.server)
            try:
                self.unterwegs.pc_weg(self.ssh, b.server)
            except verbindung.Fehler:       # Der Server behält den Eintrag bis zur nächsten Änderung. Ohne Gegenstelle nützt er niemandem.
                pass
            return lage

        def fertig(lage, fehler):
            self.vorgang(b, "")
            if fehler:
                self.melden(str(fehler))
                return
            weg()
            geloescht, geblieben, offen = lage
            if z and not (haken and haken.get_active()):
                geblieben = [tr("Das Konto „{}“ mit allen Dateien").format(z.konto), *geblieben]
            self._aufgeraeumt(b.server.name, geloescht, [*geblieben, tr("Updates und Programme, die du dort installiert hast")], offen)

        def ja():
            konto = z.konto if haken and haken.get_active() else ""
            self.vorgang(b, tr("Wird entkoppelt …"))
            im_hintergrund(lambda: arbeit(konto), fertig)
        if haken:
            haken.get_last_child().set_wrap(True)
        self._fragen(tr("„{}“ entkoppeln?").format(b.server.name), tr("FamilyTux räumt dort alles wieder weg: das Programm, die Bildschirmzeit, sein Konto und seinen Schlüssel. "
                     "Das dauert bis zu zwei Minuten. Danach kommst du von hier nicht mehr an den PC."), tr("Entkoppeln"), ja, True, dazu=haken)

    def _aufgeraeumt(self, name, geloescht, geblieben, offen):
        d = Adw.AlertDialog(heading=tr("„{}“ ist entkoppelt").format(name))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for titel, symbol, zeilen in ((tr("Das ging nicht, bitte dort von Hand"), "dialog-warning-symbolic", offen), (tr("Entfernt"), "object-select-symbolic", geloescht),
                                      (tr("Geblieben"), "go-next-symbolic", geblieben)):
            if zeilen:
                box.append(text(titel, "heading"))
            for z in zeilen:
                reihe = Gtk.Box(spacing=8, margin_bottom=2)
                reihe.append(Gtk.Image(icon_name=symbol, valign=Gtk.Align.START, margin_top=2))
                reihe.append(text(z, wrap=True, ellipsize=0, hexpand=True, selectable=symbol == "dialog-warning-symbolic"))
                box.append(reihe)
        d.set_extra_child(box)
        d.add_response("ok", tr("Fertig"))
        d.present(self)

    # --- das kleine Programm auf dem betreuten PC ---
    def _klient_pruefen(self, b):
        """Nach einem Update von FamilyTux bekommt jeder betreute PC das passende kleine Programm von hier. Dort muss niemand etwas tun."""
        if self.ssh.demo or b.status != "online" or b.vorgang or not b.system or b.system.paket != "dnf":
            return
        kinder_pc = bool(self.zeiten.plan(b.server))
        if time.monotonic() < self._klient_wann.get((b, kinder_pc), 0):
            return
        self._klient_wann[b, kinder_pc] = float("inf")

        def geprueft(noetig, fehler):
            if fehler or not noetig or b not in self.beobachter:
                if fehler:
                    self._klient_wann[b, kinder_pc] = time.monotonic() + NOCHMAL
                return
            if b.vorgang:           # gleich noch einmal
                self._klient_wann.pop((b, kinder_pc))
                return
            self.vorgang(b, tr("Bringt FamilyTux auf Stand …"))
            im_hintergrund(lambda: betreuung.einspielen(self.ssh, b.server), fertig)

        def fertig(_r, fehler):
            if fehler:
                self._klient_wann[b, kinder_pc] = time.monotonic() + SPAETER
                self.melden(tr("FamilyTux auf „{}“ ließ sich nicht auf Stand bringen: {}").format(b.server.name, fehler))
            else:
                self.melden(tr("FamilyTux auf „{}“ ist jetzt auf demselben Stand wie hier.").format(b.server.name))
            self.vorgang(b, "")
        im_hintergrund(lambda: not self.ssh.braucht_passwort(b.server) and betreuung.braucht_neues(self.ssh, b.server, kinder_pc), geprueft)

    def terminal(self, b):
        try:
            self.ssh.terminal(b.server)
        except verbindung.Fehler as f:
            self.melden(str(f))

    # --- Aktionen auf dem PC ---
    def _fragen(self, titel, inhalt, ja_text, ja, gefahr=False, nein_text="", dazu=None, nein=None):
        d = Adw.AlertDialog(heading=titel, body=inhalt, extra_child=dazu)
        d.add_response("nein", nein_text or tr("Abbrechen"))
        d.add_response("ja", ja_text)
        d.set_response_appearance("ja", Adw.ResponseAppearance.DESTRUCTIVE if gefahr else Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("nein")
        d.set_close_response("nein")
        d.connect("response", lambda _d, r: ja() if r == "ja" else (nein() if nein else None))
        d.present(self)

    def vorgang(self, b, t):
        b.vorgang = t
        b.emit("neu")

    def _einreihen(self, b, name, was, art):
        """Läuft auf dem PC schon etwas, kommt die nächste Aktion danach von selbst dran."""
        if any(a[:3] == (name, was, art) for a in b.schlange):
            self.melden(tr("Das steht schon an."))
            return

        def dazu():
            # Entfernen fragt erst, wenn es dran ist, weil vorher niemand weiß, was alles mitgeht.
            b.schlange.append((name, was, art, name != "entfernen"))
            b.emit("neu")
            self.melden(tr("„{}“ kommt auf „{}“ als Nächstes von selbst dran.").format(tr(TITEL[name]), b.server.name))
        if name == "aufraeumen":
            self._fragen(tr("„{}“ danach aufräumen?").format(b.server.name), tr("Sobald der laufende Vorgang fertig ist, entfernt FamilyTux nicht mehr benötigte Pakete und alte Downloads."),
                         tr("Aufräumen"), dazu)
        else:
            dazu()

    def _schlange_pruefen(self, b):
        """Startet die nächste eingereihte Aktion, sobald der PC frei ist."""
        if b.schlange and not b.vorgang and not b.belegt:
            GLib.idle_add(lambda: self._schlange_weiter(b) and False)

    def _schlange_weiter(self, b):
        if b.vorgang or b.belegt or not b.schlange or b not in self.beobachter or b.status == "verbinde":
            return
        if b.status != "online":
            b.schlange.clear()
            self.melden(tr("„{}“ ist nicht mehr erreichbar. Die eingereihten Aktionen starten nicht.").format(b.server.name))
            b.emit("neu")
            return
        self.paket(b, *b.schlange.pop(0))

    def schlange_leeren(self, b):
        b.schlange.clear()
        b.emit("neu")

    def _paket_frei(self, b):
        """Vorschau und Rückfrage sind vorbei, ohne dass etwas startet."""
        b.belegt = False
        b.emit("neu")

    def paket(self, b, name, was=(), art="", bestaetigt=False):
        """Paketaktion mit Vorschau und Rückfrage. was: Paketnamen, art: "flatpak" für Programme von dort, bestaetigt: schon beim Einreihen gefragt"""
        if not b.system:
            return
        if b.vorgang or b.belegt:
            self._einreihen(b, name, was, art)
            return
        b.belegt = True         # bis die Aktion läuft oder jemand abbricht
        art = art or b.system.paket
        titel = tr("{} auf „{}“?").format(tr(TITEL[name]), b.server.name)
        if was:
            titel = (tr("„{}“ von „{}“ entfernen?") if name == "entfernen" else tr("„{}“ auf „{}“ installieren?")).format(was[-1], b.server.name)
        if name == "listen" or art == "flatpak":
            if name == "listen" or bestaetigt:
                self._paket_start(b, name, art, was)
            else:
                self._fragen(titel, tr("Ein Flatpak-Programm, für alle Benutzer dieses PCs."), tr(TITEL[name]),
                    lambda: self._paket_start(b, name, art, was), name == "entfernen", nein=lambda: self._paket_frei(b))
            return
        self.vorgang(b, tr("Prüfe …"))

        def fertig(ergebnis, fehler):
            self.vorgang(b, "")
            if fehler:
                self.melden(str(fehler))
                self._paket_frei(b)
                return
            text, (alt, neu, weg) = ergebnis
            if name == "aufraeumen" and auswertung.laufender_kernel_faellt_weg(text):
                self.melden(tr("Der laufende Kernel würde entfernt. Bitte den PC zuerst neu starten."))
                self._paket_frei(b)
                return
            if UNENTBEHRLICH.intersection(weg):
                self.melden(tr("Dabei würde {} entfernt. Ohne das käme FamilyTux nicht mehr auf den PC.").format(
                    ", ".join(sorted(UNENTBEHRLICH.intersection(weg)))))
                self._paket_frei(b)
                return
            if name == "aufraeumen":
                self._aufraeumen_fragen(b, weg, auswertung.apt_cache(text), bestaetigt)
                return
            if bestaetigt and not weg and (neu or alt or name == "upgrade"):
                self._paket_start(b, name, art, was)    # Ob Flatpaks offen sind, weiß b.system so kurz nach dem Suchen noch nicht.
                return
            programme = [u.name for u in b.system.updates if u.flatpak] if name in ("upgrade", "voll") else []
            if not (alt or neu or weg or programme):
                self.melden(tr("Es gibt nichts zu tun.") if was else tr("Es gibt nichts zu installieren."))
                self._paket_frei(b)
                return
            teile = []
            if alt:
                teile.append(tr("Aktualisiert: {}").format(len(alt)))
            if programme:
                teile.append(tr("Flatpak-Programme: {}").format(", ".join(programme)))
            if neu:
                teile.append(tr("Neu installiert: {}").format(", ".join(neu)))
            if weg:
                teile.append(tr("Entfernt: {}").format(", ".join(weg)))
            if not was:
                teile.append(tr("Dienste können dabei kurz neu starten."))
            self._fragen(titel, "\n".join(teile),
                         tr("Entfernen") if name == "entfernen" else tr("Installieren"), lambda: self._paket_start(b, name, art, was), bool(weg),
                         nein=lambda: self._paket_frei(b))

        def pruefen():
            text = self.ssh.ausfuehren(b.server, skripte.vorschau(name, art, was), 240)
            return text, auswertung.vorschau(text, art)
        im_hintergrund(pruefen, fertig)

    def _aufraeumen_fragen(self, b, weg, cache, bestaetigt):
        if not weg and not cache:
            self.melden(tr("Es gibt nichts aufzuräumen."))
            self._paket_frei(b)
            return
        if bestaetigt:
            self._paket_start(b, "aufraeumen", b.system.paket)
            return
        teile = []
        if weg:
            teile.append(tr("Nicht mehr benötigte Pakete ({}): {}").format(len(weg), ", ".join(weg)))
        if cache:
            teile.append(tr("Heruntergeladene Paketdateien: {}").format(auswertung.groesse(cache)))
        self._fragen(tr("„{}“ aufräumen?").format(b.server.name), "\n\n".join(teile), tr("Aufräumen"),
                     lambda: self._paket_start(b, "aufraeumen", b.system.paket), bool(weg), nein=lambda: self._paket_frei(b))

    def _paket_start(self, b, name, art, was=()):
        if name == "listen" and art == "dnf":       # braucht kein root
            self._paket_los(b, name, art, was)
        else:
            self.mit_rechten([b], lambda gut: self._paket_los(b, name, art, was), lambda: self._paket_frei(b))

    # --- Bildschirmzeit ---
    def _zeit_abgleichen(self, b):
        """Einmal in der Minute: Regeln nachreichen, gezählte Zeit holen und sehen, ob das Kind etwas fragt. Kommt bei jeder Messung vorbei."""
        if b.status != "online" or not self.zeiten.plan(b.server):
            return
        self._zeit_warten(b)
        if time.monotonic() < self._zeit_wann.get(b, 0):
            return
        self._zeit_wann[b] = time.monotonic() + ZEIT_TAKT

        def fertig(_r, fehler):
            b.zeitfehler = str(fehler) if fehler else ""
            self._stumm[b] = self._stumm.get(b, 0) + 1 if fehler and b.status == "online" else 0
            if self._stumm[b] >= STUMM:
                self.zeiten.dienst_stumm(b.server)
            self._alarme_zeigen(b)
            self._zeit_frage(b)
            if b in self.beobachter:
                self._anruf_annehmen(b)
                b.emit("neu")
                if not fehler:
                    self._dienst_erneuern(b)
        im_hintergrund(lambda: self.zeiten.abgleichen(b.server), fertig)

    def _alarme_zeigen(self, b):
        """Was am PC des Kindes neu auffällt. Nachlesen lässt es sich danach im Reiter „Regeln“."""
        neue, z = self.zeiten.neue_alarme(b.server), self.zeiten.plan(b.server)
        for a in neue:
            t, dazu = alarme.satz(a)
            self.protokoll.dazu(b.server, protokoll.ALARM, konto=z.konto, text=a["art"], datei=a["name"])
            self._benachrichtigen(f"alarm-{b.server.name}-{a['art']}-{a['name']}", tr("Auffällig bei {}").format(z.konto) + ": " + t, dazu)
        if neue:
            h = Adw.Toast(title=GLib.markup_escape_text(tr("Auffällig bei {}").format(z.konto) + ": " + alarme.satz(neue[-1])[0]), button_label=tr("Ansehen"), timeout=20)
            h.connect("button-clicked", lambda _h: self.oeffnen(b, "zeit"))
            self.hinweise.add_toast(h)

    def _post_pruefen(self, b):
        if not self.ssh.demo and b in getattr(self, "beobachter", ()):
            self.postfach.pruefen(b)

    def _zeit_warten(self, b):
        """Der Dienst meldet sich, sobald sich etwas ändert. So kommt eine Frage des Kindes sofort an, ohne dass ständig jemand nachsieht."""
        if b in self._wartet or not (self.zeiten.lage(b.server) or {}).get("rev"):
            return                  # ein älterer Dienst kann das nicht
        self._wartet.add(b)

        def fertig(neues, fehler):
            self._wartet.discard(b)
            if b not in self.beobachter or fehler:
                return              # die nächste Messung versucht es wieder
            if neues:
                self._zeit_wann.pop(b, None)
                self._zeit_abgleichen(b)
            else:
                self._zeit_warten(b)
        im_hintergrund(lambda: self.zeiten.warten(b.server), fertig)

    def _dienst_erneuern(self, b):
        """Nach einem Update von FamilyTux bekommt der betreute PC den passenden Dienst von selbst, wenn dafür kein Passwort nötig ist."""
        z = self.zeiten.plan(b.server)
        if b in self._erneuert or b.vorgang or not z or not z.version or z.version == DIENST:
            return
        self._erneuert.add(b)       # nur einmal versuchen, sonst bleibt der Knopf im Reiter „Regeln“

        def arbeit():
            if self.ssh.braucht_passwort(b.server):
                return False
            arch, _konten = self.zeiten.konten(b.server)
            self.zeiten.einrichten(b.server, arch, z.konto, z.abgeriegelt)
            return True

        def fertig(neu, fehler):
            if fehler:
                b.zeitfehler = str(fehler)
            elif neu:
                self.melden(tr("Der Dienst für die Bildschirmzeit auf „{}“ ist jetzt aktuell.").format(b.server.name))
            b.emit("neu")
        im_hintergrund(arbeit, fertig)

    def _zeit_frage(self, b):
        """Zeigt eine neue Frage des Kindes einmal an und räumt sie weg, wenn sie beantwortet ist."""
        z = self.zeiten.plan(b.server)
        neu, alt = z.frage.get("at") if z else None, self._fragen_da.get(b)
        if neu == (alt[0] if alt else None):
            return
        if alt:
            self._fragen_da.pop(b)
            alt[1].dismiss()
            self.get_application().withdraw_notification("zeitfrage-" + b.server.name)
        if neu:
            titel = tr("{} möchte noch {} Minuten").format(z.konto, z.frage["minutes"])
            hinweis = Adw.Toast(title=GLib.markup_escape_text(titel), button_label=tr("Ansehen"), timeout=0)
            hinweis.connect("button-clicked", lambda _h: self.oeffnen(b, "zeit"))
            self._fragen_da[b] = neu, hinweis
            self.protokoll.dazu(b.server, protokoll.ZEIT, neu, z.konto, str(z.frage["minutes"]))
            self.hinweise.add_toast(hinweis)
            ziel = GLib.Variant("(ss)", (b.server.name, neu))
            self._benachrichtigen("zeitfrage-" + b.server.name, titel, b.server.name, ((tr("Ja"), "app.zeit-ja", ziel), (tr("Nein"), "app.zeit-nein", ziel)))

    # --- Steuern und Anrufen nach Alter ---
    def stufe_setzen(self, b, stufe, wer=None, name=None):
        """Legt fest, wer an diesem PC sitzt, wie man dort heißt und ob sich Steuern und Anrufe dort ablehnen lassen."""
        self.steuerregeln.setzen(b.server, stufe, wer, name)
        self._steuerregel_pruefen(b)
        self._zeit_wann.pop(b, None)        # Davon hängt auch ab, ob die Sperrlisten gelten und wer in ihren Hinweisen steht.
        self._zeit_abgleichen(b)
        b.emit("neu")

    def stufe_waehlen(self, b, fenster, dann=lambda: None, knopf=""):
        """Fragt, wer den PC benutzt, danach kommt dann()."""
        stufenwahl.fragen(fenster, b.server, self.steuerregeln, lambda *w: (self.stufe_setzen(b, *w), dann()), knopf or tr("Übernehmen"), bool(self.zeiten.plan(b.server)))

    def mit_stufe(self, b, fenster, dann, knopf):
        """Ist für diesen PC noch keine Stufe gewählt, erst fragen, dann dann() aufrufen."""
        if self.steuerregeln.stufe(b.server):
            dann()
            return
        self.stufe_waehlen(b, fenster, dann, knopf)

    def _steuerregel_pruefen(self, b):
        """Legt auf dem betreuten PC ab, wer dort ablehnen darf, damit es dort jeder nachlesen kann. Nur wenn nötig und ohne Passwortabfrage."""
        if self.ssh.demo or b.status != "online" or b.server.benutzer != Helfer.BENUTZER or b in self._stufe_laeuft:
            return
        z = self.zeiten.plan(b.server)
        zettel = self.steuerregeln.offen(b.server, z.konto if z else "")
        if not zettel:
            return
        self._stufe_laeuft.add(b)

        def fertig(_r, fehler):
            self._stufe_laeuft.discard(b)
            if not fehler:
                self.steuerregeln.angekommen(b.server, zettel)
        im_hintergrund(lambda: self.ssh.ausfuehren(b.server, skripte.steuerregel(zettel), 30), fertig)

    # --- Videoanruf ---
    def _anruf_offen(self, b):
        f = self._anrufe.get(b)
        if f and f.get_visible() and not f.fertig:
            f.present()
            return True
        return False

    def _anrufregel(self, b):
        r, z = self.steuerregeln, self.zeiten.plan(b.server)
        return steuern.anrufregel(r.stufe(b.server) or steuern.GROSS, r.nein(b.server, "anruf"), z.konto if z else "")

    def _anruf_verbinden(self, b, art):
        def verbinden(f):
            def da(p, fehler):
                if fehler:
                    f.beendet("abgerissen")
                    return

                def danach():
                    try:
                        p.wait(1)
                    except subprocess.TimeoutExpired:
                        p.terminate()
                        p.wait()
                f.stecken(p.stdout, p.stdin, danach=danach)
            im_hintergrund(lambda: self.ssh.anruf(b.server, art, self.steuerregeln.name(b.server) or mein_name(), self._anrufregel(b)), da)
        return verbinden

    def _anruffenster(self, b, art, verbinden, abgelehnt=None):
        f = self._anrufe[b] = Anruffenster(self.get_application(), b.server.name, art, verbinden, abgelehnt,
                                           **({"medien": self.ssh.medien} if self.ssh.demo else {}))
        f.present()
        return f

    def anrufen(self, b, fenster=None):
        if not self._anruf_offen(b):
            def los(_gut):
                f = self._anruffenster(b, "raus", self._anruf_verbinden(b, "klingeln"))
                f.nachher = lambda grund: self._anruf_vorbei(b, f, grund)       # vor dem ersten Zeichen von drüben, das kommt erst über GTK
            self.mit_stufe(b, fenster or self, lambda: self.mit_rechten([b], los), tr("Anrufen"))

    def _ruf_warten(self, b):
        """Ohne Bildschirmzeit gibt es dort keinen Dienst, der sich meldet. Dann hält hier eine offene SSH-Verbindung nach einem Klingeln Ausschau."""
        if self.ssh.demo or b in self._ruf_wartet or b.status != "online" or not self.steuerregeln.erwachsen(b.server) or \
                b.server.benutzer != Helfer.BENUTZER or self.zeiten.plan(b.server):
            return
        self._ruf_wartet.add(b)
        bekannt = self._rufe.get(b, "")

        def fertig(text, fehler):
            self._ruf_wartet.discard(b)
            if b not in self.beobachter or fehler:
                return              # die nächste Messung versucht es wieder
            self._rufe[b] = text.partition("@@ruf")[2].strip()
            self._anruf_annehmen(b)
            self._ruf_warten(b)
        im_hintergrund(lambda: self.ssh.ausfuehren(b.server, skripte.ruf_warten(bekannt), 80), fertig)

    def _anruf_vorbei(self, b, f, grund):
        """Merkt sich ein Nein, das zählt. Hat dort niemand abgelehnt und wurde hier aufgelegt, zählt es wieder von vorn. Liefert einen Satz dazu."""
        r, schluss = self.steuerregeln, f.leitung.schluss_info if f.leitung else {}
        if schluss.get("art") == "ablehnen" and schluss.get("zaehlt"):
            r.abgelehnt(b.server, "anruf")
            return r.danach(b.server, "anruf")
        if f.medien and not schluss and grund == "auflegen":
            r.zugelassen(b.server, "anruf")
        return ""

    def _anruf_annehmen(self, b):
        """Dort klingelt jemand. Das Fenster kommt für jeden Anruf nur einmal."""
        ueber_dienst = self.zeiten.anruf(b.server)
        wann = ueber_dienst or self._rufe.get(b, "")
        f = self._anrufe.get(b)
        if not wann and f and f.art == "rein":
            f.beendet("verpasst")   # Dort wurde wieder aufgelegt.
            self.protokoll.lage(b.server, protokoll.ANRUF, self._letzter_ruf.get(b, ""), "verpasst")
        if not wann or wann in self._geklingelt or self._anruf_offen(b):
            return
        self._geklingelt.add(wann)
        self._letzter_ruf[b] = wann
        z = self.zeiten.plan(b.server)
        self.protokoll.dazu(b.server, protokoll.ANRUF, wann, z.konto if z else "")
        verbinden = self._anruf_verbinden(b, "rueckruf")

        def antworten(ja, dann=lambda: None):
            self.protokoll.lage(b.server, protokoll.ANRUF, wann, "ja" if ja else "nein")
            if ueber_dienst:
                im_hintergrund(lambda: self.zeiten.anruf_antworten(b.server, wann, ja), lambda _r, _f: dann())
            elif ja:
                dann()              # Der Rückruf räumt das Klingeln dort weg.
            else:
                im_hintergrund(lambda: self.ssh.ausfuehren(b.server, skripte.ruf_ablehnen(wann)), lambda *_: None)
        self._anruffenster(b, "rein", lambda f: antworten(True, lambda: verbinden(f)), lambda: antworten(False))

    def _zeit_vergessen(self, b):
        self._zeit_wann.pop(b, None)
        self.postfach.vergessen(b)
        alt = self._fragen_da.pop(b, None)
        if alt:
            alt[1].dismiss()
            self.get_application().withdraw_notification("zeitfrage-" + b.server.name)

    def zeit_antworten(self, b, ja):
        """Antwort aus der Seite oder aus der Benachrichtigung"""
        z = self.zeiten.plan(b.server)
        wann = z.frage.get("at", "") if z else ""

        def fertig(_r, fehler):
            if fehler:
                self.melden(str(fehler))
            else:
                self.protokoll.lage(b.server, protokoll.ZEIT, wann, "ja" if ja else "nein")
            self._zeit_frage(b)
            b.emit("neu")
        im_hintergrund(lambda: self.zeiten.antworten(b.server, ja), fertig)

    def zeit_antwort(self, ziel, ja):
        name, wann = ziel.unpack()
        for b in self.beobachter:
            z = self.zeiten.plan(b.server)
            if b.server.name == name and z and z.frage.get("at") == wann:
                self.zeit_antworten(b, ja)

    # --- Updates nachholen ---
    def vormerken(self, b, an):
        self.nachholliste.setzen(b.server, an)
        b.vorgemerkt = an
        self._frage_weg(b)
        b.emit("neu")

    def _frage_weg(self, b):
        hinweis = self._gefragt.pop(b, None)
        if hinweis:
            hinweis.dismiss()

    def _nachholen_pruefen(self, b):
        if b.status != "online":
            self._frage_weg(b)
            return
        if not b.vorgemerkt or b.vorgang or b in self._gefragt or not b.system or b.system.paket not in skripte.BEFEHLE:
            return
        self._gefragt[b] = None

        def geprueft(offen, fehler):
            if fehler:                  # gleich wieder weg, dann eben beim nächsten Mal
                self._gefragt.pop(b, None)
            elif offen:
                self._nachholen_fragen(b)
            else:
                self._nachholen(b)
        im_hintergrund(lambda: self.ssh.braucht_passwort(b.server), geprueft)

    def _nachholen_fragen(self, b):
        t = tr("„{}“ ist wieder da. Für die vorgemerkten Updates fehlt noch das Passwort.").format(b.server.name)
        hinweis = Adw.Toast(title=t, button_label=tr("Eingeben …"), timeout=0, use_markup=False)
        hinweis.connect("button-clicked", lambda _h: self.mit_rechten([b], lambda gut: self._nachholen(b)))
        self._gefragt[b] = hinweis
        self.hinweise.add_toast(hinweis)
        self.aktion_zu_ende(tr("Updates nachholen"), t)

    def _nachholen(self, b):
        if b.vorgemerkt and not b.vorgang and b.status == "online":
            self._paket_los(b, "upgrade", b.system.paket, (), nachholen=True)

    def _paket_los(self, b, name, art, was, nachholen=False):
        """nachholen: ohne Fenster beginnen und vorher frische Paketlisten holen"""
        if not nachholen:
            b.belegt = False
        if b.vorgang:           # Dazwischen hat etwas anderes begonnen.
            if not nachholen:
                b.schlange.insert(0, (name, was, art, True))
                b.emit("neu")
            return
        self.vorgang(b, {"listen": tr("Sucht Updates …"), "aufraeumen": tr("Räumt auf …"), "installieren": tr("Installiert …"),
                         "entfernen": tr("Entfernt …")}.get(name, tr("Installiert Updates …")))
        titel = f"{tr(TITEL[name])}: {b.server.name}"
        p = Protokoll(titel)
        leiste = Hintergrundleiste(self, p, titel)
        if nachholen:
            leiste.verbergen()
        else:
            p.present(self)

        def zeile(z):
            p.zeile(z)
            leiste.stand(z)

        def fertig(t, fehler):
            self.vorgang(b, "")
            if getattr(fehler, "art", "") in ("sudo", "passwort"):
                self.ssh.rechte_vergessen(b.server)
            b.auffrischen()
            seite = self.nav.get_visible_page()
            if name != "listen" and isinstance(seite, ServerSeite) and seite.b is b:
                seite.software_veraltet()
            if b.vorgemerkt and name in ("upgrade", "voll"):
                if nachholen and getattr(fehler, "art", "") == "offline":
                    # Frisch aufgewacht hat ein Laptop oft noch kein Internet. Die Vormerkung bleibt, der nächste Versuch kommt von selbst.
                    GLib.timeout_add_seconds(NOCHMAL, lambda: self._frage_weg(b) or b.emit("neu") or False)
                    leiste.weg()
                    return
                elif nachholen or not fehler:
                    self.vormerken(b, False)
            t = str(fehler) if fehler else t
            p.fertig(t)
            leiste.fertig(t, not fehler)
            self.melden(f"{b.server.name}: {t}")
            self.aktion_zu_ende(titel, t)

        def arbeit():
            def melden(z):
                GLib.idle_add(lambda: zeile(z) and False)
            if nachholen:
                try:
                    sammeln.paketaktion(self.ssh, b, "listen", (), art, melden)
                except verbindung.Fehler as f:
                    raise verbindung.Fehler(str(f), f.art if f.art in ("sudo", "passwort") else "offline") from None
            return sammeln.paketaktion(self.ssh, b, name, was, art, melden)
        im_hintergrund(arbeit, fertig)

    def paketsuche(self, b, installiert, begriff=""):
        if b.vorgang or not b.system:
            return
        Paketsuche(b, installiert, lambda f: self.paket(b, "installieren", (f.quelle, f.name) if f.art == "flatpak" else (f.name,),
                                                        "flatpak" if f.art == "flatpak" else ""), begriff).present(self)

    def neustart_fragen(self, b):
        if b.vorgang:
            return
        self.vorgang(b, tr("Prüfe …"))

        def geprueft(ergebnis, fehler):
            self.vorgang(b, "")
            if fehler:
                self.melden(str(fehler))
                return
            wer, treiber = ergebnis
            teile = []
            if treiber:
                teile.append(tr("Achtung: Dem neuen Kernel fehlt der Netzwerktreiber {}. Nach dem Neustart wäre der PC wahrscheinlich nicht "
                                "mehr zu erreichen. Warte lieber, bis der Treiber gebaut ist.").format(", ".join(treiber)))
            if wer:
                teile.append(tr("Gerade angemeldet: {}. Nicht gespeicherte Arbeit und laufende Spiele gehen verloren.").format(", ".join(wer)))
            teile.append(tr("Der PC ist für kurze Zeit nicht erreichbar."))
            self._fragen(tr("„{}“ neu starten?").format(b.server.name), "\n\n".join(teile), tr("Neu starten"),
                         lambda: self.mit_rechten([b], lambda _gut: self._neustart(b)), True)
        im_hintergrund(lambda: sammeln.neustart_hindernis(self.ssh, b.server), geprueft)

    def _neustart(self, b):
        if b.vorgang:
            return
        self.vorgang(b, tr("Startet neu …"))
        self.melder.neustart_erwartet(b)

        def fertig(_r, fehler):
            self.vorgang(b, "")
            if getattr(fehler, "art", "") in ("sudo", "passwort"):
                self.ssh.rechte_vergessen(b.server)
            self.melden(str(fehler) if fehler else tr("{} startet neu.").format(b.server.name))
            b.auffrischen()
        im_hintergrund(lambda: self.ssh.neustarten(b.server, skripte.NEUSTART), fertig)


class App(Klient):
    inhalt = None           # eine Sicherung von FamilyTux selbst, die der nächste Start einsetzt

    def umziehen(self, inhalt):
        App.inhalt = inhalt
        self.quit()

    def __init__(self, demo=False, fuer_kind=False):
        super().__init__(demo, fuer_kind)
        self.betreut = "--betreut" in sys.argv
        zeigen = Gio.SimpleAction(name="zeigen")
        zeigen.connect("activate", lambda *_: self.activate())
        self.add_action(zeigen)
        for name, ja in (("zeit-ja", True), ("zeit-nein", False)):
            a = Gio.SimpleAction(name=name, parameter_type=GLib.VariantType("(ss)"))
            a.connect("activate", lambda _a, ziel, ja=ja: [f.zeit_antwort(ziel, ja) for f in self.get_windows() if isinstance(f, Fenster)])
            self.add_action(a)
        for aktion, (taste, _titel) in menue.KUERZEL.items():
            self.set_accels_for_action(aktion, [taste])

    def do_startup(self):
        Klient.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(FARBEN[i18n.farbe()])

    def _fenster(self):
        # Ein betreuter PC ist kein Adminplatz, es sei denn, jemand hat hier selbst schon PCs eingetragen.
        if self.fuer_kind:
            return super()._fenster()
        if self.betreut or not self.demo and not verbindung.laden() and (kind.betreut() or eingeladen()):
            return Betreutfenster(self, self.demo, self._verwaltung)
        return Fenster(self, self.demo)

    def _verwaltung(self, bisher):
        Adw.StyleManager.get_default().set_color_scheme(FARBEN[i18n.farbe()])
        Fenster(self, self.demo).present()
        bisher.close()


def main():
    if "--version" not in sys.argv:
        umzug.nach_neustart()
    rc = starten(App)
    if App.inhalt:
        umzug.neu_starten(App.inhalt)
    return rc
