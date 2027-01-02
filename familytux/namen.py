"""Die Namen, unter denen sich die Geräte beim direkten Weg im Internet finden. Ohne GTK.

Kein Anbieter ist vorgegeben: Jeder taugt, der sich über eine Adresse im Netz auffrischen lässt. Das Auffrischen selbst macht tunnel.sh auf jedem
Gerät. Bei deSEC legt FamilyTux auch Name und Token an, das Konto dort braucht einen Menschen.
"""
import json
import re
import secrets
import urllib.error
import urllib.request
from base64 import b64encode
from urllib.parse import quote, unquote, urlencode

from .i18n import tr
from .verbindung import Fehler

DESEC, ANDERER = "desec", "anderer"
DYNDNS2 = "/nic/update?hostname={name}&myip={ip}"
# Art: (Name, Seite zum Anlegen, Adresse zum Auffrischen)
ANBIETER = {
    DESEC: ("deSEC", "https://desec.io/signup", "https://update.dedyn.io/?hostname={name}&myipv4={ip4}&myipv6={ip6}"),
    "spdyn": ("spDYN (Securepoint)", "https://www.spdyn.de/", "https://update.spdyn.de" + DYNDNS2),
    "dynv6": ("dynv6", "https://dynv6.com/", "https://dynv6.com/api/update?zone={name}&token={geheim}&ipv4={ip4}&ipv6={ip6}"),
    "duckdns": ("DuckDNS", "https://www.duckdns.org/", "https://www.duckdns.org/update?domains={kurz}&token={geheim}&ip={ip4}&ipv6={ip6}"),
    "ddnss": ("DDNSS.de", "https://ddnss.de/register", "https://ddnss.de/upd.php?key={geheim}&host={name}&ip={ip4}&ip6={ip6}"),
    "ipv64": ("IPv64.net", "https://ipv64.net/account", "https://ipv64.net/nic/update?key={geheim}&domain={name}&ip={ip4}&ip6={ip6}"),
    "strato": ("STRATO", "", "https://dyndns.strato.com/nic/update?hostname={name}&myip={ips}"),
    ANDERER: ("", "", ""),
}
# Was hinter einem kurzen Namen steht, solange niemand etwas anderes einträgt
ENDUNG = {"spdyn": "spdns.de", "dynv6": "dynv6.net", "duckdns": "duckdns.org", "ddnss": "ddnss.de", "ipv64": "ipv64.net"}
RECHNER = {"spdyn": "spdyn.de", "dynv6": "dynv6.com", "duckdns": "duckdns.org", "ddnss": "ddnss.de", "ipv64": "ipv64.net", "strato": "dyndns.strato.com"}
JE_NAME = ("spdyn",)        # Hier gehört zu jedem Namen ein eigenes Token
NAME = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]+")
API = "https://desec.io/api/v1/"


# So heißen die Teile einer Update-URL bei den verschiedenen Anbietern, links Platzhalter einer FritzBox und von OPNsense
PLATZ = {"<ipaddr>": "{ip4}", "__MYIP__": "{ip4}", "<ip6addr>": "{ip6}", "<username>": "{nutzer}", "<passwd>": "{geheim}", "<pass>": "{geheim}", "<domain>": "{name}"}
TEILE = {"geheim": ("key", "token", "password", "passwort", "passwd", "pass", "pwd"), "nutzer": ("user", "username"), "name": ("host", "hostname", "domain", "domains", "zone"),
         "ip4": ("ip", "ip4", "ipv4", "myip", "myipv4"), "ip6": ("ip6", "ipv6", "myip6", "myipv6")}


def _teil(n):
    return next((t for t, namen in TEILE.items() if n.lower() in namen), "")


def ist_url(text):
    return bool(re.search(r"https?://|(^|[?&\s])(key|token|domains?|host|hostname|user)=[^&\s]+(&|$)", text.strip(), re.I))


def einlesen(text, art=ANDERER):
    """Was es beim Anbieter zum Kopieren gibt, mit echten Werten darin oder mit den Platzhaltern für eine FritzBox, und auch als ganzer curl-Befehl.
    Liefert {"art", "url", "nutzer", "geheim", "endung"}. Unbekannt oder nicht darin: leer. art: gilt, wenn kein Rechner dabeisteht."""
    t = text.strip().replace("&amp;", "&")
    if re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}", t):       # nur der Rechner
        t = f"https://{t}{DYNDNS2}"
    m = re.search(r"https?://[^\s\"']+", t, re.I)
    t = m[0] if m else t.lstrip("?&")
    r = {"art": art, "url": "", "nutzer": "", "geheim": "", "endung": ""}
    for alt, neu in PLATZ.items():
        t = t.replace(alt, neu)
    m = re.match(r"https?://(?:([^/@?]*)@)?([A-Za-z0-9.-]+(?::\d+)?)([^?]*)\??(.*)", t, re.I)
    wer, rechner, pfad, frage = m.groups() if m else ("", "", "", t)
    rechner = rechner.lower()
    if wer:                                                     # https://benutzer:passwort@…
        n, _, g = wer.partition(":")
        r |= {k: unquote(w) for k, w in (("nutzer", n), ("geheim", g)) if "{" not in w}
    r["art"] = next((a for a, ende in RECHNER.items() if rechner == ende or rechner.endswith("." + ende)), ANDERER if rechner else art)
    if r["art"] == "duckdns" and (w := re.fullmatch(r"/update/([^/]+)/([^/]+)(/.*)?", pfad)):
        r["geheim"] = w[2]
    neu = []
    if not rechner and "=" not in frage.split("&")[0]:          # nur das Stück hinter „key=“, mit etwas dahinter
        r["geheim"], _, frage = frage.partition("&")
    for paar in filter(None, frage.split("&")):
        n, gleich, w = paar.partition("=")
        teil = _teil(n) if gleich else ""
        if "<" in w:                                            # Platzhalter, die es hier nicht braucht, zum Beispiel <ip6lanprefix>
            continue
        if teil in ("geheim", "nutzer") and w and "{" not in w:
            r[teil], w = unquote(w), f"{{{teil}}}"
        elif teil == "name" and w and "{" not in w:
            erster = unquote(w).split(",")[0].strip(".").lower()
            r["endung"] = erster.partition(".")[2] if NAME.fullmatch(erster) else ""
            w = "{name}"
        elif teil in ("ip4", "ip6") and "{" not in w:
            w = f"{{{teil}}}"
        neu.append(n + gleich + w)
    if r["art"] != ANDERER or not rechner:
        return r
    if rechner == "update.dedyn.io":
        return r | {"url": ANBIETER[DESEC][2]}
    url = f"https://{rechner}{pfad}?{'&'.join(neu)}"            # auch wenn der Anbieter noch http nennt, das Passwort soll nicht offen durchs Netz
    if "{ip" not in url and pfad.endswith("/nic/update"):
        url += "&myip={ip}"
    url = url.replace("{ip4},{ip6}", "{ips}")
    if "{ip6}" not in url:
        url = url.replace("{ip4}", "{ip}")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+[!#-\[\]-~]*", url):
        raise ValueError(tr("Diese Update-URL versteht FamilyTux nicht. Kopier sie so, wie dein Anbieter sie nennt, am besten die für eine FritzBox."))
    if "{name}" not in url:
        raise ValueError(tr("In dieser Update-URL kommt kein Name vor. FamilyTux braucht eine, mit der sich jedes Gerät einzeln melden kann."))
    return r | {"url": url}


def voll(name, endung):
    """„papa“ reicht, die Endung kommt von hier. Mit einem Punkt darin gilt der Name so, wie er dasteht. Leer bleibt leer."""
    n, e = name.strip().strip(".").lower(), endung.strip().strip(".").lower()
    if not n:
        return ""
    if "." not in n:
        if not e:
            raise ValueError(tr("Für „{}“ fehlt noch die Endung, zum Beispiel example.org.").format(n))
        n += "." + e
    if not NAME.fullmatch(n):
        raise ValueError(tr("„{}“ geht als Name im Internet nicht. Erlaubt sind Buchstaben ohne Umlaute, Ziffern und Bindestriche.").format(n))
    return n


def angaben(dns, name):
    """Die Zeilen für tunnel.sh. Übrig bleiben darin nur die Plätze für die Adressen, die das Gerät selbst einsetzt."""
    nutzer = dns["nutzer"] or name      # bei Anbietern mit einem Token je Name ist der Name der Benutzer
    url, geheim = dns["url"], dns.get("je", {}).get(name) or dns["geheim"]
    if geheim and ("{geheim}" not in url or dns["nutzer"]):
        zugang = ["zugang " + b64encode(f"{nutzer}:{geheim}".encode()).decode()]
    else:
        zugang = []
    for platz, wert in (("{name}", name), ("{kurz}", name.split(".")[0]), ("{nutzer}", nutzer), ("{geheim}", geheim)):
        url = url.replace(platz, quote(wert, safe=""))
    return [f"name {name}", f"url {url}", *zugang]


# --- deSEC ---
def _frage(weg, token="", daten=None, art=None):
    kopf = {"Content-Type": "application/json", "User-Agent": "FamilyTux"} | ({"Authorization": f"Token {token}"} if token else {})
    f = urllib.request.Request(API + weg, None if daten is None else json.dumps(daten).encode(), kopf, method=art)
    with urllib.request.urlopen(f, timeout=25) as a:
        t = a.read()
    return json.loads(t) if t else None


def desec(mail, passwort):
    """Meldet sich einmal an und legt an, was fehlt. Liefert den Namen der Domain und ein Token, das nur deren Adressen ändern darf."""
    an = ""
    try:
        try:
            an = _frage("auth/login/", daten={"email": mail, "password": passwort})["token"]
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403):
                raise Fehler(tr("deSEC nimmt diese Anmeldung nicht an. Stimmen E-Mail und Passwort, und hast du den Link aus der Mail von deSEC geöffnet?")) from None
            raise
        try:
            da = [d["name"] for d in _frage("domains/", an)]
            domain = next((d for d in da if d.endswith(".dedyn.io")), "")
            if not domain:
                try:
                    domain = _frage("domains/", an, {"name": f"ft-{secrets.token_hex(5)}.dedyn.io"})["name"]
                except urllib.error.HTTPError as e:
                    if not da or e.code not in (400, 403):
                        raise
                    domain = da[0]
            token = _frage("auth/tokens/", an, {"name": "FamilyTux"})
            regeln = f"auth/tokens/{token['id']}/policies/rrsets/"
            _frage(regeln, an, {"domain": None, "subname": None, "type": None, "perm_write": False})
            for art in ("A", "AAAA"):
                _frage(regeln, an, {"domain": domain, "subname": None, "type": art, "perm_write": True})
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise Fehler(tr("deSEC lässt FamilyTux hier nichts anlegen. Ist die Anmeldung in zwei Schritten an? Dann leg dort selbst ein Token an und wähl hier „Anderer Anbieter“ mit der Update-URL {}.").format("update.dedyn.io")) from None
            raise
        return domain, token["token"]
    except (OSError, ValueError, KeyError, TypeError) as e:       # HTTPError und URLError gehören zu OSError
        raise Fehler(tr("deSEC antwortet gerade nicht wie erwartet. Versuch es in ein paar Minuten noch einmal.") + f" ({getattr(e, 'code', type(e).__name__)})") from None
    finally:
        _abmelden(an)


def _abmelden(token):
    """Macht ein Token bei deSEC ungültig."""
    try:
        if token:
            _frage("auth/logout/", token, {})
    except (OSError, ValueError):
        pass


def vergessen(dns, bleiben=()):
    """Räumt bei deSEC auf, was dieser Tunnel angelegt hat. Anderswo bleiben die Namen, die hat jemand von Hand angelegt."""
    if dns.get("art") != DESEC:
        return
    namen, token = sorted(set(dns["namen"].values()) - set(bleiben)), dns["geheim"]
    try:
        f = urllib.request.Request("https://update.dedyn.io/?" + urlencode({"hostname": ",".join(namen), "myipv4": "", "myipv6": ""}),
                                   headers={"Authorization": f"Token {token}", "User-Agent": "FamilyTux"})
        if namen:
            urllib.request.urlopen(f, timeout=25).close()
    except (OSError, ValueError):
        pass
    _abmelden(token)
