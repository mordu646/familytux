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
    ANDERER: ("", "", ""),
}
# Was hinter einem kurzen Namen steht, solange niemand etwas anderes einträgt
ENDUNG = {"spdyn": "spdns.de", "dynv6": "dynv6.net", "duckdns": "duckdns.org", "ddnss": "ddnss.de"}
NAME = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]+")
API = "https://desec.io/api/v1/"


def vorlage(text):
    """Aus dem, was der Anbieter als Update-Adresse nennt: nur der Rechner, oder die ganze Zeile, auch so, wie sie für eine FritzBox gedacht ist."""
    t = text.strip()
    if re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}", t):
        t = f"https://{t}{DYNDNS2}"
    for alt, neu in (("<ipaddr>", "{ip4}"), ("<ip6addr>", "{ip6}"), ("<username>", "{nutzer}"), ("<passwd>", "{geheim}"), ("<pass>", "{geheim}"), ("<domain>", "{name}")):
        t = t.replace(alt, neu)
    if t.startswith("http://"):
        raise ValueError(tr("Die Update-Adresse muss mit https:// beginnen, sonst geht das Passwort offen durchs Netz."))
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+[!#-\[\]-~]*", t) or "{name}" not in t or not re.search(r"\{ip[46]?\}", t):
        raise ValueError(tr("Diese Update-Adresse versteht FamilyTux nicht. Es fehlt der Platz für den Namen {name} oder die Adresse {ip}."))
    return t


def aus_url(text, art):
    """Statt nur den Schlüssel darf man die ganze Update-URL einfügen, so wie es sie beim Anbieter zum Kopieren gibt.
    Liefert (Schlüssel, Endung des Namens darin). Ist es gar keine URL, kommt der Text unverändert zurück."""
    t = text.strip()
    if "{geheim}" not in ANBIETER[art][2] or not (re.match(r"https?://|[a-z0-9.-]+/|\??(key|token)=", t, re.I) or art == "ddnss" and "&" in t):
        return t, ""
    teile = {n.lower(): unquote(w) for n, w in re.findall(r"([A-Za-z]+)=([^&\s]*)", t)}
    geheim = teile.get("key") or teile.get("token") or ("" if re.search(r"[/?]|(^|&)(user|pwd)=", t) else t.partition("&")[0])
    if not geheim or "<" in geheim:
        raise ValueError(tr("In dieser Adresse steht kein Schlüssel. Kopier sie dort, wo „key=“ oder „token=“ darin vorkommt."))
    name = (teile.get("host") or teile.get("hostname") or teile.get("zone") or "").split(",")[0].strip(".").lower()
    return geheim, name.partition(".")[2] if NAME.fullmatch(name) else ""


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
    url = dns["url"]
    if "{geheim}" not in url:
        zugang = ["zugang " + b64encode(f"{nutzer}:{dns['geheim']}".encode()).decode()]
    else:
        zugang = []
    for platz, wert in (("{name}", name), ("{kurz}", name.split(".")[0]), ("{nutzer}", nutzer), ("{geheim}", dns["geheim"])):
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
                raise Fehler(tr("deSEC lässt FamilyTux hier nichts anlegen. Ist die Anmeldung in zwei Schritten an? Dann leg dort selbst ein Token an und wähl hier „Anderer Anbieter“ mit der Update-Adresse {}.").format("update.dedyn.io")) from None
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
