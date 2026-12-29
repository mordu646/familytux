"""Dateien zwischen dem Adminplatz und einem anderen PC, über die SSH-Verbindung. Kein GTK, damit es sich testen lässt.

Was drüben passiert, steht in datei_helfer.py.
"""
import json
import os

from .datei_helfer import ABLAGE_HOECHSTENS, RESERVE, STUECK, ablegen, ausgeben, ordner_ablegen, sammeln
from .i18n import tr
from .verbindung import Fehler


def _warum(grund):
    return {"platz": tr("Auf der Festplatte ist nicht genug Platz."),
            "abgebrochen": tr("Die Übertragung wurde abgebrochen."),
            "abgelehnt": tr("Am anderen PC wurde abgelehnt, oder es hat niemand geantwortet."),
            "weg": tr("Das gibt es dort nicht mehr."),
            "rechte": tr("Das darf dieses Konto dort nicht lesen."),
            "gesperrt": tr("An die Zwischenablage dort komme ich gerade nicht. Ist der Bildschirm gesperrt? Es geht nur mit GNOME."),
            "ablage": tr("Mit der Zwischenablage dort hat es nicht geklappt. Versuch es noch einmal."),
            "leer": tr("In der Zwischenablage dort liegt nichts."),
            "geheim": tr("Dort liegt etwas aus einem Passwortmanager. Das holt FamilyTux nicht."),
            "draussen": tr("Die kopierten Dateien liegen nicht im persönlichen Ordner. Von dort holt FamilyTux nichts."),
            "art": tr("Dort liegt etwas, das weder Text noch ein Bild ist."),
            "gross": tr("Das ist zu groß für die Zwischenablage. Schick es als Datei."),
            "niemand": tr("Gerade ist an diesem PC niemand angemeldet.")}.get(grund, tr("Die Verbindung ist abgerissen."))


def _antwort(p):
    """Die nächste Zeile von drüben"""
    try:
        a = json.loads(p.stdout.readline())
    except ValueError:
        a = {"fehler": "leitung"}
    if a.get("fehler"):
        raise Fehler(_warum(a["fehler"]))
    return a


class Uebertragung:
    """Eine Datei. Läuft in einem eigenen Thread, abbrechen() darf von überall kommen."""
    def __init__(self, ssh, server, konto=""):
        """konto: wem die Datei drüben gehört. Leer = wer dort gerade am Bildschirm sitzt"""
        self.ssh, self.server, self.konto, self.p, self.zu = ssh, server, konto, None, False

    def abbrechen(self):
        self.zu = True
        if self.p:
            self.p.kill()

    def _los(self, art, angaben):
        self.p = self.ssh.datei(self.server, art, json.dumps(angaben), *([self.konto] if self.konto else []))
        if self.zu:
            self.p.kill()
        return self.p

    def _fertig(self):
        for f in (self.p.stdin, self.p.stdout):
            try:
                f.close()
            except OSError:
                pass
        if self.p.poll() is None:
            self.p.terminate()
        self.p.wait()

    def _versuchen(self, tun):
        try:
            return tun()
        except (Fehler, BrokenPipeError):
            if self.zu:
                raise Fehler(_warum("abgebrochen")) from None
            raise
        finally:
            if self.p:
                self._fertig()

    def schicken(self, pfad, hinweis, fortschritt):
        """Liefert den Namen, unter dem die Datei drüben in den Downloads liegt."""
        def tun():
            with open(pfad, "rb") as f:
                groesse = os.fstat(f.fileno()).st_size
                p = self._los("nehmen", {"name": os.path.basename(pfad), "groesse": groesse, "hinweis": hinweis})
                _antwort(p)
                da = 0
                try:
                    while da < groesse:
                        daten = f.read(min(STUECK, groesse - da))
                        if not daten:       # wurde gerade kürzer
                            raise Fehler(tr("Die Datei hat sich beim Übertragen geändert."))
                        p.stdin.write(daten)
                        p.stdin.flush()
                        da += len(daten)
                        fortschritt(da, groesse)
                except BrokenPipeError:     # Drüben steht, warum.
                    pass
                return _antwort(p)["name"]
        return self._versuchen(tun)

    def holen(self, pfad, ordner, hinweis, fortschritt):
        """pfad: vom Ordner des angemeldeten Kontos aus. Liefert den Namen, unter dem die Datei hier in ordner liegt."""
        def tun():
            p = self._los("geben", {"pfad": pfad, "hinweis": hinweis})
            a = _antwort(p)
            platz = os.statvfs(ordner)
            if platz.f_bavail * platz.f_frsize < a["groesse"] + RESERVE:
                raise Fehler(_warum("platz"))
            name = ablegen(ordner, a["name"], a["groesse"], p.stdout.read1, lambda n: fortschritt(n, a["groesse"]))
            if name is None:
                raise Fehler(_warum("leitung"))
            p.wait()            # erst danach steht der Hinweis am anderen PC
            return name
        return self._versuchen(tun)

    # --- ganze Ordner: (Name, wie viele Dateien fehlen) ---
    def ordner_schicken(self, pfad, hinweis, fortschritt):
        def tun():
            os.listdir(pfad)
            liste, summe, fehlt = sammeln(pfad)
            p = self._los("ordner_nehmen", {"name": os.path.basename(pfad), "groesse": summe, "hinweis": hinweis})
            _antwort(p)
            try:
                ausgeben(pfad, liste, p.stdin.write, lambda n: fortschritt(n, summe))
                p.stdin.flush()
            except BrokenPipeError:         # Drüben steht, warum.
                pass
            except EOFError:
                raise Fehler(tr("Eine Datei hat sich beim Übertragen geändert.")) from None
            a = _antwort(p)
            return a["name"], a["fehlt"] + fehlt
        return self._versuchen(tun)

    def ordner_holen(self, pfad, ordner, hinweis, fortschritt):
        def tun():
            p = self._los("ordner_geben", {"pfad": pfad, "hinweis": hinweis})
            a = _antwort(p)
            platz = os.statvfs(ordner)
            if platz.f_bavail * platz.f_frsize < a["groesse"] + RESERVE:
                raise Fehler(_warum("platz"))
            e = ordner_ablegen(ordner, a["name"], a["groesse"], p.stdout, lambda n: fortschritt(n, a["groesse"]))
            if e is None:
                raise Fehler(_warum("leitung"))
            p.wait()
            return e[0], e[1] + a["fehlt"]
        return self._versuchen(tun)

    # --- Zwischenablage ---
    def ablage_schicken(self, art, daten, hinweis):
        """art: "text" oder "bild" (PNG)"""
        def tun():
            if len(daten) > ABLAGE_HOECHSTENS:
                raise Fehler(_warum("gross"))
            p = self._los("ablage_nehmen", {"art": art, "groesse": len(daten), "hinweis": hinweis})
            _antwort(p)
            p.stdin.write(daten)
            p.stdin.flush()
            _antwort(p)
        return self._versuchen(tun)

    def ablage_holen(self, frage, konto, hinweis):
        """(art, daten), bei "dateien" eine Liste [Pfad, ist ein Ordner]. frage und konto wie bei liste"""
        def tun():
            p = self._los("ablage_geben", {"frage": frage, "konto": konto, "hinweis": hinweis})
            a = _antwort(p)
            if a["art"] == "dateien":
                return "dateien", [(str(pfad), bool(ordner)) for pfad, ordner in a["dateien"]]
            if a["art"] not in ("text", "bild") or not 0 < a["groesse"] <= ABLAGE_HOECHSTENS:
                raise Fehler(_warum("art"))
            daten = p.stdout.read(a["groesse"])
            if len(daten) != a["groesse"]:
                raise Fehler(_warum("leitung"))
            p.wait()
            return a["art"], daten
        return self._versuchen(tun)

    def liste(self, pfad=None, frage=None, konto=""):
        """(Ordner, Einträge). Ohne pfad der Ordner für Downloads. frage: vorher am anderen PC um Erlaubnis bitten, außer bei konto"""
        def tun():
            a = _antwort(self._los("liste", {"pfad": pfad, "frage": frage, "konto": konto}))
            return a["pfad"], a["liste"]
        return self._versuchen(tun)

    # --- Nachrichten, siehe post.py ---
    def briefe(self):
        """Was in diesem Konto auf eine Antwort wartet: [{"id", "art", "text", "name", "groesse"}]"""
        return self._versuchen(lambda: _antwort(self._los("briefe", {}))["briefe"])

    def beantworten(self, brief, ja, name="", hinweis=None):
        return self._versuchen(lambda: _antwort(self._los("antwort", {"id": brief["id"], "ja": ja, "name": name, "hinweis": hinweis})))
