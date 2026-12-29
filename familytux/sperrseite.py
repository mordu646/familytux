"""Die beiden Dialoge zu den Sperrlisten: welche Webseiten und welche Programme für das Kind offen sind."""
from datetime import datetime

from gi.repository import Adw, GLib, Gtk

from . import sperrliste
from .bausteine import leeren, text
from .i18n import sprache, tr
from .nebenbei import im_hintergrund
from .sperrliste import NICHT, NUR


def kurz_seiten(z):
    n = len(z.woerter)
    return _kurz_seiten(z) + (" · " + (tr("{} Schlagwörter").format(n) if n != 1 else tr("ein Schlagwort")) if n else "")


def _kurz_seiten(z):
    n = len(sperrliste.seiten(z))
    if z.seiten_art == NUR:
        return tr("Nur {} sind offen").format(n) if n != 1 else tr("Nur eine ist offen")
    if z.seiten_art == NICHT and n:
        return tr("{} gesperrt").format(n)
    return tr("Alle sind offen")


def kurz_programme(z):
    n = len(sperrliste.zu(z))
    t = tr("{} gesperrt").format(n) if n else tr("Alle sind offen")
    return t + " · " + tr("neue erst nach deiner Freigabe") if z.programme_art == NUR else t


def _wann(zeitstempel):
    t, jetzt = datetime.fromisoformat(zeitstempel).astimezone(), datetime.now().astimezone()
    return t.strftime("%H:%M") if t.date() == jetzt.date() else t.strftime("%d.%m., %H:%M")


TAKT = 5


class Sperrdialog(Adw.Dialog):
    """Änderungen gelten sofort, ein „Speichern“ gibt es nicht."""
    FELDER = ()

    def __init__(self, seite, titel):
        super().__init__(title=titel, content_width=520, content_height=680)
        self.seite, self.zeiten, self.server = seite, seite.zeiten, seite.b.server
        z = self.z
        self.werte = {f: list(w) if isinstance(w := getattr(z, f), list) else w for f in self.FELDER}
        self._spaeter = 0
        self.ansicht = Adw.ToolbarView()
        self.ansicht.add_top_bar(Adw.HeaderBar())
        self.set_child(self.ansicht)
        self._holt = False
        uhr = GLib.timeout_add_seconds(TAKT, self._nachsehen)
        self.connect("closed", lambda _d: (GLib.source_remove(uhr), self._schicken() if self._spaeter else None))
        self._nachsehen()

    def _nachsehen(self):
        """Solange der Dialog offen ist, kommen neue Versuche gleich dazu. Sonst fragt FamilyTux nur einmal in der Minute."""
        def fertig(_r, _fehler):
            self._holt = False
            self.seite.zeigen()
        if not self._holt and not self._spaeter:
            self._holt = True
            im_hintergrund(lambda: self.zeiten.abgleichen(self.server), fertig)
        return True

    @property
    def z(self):
        return self.zeiten.plan(self.server)

    def zuletzt(self, art):
        return [x for x in (self.zeiten.lage(self.server) or {}).get("blocked") or () if x["kind"] == art]

    def aendern(self, **werte):
        """Kurz warten, oft kommt gleich noch ein Klick."""
        self.werte |= werte
        if self._spaeter:
            GLib.source_remove(self._spaeter)
        self._spaeter = GLib.timeout_add(700, self._schicken)

    def _schicken(self):
        if self._spaeter:
            GLib.source_remove(self._spaeter)
        self._spaeter, werte = 0, {f: list(w) if isinstance(w, list) else w for f, w in self.werte.items()}
        self.seite._tun(lambda: self.zeiten.aendern(self.server, **werte))
        return False


class Webseiten(Sperrdialog):
    FELDER = ("seiten_art", "seiten_nicht", "seiten_nur", "woerter", "woerter_aus")

    def __init__(self, seite):
        super().__init__(seite, tr("Webseiten"))
        blatt = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr(
            "Das gilt in jedem Browser, aber nur im Konto {}. Geht dort eine Seite nicht auf, steht dabei, wen man fragen kann.").format(GLib.markup_escape_text(self.z.konto)))
        erster = None
        for art, titel, unter in (("", tr("Alle Webseiten sind offen"), ""), (NICHT, tr("Alle außer denen auf der Liste"), tr("Du sperrst einzelne Seiten.")),
                                  (NUR, tr("Nur die auf der Liste"), tr("Alles andere bleibt zu. Das passt für jüngere Kinder."))):
            k = Gtk.CheckButton(group=erster, active=self.werte["seiten_art"] == art, valign=Gtk.Align.CENTER)
            erster = erster or k
            k.connect("toggled", lambda k, art=art: (self.aendern(seiten_art=art), self._listen()) if k.get_active() else None)
            r = Adw.ActionRow(title=titel, subtitle=unter, activatable_widget=k)
            r.add_prefix(k)
            g.add(r)
        blatt.add(g)
        self.liste = Adw.PreferencesGroup()
        self.neu = Adw.EntryRow(title=tr("Webseite hinzufügen"), show_apply_button=True, input_purpose=Gtk.InputPurpose.URL)
        self.neu.connect("apply", lambda _z: self._dazu(self.neu.get_text()))
        self.neu.connect("changed", lambda _z: self.neu.remove_css_class("error"))
        self.eintraege = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], margin_top=12)
        self.vorschlaege = Adw.WrapBox(child_spacing=6, line_spacing=6, margin_top=12)
        eingabe = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        eingabe.append(self.neu)
        self.falsch = text(tr("Das ist keine Webseite. Schreib sie so: beispiel.de"), "error", "caption", wrap=True, ellipsize=0, margin_top=6, visible=False)
        self.neu.connect("changed", lambda _z: self.falsch.set_visible(False))
        for w in (eingabe, self.falsch, self.eintraege, self.vorschlaege):
            self.liste.add(w)
        blatt.add(self.liste)
        self.woerter = Adw.PreferencesGroup(title=tr("Schlagwörter"), description=tr(
            "Steht so ein Wort im Namen einer Webseite, bleibt sie zu, und du bekommst Bescheid. Geprüft wird nur der Name, nicht was auf der Seite steht und nicht was jemand schreibt."))
        self.wort = Adw.EntryRow(title=tr("Schlagwort hinzufügen"), show_apply_button=True)
        self.wort.connect("apply", lambda _z: self._wort_dazu(self.wort.get_text()))
        self.wort.connect("changed", lambda _z: (self.wort.remove_css_class("error"), self.wortfalsch.set_visible(False)))
        self.wortfalsch = text(tr("Nimm ein einzelnes Wort mit mindestens drei Buchstaben."), "error", "caption", wrap=True, ellipsize=0, margin_top=6, visible=False)
        eingabe = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        eingabe.append(self.wort)
        self.wortkasten = Adw.WrapBox(child_spacing=6, line_spacing=6, margin_top=12)
        self.ueblich = Gtk.Button(label=tr("Übliche Wörter für Erwachsenenseiten"), css_classes=["pill", "vorschlag"], halign=Gtk.Align.START, margin_top=12)
        self.ueblich.connect("clicked", lambda _k: self._woerter_setzen({*self.werte["woerter"], *sperrliste.WOERTER}))
        self.ausnahmen = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], margin_top=12)
        for w in (eingabe, self.wortfalsch, self.wortkasten, self.ueblich, self.ausnahmen):
            self.woerter.add(w)
        blatt.add(self.woerter)
        self.versuche = Adw.PreferencesGroup(title=tr("Zuletzt gesperrt"), description=tr(
            "Was dort zuletzt nicht aufging. Welche anderen Seiten jemand besucht, sieht FamilyTux nicht."))
        self.versuchliste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.versuche.add(self.versuchliste)
        blatt.add(self.versuche)
        self.ansicht.set_content(blatt)
        self._versuche_da = None
        self._listen()

    @property
    def _feld(self):
        return "seiten_nur" if self.werte["seiten_art"] == NUR else "seiten_nicht"

    def _dazu(self, eingabe):
        s = sperrliste.adresse(eingabe)
        if not s:
            self.neu.add_css_class("error")
            self.falsch.set_visible(True)
            return
        self.neu.set_text("")
        if s not in self.werte[self._feld]:
            self.aendern(**{self._feld: sorted([*self.werte[self._feld], s])})
        self._listen()

    def _woerter_setzen(self, liste):
        self.aendern(woerter=sorted(liste))
        self._listen()

    def _wort_dazu(self, eingabe):
        w = sperrliste.wort(eingabe)
        if not w:
            self.wort.add_css_class("error")
            self.wortfalsch.set_visible(True)
            return
        self.wort.set_text("")
        self._woerter_setzen({*self.werte["woerter"], w})

    def _woerter(self):
        da = self.werte["woerter"]
        leeren(self.wortkasten)
        for w in da:
            k = Gtk.Button(child=Adw.ButtonContent(icon_name="window-close-symbolic", label=w), css_classes=["pill", "vorschlag"], tooltip_text=tr("Von der Liste nehmen"))
            k.connect("clicked", lambda _k, w=w: self._woerter_setzen({x for x in self.werte["woerter"] if x != w}))
            self.wortkasten.append(k)
        self.wortkasten.set_visible(bool(da))
        self.ueblich.set_visible(not {*sperrliste.WOERTER} <= {*da})
        leeren(self.ausnahmen)
        for s in self.werte["woerter_aus"]:
            z = Adw.ActionRow(title=GLib.markup_escape_text(sperrliste.lesbar(s)), subtitle=tr("Trotz Schlagwort offen"))
            k = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"], valign=Gtk.Align.CENTER, tooltip_text=tr("Von der Liste nehmen"))
            k.connect("clicked", lambda _k, s=s: (self.aendern(woerter_aus=[x for x in self.werte["woerter_aus"] if x != s]), self._listen()))
            z.add_suffix(k)
            self.ausnahmen.append(z)
        self.ausnahmen.set_visible(bool(self.werte["woerter_aus"]))

    def _weg(self, s):
        self.aendern(**{self._feld: [x for x in self.werte[self._feld] if x != s]})
        self._listen()

    def _listen(self):
        art, da = self.werte["seiten_art"], self.werte[self._feld]
        self.liste.set_visible(bool(art))
        self.liste.set_title(tr("Offene Webseiten") if art == NUR else tr("Gesperrte Webseiten"))
        self.liste.set_description(tr("Noch steht nichts auf der Liste, darum geht dort gerade keine Webseite auf.") if art == NUR and not da else
                                   tr("Unterseiten gehören immer dazu. Fehlt auf einer Seite etwas, steht es weiter unten bei „Zuletzt gesperrt“.") if art == NUR else
                                   tr("Unterseiten gehören immer dazu."))
        leeren(self.eintraege)
        for s in da:
            z = Adw.ActionRow(title=GLib.markup_escape_text(sperrliste.lesbar(s)))
            k = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"], valign=Gtk.Align.CENTER, tooltip_text=tr("Von der Liste nehmen"))
            k.connect("clicked", lambda _k, s=s: self._weg(s))
            z.add_suffix(k)
            self.eintraege.append(z)
        self.eintraege.set_visible(bool(da))
        leeren(self.vorschlaege)
        fehlt = [s for s in (sperrliste.VORSCHLAG_NUR[sprache()] if art == NUR else sperrliste.VORSCHLAG_NICHT) if s not in da]
        for s in fehlt:
            k = Gtk.Button(child=Adw.ButtonContent(icon_name="list-add-symbolic", label=s), css_classes=["pill", "vorschlag"])
            k.connect("clicked", lambda _k, s=s: self._dazu(s))
            self.vorschlaege.append(k)
        self.vorschlaege.set_visible(bool(fehlt))
        self._versuche_da = None
        self._woerter()
        self.zeigen()

    def _wegen_wort(self, name):
        w = self.werte
        return any(x in name for x in w["woerter"]) and not any(sperrliste.darunter(name, s) for s in (*w["woerter_aus"], *(w["seiten_nur"] if w["seiten_art"] == NUR else ())))

    def _freigeben(self, name):
        if self._wegen_wort(name):
            self.aendern(woerter_aus=sorted({*self.werte["woerter_aus"], sperrliste.kuerzer(name)}))
            self._listen()
        if not self.werte["seiten_art"]:
            return
        if self.werte["seiten_art"] == NUR:
            self._dazu(sperrliste.kuerzer(name))
        else:
            e = sperrliste.eintrag(self.werte["seiten_nicht"], name)
            if e:
                self._weg(e)

    def _noch_zu(self, name):
        if self._wegen_wort(name):
            return True
        if not self.werte["seiten_art"]:
            return False
        zu = sperrliste.eintrag(self.werte["seiten_nicht"], name)
        return bool(zu) if self.werte["seiten_art"] == NICHT else not any(sperrliste.darunter(name, s) for s in self.werte["seiten_nur"])

    def zeigen(self):
        """Kommt auch vorbei, wenn der Dienst etwas Neues meldet."""
        neu = [x for x in self.zuletzt("site") if self._noch_zu(x["name"])]
        if neu == self._versuche_da:
            return
        self._versuche_da = neu
        leeren(self.versuchliste)
        for x in neu[:20]:
            z = Adw.ActionRow(title=GLib.markup_escape_text(sperrliste.lesbar(x["name"])), subtitle=tr("{}-mal, zuletzt {}").format(x["count"], _wann(x["last"])))
            k = Gtk.Button(label=tr("Freigeben"), valign=Gtk.Align.CENTER)
            k.connect("clicked", lambda _k, n=x["name"]: self._freigeben(n))
            z.add_suffix(k)
            self.versuchliste.append(z)
        self.versuche.set_visible(bool(neu))


class Programme(Sperrdialog):
    FELDER = ("programme_art", "programme")

    def __init__(self, seite):
        super().__init__(seite, tr("Programme"))
        self.fuellt, self.zeilen, self.namen = False, {}, {}
        blatt = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(description=tr(
            "Was hier ausgeschaltet ist, verschwindet im Konto {} aus dem App-Menü. Startet es trotzdem jemand, schließt es sich mit einem Hinweis. "
            "Auch ein laufendes Programm schließt sich dann sofort, ohne zu speichern.").format(GLib.markup_escape_text(self.z.konto)))
        self.nur = Adw.SwitchRow(title=tr("Neue Programme erst nach deiner Freigabe"), subtitle=tr("Was später dazukommt, bleibt zu, bis du es hier einschaltest."),
                                 active=self.werte["programme_art"] == NUR)
        self.nur.connect("notify::active", self._umstellen)
        g.add(self.nur)
        blatt.add(g)
        self.liste = Adw.PreferencesGroup(title=tr("Programme auf diesem PC"))
        self.suche = Gtk.SearchEntry(placeholder_text=tr("Programm suchen"))
        self.suche.connect("search-changed", lambda _s: self._filtern())
        self.kasten = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], margin_top=12)
        self.lage = text("", "dim-label", wrap=True, ellipsize=0, margin_top=12, visible=False)
        self.dreht = Adw.Spinner(height_request=32, margin_top=18)
        for w in (self.suche, self.lage, self.dreht, self.kasten):
            self.liste.add(w)
        blatt.add(self.liste)
        self.ansicht.set_content(blatt)
        self._fuellen(dict(self.z.programmnamen))
        im_hintergrund(lambda: self.zeiten.programme(self.server), self._da)

    def _da(self, namen, fehler):
        self.dreht.set_visible(False)
        if fehler:
            self.lage.set_label(tr("Die Liste ist vielleicht nicht aktuell: {}").format(fehler))
            self.lage.set_visible(True)
        else:
            self._fuellen(dict(namen))
        self.nur.set_sensitive(bool(self.namen))

    def _offen(self, k):
        return (k in self.werte["programme"]) == (self.werte["programme_art"] == NUR)

    def _fuellen(self, namen):
        self.dreht.set_visible(not namen)
        self.nur.set_sensitive(bool(namen))     # Ohne Liste wüsste niemand, was offen bleiben soll.
        if namen == self.namen:
            return
        self.namen, self.zeilen = namen, {}
        leeren(self.kasten)
        for k, n in sorted(namen.items(), key=lambda p: p[1].casefold()):
            z = self.zeilen[k] = Adw.SwitchRow(title=GLib.markup_escape_text(n), active=self._offen(k))
            z.connect("notify::active", self._geschaltet, k)
            self.kasten.append(z)
        self._filtern()
        self.zeigen()

    def _filtern(self):
        s = self.suche.get_text().strip().casefold()
        for k, z in self.zeilen.items():
            z.set_visible(s in self.namen[k].casefold())
        self.kasten.set_visible(any(z.get_visible() for z in self.zeilen.values()))

    def _geschaltet(self, zeile, _p, k):
        liste = set(self.werte["programme"])
        (liste.add if zeile.get_active() == (self.werte["programme_art"] == NUR) else liste.discard)(k)
        self.aendern(programme=sorted(liste))

    def _umstellen(self, *_):
        art = NUR if self.nur.get_active() else NICHT
        offen = {k for k in self.namen if self._offen(k)}
        self.aendern(programme_art=art, programme=sorted(offen if art == NUR else self.namen.keys() - offen))

    def zeigen(self):
        for x in self.zuletzt("app"):
            for k, z in self.zeilen.items():
                if self.namen[k] == x["name"]:
                    z.set_subtitle(tr("Zuletzt versucht: {}").format(_wann(x["last"])) if not self._offen(k) else "")
