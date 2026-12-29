"""Nachrichten von diesem PC an den, der ihn betreut: um Hilfe rufen, eine Datei schicken oder um eine bitten. Kein GTK, damit es sich testen lässt.

Jede Nachricht ist ein Ordner im eigenen Konto und wartet dort, bis der Adminplatz sie über SSH findet (skripte.post_warten) und
antwortet (datei_helfer.py). So geht nichts verloren, wenn sein PC gerade aus ist, und kein anderes Konto kann mitlesen.
"""
import json
import os
import re
import shutil
import time

HILFE, DATEI, BITTE = "hilfe", "datei", "bitte"
HOECHSTENS = 10         # so viele dürfen gleichzeitig warten
TEXT = 500
RESERVE = 200 << 20


class Voll(Exception):
    """Es warten schon zu viele Nachrichten, oder auf der Festplatte ist kein Platz"""


def ordner():
    return os.path.expanduser("~/.local/state/familytux/post")


def schreiben(art, text="", datei=None):
    """Legt eine Nachricht ab. datei: Pfad, davon wird eine Kopie mitgeschickt"""
    o = ordner()
    os.makedirs(o, mode=0o700, exist_ok=True)
    if sum(not b["antwort"] for b in briefe()) >= HOECHSTENS:
        raise Voll
    if datei and shutil.disk_usage(o).free < os.path.getsize(datei) + RESERVE:
        raise Voll
    nummer = time.time_ns() // 1_000_000
    while os.path.exists(os.path.join(o, str(nummer))):     # zwei im selben Augenblick
        nummer += 1
    nummer = str(nummer)
    ort = os.path.join(o, nummer)
    os.mkdir(ort, 0o700)
    try:
        b = {"art": art, "text": text.strip()[:TEXT]}
        if datei:
            b["name"] = re.sub(r"[\x00-\x1f\x7f]", "_", os.path.basename(datei)).lstrip(".") or "Datei"
            if b["name"] in ("brief.json", "antwort.json", "brief.neu", "antwort.neu"):
                b["name"] = "_" + b["name"]
            shutil.copyfile(datei, os.path.join(ort, b["name"]))
        with open(os.path.join(ort, "brief.neu"), "w") as f:
            json.dump(b, f)
        os.replace(os.path.join(ort, "brief.neu"), os.path.join(ort, "brief.json"))     # erst jetzt ist sie fertig und wird gefunden
    except BaseException:
        shutil.rmtree(ort, ignore_errors=True)
        raise
    return nummer


def _lesen(pfad):
    try:
        with open(pfad) as f:
            w = json.load(f)
        return w if isinstance(w, dict) else {}
    except (OSError, ValueError):
        return {}


def briefe():
    """Alle eigenen Nachrichten, die neueste zuerst: {"id", "art", "text", "name", "antwort": {} oder {"ja", "name"}}"""
    aus = []
    try:
        namen = sorted((n for n in os.listdir(ordner()) if n.isdecimal()), key=int, reverse=True)
    except OSError:
        return []
    for n in namen:
        b = _lesen(os.path.join(ordner(), n, "brief.json"))
        if b:
            aus.append({"text": "", "name": ""} | b | {"id": n, "antwort": _lesen(os.path.join(ordner(), n, "antwort.json"))})
    return aus


def weg(nummer):
    """Zurücknehmen oder nach der Antwort wegräumen"""
    if str(nummer).isdecimal():
        shutil.rmtree(os.path.join(ordner(), str(nummer)), ignore_errors=True)
