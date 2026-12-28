"""Was ein Kinderkonto von einem anderen Konto auf demselben PC bekommt: Programme, die dort nur für einen Benutzer installiert sind,
und auf Wunsch Spiele samt Spielständen. Kein GTK, damit es sich testen lässt.

Anmeldungen sind immer eine eigene Entscheidung. Gelesen wird als das alte Konto und geschrieben als das des Kindes, nie als root:
So kann keiner von beiden mit einem Link an Dateien kommen, die ihm nicht gehören.
"""
import re
import shlex
from dataclasses import dataclass

from .auswertung import abschnitte
from .skripte import _ROOT

# Kennung: (Name, Ordner im persönlichen Ordner, was zur Anmeldung gehört, lässt sich die Anmeldung mitnehmen?)
SPIELE = {
    "prism": ("Prism Launcher", (".local/share/PrismLauncher", ".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher"), ("accounts.json",), True),
    # Die Anmeldung von Steam gilt nur für den Benutzer, der sie gemacht hat.
    "steam": ("Steam", (".local/share/Steam", ".var/app/com.valvesoftware.Steam/.local/share/Steam"),
              ("userdata", "ssfn*", "local.vdf", "registry.vdf", "config/loginusers.vdf", "config/config.vdf", "config/htmlcache"), False)}


@dataclass(frozen=True)
class Eigene:
    """Ein Flatpak-Programm, das bisher nur einem Konto gehört"""
    konto: str
    kennung: str
    name: str


@dataclass(frozen=True)
class Daten:
    konto: str
    art: str
    ordner: str
    kb: int


_ANGEBOT = r"""
kh=$(getent passwd "$1" | cut -d: -f6)
da=$(flatpak list --system --app --columns=application 2>/dev/null)
konten=$(getent passwd | awk -F: -v kind="$1" '$3 >= 1000 && $3 < 60000 && $1 != kind && $6 !~ /[ \t]/ && $7 !~ /(nologin|false)$/ { print $1 ":" $6 }')
echo @@eigene
for z in $konten; do
    k=${z%%:*}; h=${z#*:}
    [ -d "$h/.local/share/flatpak/repo" ] || continue
    timeout 30 runuser -u "$k" -- env -i PATH="$PATH" LC_ALL=C HOME="$h" flatpak list --user --app --columns=application,name,origin </dev/null 2>/dev/null |
        while IFS="$(printf '\t')" read -r app name quelle; do
            [ "$quelle" = flathub ] && ! printf '%s\n' "$da" | grep -qxF "$app" && printf '%s\t%s\t%s\n' "$k" "$app" "$name"
        done
done
echo @@daten
for z in $konten; do
    k=${z%%:*}; h=${z#*:}
    for a in ORDNER; do
        o=${a#*:}
        [ -d "$h/$o" ] && [ ! -L "$h/$o" ] && [ ! -e "$kh/$o" ] || continue
        printf '%s\t%s\t%s\t%s\n' "$k" "${a%%:*}" "$o" "$(timeout 60 du -skx "$h/$o" 2>/dev/null | cut -f1)"
    done
done
echo @@fertig
"""

_FLATHUB = r"""
flatpak remotes --system --show-disabled --columns=name 2>/dev/null | grep -qx flathub ||
    als_root flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo || exit $?
als_root flatpak remote-modify --system --enable flathub >/dev/null 2>&1
"""

_KOPIEREN = r"""
von=$1; kind=$2; o=$3; shift 3
vh=$(getent passwd "$von" | cut -d: -f6); kh=$(getent passwd "$kind" | cut -d: -f6)
[ -n "$vh" ] && [ -n "$kh" ] || exit 1
kb=$(du -skx "$vh/$o" | cut -f1); frei=$(df -Pk "$kh" | awk 'NR == 2 { print $4 }')
[ $((kb + 5000000)) -lt "$frei" ] || { echo "Auf dem PC ist dafür nicht genug Platz frei." >&2; exit 1; }
cd /
runuser -u "$von" -- tar -C "$vh/$o" "$@" -cf - . | runuser -u "$kind" -- sh -c '
    umask 077
    z=$1/$2; neu=$z.familytux
    [ ! -e "$z" ] && mkdir -p "$neu" || exit 1
    if tar -C "$neu" -xf -; then
        find "$neu" -maxdepth 3 -type f \( -name "*.vdf" -o -name "*.cfg" \) -size -1024k -exec sed -i "s|$3/|$1/|g" {} +
        mv "$neu" "$z"
    else rm -rf "$neu"; exit 1; fi' sh "$kh" "$o" "$vh"
"""


def angebot_skript(kind):
    ordner = " ".join(f"{art}:{o}" for art, (_n, alle, _a, _m) in SPIELE.items() for o in alle)
    return _ROOT + f"als_root sh -c {shlex.quote(_ANGEBOT.replace('ORDNER', ordner))} sh {shlex.quote(kind)}\n"


def angebot(text):
    a = abschnitte(text)
    eigene = [Eigene(*z.split("\t")[:3]) for z in a["eigene"] if z.count("\t") >= 2]
    daten = [Daten(k, art, o, int(kb or 0)) for k, art, o, kb in (z.split("\t") for z in a["daten"])]
    return list({e.kennung: e for e in eigene}.values()), [d for d in daten if d.art in SPIELE]


def fuer_alle(kennung):
    """Installiert ein Flatpak-Programm noch einmal für alle Konten."""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", kennung):
        raise ValueError(kennung)
    return _ROOT + _FLATHUB + f"als_root flatpak install -y --system --noninteractive flathub {kennung} >&2\n"


def kopieren(d, kind, mit_anmeldung):
    _name, _ordner, dateien, geht = SPIELE[d.art]
    ohne = [] if mit_anmeldung and geht else [f"--exclude=./{a}" for a in dateien]
    return _ROOT + "als_root bash -o pipefail -c " + " ".join(shlex.quote(t) for t in (_KOPIEREN, "sh", d.konto, kind, d.ordner, *ohne)) + "\n"


class Kinderapps:
    def __init__(self, ssh):
        self.ssh = ssh

    def angebot(self, server, kind):
        return angebot(self.ssh.ausfuehren(server, angebot_skript(kind), 150))

    def geben(self, server, kind, programme, spiele):
        """programme: Kennungen, spiele: [(Daten, mit Anmeldung?)]"""
        for k in programme:
            self.ssh.ausfuehren(server, fuer_alle(k), 1800)
        for d, mit in spiele:
            self.ssh.ausfuehren(server, kopieren(d, kind, mit), 4 * 3600)
