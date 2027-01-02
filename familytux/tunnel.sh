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
suche=/run/familytux-tunnel.suche
umweg=/run/familytux-tunnel.umweg
takt=/run/familytux-tunnel.takt
hart=/run/familytux-tunnel.hart
proto=/run/familytux-tunnel.protokoll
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
    # Was die Shell nicht kann: Pakete vom Port des Tunnels aus schicken. WireGuard selbst hält diesen Port besetzt.
    cat > "$o/port.py" <<'PY'
import hashlib, ipaddress, os, random, select, socket, struct, sys, time
MAGISCH = 0x2112A442


def roh():
    """Hört und schickt an WireGuard vorbei. Was nicht von WireGuard ist, verwirft der Kernel dort selbst."""
    s = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    s.setblocking(False)
    return s


def udp(s, von, ziel, d):
    try:        # Prüfsumme 0 heißt bei IPv4: keine
        s.sendto(struct.pack("!4H", von, ziel[1], 8 + len(d), 0) + d, (ziel[0], 0))
    except OSError:
        pass


def lesen(s, port):
    """(Absender, Inhalt) von allem, was gerade an diesem Port ankam"""
    while True:
        try:
            d = s.recv(2048)
        except OSError:
            return
        k = (d[0] & 15) * 4
        von, nach = struct.unpack("!HH", d[k:k + 4])
        if nach == port:
            yield (socket.inet_ntoa(d[12:16]), von), d[k + 8:]


def aaaa(name):
    for z in open("/etc/resolv.conf"):
        w = z.split()
        if len(w) < 2 or w[0] != "nameserver":
            continue
        try:
            wer, wohin = os.urandom(2), w[1].split("%")[0]
            with socket.socket(socket.AF_INET6 if ":" in wohin else socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(3)
                s.connect((wohin, 53))
                s.send(wer + struct.pack("!5H", 256, 1, 0, 0, 0) + b"".join(bytes([len(t)]) + t.encode() for t in name.strip(".").split(".")) + bytes(1) + struct.pack("!HH", 28, 1))
                d = s.recv(4096)
            if d[:2] != wer or d[3] & 15 not in (0, 3):
                continue
            i = 12
            while d[i]:
                i += d[i] + 1
            i += 5
            for _ in range(struct.unpack("!H", d[6:8])[0]):
                while d[i] and d[i] < 192:
                    i += d[i] + 1
                i += 2 if d[i] else 1
                art, _k, _t, lang = struct.unpack("!HHIH", d[i:i + 10])
                i += 10
                if art == 28:
                    return print(ipaddress.ip_address(d[i:i + lang]))
                i += lang
            return
        except (OSError, IndexError, struct.error, ValueError):
            continue
    sys.exit(1)


def port(p):
    """Fragt zwei Stellen per STUN. bleibt, fest-PORT (für alle Ziele derselbe andere), wechselt oder unklar"""
    s, offen, da = roh(), {}, {}
    for name, q in ("stun.cloudflare.com", 3478), ("stun.l.google.com", 19302):
        try:
            offen[os.urandom(12)] = socket.getaddrinfo(name, q, socket.AF_INET, socket.SOCK_DGRAM)[0][4]
        except OSError:
            pass
    for _ in range(3):
        for wer, ziel in offen.items():
            if wer not in da:
                udp(s, p, ziel, struct.pack("!HHI", 1, 0, MAGISCH) + wer)
        bis = time.monotonic() + 1.5
        while len(da) < len(offen) and time.monotonic() < bis:
            select.select([s], [], [], .2)
            for _von, d in lesen(s, p):
                if d[8:20] in offen and d[:2] == b"\1\1":
                    i = 20
                    while i + 8 <= len(d):
                        art, lang = struct.unpack("!HH", d[i:i + 4])
                        if art == 0x20:
                            da[d[8:20]] = struct.unpack("!H", d[i + 6:i + 8])[0] ^ MAGISCH >> 16
                        i += 4 + lang + -lang % 4
    q = set(da.values())
    print("unklar" if not q else "wechselt" if len(q) > 1 else "bleibt" if q == {p} else f"fest-{q.pop()}")


def suchen(p, ich):
    """Zeilen "ich-Art er-Art Schlüssel Adresse Port". Art: bleibt, fest oder wechselt, wie bei port().
    Beide Seiten tun das in derselben halben Minute, Sekunde 8 bis 27, und halten sich an denselben Plan:
    - Jeder Versuch nimmt neue Ports. Manche Router merken sich, wer zu früh angeklopft hat, und geben der Antwort dann einen anderen Port.
    - Aus demselben Grund fängt immer eine Seite an, abwechselnd. Wer den Port behält, ist in den geraden halben Minuten zuerst dran.
    Gefunden: "Schlüssel Adresse Port lokaler-Port", 0 heißt der Port von WireGuard. Auf der zweiten Ausgabe steht, was geschah."""
    runde, phase = int(time.time() // 30), time.time() % 30
    if phase > 18:
        return
    time.sleep(max(0, 8 - phase))
    los = runde * 30 + 8
    ende, s, auf, wohin = los + 19, roh(), {}, {}

    class Weg:
        pass
    for z in sys.stdin:
        a = Weg()
        a.ich, a.er, er, a.ip, q = z.split()
        # Nur die beiden kennen ihre Schlüssel. Wer sonst etwas schickt, wird überhört. Die Verbindung selbst sichert ohnehin WireGuard.
        a.t = b"FTUX" + hashlib.sha256(("familytux " + " ".join(sorted((ich, er)))).encode()).digest()[:16]

        def frisch(wer):
            return 20000 + int.from_bytes(hashlib.sha256(a.t + f"{wer} {runde}".encode()).digest()[:4], "big") % 40000
        a.erster = ((a.ich == "bleibt", ich < er) > (a.er == "bleibt", er < ich)) == (runde % 2 == 0)
        a.fuehrt = (a.ich == "wechselt", ich < er) > (a.er == "wechselt", er < ich)     # sucht aus, welche Tür es wird
        a.tueren, a.wahl, a.ziel, a.bis, a.geschickt, a.gehoert = [], None, None, None, 0, 0
        a.ports = random.sample(range(1024, 65536), 1800) if a.er == "wechselt" else []
        a.dahin = (a.ip, frisch(er) if a.er == "bleibt" else int(q))
        # Wer viele Türen öffnet und nicht anfängt, wartet, bis drüben überall angeklopft ist.
        a.naechstes = los + (0 if a.erster else 13 if a.ich == "wechselt" else 1 if a.ports else 3)
        for von in {"bleibt": [frisch(ich)], "fest": [], "wechselt": [0] * 256}[a.ich]:
            try:
                c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                c.setblocking(False)
                c.bind(("", von))
                a.tueren.append(c)
                wohin[c] = a
            except OSError:
                break
        if a.ich == "fest":
            a.tueren.append(None)
        auf[er] = a

    def schick(a, c, ziel, d):
        a.geschickt += 1
        if c is None:
            return udp(s, p, ziel, a.t + d)
        try:
            c.sendto(a.t + d, ziel)
        except OSError:
            pass

    def kam(a, c, von, d):
        if von[0] != a.ip or d[:20] != a.t or c not in a.tueren:
            return
        a.gehoert += 1
        d = d[20:]
        if a.fuehrt:
            if a.wahl is None:
                a.wahl, a.ziel, a.bis = (c,), von, time.time() + 3
            if (c,) == a.wahl and von == a.ziel:
                if d == b"C":
                    a.bis = 0
                else:
                    schick(a, c, von, b"B")
        elif d == b"B" and a.wahl in (None, (c,)):
            a.wahl, a.ziel, a.bis = (c,), von, a.bis or time.time() + .5
            schick(a, c, von, b"C")
        elif d == b"A" and a.wahl is None and a.gehoert < 200:
            schick(a, c, von, b"A")
    while time.time() < ende and any(a.bis is None or a.bis > time.time() for a in auf.values()):
        jetzt, eilig = time.time(), False
        for a in auf.values():
            if a.wahl or jetzt < a.naechstes or not a.tueren:
                eilig = eilig or bool(a.ports and not a.wahl)
                continue
            if a.ports:
                a.naechstes, eilig = jetzt + .01, True
                schick(a, a.tueren[0], (a.ip, a.ports.pop()), b"A")
            elif a.er != "wechselt":
                a.naechstes = jetzt + (4 if a.ich == "wechselt" else 1)
                for c in a.tueren:
                    schick(a, c, a.dahin, b"A")
        for c in select.select([s, *wohin], [], [], .005 if eilig else .05)[0]:
            if c is s:
                for von, d in lesen(s, p):
                    for a in auf.values():
                        kam(a, None, von, d)
                continue
            try:
                d, von = c.recvfrom(2048)
            except OSError:
                continue
            kam(wohin[c], c, von, d)
    for er, a in auf.items():
        anders = " anderer Port als erwartet" if a.ziel and a.er != "wechselt" and a.ziel != a.dahin else ""
        print(time.strftime("%H:%M:%S"), f"{a.ich}/{a.er}", "zuerst" if a.erster else "danach", f"geschickt {a.geschickt} gehoert {a.gehoert}",
              "verbunden" + anders if a.wahl else "nichts", file=sys.stderr)
        if a.wahl:
            print(er, *a.ziel, a.wahl[0].getsockname()[1] if a.wahl[0] else 0)


if sys.argv[1] == "aaaa":
    aaaa(sys.argv[2])
elif sys.argv[1] == "port":
    port(int(sys.argv[2]))
else:
    suchen(int(sys.argv[2]), sys.argv[3])
PY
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
    frisch kurz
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
    rm -f "$umweg"; umleiten
    return 0
}

# Zweimal in der Minute: Stehen Tunnel und Regeln noch, und ist eine Gegenstelle verstummt, deren Name jetzt vielleicht zu einer neuen Adresse führt?
frisch() {
    [ -s "$o/angaben" ] || exit 0
    ip link show "$k" >/dev/null 2>&1 && nft list table inet "$k" >/dev/null 2>&1 || an
    tor an
    ip route replace "$(wert netz)" dev "$k" 2>/dev/null
    # Lief das hier eine Weile nicht, hat das Gerät geschlafen oder war aus. Dann fängt das Suchen von vorn an.
    wach=; [ $(($(date +%s) - $(cat "$takt" 2>/dev/null || echo 0))) -lt 120 ] || wach=ja
    date +%s > "$takt"
    horchen
    # Beim direkten Weg melden sich beide Seiten alle 25 Sekunden. Ein Server antwortet nur etwa alle zwei Minuten.
    geduld=150; [ -z "$(wert name)" ] || geduld=55
    gegen | while read -r s _w host port _ssh; do
        [ "$host" = - ] && continue
        [ "$(stille "$s")" -gt "$geduld" ] || continue
        if [ -n "$(wert name)" ]; then
            umweg_weg "$s"
            ziel=$(treffpunkt "$host" "$port"); [ -n "$ziel" ] || continue
            host=${ziel% *}; port=${ziel#* }
        fi
        case $host in *:*) host="[$host]" ;; esac
        # Aus und wieder an: Dann meldet sich dieser PC sofort und nicht erst beim nächsten Takt.
        WG_ENDPOINT_RESOLUTION_RETRIES=2 wg set "$k" peer "$s" persistent-keepalive 0 endpoint "$host:$port" 2>/dev/null
        wg set "$k" peer "$s" persistent-keepalive 25
    done
    reicht_nicht && touch "$hart"
    melden
    lage_schreiben
    [ "${1:-}" = kurz ] || suchen
}

lage_schreiben() {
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
treffpunkt() {    # Name, Port. Ergebnis: Adresse und Port
    nachschlagen "$1"
    [ -n "$(ip -6 route show default 2>/dev/null)" ] || v6=
    if [ -n "$v4" ] && [ -n "$v6" ]; then [ $(($(date +%s) / 30 % 2)) = 1 ] && v6= || v4=; fi
    [ -n "$v4$v6" ] || return 0
    [ -n "$v4" ] && [ "$art" = fest ] && echo "$v4 $gport" || echo "${v4:-$v6} $2"
}

# Ändert ein Netz die Portnummer, muss die Gegenstelle das wissen. Dafür gibt es beim DNS-Anbieter nur ein Feld, das überall gleich ist: die
# IPv6-Adresse. Braucht die gerade niemand, steht dort 100::f…:Port. Der Bereich 100::/64 ist weltweit für "wegwerfen" reserviert (RFC 6666),
# dort steht nie ein Gerät. In f… stecken ein Zähler und zwei Zeichen: 1 = hat selbst IPv6, 2 = der Port ist für jedes Ziel ein anderer.
nachschlagen() {  # setzt v4, v6, hat6 (auch wenn v6 gerade nicht dasteht), art (fest, wechselt oder leer), gport, marke
    v4=$(getent ahostsv4 "$1" | awk '{ print $1; exit }'); hat6=; art=; gport=; marke=
    # Ohne eigenes IPv6 verschweigt getent die IPv6-Adressen.
    v6=$(python3 "$o/port.py" aaaa "$1" 2>/dev/null || getent ahostsv6 "$1" | awk '$1 ~ /:/ && $1 !~ /^::ffff:/ { print $1; exit }')
    # Manche Mobilfunknetze bauen aus der IPv4-Adresse selbst eine für IPv6 (DNS64). Die Gegenstelle hat dann gar kein IPv6.
    [ -z "$v4" ] || case $v6 in *:$(echo "$v4" | awk -F. '{ printf "%x:%x", $1 * 256 + $2, $3 * 256 + $4 }')) v6= ;; esac
    case $v6 in
        100::f???:*)
            marke=$v6; v6=${v6#100::}; gport=$((0x${v6#*:})); zeichen=$((0x${v6%%:*})); v6=
            [ $((zeichen & 1)) = 0 ] || hat6=ja
            [ $((zeichen & 2)) = 0 ] && art=fest || art=wechselt ;;
        ?*) hat6=ja ;;
    esac
}

# Kommt WireGuard mit bloßem Anklopfen nicht durch, suchen beide Seiten gezielt: erst mit dem Port, den die andere mitgeteilt hat. Hilft das nicht oder
# ist er für jedes Ziel ein anderer, öffnet eine Seite viele Türen zugleich, und die andere klopft an viele. Schon nach wenigen Sekunden treffen
# sich zwei, so wie in einer Gruppe schnell zwei am selben Tag Geburtstag haben.
# Manche Mobilfunknetze nennen für beide Nachfragen denselben Port und nehmen für den PC dann doch einen anderen. Waren beide Seiten einmal
# mit dem Anfangen dran und es kam nichts, gilt er ab jetzt als einer, der wechselt. Hat auch die andere Seite keinen festen, hilft das nichts.
reicht_nicht() {
    [ -e "$suche" ] && awk -v t="$(date +%s)" '$5 == "festbleibt" && $4 >= 3 && t - $3 >= 80 { ja = 1 } $5 ~ /^fest(fest|wechselt)$/ { nein = 1 } END { exit !(ja && !nein) }' "$suche"
}

anfang() { echo "${ip4:-$(gemerkt ip4)}" | cut -d. -f1,2; }     # Mobilfunknetze geben oft Adressen mit demselben Anfang

suchen() {
    ich=$(gemerkt nat); [ -n "$(wert name)" ] && [ -n "$ich" ] && [ "$ich" != unklar ] || return 0
    # Kann der Anbieter den Port nicht mitteilen, weiß die andere Seite nichts davon.
    case $ich:$(wert url) in bleibt:*|*'{ip6}'*|*'{ips}'*) ;; *) return 0 ;; esac
    jetzt=$(date +%s); : > "$suche.neu"
    auftrag=$(gegen | while read -r s _w host port _ssh; do
        [ "$host" != - ] && [ "$(stille "$s")" -gt 55 ] || continue
        nachschlagen "$host"
        [ -n "$v4" ] || { notiz "kein Versuch, der Name führt zu keiner IPv4-Adresse"; continue; }
        [ "$v4" != "$(gemerkt ip4)" ] || { notiz "kein Versuch, beide im selben Netz"; continue; }
        [ -z "$hat6" ] || [ -z "$(gemerkt ip6)" ] || { notiz "kein Versuch, beide haben IPv6"; continue; }     # darüber geht es einfacher
        er=${art:-bleibt}; [ "$er$gport" != "fest$port" ] || er=bleibt
        du=${ich%-*}
        [ "$du$er" != wechseltwechselt ] || { notiz "kein Versuch, beide Netze ändern die Portnummern"; continue; }
        set -- $(awk -v s="$s" -v m="$v4-$marke-$ich" '$1 == s && $2 == m { print $3, $4 }' "$suche" 2>/dev/null)
        seit=${1:-}; mal=${2:-0}
        [ -n "$seit" ] && [ -z "$wach" ] && [ "$(awk -v s="$s" '$1 == s { print $3 }' "$horch")" -lt "$seit" ] || { seit=$jetzt; mal=0; }
        lang=$((jetzt - seit)); minute=$((jetzt / 60))
        # Zehn Minuten lang immer, dann seltener. Wer an fremde Türen klopft, gibt nach einer Stunde auf, bis sich drüben etwas tut.
        dran=ja
        case $lang:$du$er in
            ?:*|??:*|[1-5]??:*) ;;
            *wechselt*) [ $((minute % 10)) = 0 ] && { [ "$du" = wechselt ] || [ "$lang" -lt 3600 ]; } || dran= ;;
            *) [ $((minute % 2)) = 0 ] || dran= ;;
        esac
        [ -z "$dran" ] || mal=$((mal + 1))
        echo "$s $v4-$marke-$ich $seit $mal $du$er" >> "$suche.neu"
        [ -n "$dran" ] || continue
        [ "$er" != fest ] || port=$gport
        echo "$du $er $s $v4 $port"
    done)
    mv "$suche.neu" "$suche"
    [ -n "$auftrag" ] || return 0
    lage_schreiben      # Der Versuch dauert fast eine halbe Minute. FamilyTux zeigt ihn schon jetzt.
    treffer=$(echo "$auftrag" | python3 "$o/port.py" suchen "$(wert port)" "$(wg show "$k" public-key)" 2>> "$proto")
    tail -n 200 "$proto" > "$proto.neu" && chmod 644 "$proto.neu" && mv "$proto.neu" "$proto"
    [ -n "$treffer" ] || return 0
    echo "$treffer" | while read -r s ip port lokal; do
        if [ "$lokal" != 0 ]; then
            { grep -v "^$s " "$umweg" 2>/dev/null; echo "$s $ip $port $lokal"; } > "$umweg.neu"; mv "$umweg.neu" "$umweg"; umleiten
        fi
        wg set "$k" peer "$s" persistent-keepalive 0 endpoint "$ip:$port"
        wg set "$k" peer "$s" persistent-keepalive 25
    done
    # Wo der mitgeteilte Port einmal nicht reichte und viele zum Ziel führten, geht es beim nächsten Mal gleich so.
    [ ! -e "$hart" ] || { { cat "$o/wechselnetze" 2>/dev/null; anfang; } | sort -u > "$o/wechselnetze.neu"; mv "$o/wechselnetze.neu" "$o/wechselnetze"; }
    sleep 3; horchen; lage_schreiben    # damit FamilyTux es gleich merkt
}

# Was im Protokoll steht, darf jeder lesen: keine Adressen, keine Schlüssel. Dasselbe steht nicht zweimal hintereinander da.
notiz() {
    tail -n 1 "$proto" 2>/dev/null | grep -qF "$1" || echo "$(date +%T) $1" >> "$proto"
    chmod 644 "$proto"
}

protokoll() { echo "@@protokoll"; cat "$proto" 2>/dev/null; return 0; }

# WireGuard hat für alle Gegenstellen nur einen Port. Kam eine über einen anderen zustande, tauscht der Kernel ihn unterwegs aus.
umleiten() {
    nft delete table ip ${k}_port 2>/dev/null
    [ -s "$umweg" ] || { rm -f "$umweg"; return 0; }
    {
        echo "table ip ${k}_port {"
        echo "chain raus { type filter hook output priority -310; policy accept;"
        awk -v p="$(wert port)" '{ print "ip daddr " $2 " udp dport " $3 " udp sport " p " udp sport set " $4 }' "$umweg"
        echo "}"
        echo "chain rein { type filter hook prerouting priority -310; policy accept;"
        awk -v p="$(wert port)" '{ print "ip saddr " $2 " udp sport " $3 " udp dport " $4 " udp dport set " p }' "$umweg"
        echo "}"
        echo "}"
    } | nft -f -
}

umweg_weg() {
    grep -q "^$1 " "$umweg" 2>/dev/null || return 0
    grep -v "^$1 " "$umweg" > "$umweg.neu"; mv "$umweg.neu" "$umweg"; umleiten
}

gemerkt() { awk -v w="$1" '$1 == w { print $2; exit }' "$o/gemeldet" 2>/dev/null; }

merken() {  # Stand, IPv4, IPv6, wann zuletzt gemeldet
    m=$(gemerkt mal); [ "$1" = spaeter ] && m=$((${m:-0} + 1)) || m=0
    printf 'stand %s\nwann %s\nnetz %s\nip4 %s\nip6 %s\ngemeldet %s\nmal %s\nnat %s\neintrag %s\nzaehler %s\nohnemarke %s\n' \
        "$1" "$(date +%s)" "$netz" "$2" "$3" "$4" "$m" "$nat" "$eintrag" "$zaehler" "$ohnemarke" > "$o/gemeldet"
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
    nat=$(gemerkt nat); eintrag=$(gemerkt eintrag); zaehler=$(gemerkt zaehler); ohnemarke=$(gemerkt ohnemarke)
    [ -z "$wach" ] || [ "$(gemerkt stand)" != gut ] || warten=0
    [ "$netz" = "$(gemerkt netz)" ] && [ -z "$wach" ] || rm -f "$hart"
    case $nat in fest-*) [ ! -e "$hart" ] || warten=0 ;; esac
    [ "$netz" = "$(gemerkt netz)" ] && [ "$alter" -lt "$warten" ] && return 0
    ip4=$(curl -4 -fsS -m 8 https://checkipv4.dedyn.io 2>/dev/null | grep -xE '[0-9]{1,3}(\.[0-9]{1,3}){3}')
    ip6=$(curl -6 -fsS -m 8 https://checkipv6.dedyn.io 2>/dev/null | grep -xE '[0-9a-fA-F:]{3,39}')
    [ -n "$ip4$ip6" ] || { merken spaeter "$(gemerkt ip4)" "$(gemerkt ip6)" "$(gemerkt gemeldet)"; return 0; }
    # Welche Portnummer sieht das Internet? Gefragt wird nur, wenn gerade keine Verbindung steht.
    [ "$still" -le 55 ] && [ "$netz" = "$(gemerkt netz)" ] && [ -n "$nat" ] || nat=$([ -z "$ip4" ] || python3 "$o/port.py" port "$(wert port)" 2>/dev/null)
    case $nat in fest-*) if [ -e "$hart" ] || grep -qxF "$(anfang)" "$o/wechselnetze" 2>/dev/null; then nat=wechselt; fi ;; esac
    notiz "Port am Internet: $nat"
    [ -z "$wach" ] || zaehler=$(((${zaehler:-0} + 1) % 256))
    soll=$(eintragen)
    zuletzt=$(gemerkt gemeldet)
    if [ "$(gemerkt stand)" = gut ] && [ "$ip4,$soll" = "$(gemerkt ip4),$eintrag" ] && [ $(($(date +%s) - ${zuletzt:-0})) -lt 864000 ]; then
        merken gut "$ip4" "$ip6" "$zuletzt"; return 0
    fi
    absenden "$soll"
    # Nicht jeder Anbieter nimmt so eine Adresse. Dann geht es ohne sie weiter wie bisher.
    case $stand:$soll in abgelehnt:100::f*) ohnemarke=$(date +%s); soll=$ip6; absenden "$soll" ;; esac
    eintrag=$soll
    merken $stand "$ip4" "$ip6" "$(date +%s)"
}

absenden() {  # was als IPv6-Adresse eingetragen wird
    url=$(wert url | sed "s/{ip4}/$ip4/g; s/{ip6}/$1/g; s/{ip}/${ip4:-$1}/g; s/{ips}/$ip4${ip4:+${1:+,}}$1/g")
    # Name und Passwort kommen über die Eingabe. In der Liste der laufenden Programme könnte sie jeder lesen.
    antwort=$({ echo "url = \"$url\""; z=$(wert zugang); [ -z "$z" ] || echo "header = \"Authorization: Basic $z\""; } | curl -K - -sS -m 20 -A FamilyTux -w '\n%{http_code}' 2>/dev/null)
    stand=$(urteil "$(printf %s "$antwort" | tail -n 1)" "$(printf %s "$antwort" | sed '$d')")
}

# Ein leeres Feld hieße bei manchen Anbietern: Lass stehen, was da ist. Dann stünde dort weiter der Port vom letzten Netz. Ohne IPv6 kommt darum
# immer ein Hinweis hinein, auch wenn der Port einfach der eigene ist.
eintragen() {  # die echte IPv6-Adresse oder der Hinweis auf den Port
    case ${nat%-*} in fest|wechselt) ;; *) [ -z "$ip6" ] || { echo "$ip6"; return; } ;; esac
    [ -n "$ip4" ] && [ $(($(date +%s) - ${ohnemarke:-0})) -gt 86400 ] || { echo "$ip6"; return; }
    if [ -n "$ip6" ]; then      # Haben alle IPv6, geht es darüber. Wer sich noch nie gemeldet hat, zählt nicht.
        fehlt6=$(gegen | while read -r _s _w host _p _ssh; do nachschlagen "$host"; [ -z "$v4" ] || [ -n "$hat6" ] || echo ja; done)
        [ -n "$fehlt6" ] || { echo "$ip6"; return; }
    fi
    f=$((0xf000 + ${zaehler:-0} % 256 * 4)); [ -z "$ip6" ] || f=$((f + 1))
    case $nat in wechselt) f=$((f + 2)); q=1 ;; fest-*) q=${nat#fest-} ;; *) q=$(wert port) ;; esac
    printf '100::%x:%x\n' "$f" "$q"
}

# Wann hat sich wer zuletzt gemeldet, und wie viel lief hindurch? Mehr weiß der Tunnel nicht.
lage() {
    if ip link show "$k" >/dev/null 2>&1; then echo "@@tunnel an"; else echo "@@tunnel aus"; return 0; fi
    jetzt=$(date +%s)
    wg show "$k" dump | tail -n +2 | while IFS="$(printf '\t')" read -r s _psk _wo _ips zuletzt rein raus _rest; do
        [ "$zuletzt" = 0 ] && alter=- || alter=$((jetzt - zuletzt))
        # Beim direkten Weg zählt, wann wirklich zuletzt etwas ankam.
        if [ "$alter" != - ] && [ -n "$(wert name)" ] && [ -e "$horch" ]; then
            st=$(stille "$s"); [ "$st" -gt 1000000000 ] || alter=$st     # so groß: Beim letzten Nachsehen gab es noch keinen Handschlag
        fi
        echo "@@gegen $s $alter $rein $raus"
        # Seit wann gesucht wird, der wievielte Versuch es ist und auf welche Art
        [ "$(stille "$s")" -le 55 ] || awk -v s="$s" '$1 == s { print "@@suche", s, $3, $4, $5 }' "$suche" 2>/dev/null
    done
    [ -z "$(wert name)" ] || { echo "@@dns $(gemerkt stand)"; echo "@@nat $(gemerkt nat)"; }
}

weg() {
    systemctl disable --now familytux-tunnel-pflege.timer familytux-tunnel.service >/dev/null 2>&1
    [ -e "$o/angaben" ] && aus
    rm -f $dienste/familytux-tunnel.service $dienste/familytux-tunnel-pflege.service $dienste/familytux-tunnel-pflege.timer
    systemctl daemon-reload
    [ -e "$nm" ] && { rm -f "$nm"; nmcli general reload conf >/dev/null 2>&1; }
    rm -rf "$o" /run/familytux-tunnel.lage "$horch" "$suche" "$umweg" "$takt" "$hart" "$proto"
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
    abschied|abbauen|vorbereiten|einrichten|erneuern|an|aus|frisch|lage|protokoll|weg) "$1" ;;
    *) exit 2 ;;
esac
