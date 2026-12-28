"""Wer darf Nein sagen, wenn jemand steuern will oder anruft? Das hängt vom Alter ab. Kein GTK, damit es sich testen lässt.

Zu sehen ist beides immer, in jeder Stufe. Kamera und Mikrofon am anderen PC gehen in jeder Stufe erst nach dem Annehmen an. Die Stufe gilt für das Konto des Kindes, an allen anderen Konten eines PCs gilt die
Regel für Erwachsene. Ohne Bildschirmzeit gilt sie für den ganzen PC. Gefragt und gezeigt wird am anderen PC von blick_helfer.py und anruffenster.py.
"""
import json
from datetime import date

from .i18n import tr
from .pfade import SERVERLISTE

DATEI = SERVERLISTE.with_name("steuern.json")
KLEIN, TEENIE, GROSS = STUFEN = ("klein", "teenie", "gross")
FREI = 2                # so oft am Tag darf ein Teenager ablehnen
KIND = "kind"
WER = (KIND, "eltern", "grosseltern", "partner", "freund", "erwachsen")      # wer den anderen PC benutzt. Für alle außer dem Kind gilt immer GROSS
LAENGE = 24             # so lang darf der Name höchstens sein, mit dem man dort angesprochen wird
WARTEN = {TEENIE: 30, GROSS: 60}        # Sekunden bis zum Ende der Frage


def name(stufe):
    return {KLEIN: tr("Unter 12"), TEENIE: tr("12 bis 17"), GROSS: tr("Ab 18")}[stufe]


def wer_name(wer):
    return {KIND: tr("Ein Kind"), "eltern": tr("Eltern"), "grosseltern": tr("Großeltern"), "partner": tr("Partner oder Partnerin"),
            "freund": tr("Freundin oder Freund"), "erwachsen": tr("Jemand anderes")}[wer]


def vorschlaege(wer):
    """Wie man dort heißen könnte"""
    return {KIND: (tr("Mama"), tr("Papa"), tr("Oma"), tr("Opa")),
            "eltern": (tr("Tochter"), tr("Sohn"), tr("Schwiegertochter"), tr("Schwiegersohn")),
            "grosseltern": (tr("Enkelin"), tr("Enkel"), tr("Tochter"), tr("Sohn")),
            "partner": (tr("Schatz"), tr("Admin")),
            "freund": (tr("Freundin"), tr("Freund"), tr("Admin"))}.get(wer, (tr("Admin"),))


def name_dort(wer, name):
    """Ohne eigenen Namen steht dort „Eltern“ oder „Familie“. Wer nicht zur Familie gehört, liest stattdessen „Admin“."""
    return sauber(name) or (tr("Admin") if wer in ("freund", "erwachsen") else "")


def sauber(name):
    """Der Name steht dort in Fenstern und Meldungen. Zeichen, die darin eine eigene Bedeutung haben, fallen weg."""
    n = "".join(c for c in name.replace("&", "+") if c.isprintable() and c not in "<>")
    return " ".join(n.split())[:LAENGE].strip()


def erklaerung(stufe):
    return {KLEIN: tr("Steuern und Anrufe beginnen sofort und lassen sich dort nicht ablehnen."),
            TEENIE: tr("Dort wird vorher gefragt. Zweimal am Tag geht ein Nein, beim dritten Mal geht es trotzdem los."),
            GROSS: tr("Dort wird vorher gefragt. Ein Nein gilt, und ohne Antwort passiert nichts.")}[stufe]


def _ablauf(stufe, nein, weiter, name=""):
    """Was am anderen PC steht. frage: Titel, Text, Ja, Nein. danach: ohne Antwort trotzdem beginnen. hinweis: Titel, Text, Knopf
    name: wie die betreuende Person dort heißt. Er steht immer so da, dass er sich nicht beugen muss."""
    titel, beenden = tr("Dieser PC wird gerade ferngesteuert"), tr("Beenden")
    wer = tr("Maus und Tastatur werden gerade von {} bewegt, zum Beispiel um dir zu helfen.").format(name) if name else \
        tr("Jemand aus deiner Familie bewegt gerade Maus und Tastatur, zum Beispiel um dir zu helfen.")
    darf = tr("Fernsteuerung durch {} zulassen?").format(name) if name else tr("Darf jemand aus deiner Familie steuern?")
    if stufe == KLEIN:
        return {"hinweis": [titel, wer + " " + tr("Gleich bist du wieder dran."), ""]}
    if stufe == TEENIE:
        noch = FREI - nein
        if noch <= 0:
            return {"hinweis": [titel, wer + " " + tr("Du hast heute schon zweimal abgelehnt, darum geht es diesmal ohne Frage los."), ""]}
        wie_oft = tr("Das geht heute noch einmal.") if noch == 1 else tr("Das geht heute noch zweimal.")
        a = {"frage": [darf, tr("Es geht um Maus und Tastatur. Passt es gerade nicht, klick auf „Ablehnen“.") + " " + wie_oft + " " +
                       tr("Ohne Antwort geht es in {} Sekunden los.").format(WARTEN[stufe]), tr("Zulassen"), tr("Ablehnen")],
             "hinweis": [titel, wer + " " + tr("„Beenden“ zählt als Ablehnen.") + " " + wie_oft, beenden]}
    else:
        a = {"frage": [darf, tr("Es geht um Maus und Tastatur, zum Beispiel um dir zu helfen. Ohne dein Ja passiert nichts."),
                       tr("Zulassen"), tr("Ablehnen")],
             "hinweis": [titel, wer + " " + tr("Willst du das nicht, klick auf „Beenden“."), beenden]}
    a |= {"warten": WARTEN[stufe], "danach": stufe == TEENIE}
    if weiter:          # schon zugelassen, nur der Bildschirm wechselt
        del a["frage"]
    return a


def regel(stufe, nein=0, konto="", weiter=False, name=""):
    """Für blick_helfer.py. Er weiß, wer dort gerade angemeldet ist, und nimmt den passenden Teil."""
    return json.dumps({"konto": konto, "gilt": _ablauf(stufe, nein, weiter, name), "sonst": _ablauf(GROSS, 0, weiter)})


def anrufregel(stufe, nein=0, konto=""):
    """Für anruffenster.py am anderen PC. sofort: ohne Frage öffnen, noch: wie oft Ablehnen noch geht (-1 = immer)"""
    def art(stufe):
        if stufe == GROSS:
            return {"sofort": False, "noch": -1, "warten": 0}
        noch = max(0, FREI - nein) if stufe == TEENIE else 0
        return {"sofort": not noch, "noch": noch, "warten": WARTEN[TEENIE]}
    return json.dumps({"konto": konto, "gilt": art(stufe), "sonst": art(GROSS)})


def merkzettel(stufe, konto="", wer="", name=""):
    """Liegt auf dem betreuten PC, damit dort jeder nachlesen kann, was gilt, siehe kind.steuerregel."""
    return json.dumps({"stufe": stufe, "konto": konto, "wer": wer, "name": name})


class Steuerregeln:
    """Je PC die Stufe, wie oft dort heute abgelehnt wurde und was der PC zuletzt davon erfahren hat."""
    def __init__(self, datei=DATEI):
        """datei=None: nur im Arbeitsspeicher, für die Demo"""
        self.datei, self.alle = datei, {}
        try:
            roh = json.loads(datei.read_text()) if datei else {}
            self.alle = {k: w for k, w in roh.items() if isinstance(w, dict) and w.get("stufe") in STUFEN}
        except (OSError, ValueError, AttributeError):
            pass

    @staticmethod
    def _wer(server):
        return f"{server.benutzer}@{server.adresse}:{server.port}"

    def _von(self, server):
        return self.alle.get(self._wer(server), {})

    def stufe(self, server):
        """Leer, solange niemand gewählt hat"""
        return self._von(server).get("stufe", "")

    def wer(self, server):
        """Wer den PC benutzt. Leer, solange niemand gewählt hat"""
        w = self._von(server)
        return w["wer"] if w.get("wer") in WER else KIND if w.get("stufe") in (KLEIN, TEENIE) else ""

    def erwachsen(self, server):
        return self.wer(server) not in ("", KIND)

    def name(self, server):
        """Wie die betreuende Person dort heißt, zum Beispiel Papa"""
        n = self._von(server).get("name", "")
        return name_dort(self.wer(server), n if isinstance(n, str) else "")

    def setzen(self, server, stufe, wer=None, name=None):
        """Ohne wer und name bleibt beides, wie es war."""
        wer = self.wer(server) if wer is None else wer
        name = self.name(server) if name is None else name_dort(wer, name)
        stufe = GROSS if wer not in ("", KIND) else stufe
        if (stufe, wer, name) != (self.stufe(server), self.wer(server), self.name(server)):
            alt = self._von(server)
            # Ein neuer Name ändert nichts daran, wie oft heute schon abgelehnt wurde.
            zaehler = {k: alt[k] for k in ("nein", "tag") if k in alt} if stufe == alt.get("stufe") else {}
            self.alle[self._wer(server)] = {"stufe": stufe, "wer": wer, "name": name, "dort": alt.get("dort", "")} | zaehler
            self._sichern()

    def offen(self, server, konto):
        """Der Merkzettel, den der PC noch nicht hat, sonst leer"""
        w = self._von(server)
        zettel = merkzettel(w["stufe"], konto, self.wer(server), self.name(server)) if w else ""
        return zettel if zettel != w.get("dort", "") else ""

    def angekommen(self, server, zettel):
        if w := self._von(server):
            w["dort"] = zettel
            self._sichern()

    def nein(self, server, was):
        """Wie oft heute schon abgelehnt wurde. was: "steuern" oder "anruf", beides zählt für sich."""
        w = self._von(server)
        return w.get("nein", {}).get(was, 0) if w.get("tag") == date.today().isoformat() else 0

    def _zaehlen(self, server, was, wie_oft):
        if w := self._von(server):
            w["nein"] = {x: self.nein(server, x) for x in ("steuern", "anruf")} | {was: wie_oft}
            w["tag"] = date.today().isoformat()
            self._sichern()

    def abgelehnt(self, server, was):
        self._zaehlen(server, was, self.nein(server, was) + 1)

    def zugelassen(self, server, was):
        """Niemand hat abgelehnt oder abgebrochen, also zählt es wieder von vorn."""
        if self.nein(server, was):
            self._zaehlen(server, was, 0)

    def danach(self, server, was):
        """Satz für den Adminplatz nach einem Nein"""
        if self.stufe(server) != TEENIE:
            return ""
        noch = FREI - self.nein(server, was)
        return " " + (tr("Ein Nein ist heute noch frei.") if noch == 1 else tr("Beim nächsten Mal geht es dort ohne Frage los."))

    def umziehen(self, alt, neu):
        if w := self.alle.pop(self._wer(alt), None):
            self.alle[self._wer(neu)] = w | {"dort": ""}
            self._sichern()

    def behalten(self, server):
        """Vergisst PCs, die nicht mehr in der Liste stehen."""
        gibt = {self._wer(s) for s in server}
        if self.alle.keys() - gibt:
            self.alle = {k: w for k, w in self.alle.items() if k in gibt}
            self._sichern()

    def _sichern(self):
        if self.datei:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            neu = self.datei.with_suffix(".neu")
            neu.write_text(json.dumps(self.alle) + "\n")
            neu.replace(self.datei)
