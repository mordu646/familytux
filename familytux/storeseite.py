"""Der Software-Store eines PCs, nachempfunden der Startseite von GNOME Software. Die Daten kommen aus appkatalog.py."""
from collections import OrderedDict

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, Pango

from . import appkatalog
from .bausteine import marke, text
from .i18n import tr
from .waechter import im_hintergrund

ART = {"dnf": "RPM", "apt": "DEB", "flatpak": "Flatpak"}
AUF_EINMAL = 40         # so viele Symbole holt eine Anfrage
IM_SPEICHER = 300       # so viele bleiben im Arbeitsspeicher
FALLS_OHNE = "application-x-executable-symbolic"


class Symbolvorrat:
    """Holt Symbole erst, wenn sie zu sehen sind, und viele zusammen."""
    def __init__(self, ssh, server):
        self.ssh, self.server = ssh, server
        self.bilder, self.offen, self.laeuft = OrderedDict(), OrderedDict(), False

    def bild(self, app):
        b = self.bilder.get(app.kennung)
        if b:
            self.bilder.move_to_end(app.kennung)
        return b

    def holen(self, app, fertig):
        if self.ssh.demo or not app.symbole:
            return
        self.offen.setdefault(app.kennung, (app, []))[1].append(fertig)
        if not self.laeuft:
            self.laeuft = True
            GLib.timeout_add(60, lambda: self._weiter() and False)

    def _weiter(self):
        # Die zuletzt gewünschten zuerst: Beim schnellen Blättern sind das die, die gerade zu sehen sind.
        packen = [self.offen.popitem() for _ in range(min(AUF_EINMAL, len(self.offen)))]
        if not packen:
            self.laeuft = False
            return

        def geholt(dateien, _fehler):       # ohne Symbol bleibt der Platzhalter
            for kennung, (_app, rufe) in packen:
                try:
                    bild = Gdk.Texture.new_from_filename(str(dateien[kennung])) if dateien and kennung in dateien else None
                except GLib.Error:
                    bild = None
                if bild:
                    self.bilder[kennung] = bild
                    for r in rufe:
                        r(bild)
            while len(self.bilder) > IM_SPEICHER:
                self.bilder.popitem(last=False)
            self._weiter()
        im_hintergrund(lambda: appkatalog.symbole_holen(self.ssh, self.server, [a for _k, (a, _r) in packen]), geholt)


class Appsymbol(Gtk.Image):
    def __init__(self, vorrat, groesse=56):
        super().__init__(pixel_size=groesse, valign=Gtk.Align.CENTER)
        self.vorrat, self.app, self.groesse = vorrat, None, groesse

    def zeigen(self, app):
        self.app = app
        bild = self.vorrat.bild(app)
        if bild:
            self._setzen(app, bild)
            return
        bereich = next((b for b in appkatalog.BEREICHE if b[0] in app.bereiche), None)
        self.set_from_icon_name(bereich[2] if bereich else FALLS_OHNE)
        self.set_pixel_size(self.groesse // 2)
        self.set_size_request(self.groesse, self.groesse)
        self.set_css_classes(["platzhalter", bereich[0] if bereich else "werkzeuge"])
        self.vorrat.holen(app, lambda b: self._setzen(app, b))

    def _setzen(self, app, bild):
        if self.app is app:                 # die Kachel kann inzwischen eine andere App zeigen
            self.set_css_classes([])
            self.set_pixel_size(self.groesse)
            self.set_from_paintable(bild)


class Kachel(Gtk.Box):
    def __init__(self, seite):
        super().__init__(spacing=14, css_classes=["card", "appkachel"])
        self.seite = seite
        self.symbol = Appsymbol(seite.vorrat)
        mitte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, valign=Gtk.Align.CENTER, hexpand=True)
        self.name = text("", "heading", max_width_chars=22)
        self.kurz = text("", "caption", "dim-label", wrap=True, lines=2, max_width_chars=24, wrap_mode=Pango.WrapMode.WORD_CHAR)
        mitte.append(self.name)
        mitte.append(self.kurz)
        self.haken = Gtk.Image(icon_name="object-select-symbolic", tooltip_text=tr("Installiert"), valign=Gtk.Align.CENTER, css_classes=["installiert"])
        for w in (self.symbol, mitte, self.haken):
            self.append(w)

    def zeigen(self, app):
        self.symbol.zeigen(app)
        self.name.set_label(app.name)
        self.kurz.set_label(app.kurz)
        self.haken.set_visible(self.seite.ist_da(app))


class Zelle(GObject.Object):
    def __init__(self, app):
        super().__init__()
        self.app = app


class Storeseite(Gtk.Box):
    def __init__(self, b, fenster, paketsuche):
        """paketsuche() öffnet die Suche in allen Paketen, auch denen ohne Fenster und Symbol"""
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.b, self.fenster, self.paketsuche = b, fenster, paketsuche
        self.laedt = False
        self.katalog, self.installiert, self.vorrat = None, set(), Symbolvorrat(b.ssh, b.server)
        self.offene_app = None          # (App, Funktion zum Auffrischen des Knopfs)
        self.feld = Gtk.SearchEntry(placeholder_text=tr("Apps suchen"), hexpand=True, search_delay=250)
        self.feld.connect("search-changed", lambda f: self._suchen(f.get_text().strip()))
        self.append(Adw.Clamp(child=self.feld, maximum_size=560, margin_top=6, margin_bottom=6, margin_start=18, margin_end=18))
        self.nav = Adw.NavigationView(vexpand=True)
        self.stapel = Gtk.Stack(vexpand=True)
        warten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER)
        warten.append(Adw.Spinner(height_request=32))
        warten.append(text(tr("Hole den App-Katalog dieses PCs. Beim ersten Mal kann das eine Minute dauern."), "dim-label", xalign=.5, wrap=True,
                           justify=Gtk.Justification.CENTER))
        self.stapel.add_named(warten, "laden")
        self.stapel.add_named(self.nav, "da")
        self.leer = Adw.StatusPage(icon_name="system-software-install-symbolic")
        self.ersatz = Gtk.Button(label=tr("In allen Paketen suchen …"), css_classes=["pill"], halign=Gtk.Align.CENTER)
        self.ersatz.connect("clicked", lambda _k: paketsuche())
        self.leer.set_child(self.ersatz)
        self.stapel.add_named(self.leer, "leer")
        self.append(self.stapel)
        self.feld.set_sensitive(False)

    # --- Daten ---
    def ruhen(self, grund):
        """Solange es keinen Katalog geben kann, steht hier der Grund statt eines endlosen Wartekreises."""
        if self.katalog or self.laedt:
            return
        self.leer.set_title(tr("Kein App-Katalog"))
        self.leer.set_description(GLib.markup_escape_text(grund))
        self.ersatz.set_visible(False)
        self.stapel.set_visible_child_name("leer")

    def laden(self, danach):
        """danach(geklappt)"""
        ssh, server, s = self.b.ssh, self.b.server, self.b.system
        titel = " ".join(w for w in s.os.split("(")[0].split() if not w[0].isdigit())
        self.stapel.set_visible_child_name("laden")
        self.laedt = True

        def fertig(katalog, fehler):
            self.laedt = False
            self.ersatz.set_visible(True)
            if fehler or not katalog.apps:
                self.leer.set_title(tr("Nicht geladen") if fehler else tr("Kein App-Katalog"))
                self.leer.set_description(GLib.markup_escape_text(str(fehler) if fehler else tr(
                    "Auf diesem PC liegen keine Daten für einen Store. Das ist auf Servern normal. Pakete lassen sich trotzdem suchen.")))
                self.stapel.set_visible_child_name("leer")
                danach(not fehler)
                return
            self.katalog = katalog
            self.feld.set_sensitive(True)
            self.nav.replace([self._startseite()])
            self.stapel.set_visible_child_name("da")
            danach(True)
        im_hintergrund(ssh.katalog if ssh.demo else lambda: appkatalog.laden(ssh, server, s.paket, titel), fertig)

    def ist_da(self, app):
        return any(q.name in self.installiert for q in app.quellen)

    def installiert_setzen(self, namen):
        if namen == self.installiert:
            return
        self.installiert = set(namen)
        if self.katalog:
            start = self.nav.find_page("start")
            start.set_child(self._startinhalt())
            if self.offene_app:
                self.offene_app[1](True)

    # --- Startseite ---
    def _startseite(self):
        return Adw.NavigationPage(title=self.katalog.laden or tr("Store"), tag="start", child=self._startinhalt())

    def _startinhalt(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=8, margin_bottom=24, margin_start=18, margin_end=18)
        bereiche = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=10, row_spacing=10, min_children_per_line=2,
                               max_children_per_line=4)
        for kennung, titel, symbol, _k in appkatalog.BEREICHE:
            apps = self.katalog.bereich(kennung)
            if not apps:
                continue
            innen = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
            innen.append(Gtk.Image(icon_name=symbol, pixel_size=22))
            innen.append(text(tr(titel), "heading"))
            k = Gtk.Button(child=innen, css_classes=["bereich", kennung])
            k.connect("clicked", lambda _k, t=titel, a=apps: self._liste(tr(t), a))
            bereiche.append(Gtk.FlowBoxChild(child=k, focusable=False))
        box.append(bereiche)
        for titel, apps in ((tr("Spielen und lernen, für jedes Alter"), self.katalog.fuer_kinder()), (tr("Neu und aktualisiert"), self.katalog.neues())):
            if not apps:
                continue
            box.append(text(titel, "title-4", margin_top=10))
            reihe = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=10, row_spacing=10, max_children_per_line=3)
            for a in apps:
                kachel = Kachel(self)
                kachel.remove_css_class("card")
                kachel.zeigen(a)
                k = Gtk.Button(child=kachel, css_classes=["card", "appknopf"])
                k.connect("clicked", lambda _k, a=a: self.oeffnen(a))
                reihe.append(Gtk.FlowBoxChild(child=k, focusable=False))
            box.append(reihe)
        unten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=14)
        alle = Gtk.Button(label=tr("Alle {} Apps zeigen").format(len(self.katalog.apps)), css_classes=["pill"], halign=Gtk.Align.CENTER)
        alle.connect("clicked", lambda _k: self._liste(tr("Alle Apps"), self.katalog.apps))
        unten.append(alle)
        box.append(unten)
        return Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=980), hscrollbar_policy=Gtk.PolicyType.NEVER)

    # --- Listen und Suche ---
    def _seite(self, titel, inhalt, tag=None):
        ansicht = Adw.ToolbarView(content=inhalt)
        ansicht.add_top_bar(Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False))
        return Adw.NavigationPage(title=titel, child=ansicht, tag=tag)

    def _gitter(self, apps):
        modell = Gio.ListStore(item_type=Zelle)
        modell.splice(0, 0, [Zelle(a) for a in apps])
        fabrik = Gtk.SignalListItemFactory()
        fabrik.connect("setup", lambda _f, z: z.set_child(Kachel(self)))
        fabrik.connect("bind", lambda _f, z: z.get_child().zeigen(z.get_item().app))
        gitter = Gtk.GridView(model=Gtk.NoSelection(model=modell), factory=fabrik, min_columns=1, max_columns=3, single_click_activate=True,
                              css_classes=["appgitter"])
        gitter.connect("activate", lambda _g, i: self.oeffnen(modell.get_item(i).app))
        return Gtk.ScrolledWindow(child=gitter, hscrollbar_policy=Gtk.PolicyType.NEVER), modell

    def _liste(self, titel, apps):
        self.nav.push(self._seite(f"{titel} ({len(apps)})", self._gitter(apps)[0]))

    def _suchen(self, begriff):
        if not self.katalog:
            return
        if len(begriff) < 2:
            if not begriff and self.nav.find_page("suche"):
                self.nav.pop_to_tag("start")
            return
        treffer = self.katalog.suche(begriff)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        if treffer:
            gitter = self._gitter(treffer)[0]
            gitter.set_vexpand(True)
            box.append(gitter)
        else:
            box.append(Adw.StatusPage(icon_name="system-search-symbolic", title=tr("Nichts gefunden"), vexpand=True))
        k = Gtk.Button(label=tr("In allen Paketen suchen …"), css_classes=["flat"], halign=Gtk.Align.CENTER, margin_top=6, margin_bottom=8)
        k.connect("clicked", lambda _k: self.paketsuche(begriff))
        box.append(k)
        seite = self._seite(tr("„{}“: {} Treffer").format(begriff, len(treffer)), box, "suche")
        # Beim Weitertippen wird die Ergebnisseite ersetzt, sonst müsste man sich durch jeden Buchstaben zurückklicken.
        self.offene_app = None
        self.nav.replace([self.nav.find_page("start"), seite])

    # --- Eine App ---
    def oeffnen(self, app):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20, margin_top=10, margin_bottom=30, margin_start=18, margin_end=18)
        kopf = Gtk.Box(spacing=18)
        symbol = Appsymbol(self.vorrat, 96)
        symbol.zeigen(app)
        mitte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER, hexpand=True)
        mitte.append(text(app.name, "title-1", wrap=True, ellipsize=Pango.EllipsizeMode.NONE))
        if app.von:
            mitte.append(text(app.von, "dim-label"))
        kopf.append(symbol)
        kopf.append(mitte)
        rechts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER)
        knopf = Gtk.Button(css_classes=["pill"])
        wahl = Gtk.DropDown(model=Gtk.StringList.new([f"{q.titel} ({ART[q.art]})" for q in app.quellen]), tooltip_text=tr("Quelle"))
        zustand = {}

        def auffrischen(vorwaehlen=False):
            if vorwaehlen:          # Schon installiert? Dann gilt die Quelle, aus der die App kam.
                wahl.set_selected(next((i for i, q in enumerate(app.quellen) if q.name in self.installiert), wahl.get_selected()))
            q = app.quellen[wahl.get_selected()]
            zustand["name"] = "entfernen" if q.name in self.installiert else "installieren"
            da = zustand["name"] == "entfernen"
            knopf.set_label(tr("Entfernen …") if da else tr("Installieren …"))
            knopf.set_css_classes(["pill", "destructive-action" if da else "suggested-action"])

        def klick(_k):
            q = app.quellen[wahl.get_selected()]
            quelle = (q.remote,) if q.art == "flatpak" and zustand["name"] == "installieren" else ()
            self.fenster.paket(self.b, zustand["name"], (*quelle, q.name), "flatpak" if q.art == "flatpak" else "")
        wahl.connect("notify::selected", lambda *_: auffrischen())
        knopf.connect("clicked", klick)
        auffrischen(True)
        rechts.append(knopf)
        if len(app.quellen) > 1:
            rechts.append(wahl)
        else:
            rechts.append(text(f"{app.quellen[0].titel} ({ART[app.quellen[0].art]})", "caption", "dim-label", xalign=.5))
        kopf.append(rechts)
        box.append(kopf)
        if app.bilder:
            box.append(self._bilder(app))
        box.append(text(app.kurz, "title-4", wrap=True, ellipsize=Pango.EllipsizeMode.NONE))
        if app.text:
            box.append(text(app.text, wrap=True, ellipsize=Pango.EllipsizeMode.NONE, selectable=True))
        marken = Adw.WrapBox(child_spacing=8, line_spacing=8)
        for t in ((tr("Für jedes Alter") if app.alter < 3 else tr("Ab {} Jahren").format(app.alter)) if app.alter is not None else tr("Keine Altersangabe"),
                  app.quellen[0].version and tr("Version {}").format(app.quellen[0].version), app.lizenz):
            if t:
                marken.append(marke(t))
        box.append(marken)
        if app.alter is not None:
            box.append(text(tr("Die Altersangabe stammt vom Projekt selbst. Auch Chat oder Käufe in der App heben sie an."), "caption", "dim-label",
                            wrap=True, ellipsize=Pango.EllipsizeMode.NONE))
        if app.seite:
            box.append(Gtk.LinkButton(uri=app.seite, label=tr("Webseite"), halign=Gtk.Align.START))
        seite = self._seite(app.name, Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=820), hscrollbar_policy=Gtk.PolicyType.NEVER))
        seite.connect("hidden", lambda _s: setattr(self, "offene_app", None))
        self.nav.push(seite)
        self.offene_app = (app, auffrischen)

    def _bilder(self, app):
        karussell = Adw.Carousel(spacing=12, allow_long_swipes=True)
        aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        aussen.append(karussell)
        punkte = Adw.CarouselIndicatorDots(carousel=karussell)

        def hinein(datei, fehler):
            if fehler:
                return
            try:
                bild = Gdk.Texture.new_from_filename(str(datei))
            except GLib.Error:
                return
            karussell.append(Gtk.Picture(paintable=bild, height_request=340, hexpand=True, content_fit=Gtk.ContentFit.SCALE_DOWN,
                                         alternative_text=tr("Bildschirmfoto von {}").format(app.name)))
            if karussell.get_n_pages() == 2:
                aussen.append(punkte)
        for adresse in app.bilder:
            im_hintergrund(lambda a=adresse: appkatalog.bild_holen(a), hinein)
        return aussen


