#!/bin/sh
# Läuft als root auf dem PC, der betreut werden soll. FamilyTux startet es über pkexec.
#   einrichten.sh BENUTZER
# Schaltet SSH ein, meldet "@@bereit" und wartet dann auf einen öffentlichen Schlüssel auf der Eingabe.
# Endet die Eingabe ohne Schlüssel, ist SSH danach wieder so wie vorher.
set -u
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
umask 022
wer=${1:-}

ende() { echo "@@fehler $1"; exit 1; }

case $wer in ''|-*|*[!A-Za-z0-9_.-]*) ende benutzer ;; esac
[ "$wer" != root ] && id "$wer" >/dev/null 2>&1 || ende benutzer
id -nG "$wer" | tr ' ' '\n' | grep -qxE 'wheel|sudo|admin' || ende benutzer
heim=$(getent passwd "$wer" | cut -d: -f6)
[ -d "$heim" ] || ende benutzer

if ! command -v sshd >/dev/null; then
    echo "@@laden"
    if command -v dnf >/dev/null; then dnf install -y openssh-server
    elif command -v apt-get >/dev/null; then apt-get update; DEBIAN_FRONTEND=noninteractive apt-get install -y openssh-server
    fi >/dev/null 2>&1 </dev/null
    command -v sshd >/dev/null || ende laden
fi
# Fedora nennt den Dienst sshd, Debian und Ubuntu ssh.
dienst=sshd
systemctl cat ssh.service >/dev/null 2>&1 && dienst=ssh
an=$(systemctl is-enabled "$dienst" 2>/dev/null)
lief=$(systemctl is-active "$dienst" 2>/dev/null)

zurueck() {
    [ "$lief" = active ] || systemctl stop "$dienst"
    [ "$an" = enabled ] || systemctl disable "$dienst"
} >/dev/null 2>&1

systemctl enable --now "$dienst" >/dev/null 2>&1 || { zurueck; ende dienst; }
port=$(sshd -T 2>/dev/null | awk '$1 == "port" {print $2; exit}')
for i in 1 2 3 4 5; do ls /etc/ssh/ssh_host_*_key.pub >/dev/null 2>&1 && break; sleep 1; done
for k in /etc/ssh/ssh_host_*_key.pub; do [ -r "$k" ] && awk '{print "@@host", $1, $2}' "$k"; done
echo "@@port ${port:-22}"
echo "@@bereit"

if ! IFS= read -r schluessel || ! printf '%s\n' "$schluessel" | grep -qxE '[a-z0-9-]+ [A-Za-z0-9+/]+={0,2}'; then
    zurueck
    exit 0
fi
if command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1; then
    firewall-cmd -q --add-service=ssh
    firewall-cmd -q --permanent --add-service=ssh
elif command -v ufw >/dev/null && ufw status | grep -q '^Status: active'; then
    ufw allow OpenSSH >/dev/null
fi
# Als der Benutzer selbst, damit die Dateien ihm gehören und ein Verweis in seinem Ordner nichts anderes überschreibt.
printf '%s familytux\n' "$schluessel" | runuser -u "$wer" -- sh -c '
    umask 077
    mkdir -p "$1/.ssh" && cd "$1/.ssh" && touch authorized_keys && chmod 700 . && chmod 600 authorized_keys || exit 1
    IFS= read -r z
    grep -qxF "$z" authorized_keys && exit 0
    [ -z "$(tail -c1 authorized_keys)" ] || echo >> authorized_keys
    printf "%s\n" "$z" >> authorized_keys' sh "$heim" >/dev/null 2>&1 || { zurueck; ende schluessel; }
command -v restorecon >/dev/null && restorecon -R "$heim/.ssh" >/dev/null 2>&1
rm -f /etc/familytux/einladung.json     # eine Einladung gilt nur einmal
echo "@@fertig"
