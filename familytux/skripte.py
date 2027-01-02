"""Alles, was auf den PCs ausgeführt wird, steht in dieser Datei.

Die Skripte laufen über die Standardeingabe von `ssh ... sh -s`. Auf dem PC wird nichts installiert.
Jeder Abschnitt der Ausgabe beginnt mit @@name, ausgewertet wird er in auswertung.py.

Zwei Paketwelten: "dnf" (Fedora) und "apt" (Debian, Ubuntu). Welche gilt, meldet SYSTEM im Abschnitt @@paket.
Programme aus Flatpak kommen bei beiden dazu. Verwaltet werden die systemweit installierten, Updates gibt es auch für die, die ein
Benutzer nur für sich installiert hat.
"""
import re
import shlex
from pathlib import Path

from .anruf import zeichen

# Beschriftung der Paketaktionen, auch für die Warteschlange gebraucht.
TITEL = {"listen": "Nach Updates suchen", "upgrade": "Updates installieren", "voll": "Updates mit Paket-Entfernung",
         "aufraeumen": "Aufräumen", "installieren": "Installieren", "entfernen": "Entfernen"}

# Alle paar Sekunden: nur /proc und df, ohne sudo.
METRIKEN = r"""
LC_ALL=C; export LC_ALL
echo @@cpu; head -n 1 /proc/stat
echo @@kerne; grep -c ^processor /proc/cpuinfo
echo @@speicher; grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo
echo @@last; cat /proc/loadavg
echo @@laufzeit; cat /proc/uptime
echo @@route; awk '$2 == "00000000" { print $1; exit }' /proc/net/route
echo @@netz; cat /proc/net/dev
echo @@platten; df -PkTl -x tmpfs -x devtmpfs -x overlay -x squashfs -x efivarfs 2>/dev/null | tail -n +2
echo @@fertig
"""

# Was gegen einen Neustart spricht. Setzt nebenbei kernel_neu.
_HINDERNIS = r"""kernel_neu=$(ls -v /boot/vmlinuz-* 2>/dev/null | sed 's|.*/vmlinuz-||' | grep -v rescue)
# Fehlt einem neuen Kernel der Treiber einer Netzwerkkarte, wäre der PC nach dem Neustart nicht mehr zu erreichen.
echo @@treiber
neuester=$(echo "$kernel_neu" | tail -n 1)
if [ -n "$neuester" ] && [ "$neuester" != "$(uname -r)" ] && command -v modinfo >/dev/null; then
    for m in /sys/class/net/*/device/driver/module; do
        [ -e "$m" ] || continue
        m=$(basename "$(readlink -f "$m")")
        modinfo -k "$neuester" "$m" >/dev/null 2>&1 || echo "$m"
    done | sort -u
fi
# Wer sitzt gerade am Bildschirm?
echo @@angemeldet
for i in $(loginctl list-sessions --no-legend 2>/dev/null | awk '{ print $1 }'); do
    loginctl show-session "$i" -p Name -p Class -p Type -p State 2>/dev/null | tr '\n' ' '; echo
done | grep 'Class=user ' | grep -E 'Type=(wayland|x11|mir) ' | grep -v 'State=closing' | sed 's/.*Name=\([^ ]*\).*/\1/' | sort -u
"""

# dnf überspringt Quellen, die es nicht erreicht, und meldet trotzdem Erfolg. Ohne Internet hieße das "keine Updates".
# Bei den beiden Quellen von Fedora selbst soll das ein Fehler sein. Eine tote Zusatzquelle hält weiterhin nichts auf.
_STRENG = r"""
streng=
for r in fedora updates; do
    grep -qsxF "[$r]" /etc/yum.repos.d/*.repo /usr/share/dnf5/repos.d/*.repo && streng="$streng --setopt=$r.skip_if_unavailable=0"
done
"""

# Was sich ein Benutzer in seinen eigenen Ordner installiert hat, sieht nur er. Braucht root und läuft dann als dieser Benutzer.
_FLATPAK_EIGENE = r"""
rc=0
for z in $(getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 && $6 !~ /[ \t]/ { print $1 ":" $6 }'); do
    k=${z%%:*}; h=${z#*:}
    [ -d "$h/.local/share/flatpak/repo" ] || continue
    TUN
done
exit $rc
"""
_ALS_K = 'timeout ZEIT runuser -u "$k" -- env -i PATH="$PATH" LC_ALL=C HOME="$h" '
_FLATPAK_EIGENE_UPDATE = _FLATPAK_EIGENE.replace("TUN", _ALS_K.replace("ZEIT", "1800") + "flatpak update -y --user --noninteractive </dev/null || rc=1")

# Braucht root: Die Quelle "fedora", die Fedora mitbringt, darf ein Konto ohne Sitzung am Bildschirm sonst nicht abfragen.
# Jede Quelle wird einzeln gefragt, denn Flatpak bricht bei der ersten, die klemmt, ganz ab. Gefragt werden nur die, aus denen
# etwas installiert ist. Quellen ohne Adresse stammen von Programmen aus einer Datei, dort gibt es nichts zu holen.
# Flatpak bis 1.18 nennt Pakete aus Fedoras Quelle immer wieder, auch wenn sie längst neu sind. Dann steht der angebotene Stand
# schon in der Datei "deploy" des installierten.
_FLATPAK_NEU = r"""
unklar=$(mktemp); meldung=$(mktemp)
T=$(printf '\t')
neue() {    # --system oder --user, was vor jeder Zeile steht, wo es installiert ist, wie es aufgerufen wird
    art=$1; davor=$2; ort=$3; shift 3
    da=$(timeout 60 "$@" flatpak list $art --columns=origin </dev/null 2>/dev/null | sort -u)
    for q in $(timeout 60 "$@" flatpak remotes $art --columns=name,url </dev/null 2>/dev/null | awk 'NF > 1 { print $1 }'); do
        echo "$da" | grep -qxF "$q" || continue
        if zeilen=$(timeout 60 "$@" flatpak remote-ls --updates $art --columns=ref,commit,application,name,version,branch "$q" </dev/null 2>"$meldung"); then
            [ -z "$zeilen" ] || echo "$zeilen" | while IFS= read -r z; do
                ref=${z%%"$T"*}; z=${z#*"$T"}; stand=${z%%"$T"*}
                [ -n "$stand" ] && grep -qaF -- "$stand" "$ort/$ref/active/deploy" 2>/dev/null || printf '%s%s\n' "$davor" "${z#*"$T"}"
            done
        else echo "$q: $(grep . "$meldung" | tail -n 1)" >>"$unklar"; fi
    done
}
neue --system "" /var/lib/flatpak
echo @@flatpak_eigene
if [ "$(id -u)" = 0 ]; then
""" + _FLATPAK_EIGENE.replace("exit $rc\n", "").replace(
    "TUN", 'neue --user "$k$T" "$h/.local/share/flatpak" runuser -u "$k" -- env -i PATH="$PATH" LC_ALL=C HOME="$h"') + r"""
fi
[ ! -s "$unklar" ] || { echo @@flatpak_unklar; cat "$unklar"; }
rm -f "$unklar" "$meldung"
"""

# Beim Verbinden, nach Aktionen und alle 15 Minuten: Systemzustand und offene Updates, ohne sudo.
# Mit dem eigenen Konto geht das ohne Passwort und ohne Nachfrage, siehe fernsitzung.sh.
_FERNSITZUNG = Path(__file__).with_name("fernsitzung.sh").read_text()
_FERNSITZUNG_PRUEFEN = r"""
if [ "$(id -un)" = familytux ] && [ -r /etc/pam.d/sshd ]; then
    wer=familytux; [ -x /usr/local/bin/hearthguard-agent ] && wer=familytux:root
    grep -qxF "session    [success=ignore default=1] pam_succeed_if.so quiet user in $wer" /etc/pam.d/sshd ||
        { sudo -n sh -c """ + shlex.quote(_FERNSITZUNG) + r""" >/dev/null 2>&1 && echo @@neu_anmelden && echo ja; }
fi
"""

# Kommt man per SSH nur noch mit Schlüssel hinein? Braucht root. Gefragt wird sshd selbst, für jedes Konto, denn eine Regel mit "Match" kann
# für einzelne etwas anderes sagen. $1 ist die Adresse, von der aus gefragt wird. "fest" heißt: So hat es jemand am PC eingestellt, nicht FamilyTux.
SSH_DATEI = "/etc/ssh/sshd_config.d/00-familytux.conf"
SSH_LAGE = "f=" + SSH_DATEI + r"""
PATH=$PATH:/usr/sbin:/sbin
ssh_lage() {
    for k in $(getent passwd | awk -F: '($3 == 0 || $3 >= 1000 && $3 < 60000) && $7 !~ /(nologin|false)$/ { print $1 }'); do
        t=$(sshd -T -C "user=$k,host=${1:-localhost},addr=${1:-127.0.0.1}" 2>/dev/null) || return
        if echo "$t" | grep -qixE '(password|kbdinteractive)authentication yes'; then echo aus; return; fi
    done
    if [ -e "$f" ]; then echo an; else echo fest; fi
}
"""

SYSTEM = r"""
LC_ALL=C; export LC_ALL
""" + _FERNSITZUNG_PRUEFEN + r"""
echo @@os; cat /etc/os-release
echo @@kernel; uname -r; uname -m
PATH=$PATH:/usr/sbin:/sbin; T=$(printf '\t')
paket=
if [ -e /run/ostree-booted ]; then paket=ostree
elif command -v dnf >/dev/null; then paket=dnf
elif command -v apt-get >/dev/null; then paket=apt; fi
echo @@paket; echo "$paket"
""" + _HINDERNIS + r"""echo @@kernel_neu; echo "$kernel_neu"
echo @@neustart; [ -e /run/reboot-required ] && echo ja
[ "$paket" = dnf ] && dnf -q needs-restarting 2>/dev/null | grep -q 'Reboot is required' && echo ja
echo @@ssh
if [ "$(id -u)" = 0 ]; then w=; else w="sudo -n"; fi
$w true 2>/dev/null && $w sh -c """ + shlex.quote(SSH_LAGE + 'ssh_lage "$1"') + r""" sh "${SSH_CONNECTION%% *}" 2>/dev/null
echo @@release; cat /var/lib/ubuntu-release-upgrader/release-upgrade-available 2>/dev/null
echo @@fehler; systemctl --failed --no-legend --plain 2>/dev/null | awk '{ print $1 }'
echo @@updates; [ "$paket" = apt ] && apt list --upgradable 2>/dev/null
if [ "$paket" = dnf ]; then
""" + _STRENG + r"""
    neue=$(dnf -q $streng repoquery --upgrades --qf "%{name}${T}%{evr}${T}%{arch}\n" 2>/dev/null) || { echo @@dnf_unklar; echo ja; }
    echo @@dnf_neu; echo "$neue"
    echo @@dnf_sicher; [ -n "$neue" ] && dnf -q repoquery --upgrades --security --qf '%{name}\n' 2>/dev/null
    echo @@dnf_alt; [ -n "$neue" ] && rpm -q --qf '%{NAME}\t%{EVR}\t%{ARCH}\n' $(echo "$neue" | cut -f 1 | sort -u) 2>/dev/null
fi
echo @@flatpak
if command -v flatpak >/dev/null; then
    if [ "$(id -u)" != 0 ] && sudo -n true 2>/dev/null; then sudo -n sh -c """ + shlex.quote(_FLATPAK_NEU) + r"""
    else sh -c """ + shlex.quote(_FLATPAK_NEU) + r"""; fi
fi
echo @@gehalten; [ "$paket" = apt ] && apt-mark showhold 2>/dev/null
echo @@listenalter
if [ "$paket" = dnf ]; then neu=$(ls -t ~/.cache/libdnf5/*/repodata/repomd.xml 2>/dev/null | head -n 1); anker=fedoraproject.org
else neu=$(ls -td /var/lib/apt/periodic/update-success-stamp /var/lib/apt/lists/partial /var/lib/apt/lists 2>/dev/null | head -n 1); anker=deb.debian.org; fi
[ -n "$neu" ] && echo $(( $(date +%s) - $(stat -c %Y "$neu") ))
echo @@internet
if command -v ping >/dev/null; then
    ping -n -c 1 -W 2 "$anker" 2>/dev/null | sed -n 's/.*time=\([0-9.]*\).*/\1/p' | grep . || echo nein
fi
echo @@zertifikate
# Nur übliche Web-Ports, auf denen wirklich etwas lauscht. So geht es ohne root, und es zählt, was ausgeliefert wird.
if command -v openssl >/dev/null && command -v ss >/dev/null; then
    ss -ltnH | awk '{ print $4 }' | sed 's/%[^:]*//; s/^\*:/127.0.0.1:/; s/^0\.0\.0\.0:/127.0.0.1:/; s/^\[::\]:/127.0.0.1:/' | sort -u |
    grep -E ':(443|8006|8080|8443|9443|10000)$' | while read -r ziel; do
        timeout 4 openssl s_client -connect "$ziel" </dev/null 2>/dev/null |
        openssl x509 -noout -enddate -subject -ext subjectAltName -nameopt RFC2253 2>/dev/null |
        tr '\n' '\t' | grep notAfter | sed "s|^|${ziel##*:}\t|"
    done
fi
echo @@fertig
"""

_FLATPAK_LISTE = r"""
echo @@flatpak
if command -v flatpak >/dev/null; then flatpak list --app --system --columns=application,name,version,size 2>/dev/null; fi
echo @@fertig
"""

SOFTWARE = {
    "apt": r"""
LC_ALL=C; export LC_ALL
echo @@pakete
dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\t${Version}\t${Installed-Size}\t${binary:Summary}\t${Priority}\t${Essential}\t${Pre-Depends}, ${Depends}, ${Recommends}\t${Provides}\n'
echo @@manuell; apt-mark showmanual
# Die Host-Schlüssel entstehen beim ersten Start. Was vorher installiert wurde, kam mit dem System.
echo @@erststart; date -d "@$(stat -c %Y /etc/ssh/ssh_host_*_key.pub 2>/dev/null | sort -n | head -n 1)" '+%Y-%m-%d %H:%M:%S' 2>/dev/null
echo @@verlauf; for f in $(ls -tr /var/log/apt/history.log*); do zcat -f "$f"; done 2>/dev/null | grep -E '^(Start-Date|Commandline|Install): '
""" + _FLATPAK_LISTE,
    "dnf": r"""
LC_ALL=C.UTF-8; export LC_ALL; T=$(printf '\t')
echo @@dnf
dnf -q repoquery --installed --qf "%{name}${T}%{evr}${T}%{installsize}${T}%{reason}${T}%{summary}\n"
""" + _FLATPAK_LISTE,
}

DIENSTE = r"""
LC_ALL=C systemctl list-units --type=service --all --no-legend --plain --no-pager
"""

# --- Als root ---
# Drei Wege: schon root, sudo ohne Passwort, sudo mit Passwort. Das Passwort steht in der Shell-Variablen KL_PW, die
# nicht exportiert wird. So taucht es weder in der Prozessliste noch in der Umgebung eines Programms auf.
# Der Befehl selbst bekommt eine leere Eingabe, damit er vom Passwort nichts lesen kann.
_ROOT = r"""
LC_ALL=C; export LC_ALL
frei="DEBIAN_FRONTEND=noninteractive"
als_root() {
    if [ "$(id -u)" = 0 ]; then env "$frei" "$@"
    elif [ -n "$KL_PW" ]; then printf '%s\n' "$KL_PW" | sudo -S -p '' sh -c 'exec env "$@" </dev/null' sh "$frei" "$@"
    else sudo -n "$frei" "$@"; fi
}
"""

# Welcher der drei Wege gilt hier? Die beiden Paketprogramme stehen da, weil eine sudo-Regel nur sie freigeben kann.
RECHTE = r"""
if [ "$(id -u)" = 0 ]; then echo root
elif sudo -n true 2>/dev/null || sudo -n apt-get --version >/dev/null 2>&1 || sudo -n dnf --version >/dev/null 2>&1; then echo frei
else echo passwort; fi
"""

PASSWORT_PRUEFEN = _ROOT + "als_root true\n"


def mit_passwort(skript, passwort):
    """Stellt das sudo-Passwort voran, aber nur, wenn das Skript root braucht."""
    return f"KL_PW={shlex.quote(passwort)}\n{skript}" if passwort and "als_root" in skript else skript


def ssh_nur_schluessel(an):
    """Schaltet die Anmeldung mit Passwort über SSH ab oder wieder frei, die Anmeldung am PC selbst nicht. Antwortet mit dem, was danach gilt.
    Prüft sshd die neue Einstellung nicht ab oder wirkt sie nicht, ist gleich alles wieder wie vorher."""
    return _ROOT + "als_root sh -c " + shlex.quote("LC_ALL=C; export LC_ALL\n" + SSH_LAGE + r"""
neu_laden() { for d in sshd ssh; do [ "$(systemctl is-active $d 2>/dev/null)" = active ] && { systemctl reload-or-restart $d; break; }; done; }
if [ "$2" = an ]; then
    [ -d "${f%/*}" ] || { echo @@ssh; echo geht_nicht; echo @@fertig; exit 0; }
    umask 077
    printf '%s\n' '# Von FamilyTux: Anmelden per SSH geht nur mit Schlüssel.' 'PasswordAuthentication no' 'KbdInteractiveAuthentication no' > "$f"
    command -v restorecon >/dev/null && restorecon "$f"
    if ! sshd -t 2>/dev/null || [ "$(ssh_lage "$1")" != an ]; then rm -f "$f"; echo @@ssh; echo geht_nicht; echo @@fertig; exit 0; fi
else rm -f "$f"; fi
neu_laden >/dev/null 2>&1
echo @@ssh; ssh_lage "$1"; echo @@fertig
""") + f' sh "${{SSH_CONNECTION%% *}}" {"an" if an else "aus"}\n'


# --- das kleine Programm auf dem betreuten PC, siehe klientpaket.py ---
# Hat hier jemand selbst PCs eingetragen? Dann bleibt das ganze FamilyTux. Braucht root, um in die Ordner der Benutzer zu sehen.
ADMINPLATZ = r"""
adminplatz() {
    getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 { print $6 }' | while read -r h; do
        grep -qs '"adresse"' "$h/.config/familytux/server.json" && echo ja
    done | grep -q ja
}
"""

KLIENT_LAGE = _ROOT + """
echo @@paket
if [ -e /run/ostree-booted ] || ! command -v dnf >/dev/null; then echo keins
else rpm -q --qf '%{NAME} %{VERSION}\\n' familytux familytux-client 2>/dev/null | grep '^familytux'; fi
echo @@adminplatz
als_root sh -c """ + shlex.quote(ADMINPLATZ + "adminplatz && echo ja; true") + """
echo @@fertig
"""

# Offene Fenster laufen noch mit den alten Dateien. Sie schließen sich, und mit "neu" gehen sie mit den neuen wieder auf.
_FENSTER = r"""
fenster() {
    for p in /proc/[0-9]*; do
        z=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null)
        case "$z" in "/usr/bin/python3 -B -m familytux "*) ;; *) continue;; esac
        nr=$(stat -c %u "$p"); wer=$(id -un "$nr"); kill "${p#/proc/}" 2>/dev/null
        [ "$1" = neu ] || continue
        sleep 1
        runuser -u "$wer" -- env XDG_RUNTIME_DIR=/run/user/$nr DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$nr/bus \
            systemd-run --user --collect --quiet /usr/bin/familytux ${z#/usr/bin/python3 -B -m familytux } </dev/null >/dev/null 2>&1
    done
}
"""


def klient_einspielen(ort):
    """Installiert das eben abgelegte Paket. dnf schreibt in eine Datei, damit ein Abriss der Verbindung es nicht mittendrin trifft."""
    return _ROOT + "als_root sh -c " + shlex.quote("trap '' HUP PIPE\nLC_ALL=C; export LC_ALL" + _FENSTER + r"""
d=$1; mv "$d/agent" "$d/familytux-client.rpm"
# --allowerasing: Hat der PC sich mit einem Code gekoppelt, läuft dort noch das ganze FamilyTux. Ob er selbst andere betreut, ist schon geprüft.
# Ohne Internet reicht, was schon da ist. Fehlt dann etwas, sagt dnf es.
dnf install -y --allowerasing "$d/familytux-client.rpm" >"$d/aus" 2>&1 || dnf install -y --allowerasing --disablerepo='*' "$d/familytux-client.rpm" >"$d/aus" 2>&1
rc=$?
[ $rc = 0 ] || tail -n 3 "$d/aus" >&2
rm -rf "$d"
[ $rc = 0 ] || exit $rc
fenster neu
""") + f" sh {shlex.quote(ort)}\n"


# --- Entkoppeln ---
def entkoppeln(schluessel, zeit=False, kinderkonto=""):
    """Räumt alles weg, was FamilyTux auf den PC gebracht hat, und meldet Stück für Stück, was weg ist und was blieb.

    Betreut noch jemand den PC, geht nur der eigene Schlüssel. Das eigene Konto kommt zuletzt dran: Bricht es vorher ab, lässt sich das
    Entkoppeln wiederholen. zeit: Der Dienst für die Bildschirmzeit löscht sich gerade. kinderkonto: dieses Konto samt Dateien löschen
    """
    return _ROOT + "als_root sh -c " + shlex.quote("trap '' HUP PIPE\nLC_ALL=C; export LC_ALL" + ADMINPLATZ + _FENSTER + r"""
f=/home/familytux/.ssh/authorized_keys
[ -f "$f" ] || exit 1
rest=$(grep -vF " $1 " "$f")
if [ -n "$rest" ]; then
    printf '%s\n' "$rest" > "$f"
    echo "@@bleibt andere"; echo @@fertig; exit 0
fi

# Der Dienst für die Bildschirmzeit löscht sich gerade selbst. Seine eigene Datei nimmt er zuletzt weg.
if [ "$4" = ja ]; then
    i=0; while [ -e /usr/local/bin/hearthguard-agent ] && [ $i -lt 45 ]; do sleep 1; i=$((i + 1)); done
    if [ -e /usr/local/bin/hearthguard-agent ]; then echo "@@offen zeit"; else echo "@@weg zeit"; fi
fi

if adminplatz; then echo "@@bleibt adminplatz"
else
    fenster
    da=$(rpm -q --qf '%{NAME}\n' familytux familytux-client 2>/dev/null | grep '^familytux')
    if [ -n "$da" ]; then
        if dnf remove -y $da >/dev/null 2>&1; then
            rm -rf /usr/share/familytux         # Python kann dort Zwischendateien abgelegt haben
            echo "@@weg programm"
        else echo "@@offen programm"; fi
    fi
    # Merkzettel wie "schon erklärt" und was das ganze FamilyTux dort gemessen hat. Als der Benutzer selbst, denn in seinem Ordner hat root nichts zu suchen.
    getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 { print $1 }' | while read -r k; do
        runuser -u "$k" -- sh -c 'cd "$(getent passwd "$(id -un)" | cut -d: -f6)" && rm -rf .cache/familytux &&
            rm -f .config/familytux/einstellungen.json .config/familytux/einladungen.json .local/state/familytux/verlauf.db*
            rmdir .config/familytux .local/state/familytux' >/dev/null 2>&1
    done
fi

if [ -n "$3" ]; then
    if [ "$(id -u "$3" 2>/dev/null || echo 0)" -ge 1000 ] && ! id -nG "$3" | tr ' ' '\n' | grep -qxE 'wheel|sudo|admin'; then
        loginctl terminate-user "$3" 2>/dev/null; sleep 2
        userdel -f -r "$3" >/dev/null 2>&1; rm -f "/var/lib/AccountsService/users/$3"
    fi
    if id "$3" >/dev/null 2>&1; then echo "@@offen kind"; else echo "@@weg kind"; fi
fi

sh -c "$2" sh aus
if [ -e /etc/familytux/firewall-war-zu ]; then
    if command -v firewall-cmd >/dev/null; then firewall-cmd -q --remove-service=ssh; firewall-cmd -q --permanent --remove-service=ssh
    elif command -v ufw >/dev/null; then ufw delete allow OpenSSH; fi >/dev/null 2>&1
fi
if [ -e """ + SSH_DATEI + r""" ]; then
    rm -f """ + SSH_DATEI + r"""
    for d in sshd ssh; do [ "$(systemctl is-active $d 2>/dev/null)" = active ] && { systemctl reload-or-restart $d; break; }; done >/dev/null 2>&1
    echo "@@weg nurschluessel"
fi
if [ -e /etc/familytux/ssh-war-aus ]; then
    if systemctl disable --now "$(cat /etc/familytux/ssh-war-aus)" >/dev/null 2>&1; then echo "@@weg ssh"; else echo "@@offen ssh"; fi
else echo "@@bleibt ssh"; fi
rm -f /var/cache/dnf5daemon-server/@commandline-*/packages/*FamilyTux-*.rpm    # die Einladung, von GNOME Software aufgehoben
rm -f /etc/familytux/ssh-war-aus /etc/familytux/firewall-war-zu /etc/familytux/einladung.json /etc/familytux/steuern
rm -rf /var/lib/familytux
rmdir /etc/familytux 2>/dev/null
rm -f /etc/sudoers.d/familytux-konto
# Kommt der Adminplatz gerade durch den Tunnel für unterwegs, darf der erst verschwinden, wenn alles gesagt ist.
if [ -e /etc/familytux/tunnel/tunnel.sh ]; then
    if sh /etc/familytux/tunnel/tunnel.sh abschied >/dev/null 2>&1; then echo "@@weg tunnel"; else echo "@@offen tunnel"; fi
fi
userdel -f -r familytux 2>/dev/null     # -f, weil das Konto gerade noch angemeldet ist
if id familytux >/dev/null 2>&1; then echo "@@offen konto"; else echo "@@weg konto"; fi
echo @@fertig
""") + f" sh {shlex.quote(schluessel)} {shlex.quote(_FERNSITZUNG)} {shlex.quote(kinderkonto)} {'ja' if zeit else 'nein'}\n"


# --- Bildschirmzeit ---
KONTEN = r"""
LC_ALL=C; export LC_ALL
echo @@arch; uname -m
echo @@konten
getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 && $7 !~ /(nologin|false)$/ { print $1 }' | while read -r k; do
    name=$(getent passwd "$k" | cut -d: -f5 | cut -d, -f1 | tr '\t' ' ')
    id -nG "$k" | tr ' ' '\n' | grep -qxE 'wheel|sudo|admin' && admin=ja || admin=nein
    printf '%s\t%s\t%s\n' "$k" "$name" "$admin"
done
echo @@fertig
"""

# Nimmt eine Datei über die Standardeingabe an, in einem Ordner, den nur der Benutzer lesen kann. {} ist ihre Prüfsumme.
ABLEGEN = """sh -c 'd=$(mktemp -d) && cat > "$d/agent" && echo "{}  $d/agent" | sha256sum -c --status && chmod 700 "$d/agent" && echo "$d"'"""


def konto_anlegen(konto, name, passwort):
    """Ein Konto ohne Administratorrechte. Das Passwort geht über eine Datei, die nur der Benutzer lesen kann, nie über eine Befehlszeile."""
    k = shlex.quote(konto)
    return _ROOT + f"""
id {k} >/dev/null 2>&1 && {{ echo "Konto gibt es schon" >&2; exit 1; }}
umask 077; d=$(mktemp -d) || exit 1; trap 'rm -rf "$d"' EXIT
printf '%s\\n' {shlex.quote(konto + ":" + passwort)} > "$d/pw"
als_root useradd -m -c {shlex.quote(name)} -s /bin/bash {k} || exit $?
als_root sh -c 'chpasswd < "$1"' sh "$d/pw" || {{ rc=$?; als_root userdel -r {k}; exit $rc; }}
"""


def zeit_einrichten(ort, konto, schluessel, abriegeln, admin_weg):
    """Startet den eben abgelegten Dienst einmal mit setup. Er richtet sich dann selbst ein."""
    o, wahl = shlex.quote(ort), ("-lock" if abriegeln else "-unlock") + (" -remove-admin" if admin_weg else "")
    # Der Dienst prüft, ob sich noch ein Administrator am PC anmelden kann, und glaubt das jedem, der sudo benutzt hat. Unser eigenes
    # Konto hat aber kein Passwort und zählt darum nicht.
    return _ROOT + f"""
ohne=; [ "$(id -un)" = familytux ] && ohne='env -u SUDO_USER'
als_root $ohne {o}/agent setup -user {shlex.quote(konto)} -key {shlex.quote(schluessel)} {wahl} >{o}/aus 2>&1 || {{ rc=$?; tail -n 1 {o}/aus | sed 's|^[0-9/]* [0-9:]* ||' >&2; rm -rf {o}; exit $rc; }}
cat {o}/aus; rm -rf {o}
"""


# --- Blick auf den Bildschirm ---
# Wie als_root, reicht aber die Standardeingabe weiter. -k sorgt dafür, dass sudo das Passwort immer selbst liest
# und es nie bei dem Programm ankommt.
_MIT_EINGABE = r"""
mit_eingabe() {
    if [ "$(id -u)" = 0 ]; then "$@"
    elif [ -n "$KL_PW" ]; then { printf '%s\n' "$KL_PW"; cat; } | sudo -k -S -p '' "$@"
    else sudo -n "$@"; fi
}
"""


def steuerregel(zettel):
    """Legt auf dem PC ab, wer dort das Steuern ablehnen darf. Lesen darf es jeder, ändern nur root."""
    return _ROOT + "als_root sh -c " + shlex.quote("""mkdir -p /etc/familytux && printf '%s\\n' "$1" > /etc/familytux/steuern.neu &&
chmod 644 /etc/familytux/steuern.neu && mv /etc/familytux/steuern.neu /etc/familytux/steuern &&
mkdir -p -m 755 /var/lib/familytux && mkdir -p /var/lib/familytux/rufen && chmod 1777 /var/lib/familytux/rufen""") + f" sh {shlex.quote(zettel)}\n"


def blick(nummer, regel=""):
    """Sucht die Sitzung, die gerade zu sehen ist, und startet darin blick_helfer.py als ihr Benutzer.
    regel: siehe steuern.regel. Damit wird aus dem Blick das Steuern."""
    helfer = Path(__file__).with_name("blick_helfer.py").read_text()
    aufruf = f'/usr/bin/python3 -I -c "$helfer" {int(nummer)} {shlex.quote(regel) if regel else ""}'
    wie = "mit_eingabe" if regel else "als_root"
    # In Klammern, damit die Shell alles gelesen hat, bevor über dieselbe Leitung Maus und Tasten kommen.
    return _ROOT + (_MIT_EINGABE if regel else "") + f"{{\nhelfer={shlex.quote(helfer)}\n" + _am_bildschirm(wie, aufruf, """echo '{"fehler": "gesperrt"}'; exit""") + """echo '{"fehler": "niemand"}'
exit
}
"""


def anmeldung_warten():
    """Endet, sobald dort jemand angemeldet und der Bildschirm nicht gesperrt ist, spätestens nach einer knappen Minute."""
    return "mal=0\nwhile [ $mal -lt 25 ]; do\n" + _am_bildschirm("echo @@da; exit;", "", "continue") + "sleep 2; mal=$((mal + 1))\ndone\n"


def _am_bildschirm(wie, aufruf, gesperrt=":"):
    """Führt aufruf als der Benutzer aus, dessen Sitzung gerade zu sehen ist, und endet dann. Ist da keiner, geht es danach weiter.
    gesperrt: was stattdessen passiert, wenn dort gerade die Bildschirmsperre zu sehen ist"""
    return f"""for i in $(loginctl list-sessions --no-legend 2>/dev/null | awk '{{ print $1 }}'); do
    s=$(loginctl show-session "$i" -p Name -p User -p Class -p Type -p Active -p LockedHint 2>/dev/null)
    echo "$s" | grep -qx Class=user && echo "$s" | grep -qx Active=yes && echo "$s" | grep -qxE 'Type=(wayland|x11)' || continue
    wer=$(echo "$s" | sed -n 's/^Name=//p'); nr=$(echo "$s" | sed -n 's/^User=//p')
    ! echo "$s" | grep -qx LockedHint=yes || {{ {gesperrt}; }}
    {wie} runuser -u "$wer" -- env XDG_RUNTIME_DIR=/run/user/$nr DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$nr/bus {aufruf}
    exit $?
done
"""


def _als_konto(konto, aufruf):
    """Führt aufruf als dieses Konto aus, auch wenn es gerade nicht angemeldet ist. Ist es angemeldet, kann es dabei Hinweise zeigen."""
    return f"""wer={shlex.quote(konto)}; nr=$(id -u "$wer" 2>/dev/null); wo=$(getent passwd "$wer" | cut -d: -f6)
if [ "${{nr:-0}}" -ge 1000 ] && [ -d "$wo" ]; then
    mit_eingabe runuser -u "$wer" -- env HOME="$wo" XDG_RUNTIME_DIR=/run/user/$nr DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$nr/bus {aufruf}
    exit $?
fi
"""


def post_warten(bekannt):
    """Endet, sobald an diesem PC andere Nachrichten warten als bekannt, spätestens nach einer knappen Minute, siehe post.py.
    Hier werden nur Namen gelistet. Gelesen wird eine Nachricht danach als das Konto, dem sie gehört."""
    return _ROOT + "als_root sh -c " + shlex.quote(r"""
konten=$(getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 { print $1 "\t" $6 }')
i=0
while :; do
    da=$(printf '%s\n' "$konten" | while IFS='	' read -r k h; do
        for f in "$h"/.local/state/familytux/post/[0-9]*/brief.json; do
            n=${f%/brief.json}; n=${n##*/}
            case "$n" in *[!0-9]*) continue;; esac
            [ -f "$f" ] && [ ! -e "${f%/*}/antwort.json" ] && echo "$k/$n"
        done
    done | head -n 50)
    [ "$da" != "$1" ] || [ $i -ge 25 ] && break
    sleep 2; i=$((i + 1))
done
echo "@@post"
printf '%s\n' "$da"
""") + f" sh {shlex.quote(bekannt)}\n"


def datei(art, angaben, konto=""):
    """Startet datei_helfer.py als der Benutzer, der gerade am Bildschirm sitzt, oder als konto. Ein- und Ausgabe gehören dann der Datei."""
    helfer = Path(__file__).with_name("datei_helfer.py").read_text()
    aufruf = f'/usr/bin/python3 -I -c "$helfer" {shlex.quote(art)} {shlex.quote(angaben)}'
    return _ROOT + _MIT_EINGABE + f"{{\nhelfer={shlex.quote(helfer)}\n" + (_als_konto(konto, aufruf) if konto else _am_bildschirm("mit_eingabe", aufruf)) + """echo '{"fehler": "niemand"}'
exit
}
"""


# --- Videoanruf ---
FAMILYTUX = "/usr/share/familytux"


def anruf(art, name, regel=""):
    """Öffnet am anderen PC das Fenster für den Anruf, siehe gegenstelle.py. art: "klingeln" oder "rueckruf", name: wer anruft, regel: siehe steuern.anrufregel"""
    def melden(grund):          # als Rahmen, wie ihn anruf.py versteht
        return "printf '" + "".join(f"\\{b:03o}" for b in zeichen(grund)) + "'"
    start = f"import sys; sys.path.insert(0, '{FAMILYTUX}'); from familytux.gegenstelle import main; main()"
    return _ROOT + _MIT_EINGABE + f"""{{
[ -f {FAMILYTUX}/familytux/gegenstelle.py ] || {{ {melden("fehlt")}; exit; }}
""" + _am_bildschirm("mit_eingabe", f"/usr/bin/python3 -I -c {shlex.quote(start)} {shlex.quote(art)} {shlex.quote(name)} {shlex.quote(regel) if regel else ''}") + f"""{melden("niemand")}
exit
}}
"""


def ruf_warten(bekannt):
    """Endet, sobald dort jemand ohne Bildschirmzeit klingelt oder auflegt, spätestens nach einer knappen Minute, siehe kind.py.
    Jeder darf in diesen Ordner schreiben, darum zählt nur eine frische Datei, die wirklich dem Konto im Namen gehört."""
    return f"bekannt={shlex.quote(bekannt)}" + r"""
i=0
while :; do
    ruf=
    for f in /var/lib/familytux/rufen/[0-9]*-[0-9]*; do
        [ -f "$f" ] && [ ! -L "$f" ] || continue
        n=${f##*/}
        case "$n" in *[!0-9-]*) continue;; esac
        set -- $(stat -c '%u %Y' "$f" 2>/dev/null)
        [ "$1" = "${n%%-*}" ] && [ $(($(date +%s) - ${2:-0})) -lt 60 ] && ruf=$n
    done
    [ "$ruf" != "$bekannt" ] || [ $i -ge 25 ] && break
    sleep 2; i=$((i + 1))
done
echo "@@ruf $ruf"
"""


def ruf_ablehnen(ruf):
    """Der Ordner darüber gehört root, darum kann dort niemand etwas unterschieben."""
    return _ROOT + "als_root sh -c " + shlex.quote("""printf '%s\n' "$1" > /var/lib/familytux/nein && chmod 644 /var/lib/familytux/nein""") + f" sh {shlex.quote(ruf)}\n"


# --- Pakete ---
# Bestehende Konfigurationsdateien bleiben erhalten; auf eine fremde apt-Sperre wird bis zu 60 s gewartet.
_APT = ("apt-get -y -o DPkg::Lock::Timeout=60 "
        "-o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold ")
_FLATPAK_UPDATE = "als_root flatpak update -y --system --noninteractive && als_root sh -c " + shlex.quote(_FLATPAK_EIGENE_UPDATE)

# {} steht für die Paketnamen. "listen" braucht bei dnf kein root: Es füllt den Zwischenspeicher des Benutzers, aus dem auch
# die Anzeige liest. root hat einen eigenen, darum dort --refresh.
BEFEHLE = {
    "apt": {
        "listen": "als_root apt-get -o DPkg::Lock::Timeout=60 update",
        "upgrade": f"als_root {_APT}upgrade --with-new-pkgs",
        "voll": f"als_root {_APT}full-upgrade",
        "aufraeumen": f"als_root {_APT}autoremove && als_root apt-get clean",
        "installieren": f"als_root {_APT}install {{}}",
        "entfernen": f"als_root {_APT}remove {{}}",
    },
    "dnf": {
        "listen": "dnf $streng makecache --refresh",
        "upgrade": "als_root dnf -y $streng --refresh upgrade",
        "aufraeumen": "als_root dnf -y autoremove && als_root dnf clean packages",
        "installieren": "als_root dnf -y install {}",
        "entfernen": "als_root dnf -y remove {}",
    },
    "flatpak": {
        "installieren": "als_root flatpak install -y --system --noninteractive {}",
        "entfernen": "als_root flatpak uninstall -y --system --noninteractive {}",
    },
}

_SIMULATION = {
    "apt": {
        "upgrade": "apt-get -s upgrade --with-new-pkgs",
        "voll": "apt-get -s full-upgrade",
        # Ein normaler Benutzer darf den Unterordner partial nicht lesen und du endet dann mit einem Fehler, das ist hier egal.
        "aufraeumen": "apt-get -s autoremove || exit\n"
                      "echo \"@@cache $(du -sk /var/cache/apt/archives 2>/dev/null | cut -f1)\"\n"
                      "echo \"@@laeuft $(uname -r)\"",
        "installieren": "apt-get -s install {}",
        "entfernen": "apt-get -s remove {}",
    },
    # --assumeno zeigt die Tabelle und endet immer mit einem Fehler. Ob es geklappt hat, liest auswertung.vorschau heraus.
    "dnf": {
        "upgrade": "dnf -q $streng upgrade --assumeno 2>&1; true",
        "aufraeumen": "dnf -q autoremove --assumeno 2>&1\n"
                      "echo \"@@cache $(du -sck /var/cache/libdnf5/*/packages 2>/dev/null | tail -n 1 | cut -f1)\"",
        "installieren": "dnf -q install --assumeno {} 2>&1; true",
        "entfernen": "dnf -q remove --assumeno {} 2>&1; true",
    },
}


def _namen(was):
    """Paketnamen für die Befehlszeile. Ein führender Bindestrich wäre eine Option."""
    for n in was:
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+:~-]*", n):
            raise ValueError(f"Kein Paketname: {n!r}")
    return " ".join(was)


def vorschau(name, art, was=()):
    return "LC_ALL=C; export LC_ALL\n" + (_STRENG if art == "dnf" else "") + _SIMULATION[art][name].replace("{}", _namen(was)) + "\n"


def aktion(name, art, was=(), flatpak=False):
    """Der Vorgang läuft abgekoppelt: Reißt die Verbindung ab, bricht das Paketprogramm nicht mittendrin ab.
    flatpak: beim Aktualisieren auch die Flatpak-Programme mitnehmen"""
    befehl = BEFEHLE[art][name].replace("{}", _namen(was))
    if flatpak and name in ("upgrade", "voll"):
        befehl += " && " + _FLATPAK_UPDATE
    return _ROOT + (_STRENG if art == "dnf" else "") + r"""
echo @@start
log=$(mktemp) || exit 1
( trap '' HUP PIPE; """ + befehl + r"""; echo "@@ende $?" ) >"$log" 2>&1 </dev/null &
tail -n +1 -f --pid=$! "$log"
rm -f "$log"
"""


def suche(begriff, art):
    """Sucht im Katalog des PCs nach Namen und Beschreibung. Der Begriff kommt aus einem Textfeld."""
    worte = " ".join(shlex.quote(w) for w in begriff.split() if not w.startswith("-"))
    befehl = {"apt": f"apt-cache search -- {worte}", "dnf": f"dnf -q search {worte}"}[art]
    return f"""LC_ALL=C.UTF-8; export LC_ALL
echo @@{art}; {befehl} 2>/dev/null | head -n 400
echo @@flatpak
if command -v flatpak >/dev/null; then
    # Ist das Verzeichnis zu alt, lädt Flatpak es zuerst neu, und das darf nur root ohne Rückfrage.
    r=; [ "$(id -u)" = 0 ] || {{ sudo -n true 2>/dev/null && r="sudo -n"; }}
    timeout 60 $r flatpak search --system --columns=application,name,description,remotes {shlex.quote(" ".join(begriff.split()).lstrip("-"))} 2>/dev/null | head -n 100
fi
echo @@fertig
"""


# --- App-Katalog ---
# Dieselben Dateien, aus denen das Softwarecenter des PCs liest. Nur lesen, ohne root.
KATALOG_LISTE = r"""
for p in gnome-software plasma-discover mintinstall io.elementary.appcenter snap-store; do
    command -v "$p" >/dev/null && printf 'laden\t%s\n' "$p"
done
for f in /usr/share/swcatalog/xml/*.xml.gz /var/lib/swcatalog/xml/*.xml.gz /var/lib/swcatalog/yaml/*.yml.gz \
         /usr/share/app-info/xmls/*.xml.gz /var/lib/app-info/yaml/*.yml.gz \
         /var/lib/flatpak/appstream/*/"$(uname -m)"/active/appstream.xml.gz; do
    [ -r "$f" ] && printf 'datei\t%s\t%s\t%s\n' "$(sha256sum <"$f" | cut -d ' ' -f 1)" "$(stat -L -c %s "$f")" "$f"
done
true
"""


def datei_ausgeben(pfad):
    return f"cat -- {shlex.quote(pfad)}\n"


def dateien_packen(pfade):
    """Pfade relativ zu /. Was fehlt, wird übergangen."""
    return "cd / && tar -chf - -- " + " ".join(shlex.quote(p) for p in pfade) + " 2>/dev/null; true\n"


NEUSTART_PRUEFEN = "LC_ALL=C; export LC_ALL; PATH=$PATH:/usr/sbin:/sbin\n" + _HINDERNIS + "echo @@fertig\n"
NEUSTART = _ROOT + "als_root systemctl reboot\n"
# Ändert sich bei jedem Start. Daran erkennt FamilyTux, dass ein PC wirklich neu gestartet ist.
STARTKENNUNG = "cat /proc/sys/kernel/random/boot_id\n"
