"""Persönliche Ordner der Konten eines PCs finden und auswählen, was davon gesichert wird. Kein GTK, damit es sich testen lässt.

Nachgesehen wird mit tar nach /dev/null, denn mehr als tar darf der Benutzer mit root vielleicht nicht. Gelesen werden dabei nur Namen von Ordnern.
"""
import re
import shlex
from dataclasses import dataclass, field

from .sicherung import _WURZEL
from .i18n import tr

KNECHT = "familytux"        # das eigene Konto auf gekoppelten PCs
# Art laut xdg-user-dirs: (Symbol, übliche Namen, falls die Einstellung fehlt)
ARTEN = {"DESKTOP": ("user-desktop-symbolic", ("Schreibtisch", "Desktop")),
         "DOCUMENTS": ("folder-documents-symbolic", ("Dokumente", "Documents")),
         "PICTURES": ("folder-pictures-symbolic", ("Bilder", "Pictures")),
         "MUSIC": ("folder-music-symbolic", ("Musik", "Music")),
         "VIDEOS": ("folder-videos-symbolic", ("Videos",)),
         "DOWNLOAD": ("folder-download-symbolic", ("Downloads",))}
UEBLICH = ("DESKTOP", "DOCUMENTS", "PICTURES", "MUSIC", "VIDEOS")       # Downloads lassen sich meist noch einmal laden


@dataclass
class Konto:
    name: str
    titel: str
    ort: str                                        # sein persönlicher Ordner, zum Beispiel /home/lena
    ordner: list = field(default_factory=list)      # Pfade direkt darin, übliche zuerst
    arten: dict = field(default_factory=dict)       # Pfad: Art aus ARTEN
    lesbar: bool = True

    def ueblich(self):
        return [p for p in self.ordner if self.arten.get(p) in UEBLICH]


def _liste(pfade):
    """Alles, was direkt in diesen Ordnern liegt. Ordner enden auf /, Verweise nicht."""
    def muster(p):
        return re.sub(r"([\\*?\[\]])", r"\\\1", p.strip("/")) + "/*/*"
    return ("LC_ALL=C $w /usr/bin/tar --create --file=/dev/null --verbose --quoting-style=escape --anchored --wildcards --no-wildcards-match-slash "
            + " ".join("--exclude=" + shlex.quote(muster(p)) for p in pfade)
            + " --directory=/ -- " + " ".join(shlex.quote(p.strip("/")) for p in pfade) + " 2>/dev/null; true\n")


def skript_konten():
    return _WURZEL + r"""getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 && $7 !~ /(nologin|false)$/ && $1 != "%s" { print $1 "\t" $6 "\t" $5 }' | while IFS='	' read -r k h g; do
    [ -d "$h" ] && [ ! -L "$h" ] || continue
    printf '@@konto\t%%s\t%%s\t%%s\n' "$k" "${g%%%%,*}" "$h"
    $w /usr/bin/tar --create --file=- --directory=/ -- "${h#/}/.config/user-dirs.dirs" 2>/dev/null </dev/null | /usr/bin/tar --extract --to-stdout --file=- 2>/dev/null | grep '^XDG_[A-Z]*_DIR='
    echo @@ordner
    m=$(printf '%%s' "${h#/}" | sed 's/[][\\*?]/\\&/g')
    LC_ALL=C $w /usr/bin/tar --create --file=/dev/null --verbose --quoting-style=escape --anchored --wildcards --no-wildcards-match-slash "--exclude=$m/*/*" --directory=/ -- "${h#/}" 2>/dev/null </dev/null
done
true
""" % KNECHT


def skript_unterordner(pfad):
    return _WURZEL + _liste([pfad])


def _entziffern(z):
    """tar schreibt Umlaute und Sonderzeichen als \\303\\244."""
    kurz = {"n": 10, "t": 9, "r": 13, "a": 7, "b": 8, "f": 12, "v": 11, "\\": 92}

    def eins(m):
        t = m[1]
        return bytes([int(t, 8) & 255 if t[0].isdigit() else kurz.get(t, ord(t) & 255)])
    roh = re.sub(rb"\\([0-7]{3}|.)", lambda m: eins([None, m[1].decode("latin-1")]), z.encode("utf-8", "surrogateescape"))
    return roh.decode("utf-8", "surrogateescape")


def ordner_lesen(zeilen, pfad):
    """Pfade der Ordner, die direkt in pfad liegen. Namen, mit denen später niemand umgehen kann, fehlen."""
    vorn, aus = pfad.strip("/") + "/", []
    for z in zeilen:
        n = _entziffern(z)
        name = n[len(vorn):-1]
        if n.startswith(vorn) and n.endswith("/") and name and "/" not in name and name.isprintable():
            aus.append("/" + vorn + name)
    return sorted(aus, key=str.casefold)


def konten_lesen(text):
    konten, modus = [], ""
    for z in text.splitlines():
        if z.startswith("@@konto\t"):
            _, name, titel, ort = z.split("\t")
            konten.append((Konto(name, titel.strip() or name, ort.rstrip("/")), {}, []))
            modus = "arten"
        elif z == "@@ordner":
            modus = "ordner"
        elif konten and modus == "arten":
            # Die Datei gehört dem Konto. Was darin steht, zählt nur für Ordner, die es dort wirklich gibt.
            if m := re.fullmatch(r'XDG_([A-Z]+)_DIR="\$HOME/([^/"]+)/?"', z):
                konten[-1][1][m[1]] = m[2]
        elif konten:
            konten[-1][2].append(z)
    for k, arten, zeilen in konten:
        da = ordner_lesen(zeilen, k.ort)
        k.lesbar = bool(zeilen)
        for art, (_symbol, namen) in ARTEN.items():
            for n in [arten[art]] if art in arten else namen:
                p = f"{k.ort}/{n}"
                if p in da and p not in k.arten:
                    k.arten[p] = art
                    break
        k.ordner = list(k.arten) + [p for p in da if p not in k.arten]
    return [k for k, *_ in konten]


def name(pfad):
    return pfad.rsplit("/", 1)[-1]


def versteckt(pfad):
    return name(pfad).startswith(".")


def in_ordner(pfad, oben):
    return pfad == oben or pfad.startswith(oben + "/")


class Auswahl:
    """Angehakte Ordner und, was darin nicht mitkommt. Neues in einem angehakten Ordner kommt von selbst mit."""
    def __init__(self, ordner=(), ohne=()):
        self.ordner, self.ohne = list(ordner), list(ohne)

    def drin(self, p):
        """Wird dieser Ordner gesichert? Es zählt, was am nächsten darüber steht."""
        oben = max((o for o in self.ordner if in_ordner(p, o)), key=len, default="")
        return bool(oben) and not any(in_ordner(p, o) for o in self.ohne)

    def zustand(self, p):
        """True, False oder None für „nur zum Teil“"""
        if self.drin(p):
            return None if any(in_ordner(o, p) and o != p for o in self.ohne) else True
        return None if any(in_ordner(o, p) and o != p for o in self.ordner) else False

    def setzen(self, p, an, kinder=lambda pfad: ()):
        """kinder(pfad): bekannte Ordner direkt darin. Gebraucht, wenn etwas mitten in einem abgewählten Ordner doch mitkommen soll"""
        self.ordner = [o for o in self.ordner if not in_ordner(o, p)]
        self.ohne = [o for o in self.ohne if not in_ordner(o, p)]
        if an == self.drin(p):
            return
        if not an:
            self.ohne.append(p)
            return
        zu = next((o for o in self.ohne if in_ordner(p, o)), "")
        if not zu:
            self.ordner.append(p)
            return
        # tar lässt aus, was in einem ausgeschlossenen Ordner liegt. Darum wird der wieder offen, und seine anderen Ordner bleiben aus.
        self.ohne.remove(zu)
        while zu != p:
            weiter = zu + "/" + p[len(zu) + 1:].split("/", 1)[0]
            self.ohne += [k for k in kinder(zu) if k != weiter and k not in self.ohne]
            zu = weiter


def aufteilen(ordner, ohne, konto):
    """(Auswahl nur für dieses Konto, der Rest der Ordner, der Rest der Ausnahmen)"""
    mein = [o for o in ordner if in_ordner(o, konto.ort) and o != konto.ort]
    return Auswahl(mein, [o for o in ohne if in_ordner(o, konto.ort)]), [o for o in ordner if o not in mein], [o for o in ohne if not in_ordner(o, konto.ort)]


def kurz(konto, ordner, ohne):
    """Eine Zeile für die Übersicht"""
    if any(in_ordner(konto.ort, o) for o in ordner):
        return tr("Alles, als ganzer Ordner unter „Erweitert“")
    mein = [o for o in ordner if in_ordner(o, konto.ort)]
    if not mein:
        return tr("Nichts ausgewählt")
    t = ", ".join(o[len(konto.ort) + 1:] for o in mein[:4])
    if len(mein) > 4:
        t += " " + tr("und {} weitere").format(len(mein) - 4)
    return t + (" · " + tr("nicht alles darin") if any(in_ordner(o, konto.ort) for o in ohne) else "")
