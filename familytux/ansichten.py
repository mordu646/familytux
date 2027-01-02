"""Die Karte in der Übersicht und die Seite eines einzelnen PCs."""
import time

from gi.repository import Adw, Gio, GLib, GObject, Gtk, Pango

from . import auswertung, skripte, stufenwahl
from .auswertung import dauer, groesse
from .bausteine import Messbalken, Verlauf, leeren, marke, text
from .herkunft import SELBST
from .i18n import tr, zahl
from .protokolldialog import Protokolldialog
from .sicherung import ALT_NACH
from .sicherungsseite import Sicherungsseite
from .storeseite import Storeseite
from .unterwegs import wie_lange
from .verbindung import Fehler
from .nebenbei import im_hintergrund
from .waechter import TAKT_FERN
from . import blickfenster
from .werkzeuge import knopf
from .zeitseite import Zeitseite

STATUS = {"verbinde": "Verbinde …", "online": "Online", "offline": "Nicht erreichbar", "fehler": "Problem"}


def rate(w):
    return "–" if w is None else groesse(w, "/s")


def danach(b):
    return tr("Danach: {}").format(", ".join(tr(skripte.TITEL[a[0]]) for a in b.schlange))


def marken(b):
    """Alles, was Aufmerksamkeit braucht: [(Text, Art)]"""
    if b.vorgang:
        return [(b.vorgang, "")] + ([(danach(b), "")] if b.schlange else [])
    s = b.system
    m = [(tr("Updates vorgemerkt"), "")] if b.vorgemerkt else []
    if b.status != "online" or not s:
        return m
    if s.updates:
        n, sicher = len(s.updates), sum(u.sicherheit for u in s.updates)
        m.append((tr("{} Update" if n == 1 else "{} Updates").format(n)
                  + (tr(", {} Sicherheit").format(sicher) if sicher else ""),
                  "warnung" if sicher else ""))
    elif s.updates_unklar:
        m.append((tr("Updates unklar"), "warnung"))
    if s.neustart:
        m.append((tr("Neustart nötig"), "warnung"))
    if s.fehler:
        m.append((tr("{} Dienst fehlgeschlagen" if len(s.fehler) == 1 else "{} Dienste fehlgeschlagen").format(len(s.fehler)), "schlecht"))
    for z in s.zertifikate:
        if z.warnung:
            m.append((tr("Zertifikat abgelaufen") if z.warnung == "abgelaufen" else tr("Zertifikat läuft ab"),
                      "schlecht" if z.warnung == "abgelaufen" else "warnung"))
            break
    tage = b.sicherung_alter()
    if tage is not None and tage >= ALT_NACH:
        m.append((tr("Sicherung {} Tage alt").format(tage), "warnung"))
    if s.internet == -1:
        m.append((tr("Kein Ping ins Internet"), "warnung"))
    return m or [(tr("Alles aktuell"), "")]


class Karte(Gtk.Button):
    def __init__(self, b, oeffnen, versuch=lambda s: None):
        """versuch(server): wie weit die Suche von unterwegs ist, siehe unterwegs.py"""
        super().__init__(css_classes=["card", "karte"], width_request=300)
        self.b = b
        self.connect("clicked", lambda _k: oeffnen(b))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        kopf = Gtk.Box(spacing=10)
        self.punkt = Gtk.Box(css_classes=["punkt"], valign=Gtk.Align.CENTER)
        self.weg = text("", "caption", "dim-label", "numeric")
        kopf.append(self.punkt)
        kopf.append(text(b.server.name, "title-4", hexpand=True))
        kopf.append(self.weg)
        self.zeile = text("", "caption", "dim-label")
        self.werte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.cpu, self.ram, self.platte = Messbalken(tr("CPU")), Messbalken(tr("RAM")), Messbalken(tr("Speicher"))
        for w in (self.cpu, self.ram, self.platte):
            self.werte.append(w)
        self.netz = text("", "caption", "numeric", "dim-label")
        self.werte.append(self.netz)
        self.meldung = text("", wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, ellipsize=0, max_width_chars=34, valign=Gtk.Align.START, vexpand=True)
        self.marken = Adw.WrapBox(child_spacing=6, line_spacing=6)
        for w in (kopf, self.zeile, self.werte, self.meldung, self.marken):
            box.append(w)
        self.set_child(box)
        self._verbindung = b.connect("neu", lambda _b: self.zeigen())
        self.versuch = versuch
        self._uhr = GLib.timeout_add_seconds(5, lambda: self._meldung() or True)
        self.zeigen()

    def loesen(self):
        self.b.disconnect(self._verbindung)
        GLib.source_remove(self._uhr)

    def _meldung(self):
        v = None if self.b.status == "online" else self.versuch(self.b.server)
        self.meldung.set_label(tr("Von unterwegs: Sucht den PC, Versuch {}, seit {}.").format(v[1], wie_lange(v[0])) if v else self.b.meldung)

    def zeigen(self):
        b, m = self.b, self.b.metriken
        self.punkt.set_css_classes(["punkt", b.status])
        online = b.status == "online"
        self.weg.set_label(f"{b.weg[1]} · {b.weg[0]:.0f} ms" if online and b.weg else "")
        self.zeile.set_label(b.system.os if online and b.system else tr(STATUS[b.status]))
        self.werte.set_visible(online)
        self.meldung.set_visible(not online)
        self._meldung()
        if online and m:
            self.cpu.setzen(m.cpu)
            self.ram.setzen(m.ram)
            self.platte.setzen(m.platte)
            self.netz.set_label(f"↓ {rate(m.runter)}   ↑ {rate(m.hoch)}")
        leeren(self.marken)
        for t, art in marken(b):
            self.marken.append(marke(t, art))


class Eintrag(GObject.Object):
    def __init__(self, name, version, unter, rechts, gruppe="", paket=None):
        super().__init__()
        self.paket = paket          # auswertung.Paket, wenn die Zeile eins zeigt
        self.name, self.version, self.unter, self.rechts, self.gruppe = name, version, unter, rechts, gruppe
        self.suche = f"{name} {unter}".lower()


class Suchliste(Gtk.Box):
    """Durchsuchbare Liste, die auch mit einigen Tausend Paketen flott bleibt."""
    def __init__(self, hinweis, gruppen=(), entfernen=None):
        """gruppen: [(Kennung, Titel)] für die Umschalter über der Liste, leere Kennung = alle
        entfernen(paket): bekommt jede Zeile, deren Paket selbst installiert wurde, als Knopf"""
        self.entfernen = entfernen
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18, margin_start=18, margin_end=18)
        self.modell = Gio.ListStore(item_type=Eintrag)
        self.filter = Gtk.CustomFilter.new(lambda e: self.begriff in e.suche and self.gruppe in ("", e.gruppe))
        self.begriff = self.gruppe = ""
        gefiltert = Gtk.FilterListModel(model=self.modell, filter=self.filter)
        feld = Gtk.SearchEntry(placeholder_text=hinweis, hexpand=True)
        feld.connect("search-changed", self._suchen)
        self.zahl = text("", "dim-label", "numeric")
        kopf = Gtk.Box(spacing=12)
        kopf.append(feld)
        kopf.append(self.zahl)
        self.kopf = kopf
        gefiltert.connect("items-changed", lambda *_: self.zahl.set_label(str(gefiltert.get_n_items())))
        fabrik = Gtk.SignalListItemFactory()
        fabrik.connect("setup", self._bauen)
        fabrik.connect("bind", self._fuellen)
        liste = Gtk.ListView(model=Gtk.NoSelection(model=gefiltert), factory=fabrik, show_separators=True,
                             css_classes=["card"])
        self.stapel = Gtk.Stack(vexpand=True)
        self.stapel.add_named(Adw.Spinner(), "laden")
        self.stapel.add_named(Gtk.ScrolledWindow(child=liste, margin_bottom=18), "liste")
        self.fehler = Adw.StatusPage(icon_name="dialog-warning-symbolic", title=tr("Nicht geladen"))
        self.stapel.add_named(self.fehler, "fehler")
        self.append(kopf)
        self.gruppen = [(k, t, Adw.Toggle(name=k or "alle", label=t)) for k, t in gruppen]
        if gruppen:
            schalter = Adw.ToggleGroup(halign=Gtk.Align.START)
            for _k, _t, s in self.gruppen:
                schalter.add(s)
            schalter.connect("notify::active-name", self._gruppe_waehlen)
            self.append(schalter)
        self.append(self.stapel)

    def _gruppe_waehlen(self, schalter, _p):
        name = schalter.get_active_name()
        self.gruppe = "" if name == "alle" else name
        self.filter.changed(Gtk.FilterChange.DIFFERENT)

    def _suchen(self, feld):
        self.begriff = feld.get_text().lower()
        self.filter.changed(Gtk.FilterChange.DIFFERENT)

    def _bauen(self, _f, zelle):
        zeile = Gtk.Box(spacing=12, margin_top=8, margin_bottom=8, margin_start=12, margin_end=12)
        links = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        links.append(text())
        links.append(text("", "caption", "dim-label"))
        zeile.append(links)
        zeile.append(text("", "caption", "numeric", max_width_chars=32))
        zeile.append(text("", "caption", "dim-label", "numeric", xalign=1, width_chars=12))
        if self.entfernen:
            k = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text=tr("Entfernen …"), css_classes=["flat"], valign=Gtk.Align.CENTER)
            k.connect("clicked", lambda _k: self.entfernen(zelle.get_item().paket))
            zeile.append(k)
        zelle.set_child(zeile)

    def _fuellen(self, _f, zelle):
        e, links = zelle.get_item(), zelle.get_child().get_first_child()
        links.get_first_child().set_label(e.name)
        links.get_last_child().set_label(e.unter)
        version = links.get_next_sibling()
        version.set_label(e.version)
        rechts = version.get_next_sibling()
        rechts.set_label(e.rechts)
        if self.entfernen:
            # Unsichtbar statt weg, damit die Spalten untereinander bleiben.
            k = rechts.get_next_sibling()
            geht = bool(e.paket and e.paket.woher == SELBST)
            k.set_opacity(1 if geht else 0)
            k.set_sensitive(geht)

    def setzen(self, eintraege, fehler=None):
        if fehler:
            self.fehler.set_description(str(fehler))
            self.stapel.set_visible_child_name("fehler")
            return
        self.modell.splice(0, self.modell.get_n_items(), eintraege)
        for k, t, s in self.gruppen:
            s.set_label(f"{t} ({sum(k in ('', e.gruppe) for e in eintraege)})")
        self.stapel.set_visible_child_name("liste")


def eigenschaft(titel):
    return Adw.ActionRow(title=titel, css_classes=["property"], subtitle_selectable=True, use_markup=False)


REITER = (("Übersicht", "computer-symbolic"), ("Updates", "software-update-available-symbolic"), ("Software", "system-software-install-symbolic"),
          ("Dienste", "emblem-system-symbolic"), ("Regeln", "alarm-symbolic"), ("Sicherung", "drive-harddisk-symbolic"))


def kopfbreite(namen):
    """So breit wird die Kopfzeile einer PC-Seite, gemessen an einer Attrappe. So hat das Fenster schon beim Start die richtige Breite."""
    stapel = Adw.ViewStack()
    for titel, symbol in REITER:
        stapel.add_titled_with_icon(Gtk.Box(), titel, tr(titel), symbol)
    name = Adw.WindowTitle(subtitle="FamilyTux", margin_start=6)
    kopf = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=stapel, policy=Adw.ViewSwitcherPolicy.WIDE))
    kopf.pack_start(Gtk.Button(icon_name="go-previous-symbolic"))
    kopf.pack_start(name)
    fenster = Adw.Window(content=kopf)
    breiten = []
    for n in namen:
        name.set_title(n)
        breiten.append(kopf.measure(Gtk.Orientation.HORIZONTAL, -1)[1])
    fenster.destroy()
    return breiten


class ServerSeite(Adw.NavigationPage):
    def __init__(self, b, fenster):
        super().__init__(title=b.server.name)
        self.b, self.fenster, self._geladen, self._installiert = b, fenster, set(), set()
        self._updates_stand, self._gelesen = None, float("-inf")
        self.reiter = Adw.ViewStack()
        self.reiter.add_titled_with_icon(self._uebersicht(), "uebersicht", tr("Übersicht"), "computer-symbolic")
        self.updates_reiter = self.reiter.add_titled_with_icon(self._updates(), "updates", tr("Updates"),
                                                               "software-update-available-symbolic")
        self.software, self.dienste = Suchliste(tr("Paket suchen"), (
            ("", tr("Alle")), ("selbst", tr("Selbst installiert")), ("dazu", tr("Dazu nötig")), ("system", tr("Vom System"))), self._entfernen), Suchliste(tr("Dienst suchen"))
        self.dazu = Gtk.Button(label=tr("Paket hinzufügen …"))
        self.dazu.connect("clicked", lambda _k: fenster.paketsuche(b, self._installiert))
        self.software.kopf.append(self.dazu)
        self.store = Storeseite(b, fenster, lambda begriff="": fenster.paketsuche(b, self._installiert, begriff))
        self.softwarestapel = Gtk.Stack(vexpand=True)
        self.softwarestapel.add_named(self.store, "store")
        self.softwarestapel.add_named(self.software, "installiert")
        schalter = Adw.ToggleGroup(halign=Gtk.Align.CENTER, margin_top=12)
        schalter.add(Adw.Toggle(name="store", label=tr("Entdecken")))
        schalter.add(Adw.Toggle(name="installiert", label=tr("Installiert")))
        schalter.connect("notify::active-name", lambda s, _p: self.softwarestapel.set_visible_child_name(s.get_active_name()))
        beides = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        beides.append(schalter)
        beides.append(self.softwarestapel)
        self.reiter.add_titled_with_icon(beides, "software", tr("Software"), "system-software-install-symbolic")
        self.reiter.add_titled_with_icon(self.dienste, "dienste", tr("Dienste"), "emblem-system-symbolic")
        self.zeit = Zeitseite(b, fenster)
        self.zeit_reiter = self.reiter.add_titled_with_icon(self.zeit, "zeit", tr("Regeln"), "alarm-symbolic")
        self.sicherung = Sicherungsseite(b, fenster)
        self.reiter.add_titled_with_icon(self.sicherung, "sicherung", tr("Sicherung"), "drive-harddisk-symbolic")
        self.reiter.connect("notify::visible-child-name", lambda *_: self._listen_laden())

        self.kopf = kopf = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=self.reiter, policy=Adw.ViewSwitcherPolicy.WIDE))
        name = Adw.WindowTitle(title=b.server.name, subtitle="FamilyTux", margin_start=6)
        kopf.pack_start(name)
        self.unten = unten = Adw.ViewSwitcherBar(stack=self.reiter)
        self.aus = knopf("system-reboot-symbolic", tr("PC neu starten"), lambda: fenster.neustart_fragen(b))
        self.anruf = knopf("call-start-symbolic", tr("Videoanruf starten"), lambda: fenster.anrufen(b))
        self.blick = knopf("view-reveal-symbolic", tr("Auf den Bildschirm schauen"), lambda: blickfenster.oeffnen(fenster, b))
        self.werkzeuge = [
            [self.blick, self.anruf, knopf("utilities-terminal-symbolic", tr("Terminal auf dem anderen PC öffnen"), lambda: fenster.terminal(b)),
             knopf("view-refresh-symbolic", tr("Neu abfragen"), aktion="win.auffrischen"), self.aus],
            [knopf("document-open-recent-symbolic", tr("Protokoll dieses PCs"), lambda: Protokolldialog(fenster, b.server).present(fenster)),
             knopf("document-edit-symbolic", tr("Bearbeiten …"), lambda: fenster.bearbeiten(b)),
             knopf("user-trash-symbolic", tr("Aus FamilyTux entfernen …"), lambda: fenster.entfernen(b))]]

        self.banner = Adw.Banner(button_label=tr("Terminal öffnen"))
        self.banner.connect("button-clicked", lambda _b: fenster.vormerken(b, not b.vorgemerkt) if b.status == "offline" else fenster.entsperren() if b.fehlerart == "gesperrt" else fenster.terminal(b))
        ansicht = Adw.ToolbarView(content=self.reiter)
        ansicht.add_top_bar(kopf)
        ansicht.add_top_bar(self.banner)
        ansicht.add_bottom_bar(unten)
        # Passen Name und Reiter nicht nebeneinander, wandern die Reiter nach unten. Wie viel Platz sie brauchen, hängt von Schrift und
        # Sprache ab. Vorher zählt die Attrappe, danach misst breite_pruefen() nach.
        self.breite, = kopfbreite([b.server.name])
        self.schmal = schmal = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(f"max-width: {self.breite - 1}px"))
        schmal.add_setter(kopf, "title-widget", Adw.WindowTitle(title=b.server.name, subtitle="FamilyTux"))
        schmal.add_setter(name, "visible", False)
        schmal.add_setter(unten, "reveal", True)
        huelle = Adw.BreakpointBin(child=ansicht, width_request=300, height_request=300)
        huelle.add_breakpoint(schmal)
        self.set_child(huelle)
        self._verbindung = b.connect("neu", lambda _b: self.zeigen())
        self.connect("hidden", self._weg)
        self.connect("shown", lambda _s: self.breite_pruefen())
        self.connect("map", lambda _s: fenster.mitwachsen(self.breite))
        b.beobachten(True)
        self.zeigen()

    def breite_pruefen(self):
        """Kein Reiter soll abgeschnitten sein: Das Fenster wird breit genug, oder die Reiter wandern nach unten."""
        if self.unten.get_reveal() or not self.kopf.get_mapped() or self.fenster.nav.get_visible_page() is not self:
            return
        breite = self.kopf.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
        if breite != self.breite:
            self.breite = breite
            self.fenster.mitwachsen(breite)
            self.schmal.set_condition(Adw.BreakpointCondition.parse(f"max-width: {breite - 1}px"))

    def _weg(self, _s):
        if self._verbindung:
            self.b.disconnect(self._verbindung)
            self._verbindung = None
            self.b.beobachten(False)

    def _entfernen(self, p):
        self.fenster.paket(self.b, "entfernen", (p.name.split(":")[0],), "flatpak" if p.flatpak else "")

    def software_veraltet(self):
        self._geladen.discard("software")
        self._listen_laden()

    # --- Übersicht ---
    def _uebersicht(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=24,
                      margin_start=18, margin_end=18)
        self.spanne = 600
        spannen = Adw.ToggleGroup(halign=Gtk.Align.CENTER)
        for sek, titel in ((600, tr("10 Minuten")), (86400, tr("24 Stunden")), (7 * 86400, tr("7 Tage")), (30 * 86400, tr("30 Tage"))):
            spannen.add(Adw.Toggle(name=str(sek), label=titel))
        spannen.connect("notify::active-name", self._spanne_waehlen)
        box.append(spannen)
        gitter = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
        voll = Verlauf(tr("Speicher (vollstes Dateisystem)"), lambda w: f"{w:.0f} %", 100)
        self.kurven = {"cpu": Verlauf(tr("CPU"), lambda w: f"{w:.0f} %", 100), "ram": Verlauf(tr("RAM"), lambda w: f"{w:.0f} %", 100),
                       "runter": Verlauf(tr("Empfang ↓"), rate), "hoch": Verlauf(tr("Versand ↑"), rate)}
        for i, k in enumerate(self.kurven.values()):
            gitter.attach(k, i % 2, i // 2, 1, 1)
        self.kurven["platte"] = voll
        gitter.attach(voll, 0, 2, 2, 1)
        box.append(gitter)
        self.lang_hinweis = text(tr("Aufgezeichnet wird nur, solange FamilyTux läuft. Lücken sind Zeiten ohne Messung."),
                                 "caption", "dim-label", wrap=True, visible=False, ellipsize=Pango.EllipsizeMode.NONE)
        box.append(self.lang_hinweis)
        self.platten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["card", "karte"])
        box.append(self.platten)
        g = Adw.PreferencesGroup(title=tr("System"))
        self.zeilen = {k: eigenschaft(tr(k)) for k in
                       ("Betriebssystem", "Kernel", "Laufzeit", "Last", "RAM", "Verbindung zu diesem Gerät",
                        "Internet vom PC aus", "Am Bildschirm", "Zertifikate", "Neustart", "Fehlgeschlagene Dienste")}
        self.wer = Adw.ActionRow(title=tr("Wer benutzt diesen PC?"), css_classes=["property"], activatable=True, use_markup=False)
        self.wer.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.wer.connect("activated", lambda _z: self.fenster.stufe_waehlen(self.b, self.fenster))
        g.add(self.wer)
        for z in self.zeilen.values():
            g.add(z)
        self.nur_schluessel = Adw.SwitchRow(title=tr("SSH nur mit Schlüssel"), use_markup=False)
        self._stellt = False
        self.nur_schluessel.connect("notify::active", lambda z, _p: None if self._stellt else self.fenster.ssh_nur_schluessel(self.b, z.get_active()))
        g.add(self.nur_schluessel)
        box.append(g)
        return Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=860), hscrollbar_policy=Gtk.PolicyType.NEVER)

    def _spanne_waehlen(self, gruppe, _p):
        self.spanne = int(gruppe.get_active_name())
        self.lang_hinweis.set_visible(self.spanne > 600)
        self._gelesen = float("-inf")
        self._kurven_zeigen()

    def _kurven_zeigen(self):
        if self.spanne == 600:
            for k, kurve in self.kurven.items():
                # Vor dem Öffnen der Seite kam nur etwa jede Minute ein Wert, das ist keine Lücke.
                kurve.setzen([p for p in self.b.verlauf[k] if p[0] > time.time() - 600], luecke=2.5 * TAKT_FERN)
        elif time.monotonic() - self._gelesen > 60:      # neue Mittelwerte gibt es nur alle fünf Minuten
            self._gelesen = time.monotonic()
            werte, breite = self.b.archiv.lesen(self.b.server, self.spanne)
            for k, kurve in self.kurven.items():
                kurve.setzen(werte[k], self.spanne, breite * 2.5)

    # --- Updates ---
    def _updates(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=24,
                      margin_start=18, margin_end=18)
        knoepfe = Adw.WrapBox(child_spacing=8, line_spacing=8)
        self.knoepfe = {}
        for name, titel, hilfe, art in (
                ("upgrade", tr("Updates installieren"), tr("Der Normalfall: installiert alle offenen Updates"), "suggested-action"),
                ("voll", tr("Updates mit Paket-Entfernung"), tr("Entfernt auch Pakete, wenn ein Update das verlangt"), ""),
                ("listen", tr("Nach Updates suchen"), tr("Lädt die Paketlisten neu"), ""),
                ("aufraeumen", tr("Aufräumen …"), tr("Entfernt nicht mehr benötigte Pakete und alte Downloads"), "")):
            k = Gtk.Button(label=titel, tooltip_text=hilfe, css_classes=["pill", *([art] if art else [])])
            k.connect("clicked", lambda _k, name=name: self.fenster.paket(self.b, name))
            knoepfe.append(k)
            self.knoepfe[name] = k
        self.hinweise = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.neustart_zeile = Adw.ActionRow(title=tr("Neustart nötig"), use_markup=False)
        self.neustart_knopf = Gtk.Button(label=tr("Neu starten …"), valign=Gtk.Align.CENTER)
        self.neustart_knopf.connect("clicked", lambda _k: self.fenster.neustart_fragen(self.b))
        self.neustart_zeile.add_suffix(self.neustart_knopf)
        self.release_zeile = Adw.ActionRow(use_markup=False, subtitle=(
            tr("Neue Hauptversion, kein normales Update. FamilyTux installiert sie nicht. Vor dem Umstieg ein Backup machen "
            "und prüfen, ob deine Dienste die neue Version unterstützen.")))
        self.schlange_zeile = Adw.ActionRow(use_markup=False, subtitle=tr("Startet von selbst, sobald der laufende Vorgang fertig ist."))
        weg = Gtk.Button(label=tr("Doch nicht"), valign=Gtk.Align.CENTER)
        weg.connect("clicked", lambda _k: self.fenster.schlange_leeren(self.b))
        self.schlange_zeile.add_suffix(weg)
        self.hinweise.append(self.schlange_zeile)
        self.hinweise.append(self.neustart_zeile)
        self.hinweise.append(self.release_zeile)
        box.append(self.hinweise)
        box.append(knoepfe)
        self.update_info = text("", "dim-label", wrap=True, ellipsize=Pango.EllipsizeMode.NONE)
        box.append(self.update_info)
        self.update_liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        box.append(self.update_liste)
        return Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=860), hscrollbar_policy=Gtk.PolicyType.NEVER)

    def auffrischen(self):
        self.b.auffrischen()
        self._geladen.clear()
        self._listen_laden()

    def _listen_laden(self):
        name = self.reiter.get_visible_child_name()
        if name == "sicherung" and name not in self._geladen:
            self._geladen.add(name)
            self.sicherung.laden()
            return
        if name not in ("software", "dienste") or name in self._geladen:
            return
        if name == "software" and not self.b.system:
            return              # zeigen() holt es nach, sobald bekannt ist, welche Distribution das ist
        self._geladen.add(name)
        if name == "software" and not self.store.katalog and self.b.system.paket in skripte.SOFTWARE:
            self.store.laden(lambda ok: None if ok else self._geladen.discard(name))
        ssh, server = self.b.ssh, self.b.server
        neu = {u.name for u in self.b.system.updates} if self.b.system else set()

        def software():
            art = self.b.system.paket if self.b.system else ""
            if art not in skripte.SOFTWARE:
                raise Fehler(tr("Diese Distribution wird noch nicht unterstützt."))
            return [Eintrag(p.titel or p.name, p.version, f"Flatpak · {p.text}" if p.flatpak else p.text,
                            tr("Update da") if (p.titel or p.name.split(":")[0]) in neu else groesse(p.groesse) if p.sauber else tr("Unvollständig"),
                            p.woher, p) for p in auswertung.software(ssh.ausfuehren(server, skripte.SOFTWARE[art], 90))]

        def dienste():
            worte = {"active": tr("Aktiv"), "failed": tr("Fehlgeschlagen"), "inactive": tr("Inaktiv"), "activating": tr("Startet")}
            return [Eintrag(n, d, t, worte.get(a, a))
                    for n, a, d, t in auswertung.dienste(ssh.ausfuehren(server, skripte.DIENSTE))]

        def fertig(liste, fehler):
            if fehler:
                self._geladen.discard(name)
            elif name == "software":
                self._installiert = {e.paket.name.split(":")[0] for e in liste}
                self.store.installiert_setzen(self._installiert)
            getattr(self, name).setzen(liste, fehler)
        im_hintergrund(software if name == "software" else dienste, fertig)

    def zeigen(self):
        b, m, s = self.b, self.b.metriken, self.b.system
        self.breite_pruefen()
        online = b.status == "online"
        self.banner.set_revealed(b.status in ("offline", "fehler"))
        self.banner.set_title(b.meldung + (" " + tr("Updates kommen, sobald er wieder da ist.") if b.vorgemerkt and b.status == "offline" else ""))
        self.banner.set_button_label((tr("Doch nicht") if b.vorgemerkt else tr("Updates nachholen")) if b.status == "offline" else
                                     tr("Terminal öffnen") if b.fehlerart in ("hostkey", "schluessel") else tr("Entsperren …") if b.fehlerart == "gesperrt" else None)
        if b.status in ("offline", "fehler") and not s:
            self.store.ruhen(b.meldung)
        elif s and s.paket not in skripte.SOFTWARE:
            self.store.ruhen(tr("Auf diesem System kann FamilyTux noch keine Software installieren."))
        frei = online and not b.vorgang
        self.aus.set_sensitive(frei)
        self.neustart_knopf.set_sensitive(frei)
        # Updates und Aufräumen bleiben anklickbar, solange ein Vorgang läuft: der Klick reiht die Aktion ein.
        kann = online and bool(s and s.paket in skripte.SOFTWARE)
        self.dazu.set_sensitive(kann)
        self.knoepfe["voll"].set_visible(bool(s and s.paket == "apt"))
        for name, k in self.knoepfe.items():
            k.set_sensitive(kann and (name in ("listen", "aufraeumen") or bool(s and s.updates)))
        self._kurven_zeigen()
        self.sicherung.zeigen()
        self.zeit.zeigen()
        regeln = self.fenster.steuerregeln
        self.wer.set_subtitle(stufenwahl.kurz(regeln, b.server))
        # Erwachsene haben keine Bildschirmzeit, also braucht ihr PC auch den Reiter nicht.
        sichtbar = not regeln.erwachsen(b.server) or bool(self.fenster.zeiten.plan(b.server))
        if not sichtbar and self.reiter.get_visible_child_name() == "zeit":
            self.reiter.set_visible_child_name("uebersicht")
        self.zeit_reiter.set_visible(sichtbar)
        self.blick.set_sensitive(b.status == "online")
        self.anruf.set_sensitive(b.status == "online")
        self._stellt = True         # das Folgende ist kein Klick
        self.nur_schluessel.set_active(b.ssh_lage in ("an", "fest"))
        self._stellt = False
        self.nur_schluessel.set_sensitive(frei and bool(s) and b.ssh_lage != "fest")
        self.nur_schluessel.set_subtitle({"an": tr("Anmelden per SSH geht nur noch mit Schlüssel. Am PC selbst ändert sich nichts."),
                                          "aus": tr("Wer im selben Netz ein Passwort errät, kommt per SSH auf diesen PC."),
                                          "fest": tr("Anmelden per SSH geht nur mit Schlüssel. So ist es am PC selbst eingestellt, FamilyTux ändert das nicht.")}.get(
            b.ssh_lage, tr("Ob es an ist, sieht FamilyTux erst mit dem Passwort dieses PCs.")))
        z = self.zeilen
        if m:
            leeren(self.platten)
            self.platten.append(text(tr("Speicher"), "heading"))
            for ort, typ, gesamt, belegt, prozent in m.platten:
                p = Messbalken(f"{ort}  ({typ})")
                p.setzen(prozent, tr("{} von {}").format(groesse(belegt), groesse(gesamt)) + f" · {prozent:.0f} %")
                self.platten.append(p)
            z["Laufzeit"].set_subtitle(dauer(m.laufzeit))
            z["Last"].set_subtitle(tr("{} (1, 5, 15 Min.) bei {} Kernen").format(m.last, m.kerne))
            swap = tr(", Swap {} von {}").format(groesse(m.swap_belegt), groesse(m.swap_gesamt)) if m.swap_gesamt else ""
            z["RAM"].set_subtitle(tr("{} von {}").format(groesse(m.ram_belegt), groesse(m.ram_gesamt)) + swap)
        self.platten.set_visible(bool(m))
        z["Verbindung zu diesem Gerät"].set_subtitle(
            tr(STATUS[b.status]) if not online else zahl(f"{b.weg[1]}, {b.weg[0]:.1f} ms".replace(", ", " · ")) if b.weg else tr("Über Zwischenserver"))
        if s:
            z["Betriebssystem"].set_subtitle(s.os)
            z["Kernel"].set_subtitle(f"{s.kernel} ({s.arch})")
            z["Internet vom PC aus"].set_subtitle(
                tr("Nicht messbar, ping fehlt") if s.internet is None else tr("Keine Antwort auf Ping") if s.internet < 0
                else tr("Erreichbar, {} ms").format(zahl(f"{s.internet:.1f}")))
            z["Am Bildschirm"].set_subtitle(", ".join(s.angemeldet) or tr("Niemand"))
            z["Zertifikate"].set_subtitle("\n".join(f"{auswertung.zertifikat_text(c)} (Port {c.port})" for c in s.zertifikate)
                                          or tr("Auf den üblichen Web-Ports keine gefunden"))
            z["Neustart"].set_subtitle(s.neustart or tr("Nicht nötig"))
            z["Fehlgeschlagene Dienste"].set_subtitle(", ".join(s.fehler) or tr("Keine"))
            if s is not self._updates_stand:
                GLib.idle_add(lambda: self._listen_laden() and False)
                self._updates_stand = s
                self._updates_zeigen(s)

    def _updates_zeigen(self, s):
        self.updates_reiter.set_badge_number(len(s.updates))
        stand = tr("Paketlisten zuletzt geladen vor {}.").format(dauer(s.listenalter).rstrip(".")) if s.listenalter is not None else \
            tr("Die Paketlisten wurden noch nie geladen.")
        gehalten = tr(" Zurückgehalten: {}.").format(", ".join(s.gehalten)) if s.gehalten else ""
        if s.paket not in skripte.SOFTWARE:
            stand = tr("Diese Distribution wird noch nicht unterstützt.")
        elif s.updates_unklar:
            stand = tr("Der PC erreicht die Paketquellen von Fedora gerade nicht. Ob Updates offen sind, ist darum unklar.")
        erklaerung = tr("\nBeide Update-Knöpfe bleiben bei {}. Der mit Paket-Entfernung ist nur nötig, wenn nach "
                         "„Updates installieren“ noch etwas offen bleibt.").format(s.os) if s.updates and s.paket == "apt" else ""
        if s.flatpak_unklar:
            stand += " " + tr("Ob es Updates für Flatpak-Programme gibt, ließ sich gerade nicht herausfinden.") + "\n" + "\n".join(s.flatpak_unklar)
        self.update_info.set_label(("" if s.updates or s.updates_unklar or s.flatpak_unklar or s.paket not in skripte.SOFTWARE else tr("Alles installiert, keine Updates offen. ")) + stand + gehalten + erklaerung)
        self.neustart_zeile.set_visible(bool(s.neustart))
        self.neustart_zeile.set_subtitle(s.neustart)
        self.release_zeile.set_visible(bool(s.release))
        self.release_zeile.set_title(tr("Ubuntu {} ist verfügbar").format(s.release))
        self.schlange_zeile.set_visible(bool(self.b.schlange))
        self.schlange_zeile.set_title(danach(self.b))
        self.hinweise.set_visible(bool(s.neustart or s.release or self.b.schlange))
        leeren(self.update_liste)
        self.update_liste.set_visible(bool(s.updates))
        for u in s.updates:
            z = Adw.ActionRow(title=u.name, subtitle=" → ".join(v for v in (u.alt, u.neu) if v), use_markup=False)
            if u.flatpak:
                m = marke("Flatpak" + (" · " + tr("nur für {}").format(u.konto) if u.konto else ""))
                m.set_valign(Gtk.Align.CENTER)
                z.add_suffix(m)
            if u.sicherheit:
                m = marke(tr("Sicherheit"), "warnung")
                m.set_valign(Gtk.Align.CENTER)
                z.add_suffix(m)
            self.update_liste.append(z)
