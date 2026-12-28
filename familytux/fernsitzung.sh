# Läuft als root auf dem betreuten PC, mit "aus" beim Entkoppeln.
# FamilyTux hält seine SSH-Verbindung offen. Ohne das hier zählt sie dort als angemeldeter Mensch, und GNOME warnt vor jedem Neustart vor
# einer Fernsitzung. So meldet sie sich als Hintergrunddienst an. Wer sich mit einem anderen Konto über SSH anmeldet, wird weiter angezeigt.
# root kommt nur dazu, solange der Dienst für die Bildschirmzeit da ist, denn der lässt root nur noch für seinen einen Befehl herein.
umask 022
d=/etc/pam.d/sshd
[ -f "$d" ] || exit 0
wer=familytux; [ -x /usr/local/bin/hearthguard-agent ] && wer=familytux:root
neu=$(mktemp /etc/pam.d/.familytux.XXXXXX) || exit 1
awk -v wer="$wer" -v an="${1:-an}" '
    /^# FamilyTux Anfang/ { weg = 1 }
    !weg && an == "an" && !da && (/^session[ \t]+(include|substack|\[)/ || /^@include[ \t]+common-session/ || /^-?session.*pam_systemd/) {
        print "# FamilyTux Anfang: die eigene Verbindung zählt nicht als angemeldeter Mensch"
        print "session    [success=ignore default=1] pam_succeed_if.so quiet user in " wer
        print "session    optional     pam_env.so conffile=/etc/familytux/sitzung.conf envfile=/dev/null user_readenv=0"
        print "# FamilyTux Ende"
        da = 1
    }
    !weg { print }
    /^# FamilyTux Ende/ { weg = 0 }' "$d" > "$neu"
if [ "${1:-an}" = an ]; then
    mkdir -p /etc/familytux
    echo 'XDG_SESSION_CLASS DEFAULT=background' > /etc/familytux/sitzung.conf
    chmod 644 /etc/familytux/sitzung.conf
fi
# Nur übernehmen, wenn von der alten Datei nichts fehlt.
if [ "$(sed '/^# FamilyTux Anfang/,/^# FamilyTux Ende/d' "$neu")" = "$(sed '/^# FamilyTux Anfang/,/^# FamilyTux Ende/d' "$d")" ] && ! cmp -s "$neu" "$d"; then
    chmod --reference="$d" "$neu" && chown --reference="$d" "$neu" && mv "$neu" "$d"
    command -v restorecon >/dev/null && restorecon "$d" /etc/familytux/sitzung.conf 2>/dev/null
fi
rm -f "$neu"
[ "${1:-an}" = an ] || rm -f /etc/familytux/sitzung.conf
