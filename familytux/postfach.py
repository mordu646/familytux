"""Am Adminplatz: Nachrichten von den betreuten PCs. Jede steht unten im Fenster, bis sie beantwortet ist, denn sie wartet am anderen PC."""
import time

from gi.repository import Adw, Gio, GLib, Gtk

from . import blickfenster, post, protokoll, skripte
from .auswertung import groesse
from .bausteine import text
from .dateien import Uebertragung
from .dateifenster import eigene_downloads
from .i18n import tr
from .kind import bei
from .nebenbei import im_hintergrund
from .betreutdialog import Helfer


def titel(wer, art):
    return {post.HILFE: tr("{} braucht Hilfe"), post.DATEI: tr("{} schickt dir eine Datei"), post.BITTE: tr("{} bittet dich um eine Datei")}[art].format(wer)


ARTEN = {post.HILFE: protokoll.HILFE, post.DATEI: protokoll.ANGEBOT, post.BITTE: protokoll.BITTE}


class Leiste(Gtk.Box):
    """Eine Nachricht"""
    def __init__(self, postfach, b, konto, brief):
        super().__init__(spacing=12, css_classes=["leiste"])
        self.postfach, self.fenster, self.b, self.konto, self.brief = postfach, postfach.fenster, b, konto, brief
        self.titel, self.lauf, self.gezeigt = titel(konto, brief["art"]), None, 0
        self.append(Gtk.Image(icon_name={post.HILFE: "dialog-warning-symbolic", post.DATEI: "document-send-symbolic"}.get(brief["art"], "folder-download-symbolic"),
                              css_classes=["warning"] if brief["art"] == post.HILFE else []))
        texte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        texte.append(text(self.titel, "heading"))
        self.unter = text(self._unter(), "caption", "dim-label")
        texte.append(self.unter)
        self.append(texte)
        self.knopf = Gtk.Button(label=tr("Ansehen"), valign=Gtk.Align.CENTER)
        self.knopf.connect("clicked", lambda _k: self.lauf.abbrechen() if self.lauf else self.oeffnen())
        self.append(self.knopf)

    def _unter(self):
        return " · ".join(t for t in (self.b.server.name, self.brief["name"], " ".join(self.brief["text"].split())) if t)

    def oeffnen(self):
        b = self.brief
        d = Adw.AlertDialog(heading=self.titel, prefer_wide_layout=True)
        teile = [tr("„{}“").format(b["text"])] if b["text"] else []
        if b["art"] == post.DATEI:
            teile.insert(0, f"{b['name']} ({groesse(b['groesse'])})")
            teile.append(tr("Sie kommt in deine Downloads. Öffne nur, was du erwartest."))
        if b["art"] == post.HILFE:
            teile.append(tr("Bleib ruhig und frag nach, auch wenn es peinlich ist. Geht es um Bilder, die Kinder sexuell zeigen: nicht speichern und nicht weiterschicken, sondern die Polizei anrufen.")
                         if self.postfach.unter_18(self.b) else "")
        d.set_body("\n\n".join(t for t in teile if t))
        for k, t, wie in {post.HILFE: (("blick", tr("Bildschirm ansehen"), None), ("anruf", tr("Anrufen"), None), ("ok", tr("Gesehen"), Adw.ResponseAppearance.SUGGESTED)),
                          post.DATEI: (("nein", tr("Nicht annehmen"), None), ("holen", tr("Annehmen"), Adw.ResponseAppearance.SUGGESTED)),
                          post.BITTE: (("nein", tr("Nein"), None), ("waehlen", tr("Datei wählen …"), Adw.ResponseAppearance.SUGGESTED))}[b["art"]]:
            d.add_response(k, t)
            if wie:
                d.set_response_appearance(k, wie)
        d.set_close_response("spaeter")     # Schließen heißt: Sie bleibt unten stehen.
        d.connect("response", lambda _d, r: self._antwort(r))
        d.present(self.fenster)

    def _wer(self):
        return bei({"wer": "erwachsen", "name": self.fenster.steuerregeln.name(self.b.server)})

    def _antwort(self, r):
        if r in ("ok", "blick", "anruf"):
            self._beantworten(True, hinweis=[tr("Deine Nachricht ist angekommen"), tr("Gelesen hat sie: {}.").format(self._wer())])
            if r == "anruf":
                self.fenster.anrufen(self.b)
            elif r == "blick":
                blickfenster.oeffnen(self.fenster, self.b)
        elif r == "nein":
            self._beantworten(False, hinweis=[tr("Diesmal kam ein Nein"), tr("Von: {}.").format(self._wer())])
        elif r == "holen":
            self._uebertragen(lambda u, f: u.holen(self.brief["pfad"], eigene_downloads(), None, f), [tr("Deine Datei ist angekommen"), tr("„{}“ ist jetzt auch bei {}.").format("{}", self._wer())])
        elif r == "waehlen":
            def da(d, e):
                try:
                    pfad = d.open_finish(e).get_path()
                except GLib.Error:
                    return
                if pfad:
                    self._uebertragen(lambda u, f: u.schicken(pfad, None, f), [tr("Neue Datei in deinen Downloads"), tr("„{}“ kommt von {}.").format("{}", self._wer())])
            Gtk.FileDialog(title=tr("Welche Datei?")).open(self.fenster, None, da)

    def _uebertragen(self, tun, hinweis):
        u = self.lauf = Uebertragung(self.fenster.ssh, self.b.server, self.konto)
        self.knopf.set_label(tr("Abbrechen"))
        self.unter.set_label(tr("Wird übertragen …"))

        def fortschritt(da, ganz):
            if time.monotonic() - self.gezeigt > .2:
                self.gezeigt = time.monotonic()
                GLib.idle_add(lambda: self.lauf is u and self.unter.set_label(tr("Wird übertragen … {} %").format(da * 100 // max(1, ganz))) and False)

        def fertig(name, fehler):
            self.lauf = None
            self.knopf.set_label(tr("Ansehen"))
            self.unter.set_label(self._unter())
            if fehler:
                self.fenster.melden(str(fehler))
                return
            self._beantworten(True, name, hinweis)
            if self.brief["art"] == post.DATEI:
                t = Adw.Toast(title=GLib.markup_escape_text(tr("„{}“ liegt jetzt in deinen Downloads.").format(name)), button_label=tr("Öffnen"), timeout=12)
                t.connect("button-clicked", lambda _t: Gtk.FileLauncher(file=Gio.File.new_for_path(f"{eigene_downloads()}/{name}")).launch(self.fenster, None, None))
                self.fenster.hinweise.add_toast(t)
        im_hintergrund(lambda: tun(u, fortschritt), fertig)

    def _beantworten(self, ja, name="", hinweis=None):
        self.set_sensitive(False)

        def fertig(_r, fehler):
            self.set_sensitive(True)
            if fehler:
                self.fenster.melden(str(fehler))
            else:
                self.fenster.protokoll.lage(self.b.server, ARTEN[self.brief["art"]], f"{self.konto}/{self.brief['id']}",
                                            "nein" if not ja else "gesehen" if self.brief["art"] == post.HILFE else "da", name)
                self.postfach.weg(self)
        im_hintergrund(lambda: Uebertragung(self.fenster.ssh, self.b.server, self.konto).beantworten(self.brief, ja, name, hinweis), fertig)


class Postfach:
    def __init__(self, fenster):
        self.fenster, self.wartet, self.bekannt, self.leisten = fenster, set(), {}, {}

    def unter_18(self, b):
        return self.fenster.zeiten.plan(b.server) is not None and self.fenster.steuerregeln.stufe(b.server) in ("klein", "teenie")

    def pruefen(self, b):
        """Hält über eine offene SSH-Verbindung nach neuen Nachrichten Ausschau. Kommt bei jeder Messung vorbei."""
        f = self.fenster
        if b in self.wartet or b.status != "online" or b.server.benutzer != Helfer.BENUTZER:
            return
        self.wartet.add(b)
        bekannt = self.bekannt.get(b, "")

        def arbeit():
            da = f.ssh.ausfuehren(b.server, skripte.post_warten(bekannt), 80).partition("@@post")[2].strip()
            if da == bekannt:
                return da, None
            konten = sorted({z.partition("/")[0] for z in da.split("\n") if z})
            return da, {(k, x["id"]): x for k in konten for x in Uebertragung(f.ssh, b.server, k).briefe()}

        def fertig(r, fehler):
            self.wartet.discard(b)
            if b not in f.beobachter or fehler:
                return              # die nächste Messung versucht es wieder
            da, briefe = r
            if briefe is not None:
                self.bekannt[b] = da
                self._zeigen(b, briefe)
            self.pruefen(b)
        im_hintergrund(arbeit, fertig)

    def _zeigen(self, b, briefe):
        for (wo, konto, nr), l in list(self.leisten.items()):
            if wo is b and (konto, nr) not in briefe and not l.lauf and l.get_sensitive():
                self.weg(l)         # dort zurückgenommen
        arbeitet = {f"{k}/{nr}" for (wo, k, nr), l in self.leisten.items() if wo is b and (l.lauf or not l.get_sensitive())}
        self.fenster.protokoll.nur_noch(b.server, {f"{k}/{nr}" for k, nr in briefe} | arbeitet)
        for (konto, nr), x in briefe.items():
            if (b, konto, nr) not in self.leisten:
                self.fenster.protokoll.dazu(b.server, ARTEN[x["art"]], f"{konto}/{nr}", konto, x["text"], x["name"], zeit=int(nr) / 1000)
                l = self.leisten[b, konto, nr] = Leiste(self, b, konto, x)
                (self.fenster.hintergrund.prepend if x["art"] == post.HILFE else self.fenster.hintergrund.append)(l)      # Hilfe steht oben
                self.fenster._benachrichtigen(f"post-{b.server.name}-{konto}-{nr}", l.titel, l._unter())

    def weg(self, l):
        if self.leisten.pop((l.b, l.konto, l.brief["id"]), None):
            self.fenster.hintergrund.remove(l)
            self.fenster.get_application().withdraw_notification(f"post-{l.b.server.name}-{l.konto}-{l.brief['id']}")

    def vergessen(self, b):
        for l in [l for l in self.leisten.values() if l.b is b]:
            self.weg(l)
        self.bekannt.pop(b, None)
