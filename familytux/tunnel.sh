#!/bin/sh
# Der Tunnel für unterwegs, auf allen drei Seiten derselbe: am Adminplatz (master), am betreuten PC (betreut) und am eigenen Server (server).
# Läuft als root. Durch den Tunnel geht nur FamilyTux: Er hat ein eigenes kleines Netz, und hinein darf nur SSH vom Adminplatz zu den PCs.
# Alles liegt in /etc/familytux/tunnel, "weg" räumt es wieder ab. Der geheime Schlüssel entsteht hier und verlässt diesen PC nicht.
set -u
PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin
LC_ALL=C; export PATH LC_ALL
umask 077
o=/etc/familytux/tunnel
k=familytux
dienste=/etc/systemd/system
horch=/run/familytux-tunnel.horch
nm=/etc/NetworkManager/conf.d/familytux-tunnel.conf

ende() { echo "@@fehler $1"; exit 1; }
wert() { awk -v w="$1" '$1 == w { print $2; exit }' "$o/angaben" 2>/dev/null; }
gegen() { awk '$1 == "gegen" { print $2, $3, $4, $5, $6 }' "$o/angaben"; }

laden() {
    fehlt=
    command -v wg >/dev/null || fehlt=wireguard-tools
    command -v nft >/dev/null || fehlt="$fehlt nftables"
    command -v curl >/dev/null || fehlt="$fehlt curl"
    if command -v dnf >/dev/null; then
        command -v ip >/dev/null || fehlt="$fehlt iproute"
        [ -z "$fehlt" ] || dnf install -y $fehlt >/dev/null 2>&1 </dev/null
    elif command -v apt-get >/dev/null; then
        command -v ip >/dev/null || fehlt="$fehlt iproute2"
        [ -z "$fehlt" ] || { apt-get update; DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $fehlt; } >/dev/null 2>&1 </dev/null
    fi
    command -v wg >/dev/null && command -v nft >/dev/null && command -v ip >/dev/null || ende laden
}

vorbereiten() {
    laden
    mkdir -p "$o" && chmod 755 /etc/familytux && chmod 700 "$o" || ende schreiben
    [ "$0" = "$o/tunnel.sh" ] || cp "$0" "$o/tunnel.sh" || ende schreiben
    [ -s "$o/schluessel" ] || { wg genkey > "$o/schluessel.neu" && mv "$o/schluessel.neu" "$o/schluessel"; } || ende schreiben
    echo "@@schluessel $(wg pubkey < "$o/schluessel")"
}

dienste_anlegen() {
    cat > $dienste/familytux-tunnel.service <<E
[Unit]
Description=FamilyTux, Tunnel für unterwegs
After=network.target firewalld.service nftables.service netfilter-persistent.service ufw.service docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh $o/tunnel.sh an
ExecStop=/bin/sh $o/tunnel.sh aus

[Install]
WantedBy=multi-user.target
E
    cat > $dienste/familytux-tunnel-pflege.service <<E
[Unit]
Description=FamilyTux, Adresse der Gegenstelle auffrischen
After=familytux-tunnel.service

[Service]
Type=oneshot
ExecStart=/bin/sh $o/tunnel.sh frisch
LogLevelMax=notice
E
    cat > $dienste/familytux-tunnel-pflege.timer <<E
[Unit]
Description=FamilyTux, Adresse der Gegenstelle auffrischen

[Timer]
OnActiveSec=5
OnCalendar=*:*:0/30
AccuracySec=1

[Install]
WantedBy=timers.target
E
    chmod 644 $dienste/familytux-tunnel*
    systemctl daemon-reload
}

# Nach einem Update von FamilyTux: das neue Skript nehmen, sonst bleibt alles, wie es ist.
erneuern() {
    [ -s "$o/angaben" ] || { echo "@@fertig"; return 0; }
    [ "$0" = "$o/tunnel.sh" ] || { cp "$0" "$o/tunnel.sh.neu" && mv "$o/tunnel.sh.neu" "$o/tunnel.sh"; } || ende schreiben
    dienste_anlegen
    systemctl is-active -q familytux-tunnel-pflege.timer && systemctl restart familytux-tunnel-pflege.timer
    echo "@@fertig"
}

# Liest die Angaben von der Eingabe bis zur Zeile "ende". Was nicht genau passt, kommt nicht hinein.
einrichten() {
    vorbereiten
    : > "$o/angaben.neu"
    while IFS= read -r z; do
        [ "$z" = ende ] && break
        printf '%s\n' "$z" | grep -qxE '(rolle (master|betreut|server)|(ip|master) 10(\.[0-9]{1,3}){3}|netz 10(\.[0-9]{1,3}){3}/24|(port|ssh) [0-9]{1,5}|gegen [A-Za-z0-9+/]{43}= 10(\.[0-9]{1,3}){3}/(24|32) (-|[A-Za-z0-9][A-Za-z0-9.:-]*) [0-9]{1,5} [0-9]{1,5}|name [A-Za-z0-9][A-Za-z0-9.-]*|url https://[]!#-[^-~]+|zugang [A-Za-z0-9+/=]+)' || ende angaben
        printf '%s\n' "$z" >> "$o/angaben.neu"
    done
    # Endet die Eingabe vorher, ist die Gegenseite weg oder etwas ging schief. Dann bleibt alles, wie es war.
    [ "${z:-}" = ende ] || { rm -f "$o/angaben.neu"; [ -e "$o/angaben" ] || rm -rf "$o"; ende abbruch; }
    # Ein PC kann nur einen Tunnel haben. Betreut ihn noch jemand von einem anderen Adminplatz aus, bleibt dessen Tunnel.
    alt=$(wert netz); neu=$(awk '$1 == "netz" { print $2 }' "$o/angaben.neu")
    if [ -n "$alt" ] && [ "$alt" != "$neu" ] && [ "$(grep -c . /home/familytux/.ssh/authorized_keys 2>/dev/null)" -gt 1 ] 2>/dev/null; then rm -f "$o/angaben.neu"; ende vergeben; fi
    [ -z "$alt" ] || tor aus
    [ -z "$alt" ] || [ "$alt" = "$neu" ] || aus
    mv "$o/angaben.neu" "$o/angaben"
    rm -f "$o/gemeldet"
    dienste_anlegen
    systemctl enable familytux-tunnel.service >/dev/null 2>&1
    # Läuft er schon, kommt nur das Neue dazu. Wer gerade darüber verbunden ist, merkt davon nichts.
    systemctl start familytux-tunnel.service >/dev/null 2>&1 || ende tunnel
    (an) || ende tunnel
    systemctl enable --now familytux-tunnel-pflege.timer >/dev/null 2>&1
    frisch
    echo "@@fertig"
}

# Eine eigene Tabelle, die vor der Firewall des PCs drankommt. Ein Verbot hier gilt immer, eine Erlaubnis nur, wenn auch die Firewall zustimmt.
regeln() {
    rolle=$(wert rolle); m=$(wert master)
    {
        echo "table inet $k"
        echo "delete table inet $k"
        echo "table inet $k {"
        echo "chain hinein { type filter hook input priority -10; policy accept;"
        echo "iifname != \"$k\" accept"
        echo "ct state established,related accept"
        [ "$rolle" = betreut ] && echo "ip saddr $m tcp dport $(wert ssh) accept"
        [ "$rolle" = server ] && echo "icmp type echo-request accept"
        echo "drop"
        echo "}"
        echo "chain durch { type filter hook forward priority -10; policy accept;"
        if [ "$rolle" = server ]; then
            echo "iifname \"$k\" oifname \"$k\" ct state established,related accept"
            gegen | while read -r _s wohin _h _p ssh; do
                [ "${wohin%/32}" = "$m" ] || echo "iifname \"$k\" oifname \"$k\" ip saddr $m ip daddr ${wohin%/32} tcp dport $ssh accept"
            done
        fi
        echo "iifname \"$k\" drop"
        echo "oifname \"$k\" drop"
        echo "}"
        echo "}"
    } | nft -f - || return 1
}

# Ein fester Port muss offen sein, am Server und beim direkten Weg überall. WireGuard antwortet dort nur, wer einen passenden Schlüssel hat.
# Am Server darf außerdem dessen Firewall im Tunnel nicht dazwischengehen. Dort entscheidet die Tabelle oben.
tor() {     # an oder aus
    p=$(wert port); [ "${p:-0}" != 0 ] || return 0
    server=; [ "$(wert rolle)" = server ] && server=ja
    if systemctl is-active -q firewalld 2>/dev/null; then
        if [ "$1" = an ]; then firewall-cmd -q --add-port="$p/udp"; [ -z "$server" ] || firewall-cmd -q --zone=trusted --change-interface="$k"
        else firewall-cmd -q --remove-port="$p/udp"; [ -z "$server" ] || firewall-cmd -q --zone=trusted --remove-interface="$k"; fi
    elif command -v iptables >/dev/null; then
        for r in "INPUT -p udp --dport $p" "FORWARD -i $k -o $k" "INPUT -i $k"  "OUTPUT -o $k"; do
            [ -n "$server" ] || [ "$r" = "INPUT -p udp --dport $p" ] || continue
            if [ "$1" = an ]; then iptables -C $r -j ACCEPT || iptables -I $r -j ACCEPT
            else while iptables -D $r -j ACCEPT; do :; done; fi
        done
    fi >/dev/null 2>&1
    return 0
}

an() {
    [ -s "$o/angaben" ] || exit 1
    if [ -d /etc/NetworkManager ] && [ ! -e "$nm" ]; then
        # Sonst stünde der Tunnel bei den Netzwerken, und jeder könnte ihn dort ausschalten.
        mkdir -p "${nm%/*}"; printf '[keyfile]\nunmanaged-devices+=interface-name:%s\n' "$k" > "$nm"; chmod 644 "$nm"
        nmcli general reload conf >/dev/null 2>&1
    fi
    if ! ip link show "$k" >/dev/null 2>&1; then
        ip link add "$k" type wireguard 2>/dev/null || wireguard-go "$k" >/dev/null 2>&1 || exit 1
    fi
    # Erst die Regeln, dann die Verbindung.
    regeln || { ip link del "$k"; exit 1; }
    p=$(wert port)
    wg set "$k" private-key "$o/schluessel" listen-port "${p:-0}" || exit 1
    soll=$(gegen | cut -d' ' -f1)
    for s in $(wg show "$k" peers); do echo "$soll" | grep -qxF "$s" || wg set "$k" peer "$s" remove; done
    gegen | while read -r s wohin host _p _ssh; do
        wg set "$k" peer "$s" allowed-ips "$wohin" $([ "$host" = - ] || echo persistent-keepalive 25)
    done
    ip address replace "$(wert ip)/32" dev "$k"
    ip link set "$k" mtu 1280 up
    ip route replace "$(wert netz)" dev "$k"
    if [ "$(wert rolle)" = server ]; then       # Weiterreichen nur in diesem Tunnel, am übrigen Server ändert sich nichts
        echo 1 > /proc/sys/net/ipv4/conf/$k/forwarding
        echo 0 > /proc/sys/net/ipv4/conf/$k/send_redirects
    fi
    tor an
    return 0
}

aus() {
    tor aus
    ip link del "$k" 2>/dev/null || { [ -S /var/run/wireguard/$k.sock ] && rm -f /var/run/wireguard/$k.sock; }
    nft delete table inet "$k" 2>/dev/null
    return 0
}

# Zweimal in der Minute: Stehen Tunnel und Regeln noch, und ist eine Gegenstelle verstummt, deren Name jetzt vielleicht zu einer neuen Adresse führt?
frisch() {
    [ -s "$o/angaben" ] || exit 0
    ip link show "$k" >/dev/null 2>&1 && nft list table inet "$k" >/dev/null 2>&1 || an
    tor an
    ip route replace "$(wert netz)" dev "$k" 2>/dev/null
    horchen
    # Beim direkten Weg melden sich beide Seiten alle 25 Sekunden. Ein Server antwortet nur etwa alle zwei Minuten.
    geduld=150; [ -z "$(wert name)" ] || geduld=55
    gegen | while read -r s _w host port _ssh; do
        [ "$host" = - ] && continue
        [ "$(stille "$s")" -gt "$geduld" ] || continue
        [ -z "$(wert name)" ] || { host=$(treffpunkt "$host"); [ -n "$host" ] || continue; }
        case $host in *:*) host="[$host]" ;; esac
        # Aus und wieder an: Dann meldet sich dieser PC sofort und nicht erst beim nächsten Takt.
        WG_ENDPOINT_RESOLUTION_RETRIES=2 wg set "$k" peer "$s" persistent-keepalive 0 endpoint "$host:$port" 2>/dev/null
        wg set "$k" peer "$s" persistent-keepalive 25
    done
    melden
    # Damit FamilyTux am Adminplatz ohne Passwort zeigen kann, wie es steht. Geheimes steht nicht darin.
    lage > /run/familytux-tunnel.neu && chmod 644 /run/familytux-tunnel.neu && mv /run/familytux-tunnel.neu /run/familytux-tunnel.lage
}

# Wann kam von wem zuletzt etwas an? Der letzte Handschlag allein sagt das nicht, der kann zwei Minuten alt und die Gegenstelle längst fort sein.
horchen() {
    jetzt=$(date +%s)
    wg show "$k" dump | tail -n +2 | while IFS="$(printf '\t')" read -r s _psk _wo _ips hand rein _rest; do
        set -- $(awk -v s="$s" '$1 == s { print $2, $3 }' "$horch" 2>/dev/null)
        if [ "${1:-}" = "$rein" ]; then wann=$2; elif [ -n "${1:-}" ] && [ "$rein" != 0 ]; then wann=$jetzt; else wann=$hand; fi
        echo "$s $rein $wann"
    done > "$horch.neu" && mv "$horch.neu" "$horch"
}

stille() {  # Sekunden seit dem letzten Lebenszeichen
    w=$(awk -v s="$1" '$1 == s { print $3 }' "$horch" 2>/dev/null)
    echo $(($(date +%s) - ${w:-0}))
}

# Beim direkten Weg klopfen beide Seiten zur selben Zeit beieinander an. Nur so lassen ihre Router die Antwort durch.
# Damit beide dabei dieselbe Art Adresse nehmen, ist in jeder Minute erst IPv6 dran und ab der Hälfte IPv4.
# Beides muss sein: Viele Mobilfunknetze ändern bei IPv4 die Portnummer, dann geht nur IPv6. Und manche Anschlüsse haben kein IPv6.
treffpunkt() {
    v4=$(getent ahostsv4 "$1" | awk '{ print $1; exit }')
    v6=
    [ -z "$(ip -6 route show default 2>/dev/null)" ] || v6=$(getent ahostsv6 "$1" | awk '$1 ~ /:/ && $1 !~ /^::ffff:/ { print $1; exit }')
    # Manche Mobilfunknetze bauen aus der IPv4-Adresse selbst eine für IPv6 (DNS64). Die Gegenstelle hat dann gar kein IPv6.
    [ -z "$v4" ] || case $v6 in *:$(echo "$v4" | awk -F. '{ printf "%x:%x", $1 * 256 + $2, $3 * 256 + $4 }')) v6= ;; esac
    if [ -n "$v4" ] && [ -n "$v6" ]; then [ $(($(date +%s) / 30 % 2)) = 1 ] && v6= || v4=; fi
    echo "${v4:-$v6}"
}

gemerkt() { awk -v w="$1" '$1 == w { print $2; exit }' "$o/gemeldet" 2>/dev/null; }

merken() {  # Stand, IPv4, IPv6, wann zuletzt gemeldet
    m=$(gemerkt mal); [ "$1" = spaeter ] && m=$((${m:-0} + 1)) || m=0
    printf 'stand %s\nwann %s\nnetz %s\nip4 %s\nip6 %s\ngemeldet %s\nmal %s\n' "$1" "$(date +%s)" "$netz" "$2" "$3" "$4" "$m" > "$o/gemeldet"
}

# Was heißt die Antwort des Anbieters? Viele schicken auch bei einem Fehler den Code 200, manche verpacken das Wort in eine ganze Webseite.
urteil() {  # Code, Text
    text=$(printf %s "$2" | tr '\r\n' '  ' | sed 's/<[^>]*>/ /g; s/^ *//')
    case $1:$text in
        000:*|429:*|5??:*) echo spaeter; return ;;
        2??:good*|2??:nochg*|2??:OK*|2??:*"Updated "[1-9]*" hostname"*) echo gut; return ;;
        2??:!*|2??:KO*) echo abgelehnt; return ;;
    esac
    case $(printf %s "$text" | grep -owE '911|dnserr|ucount|bad(auth|ysys|agent|sys)|nohost|notfqdn|numhost|abuse|disabled' | head -n 1) in
        911|dnserr) echo spaeter; return ;;
        ucount) echo limit; return ;;
        ?*) echo abgelehnt; return ;;
    esac
    case $1 in 2??) echo gut ;; *) echo abgelehnt ;; esac
}

# Direkter Weg: Dem DNS-Anbieter sagen, unter welcher Adresse dieses Gerät gerade im Internet steht. Gefragt wird alle zehn Minuten
# oder gleich, wenn sich das Netz geändert hat. Gemeldet wird nur, wenn es etwas Neues gibt.
melden() {
    [ -n "$(wert name)" ] || return 0
    netz=$({ ip -4 route get 192.0.2.1; ip -6 route get 2001:db8::1; } 2>/dev/null | sed -n 's/.* src \([^ ]*\).*/\1/p' | paste -sd, -)
    [ -n "$netz" ] || return 0
    wann=$(gemerkt wann); alter=$(($(date +%s) - ${wann:-0}))
    warten=600; case $(gemerkt stand) in abgelehnt|limit) warten=3600 ;; esac; m=$(gemerkt mal)
    # Klappt es gerade nicht, erst jede Minute, dann immer seltener. Sonst sperrt der Anbieter irgendwann das Konto.
    [ "$(gemerkt stand)" = spaeter ] && warten=$((${m:-0} > 15 ? 890 : ${m:-0} * 60 - 10))
    # Eben noch verbunden und jetzt still: Vielleicht hat der Router nachts eine neue Adresse bekommen.
    still=$(($(date +%s) - $(awk '$3 > m { m = $3 } END { print m + 0 }' "$horch" 2>/dev/null || echo 0)))
    [ "$still" -gt 55 ] && [ "$still" -lt 900 ] && [ "$warten" = 600 ] && warten=50
    [ "$netz" = "$(gemerkt netz)" ] && [ "$alter" -lt "$warten" ] && return 0
    ip4=$(curl -4 -fsS -m 8 https://checkipv4.dedyn.io 2>/dev/null | grep -xE '[0-9]{1,3}(\.[0-9]{1,3}){3}')
    ip6=$(curl -6 -fsS -m 8 https://checkipv6.dedyn.io 2>/dev/null | grep -xE '[0-9a-fA-F:]{3,39}')
    [ -n "$ip4$ip6" ] || { merken spaeter "$(gemerkt ip4)" "$(gemerkt ip6)" "$(gemerkt gemeldet)"; return 0; }
    zuletzt=$(gemerkt gemeldet)
    if [ "$(gemerkt stand)" = gut ] && [ "$ip4,$ip6" = "$(gemerkt ip4),$(gemerkt ip6)" ] && [ $(($(date +%s) - ${zuletzt:-0})) -lt 864000 ]; then
        merken gut "$ip4" "$ip6" "$zuletzt"; return 0
    fi
    url=$(wert url | sed "s/{ip4}/$ip4/g; s/{ip6}/$ip6/g; s/{ip}/${ip4:-$ip6}/g; s/{ips}/$ip4${ip4:+${ip6:+,}}$ip6/g")
    # Name und Passwort kommen über die Eingabe. In der Liste der laufenden Programme könnte sie jeder lesen.
    antwort=$({ echo "url = \"$url\""; z=$(wert zugang); [ -z "$z" ] || echo "header = \"Authorization: Basic $z\""; } | curl -K - -sS -m 20 -A FamilyTux -w '\n%{http_code}' 2>/dev/null)
    stand=$(urteil "$(printf %s "$antwort" | tail -n 1)" "$(printf %s "$antwort" | sed '$d')")
    merken $stand "$ip4" "$ip6" "$(date +%s)"
}

# Wann hat sich wer zuletzt gemeldet, und wie viel lief hindurch? Mehr weiß der Tunnel nicht.
lage() {
    if ip link show "$k" >/dev/null 2>&1; then echo "@@tunnel an"; else echo "@@tunnel aus"; return 0; fi
    jetzt=$(date +%s)
    wg show "$k" dump | tail -n +2 | while IFS="$(printf '\t')" read -r s _psk _wo _ips zuletzt rein raus _rest; do
        [ "$zuletzt" = 0 ] && alter=- || alter=$((jetzt - zuletzt))
        # Beim direkten Weg zählt, wann wirklich zuletzt etwas ankam.
        [ "$alter" = - ] || [ -z "$(wert name)" ] || [ ! -e "$horch" ] || alter=$(stille "$s")
        echo "@@gegen $s $alter $rein $raus"
    done
    [ -z "$(wert name)" ] || echo "@@dns $(gemerkt stand)"
}

weg() {
    systemctl disable --now familytux-tunnel-pflege.timer familytux-tunnel.service >/dev/null 2>&1
    [ -e "$o/angaben" ] && aus
    rm -f $dienste/familytux-tunnel.service $dienste/familytux-tunnel-pflege.service $dienste/familytux-tunnel-pflege.timer
    systemctl daemon-reload
    [ -e "$nm" ] && { rm -f "$nm"; nmcli general reload conf >/dev/null 2>&1; }
    rm -rf "$o" /run/familytux-tunnel.lage "$horch"
    rmdir /etc/familytux 2>/dev/null
    echo "@@weg"
}

# Der Auftrag kommt vielleicht durch den Tunnel selbst. Darum verschwindet der erst, wenn die Antwort draußen ist.
abschied() {
    cp "$o/tunnel.sh" /run/familytux-tunnel.sh 2>/dev/null || { echo "@@weg"; return 0; }
    systemd-run --quiet --collect --on-active=4 --timer-property=AccuracySec=500ms /bin/sh -c 'sh /run/familytux-tunnel.sh weg; rm -f /run/familytux-tunnel.sh' >/dev/null 2>&1 || ende abschied
    echo "@@weg"
}

# Erst die Erlaubnis holen, dann warten, bis die anderen Geräte aufgeräumt sind.
abbauen() {
    echo "@@bereit"
    IFS= read -r z && [ "$z" = weg ] && weg
}

case ${1:-} in
    abschied|abbauen|vorbereiten|einrichten|erneuern|an|aus|frisch|lage|weg) "$1" ;;
    *) exit 2 ;;
esac
