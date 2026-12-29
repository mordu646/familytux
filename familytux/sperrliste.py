"""Welche Webseiten und Programme für das Kind offen sind. Kein GTK, damit es sich testen lässt.

Gilt nur für Kinder unter 18, siehe gilt(). Durchgesetzt wird es vom Dienst auf dem PC des Kindes, siehe hearthguard/internal/agent/filter.go.
"""
import re
import unicodedata

from . import steuern

NICHT, NUR = "block", "allow"       # alles außer der Liste / nur die Liste

# Was zu einer Seite gehört, ohne dass man es ihr ansieht: (beim Sperren mitgesperrt, beim Erlauben zusätzlich offen)
VERWANDT = {
    "youtube.com": (("youtu.be", "youtube-nocookie.com", "youtubekids.com", "googlevideo.com"),
                    ("ytimg.com", "ggpht.com", "googleusercontent.com", "gstatic.com", "youtubei.googleapis.com", "accounts.google.com")),
    "tiktok.com": (("tiktokv.com", "tiktokcdn.com", "tiktokcdn-eu.com"), ("ttwstatic.com", "tiktokw.eu")),
    "instagram.com": (("cdninstagram.com",), ("fbcdn.net",)),
    "facebook.com": (("fb.com", "messenger.com"), ("fbcdn.net",)),
    "snapchat.com": (("snap.com",), ("sc-cdn.net",)),
    "x.com": (("twitter.com", "t.co"), ("twimg.com",)),
    "reddit.com": (("redd.it",), ("redditstatic.com", "redditmedia.com")),
    "discord.com": (("discord.gg", "discordapp.com"), ("discordapp.net", "discord.media")),
    "twitch.tv": (("ttvnw.net",), ("jtvnw.net", "twitchcdn.net", "twitchsvc.net")),
    "roblox.com": (("rbxcdn.com",), ()),
    "whatsapp.com": (("wa.me",), ("whatsapp.net",)),
    "wikipedia.org": ((), ("wikimedia.org",)),
    "wdrmaus.de": ((), ("wdr.de",)),
}
VORSCHLAG_NICHT = ("youtube.com", "tiktok.com", "instagram.com", "snapchat.com", "discord.com", "x.com", "reddit.com", "twitch.tv")
VORSCHLAG_NUR = {"de": ("wikipedia.org", "klexikon.zum.de", "blinde-kuh.de", "fragfinn.de", "wdrmaus.de", "kika.de"),
                 "en": ("wikipedia.org", "simple.wikipedia.org", "kiddle.co", "scratch.mit.edu", "pbskids.org", "khanacademy.org")}

# Kommt eins davon im Namen einer Seite vor, geht sie nicht auf. Kurze Wörter stecken oft in harmlosen Namen, darum fehlen sie hier.
WOERTER = ("porn", "xxx", "hentai", "xvideos", "xhamster", "xnxx", "redtube", "onlyfans", "chaturbate", "stripchat", "camgirl", "erotik")


def gilt(stufe):
    """Ab 18 gibt es keine Sperren, und ohne gewähltes Alter auch nicht."""
    return stufe in (steuern.KLEIN, steuern.TEENIE)


def adresse(eingabe):
    """Macht aus „https://www.YouTube.com/watch?v=1“ die Seite „youtube.com“. Leer, wenn es keine ist."""
    t = re.sub(r"^[a-z][a-z0-9+.-]*://", "", unicodedata.normalize("NFC", eingabe.strip().lower()))
    t = re.split(r"[/?#\\]", t, maxsplit=1)[0].rsplit("@", 1)[-1]
    t = re.sub(r":\d*$", "", t).removeprefix("*").strip(".")
    if t.startswith("www.") and t.count(".") > 1:
        t = t[4:]
    # So schreibt der Browser Umlaute in Adressen. „idna“ aus Python kennt nur den alten Weg, der aus ß ein ss macht.
    teile = [w if w.isascii() else "xn--" + w.encode("punycode").decode() for w in t.split(".")]
    gut = len(teile) > 1 and len(".".join(teile)) < 254 and all(re.fullmatch(r"[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?", w) for w in teile)
    return ".".join(teile) if gut and re.search(r"[a-z]", teile[-1]) else ""


def wort(eingabe):
    """Ein Schlagwort, wie es in Namen von Webseiten stehen kann. Leer, wenn es keins ist."""
    w = unicodedata.normalize("NFC", eingabe.strip().lower())
    for von, zu in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        w = w.replace(von, zu)
    return w if re.fullmatch(r"(?=.*[a-z])[a-z0-9-]{3,40}", w) else ""


def lesbar(seite):
    """Umlaute wieder als Umlaute"""
    def teil(w):
        try:
            return w[4:].encode().decode("punycode") if w.startswith("xn--") else w
        except UnicodeError:
            return w
    return ".".join(teil(w) for w in seite.split("."))


def darunter(name, seite):
    return name == seite or name.endswith("." + seite)


def _mit(seite, art):
    """Die Seite samt allem, was dazugehört"""
    return [seite, *(x for s, paar in VERWANDT.items() if darunter(seite, s) and (seite == s or art == NUR) for x in paar[0] + (paar[1] if art == NUR else ()))]


def eintrag(liste, name):
    """Der Eintrag der Sperrliste, wegen dem diese Adresse zu ist, sonst leer"""
    return next((e for e in liste if any(darunter(name, x) for x in _mit(e, NICHT))), "")


def kuerzer(name):
    """Was auf die Liste kommt, wenn jemand eine gesperrte Adresse freigibt"""
    return name.removeprefix("www.") if name.count(".") > 1 else name


def seiten(z):
    """Die Liste, die gerade gilt. Beide bleiben gemerkt, damit beim Umschalten nichts verloren geht."""
    return z.seiten_nur if z.seiten_art == NUR else z.seiten_nicht


def programm_offen(z, kennung):
    return (kennung in z.programme) == (z.programme_art == NUR)


def zu(z):
    """Kennungen der gerade gesperrten Programme"""
    return [k for k in {**z.programmnamen, **dict.fromkeys(z.programme)} if not programm_offen(z, k)]


def filter_fuer(z, stufe, name):
    """Was der Dienst bekommt, None = nichts ist gesperrt"""
    if not gilt(stufe):
        return None
    s = {"mode": z.seiten_art, "list": sorted({x for e in seiten(z) for x in _mit(e, z.seiten_art)})}
    p = {"mode": z.programme_art, "list": sorted(z.programme)}
    leer = {"mode": "", "list": []}
    s, p = (leer if not x["mode"] or x["mode"] == NICHT and not x["list"] else x for x in (s, p))
    if z.woerter:
        s = s | {"words": sorted(z.woerter), "except": sorted(z.woerter_aus)}
    return {"sites": s, "apps": p, "by": name} if s["mode"] or p["mode"] or z.woerter else None
