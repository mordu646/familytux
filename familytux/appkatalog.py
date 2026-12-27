"""Der App-Katalog eines PCs, aus dem auch dessen Softwarecenter liest (AppStream). Kein GTK.

Fedora und Flatpak liefern ihn als XML, Debian und Ubuntu als YAML (DEP-11). FamilyTux holt die Dateien einmal über SSH,
wertet sie auf diesem Gerät aus und merkt sich das Ergebnis unter der Prüfsumme der Datei. Haben mehrere PCs denselben
Stand, wird er nur einmal übertragen.
"""
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

from . import skripte
from .i18n import sprache, tr
from .pfade import ZWISCHENLAGER
from .verbindung import Fehler

LAGER = ZWISCHENLAGER / "katalog"
FASSUNG = 1                     # erhöhen, wenn sich das Format der gemerkten Kataloge ändert
AUFHEBEN = 60 * 86400
GRENZE_DATEI, GRENZE_TEXT, GRENZE_BILD = 80 << 20, 900 << 20, 8 << 20
KENNUNG = "{http://www.w3.org/XML/1998/namespace}lang"

# Ab welchem Alter eine Angabe zum Inhalt passt: (mild, mäßig, stark). Die Zahlen stammen aus libappstream, GNOME Software nimmt dieselben.
ALTER = {
    "violence-cartoon": (3, 4, 6), "violence-fantasy": (3, 7, 8), "violence-realistic": (4, 9, 14), "violence-bloodshed": (9, 11, 18),
    "violence-sexual": (18, 18, 18), "violence-desecration": (13, 15, 18), "violence-slavery": (13, 15, 18), "violence-worship": (13, 15, 18),
    "drugs-alcohol": (11, 13, 16), "drugs-narcotics": (12, 14, 17), "drugs-tobacco": (10, 13, 13),
    "sex-nudity": (12, 14, 14), "sex-themes": (13, 14, 15), "sex-prostitution": (12, 14, 18), "sex-adultery": (8, 10, 18),
    "sex-appearance": (10, 10, 15), "language-profanity": (8, 11, 14), "language-humor": (3, 8, 14), "language-discrimination": (9, 10, 11),
    "money-advertising": (7, 8, 10), "money-gambling": (7, 10, 18), "money-purchasing": (12, 14, 15),
    "social-chat": (4, 10, 13), "social-audio": (15, 15, 15), "social-contacts": (12, 12, 12), "social-info": (0, 13, 13),
    "social-location": (13, 13, 13),
}
STUFEN = {"mild": 0, "moderate": 1, "intense": 2}

# Aufgeteilt wie die Startseite von GNOME Software: (Kennung, Titel, Symbol, Kategorien nach freedesktop.org)
BEREICHE = (
    ("spielen", "Spielen", "applications-games-symbolic", {"Game"}),
    ("lernen", "Lernen", "applications-science-symbolic", {"Education", "Science"}),
    ("erstellen", "Erstellen", "applications-graphics-symbolic", {"Graphics", "AudioVideo", "Audio", "Video"}),
    ("arbeiten", "Arbeiten", "x-office-document-symbolic", {"Office"}),
    ("kontakte", "Kontakte und Internet", "system-users-symbolic", {"Network"}),
    ("entwickeln", "Entwickeln", "applications-engineering-symbolic", {"Development"}),
    ("werkzeuge", "Werkzeuge", "applications-utilities-symbolic", {"Utility", "System", "Settings"}),
)


@dataclass
class Quelle:
    art: str                    # dnf, apt oder flatpak
    name: str                   # Paketname oder Flatpak-Kennung
    titel: str                  # wie im Softwarecenter, z. B. "Fedora Linux" oder "flathub"
    version: str = ""
    remote: str = ""            # bei Flatpak: Name der Quelle auf dem PC


@dataclass
class App:
    kennung: str
    name: str
    kurz: str = ""
    text: str = ""
    bereiche: list = field(default_factory=list)
    worte: str = ""             # Kleinbuchstaben, zum Suchen
    lizenz: str = ""
    von: str = ""
    seite: str = ""
    alter: int | None = None    # None = keine Angabe
    kinder: bool = False        # ausdrücklich für Kinder gemacht
    neu: int = 0                # Zeitpunkt der letzten Veröffentlichung
    symbole: list = field(default_factory=list)     # [(Ordner auf dem PC, Dateiname)], das größte zuerst
    bilder: list = field(default_factory=list)      # Adressen der Bildschirmfotos
    quellen: list = field(default_factory=list)


# --- Auswerten ---
def _alter(werte):
    """werte: {Kennung: Stufe} oder None, wenn das Projekt nichts angibt"""
    if werte is None:
        return None
    return max([0, *(ALTER[k][STUFEN[v]] for k, v in werte.items() if k in ALTER and v in STUFEN)])


def _absaetze(knoten):
    """Aus <p>, <ul> und <ol> wird einfacher Text."""
    teile = []
    for k in knoten:
        if k.tag == "p":
            teile.append(" ".join("".join(k.itertext()).split()))
        elif k.tag in ("ul", "ol"):
            teile.append("\n".join("• " + " ".join("".join(p.itertext()).split()) for p in k if p.tag == "li"))
    return "\n\n".join(t for t in teile if t)


def _https(adresse, basis=""):
    if basis and not re.match(r"[a-z]+://", adresse):
        adresse = basis.rstrip("/") + "/" + adresse.lstrip("/")
    return adresse if adresse.startswith("https://") else ""


def _bild(kandidaten, basis):
    """kandidaten: [(Breite, Adresse)]. Genommen wird das kleinste, das auf einem scharfen Bildschirm noch gut aussieht."""
    gut = sorted((b, ganz) for b, a in kandidaten if (ganz := _https(a, basis)))
    return next((a for b, a in gut if b >= 700), gut[-1][1] if gut else "")


def _eintrag(kennung, name, kurz, text, kategorien, worte, paket, flatpak, symbole, **mehr):
    # In alten Einträgen steckt ".desktop" in der Kennung. Ohne passt dieselbe App aus verschiedenen Quellen zusammen.
    kennung = kennung.removesuffix(".desktop")
    if not (name and (paket or flatpak)):
        return None
    kategorien = set(kategorien)
    return dict(kennung=kennung, name=name, kurz=kurz, text=text, bereiche=[k for k, _t, _s, c in BEREICHE if c & kategorien],
                worte=" ".join([name, kurz, kennung, paket, *worte]).lower(), kinder=bool({"KidsGame"} & kategorien),
                paket=paket, flatpak=flatpak, symbole=symbole, **mehr)


def _nur_sprache(text, lang):
    """Manche Kataloge übersetzen einzelne Absätze statt der ganzen Beschreibung. Übrig bleibt eine Sprache."""
    da = {x.get(KENNUNG) for x in text.iter()}
    gut = lang if lang in da - {text.get(KENNUNG)} else None
    for eltern in list(text.iter()):
        for x in list(eltern):
            if x.tag in ("p", "li") and x.get(KENNUNG) not in (gut, text.get(KENNUNG) if gut is None else gut):
                eltern.remove(x)


def aus_xml(datei, lang):
    """(Herkunft, [Einträge]) aus einer Katalogdatei. Es bleibt immer nur eine App im Speicher."""
    herkunft, basis, liste, wurzel = "", "", [], None

    def bestes(k, tag):
        ohne = mit = None
        for x in k.findall(tag):
            l = x.get(KENNUNG)
            if l is None and ohne is None:
                ohne = x
            elif l == lang:
                mit = x
        return mit if mit is not None else ohne

    def wort(k, tag):
        x = bestes(k, tag)
        return " ".join((x.text or "").split()) if x is not None else ""

    for ereignis, k in ElementTree.iterparse(datei, ("start", "end")):
        if wurzel is None:
            wurzel, herkunft, basis = k, k.get("origin", ""), k.get("media_baseurl", "")
        if ereignis != "end" or k.tag != "component":
            continue
        if k.get("type") in ("desktop", "desktop-application") and not k.get("merge"):
            symbole = sorted(((int(s.get("width") or 64) * int(s.get("scale") or 1), s.text) for s in k.findall("icon")
                              if s.get("type") == "cached" and s.text), reverse=True)
            bewertung = k.find("content_rating")
            b = k.find("bundle[@type='flatpak']")
            text = bestes(k, "description")
            if text is not None:
                _nur_sprache(text, lang)
            absaetze = _absaetze(text) if text is not None else ""
            neu = k.find("releases/release")
            entwickler = k.find("developer")
            worte = [w.text or "" for x in k.findall("keywords") if x.get(KENNUNG) in (None, lang) for w in x if w.get(KENNUNG) in (None, lang)]
            seite = next((u.text or "" for u in k.findall("url") if u.get("type") == "homepage"), "")
            e = _eintrag(
                (k.findtext("id") or "").strip(), wort(k, "name"), wort(k, "summary"), absaetze, (c.text for c in k.iterfind("categories/category")), worte,
                k.findtext("pkgname") or "", (b.text or "") if b is not None else "", symbole,
                lizenz=k.findtext("project_license") or "", von=(wort(entwickler, "name") if entwickler is not None else "") or wort(k, "developer_name"),
                seite=_https(seite) or (seite if seite.startswith("http://") else ""),
                alter=_alter({a.get("id"): (a.text or "").strip() for a in bewertung} if bewertung is not None else None),
                neu=int(neu.get("timestamp") or 0) if neu is not None and (neu.get("timestamp") or "0").isdecimal() else 0,
                version=neu.get("version", "") if neu is not None else "",
                bilder=[a for s in k.iterfind("screenshots/screenshot") if (a := _bild(
                    [(int(i.get("width") or 0), (i.text or "").strip()) for i in s.findall("image") if i.get(KENNUNG) in (None, lang)], basis))][:6])
            if e:
                liste.append(e)
        wurzel.clear()
    return herkunft, liste


def aus_yaml(datei, lang):
    try:
        import yaml
    except ImportError:
        raise Fehler(tr("Für den App-Katalog von Debian und Ubuntu fehlt auf diesem Gerät das Paket python3-pyyaml.")) from None
    lader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

    def wort(d):
        d = d if isinstance(d, dict) else {}
        return str(d.get(lang) or d.get("C") or d.get("en") or "").strip()

    def woerterbuch(x):
        return x if isinstance(x, dict) else {}

    dokumente = _dokumente(datei)
    kopf = yaml.load(next(dokumente, ""), lader) or {}
    herkunft, basis, liste = str(kopf.get("Origin", "")), str(kopf.get("MediaBaseUrl", "")), []
    for t in dokumente:
        if not re.search(r"^Type: desktop-app", t, re.M):
            continue
        k = woerterbuch(yaml.load(t, lader))
        html = wort(k.get("Description"))
        try:
            absaetze = _absaetze(ElementTree.fromstring(f"<d>{html}</d>")) if html else ""
        except ElementTree.ParseError:
            absaetze = re.sub(r"<[^>]*>", " ", html)
        symbole = sorted(((int(s.get("width") or 64) * int(s.get("scale") or 1), str(s["name"])) for s in woerterbuch(k.get("Icon")).get("cached") or []
                          if isinstance(s, dict) and s.get("name")), reverse=True)
        neu = woerterbuch((k.get("Releases") or [{}])[0])
        bilder = []
        for s in k.get("Screenshots") or []:
            alle = [woerterbuch(i) for i in [*(s.get("thumbnails") or []), s.get("source-image")]]
            a = _bild([(int(i.get("width") or 0), str(i.get("url") or "")) for i in alle if i.get("url")], basis)
            bilder += [a] if a else []
        worte = [str(w) for l in ("C", lang) for w in woerterbuch(k.get("Keywords")).get(l) or []]
        rating = k.get("ContentRating")
        seite = str(woerterbuch(k.get("Url")).get("homepage") or "")
        e = _eintrag(
            str(k.get("ID", "")), wort(k.get("Name")), wort(k.get("Summary")), absaetze, k.get("Categories") or [], worte, str(k.get("Package") or ""), "", symbole,
            lizenz=str(k.get("ProjectLicense") or ""), von=wort(woerterbuch(k.get("Developer")).get("name")) or wort(k.get("DeveloperName")),
            seite=seite if seite.startswith(("https://", "http://")) else "",
            alter=_alter({a: str(b) for a, b in woerterbuch(next(iter(rating.values()), {})).items()} if isinstance(rating, dict) and rating else None),
            neu=int(neu.get("unix-timestamp") or 0), version=str(neu.get("version") or ""), bilder=bilder[:6])
        if e:
            liste.append(e)
    return herkunft, liste


def _dokumente(datei):
    """Teilt am Trennstrich, bevor der YAML-Leser drankommt. So lässt sich alles überspringen, was keine App ist."""
    zeilen = []
    for z in io.TextIOWrapper(datei, "utf-8", "replace"):
        if z.rstrip() == "---":
            if zeilen:
                yield "".join(zeilen)
            zeilen = []
        else:
            zeilen.append(z)
    if zeilen:
        yield "".join(zeilen)


class _Begrenzt(io.RawIOBase):
    """Eine kleine Datei kann beim Entpacken riesig werden. Dann lieber aufhören."""
    def __init__(self, datei):
        self.datei, self.rest = datei, GRENZE_TEXT

    def readable(self):
        return True

    def readinto(self, b):
        d = self.datei.read(min(len(b), 1 << 16))
        self.rest -= len(d)
        if self.rest < 0:
            raise ValueError("Katalog zu groß")
        b[:len(d)] = d
        return len(d)


def auswerten(quelle, ziel, lang):
    """Läuft als eigener Prozess, sonst ruckelt solange das Fenster."""
    with gzip.open(quelle) as roh:
        datei = io.BufferedReader(_Begrenzt(roh))
        herkunft, liste = (aus_xml if datei.peek(200).lstrip()[:1] == b"<" else aus_yaml)(datei, lang)
    neu = Path(ziel).with_suffix(".neu")
    neu.write_text(json.dumps([herkunft, liste], ensure_ascii=False))
    neu.replace(ziel)


# --- Vom PC holen ---
def aus_gemerktem(datei, pfad, art, titel):
    """Macht aus einem gemerkten Katalog Apps. pfad ist der Ort auf dem PC, daneben liegen die Symbole."""
    herkunft, liste = json.loads(datei.read_text())
    remote = ""
    if "/flatpak/appstream/" in pfad:
        remote = pfad.split("/flatpak/appstream/")[1].split("/")[0]
        ordner, art, titel = os.path.dirname(pfad) + "/icons", "flatpak", remote.capitalize()
    else:
        ordner = os.path.dirname(os.path.dirname(pfad)) + "/icons/" + herkunft
    apps = []
    for e in liste:
        paket, bundle, version = e.pop("paket"), e.pop("flatpak"), e.pop("version")
        name = bundle.split("/")[1] if art == "flatpak" and bundle.count("/") >= 2 else "" if art == "flatpak" else paket
        if not name or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+:~-]*", name):
            continue
        # Die Größe steckt im Namen des Unterordners. Doppelt so scharfe liegen in "64x64@2".
        e["symbole"] = [(f"{ordner}/{o}", n) for g, n in e["symbole"] if "/" not in n and n not in (".", "..") for o in ((f"{g}x{g}", "64x64@2") if g == 128 else (f"{g}x{g}",))]
        apps.append(App(**e, quellen=[Quelle(art, name, titel, version, remote)]))
    return apps


def zusammenfuehren(listen):
    """Dieselbe App aus Paketquelle und Flatpak wird ein Eintrag mit zwei Quellen. Die erste Liste gibt Namen und Text vor."""
    apps = {}
    for liste in listen:
        for a in liste:
            da = apps.setdefault(a.kennung.lower(), a)
            if da is a:
                continue
            da.quellen += [q for q in a.quellen if (q.art, q.name, q.titel) not in {(x.art, x.name, x.titel) for x in da.quellen}]
            for feld in ("text", "von", "lizenz", "seite", "bilder", "bereiche"):
                if not getattr(da, feld):
                    setattr(da, feld, getattr(a, feld))
            da.symbole += a.symbole         # fehlt eins auf dem PC, springt das der anderen Quelle ein
            da.alter = a.alter if da.alter is None else da.alter
            da.neu, da.kinder = max(da.neu, a.neu), da.kinder or a.kinder
    return sorted(apps.values(), key=lambda a: a.name.lower())


class Katalog:
    def __init__(self, apps, laden=""):
        self.apps, self.laden = apps, laden         # laden: das Softwarecenter, das der PC selbst benutzt

    def bereich(self, kennung):
        return [a for a in self.apps if kennung in a.bereiche]

    def suche(self, begriff):
        """Alle Wörter müssen vorkommen. Treffer im Namen stehen vorn."""
        worte = begriff.lower().split()
        treffer = [a for a in self.apps if worte and all(w in a.worte for w in worte)]
        ganz = " ".join(worte)
        return sorted(treffer, key=lambda a: (not a.name.lower().startswith(ganz), ganz not in a.name.lower(), a.name.lower()))

    def fuer_kinder(self, zahl=12):
        """Spiele und Lernprogramme, die für Kinder gemacht oder laut eigener Angabe für alle Altersstufen sind. Neues zuerst."""
        gut = [a for a in self.apps if a.symbole and (a.kinder and (a.alter or 0) <= 6 or a.alter == 0 and {"spielen", "lernen"} & set(a.bereiche))]
        return sorted(gut, key=lambda a: (not a.kinder, -a.neu))[:zahl]

    def neues(self, zahl=12):
        jetzt = time.time()
        return sorted((a for a in self.apps if a.symbole and a.bereiche and 0 < a.neu <= jetzt), key=lambda a: -a.neu)[:zahl]


LAEDEN = {"gnome-software": "GNOME Software", "plasma-discover": "Discover", "mintinstall": "Mint-Anwendungsverwaltung",
          "io.elementary.appcenter": "AppCenter", "snap-store": "App Center"}


def _gemerkt(summe, lang):
    return LAGER / f"{summe}-{FASSUNG}-{lang}.json"


def laden(ssh, server, art, titel):
    """Holt die Kataloge, die FamilyTux noch nicht kennt, und liefert alles zusammen."""
    lang = sprache()
    LAGER.mkdir(mode=0o700, parents=True, exist_ok=True)
    listen, programm = [], ""
    for z in ssh.ausfuehren(server, skripte.KATALOG_LISTE, 60).splitlines():
        w = z.split("\t")
        if w[0] == "laden" and len(w) == 2:
            programm = programm or LAEDEN.get(w[1], "")
        if w[0] != "datei" or len(w) != 4 or not re.fullmatch(r"[0-9a-f]{64}", w[1]) or not w[2].isdecimal():
            continue
        summe, groesse, pfad = w[1], int(w[2]), w[3]
        ziel = _gemerkt(summe, lang)
        if not ziel.exists():
            if groesse > GRENZE_DATEI:
                continue
            roh = ssh.holen(server, skripte.datei_ausgeben(pfad), GRENZE_DATEI)
            if hashlib.sha256(roh).hexdigest() != summe:
                raise Fehler(tr("Der App-Katalog hat sich beim Laden geändert. Bitte noch einmal versuchen."))
            quelle = LAGER / f"{summe}.gz"
            quelle.write_bytes(roh)
            try:
                p = subprocess.run([sys.executable, "-m", "familytux.appkatalog", str(quelle), str(ziel), lang], capture_output=True, text=True,
                                   env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent)}, timeout=300)
            finally:
                quelle.unlink(missing_ok=True)
            if p.returncode:
                raise Fehler(tr("Der App-Katalog lässt sich nicht lesen: {}").format((p.stderr.strip().splitlines() or ["?"])[-1]))
        os.utime(ziel)
        listen.append(aus_gemerktem(ziel, pfad, art, titel))
    return Katalog(zusammenfuehren(listen), programm)


def symbole_holen(ssh, server, apps):
    """Holt die Symbole mehrerer Apps in einem Rutsch. Ergebnis: {Kennung: Datei auf diesem Gerät}"""
    aus, fehlt = {}, {}
    for a in apps:
        for ordner, name in a.symbole:
            ziel = symboldatei(ordner, name)
            if ziel.exists():
                aus[a.kennung] = ziel
                break
            fehlt.setdefault(f"{ordner}/{name}".lstrip("/"), (ziel, []))[1].append(a.kennung)
    if fehlt:
        roh = ssh.holen(server, skripte.dateien_packen(list(fehlt)), GRENZE_DATEI)
        with tarfile.open(fileobj=io.BytesIO(roh)) as tar:
            da = {}
            for m in tar:
                # Entpackt wird nichts: Nur bekannte Namen zählen, und der Ort steht hier schon fest.
                if m.isreg() and m.name in fehlt and m.size < GRENZE_BILD:
                    da[m.name] = tar.extractfile(m).read()
        for pfad, (ziel, kennungen) in fehlt.items():
            if pfad in da:
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes(da[pfad])
                for k in kennungen:
                    aus.setdefault(k, ziel)
    return aus


def symboldatei(ordner, name):
    return LAGER / "symbole" / hashlib.sha256(ordner.encode()).hexdigest()[:16] / name


class _NurHttps(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def bild_holen(adresse):
    """Ein Bildschirmfoto aus dem Netz, wie es auch das Softwarecenter lädt."""
    ziel = LAGER / "bilder" / hashlib.sha256(adresse.encode()).hexdigest()[:32]
    if not ziel.exists():
        if urllib.parse.urlsplit(adresse).scheme != "https":
            raise ValueError(adresse)
        frage = urllib.request.Request(adresse, headers={"User-Agent": "FamilyTux"})
        with urllib.request.build_opener(_NurHttps).open(frage, timeout=20) as antwort:
            roh = antwort.read(GRENZE_BILD + 1)
        if len(roh) > GRENZE_BILD:
            raise ValueError("Bild zu groß")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(roh)
    os.utime(ziel)
    return ziel


def aufraeumen():
    """Was zwei Monate niemand gebraucht hat, kommt weg. Es lässt sich jederzeit neu laden."""
    for f in [*LAGER.glob("*.json"), *LAGER.glob("*.gz"), *LAGER.glob("*.neu"), *LAGER.glob("bilder/*"), *LAGER.glob("symbole/*/*")]:
        if time.time() - f.stat().st_mtime > AUFHEBEN:
            f.unlink(missing_ok=True)


if __name__ == "__main__":
    auswerten(*sys.argv[1:4])
