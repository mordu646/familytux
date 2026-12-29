#!/bin/sh
# Läuft als root auf dem PC, der betreut werden soll. FamilyTux startet es über pkexec.
# Schaltet SSH ein, meldet "@@bereit" und wartet dann auf einen öffentlichen Schlüssel auf der Eingabe.
# Mit ihm legt es das Konto familytux an, über das der Adminplatz sich anmeldet. Rückgängig macht das skripte.entkoppeln.
# Endet die Eingabe ohne Schlüssel, ist SSH danach wieder so wie vorher.
set -u
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
umask 022
wer=familytux
heim=/home/familytux
sudoers=/etc/sudoers.d/familytux-konto

ende() { echo "@@fehler $1"; exit 1; }

# Ein fremdes Konto mit diesem Namen fasst FamilyTux nicht an.
if id "$wer" >/dev/null 2>&1; then
    [ "$(id -u "$wer")" -lt 1000 ] && [ "$(getent passwd "$wer" | cut -d: -f6)" = "$heim" ] || ende vergeben
elif [ -e "$heim" ]; then ende vergeben
fi
command -v sudo >/dev/null && [ -d /etc/sudoers.d ] || ende sudo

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
port=$(sshd -T 2>/dev/null | awk 'tolower($1) == "port" {print $2; exit}')
for i in 1 2 3 4 5; do ls /etc/ssh/ssh_host_*_key.pub >/dev/null 2>&1 && break; sleep 1; done
for k in /etc/ssh/ssh_host_*_key.pub; do [ -r "$k" ] && awk '{print "@@host", $1, $2}' "$k"; done
echo "@@port ${port:-22}"
echo "@@bereit"

if ! IFS= read -r schluessel || ! printf '%s\n' "$schluessel" | grep -qxE '[a-z0-9-]+ [A-Za-z0-9+/]+={0,2}'; then
    zurueck
    exit 0
fi
if command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1; then
    # Fürs Entkoppeln: Nur was hier aufgeht, geht danach wieder zu. Fedora Workstation lässt SSH schon von sich aus durch.
    firewall-cmd -q --permanent --query-service=ssh || { mkdir -p /etc/familytux; : > /etc/familytux/firewall-war-zu; }
    firewall-cmd -q --add-service=ssh
    firewall-cmd -q --permanent --add-service=ssh
elif command -v ufw >/dev/null && ufw status | grep -q '^Status: active'; then
    ufw status | grep -qE '^(OpenSSH|22(/tcp)?) ' || { mkdir -p /etc/familytux; : > /etc/familytux/firewall-war-zu; }
    ufw allow OpenSSH >/dev/null
fi
# Ein eigenes Konto, damit kein Konto der Familie dafür herhalten muss: ohne Passwort, nicht im Anmeldebildschirm (Systemkonto)
# und in keiner Gruppe für Administratoren. Es zählt also nirgends als Mensch, der den PC noch verwalten könnte.
umask 022
if ! id "$wer" >/dev/null 2>&1; then
    useradd -r -U -m -d "$heim" -s /bin/bash -c FamilyTux -p '*' "$wer" >/dev/null 2>&1 || { zurueck; ende konto; }
    chmod 700 "$heim"
    mkdir -p /etc/familytux
    # Fürs Entkoppeln: War SSH vorher aus, soll es danach wieder aus sein.
    if [ "$an" != enabled ]; then echo "$dienst" > /etc/familytux/ssh-war-aus; fi
fi
regel=$(mktemp /etc/sudoers.d/.familytux.XXXXXX) || { zurueck; ende konto; }
echo "$wer ALL=(ALL:ALL) NOPASSWD: ALL" > "$regel" && chmod 440 "$regel" && visudo -cqf "$regel" && mv "$regel" "$sudoers" || { rm -f "$regel"; zurueck; ende konto; }
command -v restorecon >/dev/null && restorecon "$sudoers" >/dev/null 2>&1
# Als das Konto selbst, damit die Dateien ihm gehören. Der Schlüssel darf keine Verbindungen durch diesen PC hindurch öffnen.
printf 'no-port-forwarding,no-agent-forwarding,no-X11-forwarding %s familytux\n' "$schluessel" | runuser -u "$wer" -- sh -c '
    umask 077
    mkdir -p "$1/.ssh" && cd "$1/.ssh" && touch authorized_keys && chmod 700 . && chmod 600 authorized_keys || exit 1
    IFS= read -r z
    grep -qxF "$z" authorized_keys || printf "%s\n" "$z" >> authorized_keys' sh "$heim" >/dev/null 2>&1 || { zurueck; ende schluessel; }
command -v restorecon >/dev/null && restorecon -R "$heim/.ssh" >/dev/null 2>&1
rm -f /etc/familytux/einladung.json     # eine Einladung gilt nur einmal
echo "@@fertig"
