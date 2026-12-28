"""Einen PC per Code dazunehmen, die Seite des Adminplatzes. Wie das Gespräch abläuft, steht in angebot.py."""
import hmac
import json
import os
import re
import secrets
import socket
import subprocess
from pathlib import Path

from .angebot import BENUTZER, HOSTSCHLUESSEL, SCHLUESSEL, Fehler, _beweis, _json, _Leitung
from .i18n import tr
from .verbindung import Server


def koppeln(adresse, port, code, schluessel, name):
    """Der Adminplatz. Liefert die geprüften Angaben des betreuten PCs, dazu die Adresse, unter der er geantwortet hat."""
    try:
        s = socket.create_connection((adresse, port), 6)
    except OSError:
        raise Fehler(tr("Der andere PC antwortet nicht. Zeigt er den Code noch an, und sind beide im selben Netz?")) from None
    with s:
        l = _Leitung(s)
        try:
            gruss = l.zeile()
            eigener = secrets.token_bytes(16)
            zufall = bytes.fromhex(_json(gruss)["zufall"]) + eigener
            anfrage = json.dumps({"zufall": eigener.hex(), "schluessel": schluessel, "name": name}).encode()
            l.senden(anfrage)
            l.senden(_beweis(code, zufall, b"adminplatz", gruss, anfrage).encode())
            antwort = l.zeile(90)
            a = _json(antwort)
            if "fehler" in a:
                raise Fehler({"code": tr("Der Code stimmt nicht. Schau noch mal auf den anderen PC."),
                              "abgelaufen": tr("Der Code gilt nicht mehr. Lass dir am anderen PC einen neuen zeigen."),
                              }.get(a["fehler"]) or tr("Der andere PC konnte den Zugang nicht einrichten. Dort steht, warum."))
            if not hmac.compare_digest(_beweis(code, zufall, b"betreut", gruss, anfrage, antwort), l.zeile().decode("ascii")):
                raise Fehler(tr("Der andere PC kennt den Code nicht. Ich habe nichts eingetragen."))
            if not re.fullmatch(BENUTZER, a["benutzer"]) or not a["hostschluessel"] or type(a["ssh_port"]) is not int \
                    or not all(re.fullmatch(HOSTSCHLUESSEL, k) for k in a["hostschluessel"]):
                raise ValueError
            return a | {"adresse": s.getpeername()[0]}
        except (OSError, EOFError, ValueError, KeyError, TypeError):
            raise Fehler(tr("Der andere PC hat nicht richtig geantwortet.")) from None


def beste_adresse(name, ip):
    """Der Name im Heimnetz, wenn er zu dieser IP führt. Er bleibt gültig, wenn der Router eine neue IP vergibt."""
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*\.local", name or ""):
        try:
            if ip in {a[4][0] for a in socket.getaddrinfo(name, None, socket.AF_INET)}:
                return name
        except OSError:
            pass
    return ip


def bekannt_machen(adresse, port, hostschluessel, datei=None):
    """Trägt die geprüften Host-Schlüssel ein, damit SSH nicht mehr nachfragt. Alte Einträge der Adresse fallen weg."""
    datei = datei or Path.home() / ".ssh" / "known_hosts"
    datei.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    wer = adresse if port in (0, 22) else f"[{adresse}]:{port}"
    if datei.exists():
        subprocess.run(["ssh-keygen", "-R", wer, "-f", str(datei)], capture_output=True, stdin=subprocess.DEVNULL)
    alt = datei.read_text() if datei.exists() else ""
    with open(os.open(datei, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "w") as f:
        f.write(("\n" if alt and not alt.endswith("\n") else "") + "".join(f"{wer} {k}\n" for k in hostschluessel))


def eintragen(name, gruppe, host, a):
    """Macht aus den geprüften Angaben eines gekoppelten PCs einen Eintrag für die Übersicht."""
    adresse = beste_adresse(host, a["adresse"])
    bekannt_machen(adresse, a["ssh_port"], a["hostschluessel"])
    s = Server(name, adresse, a["benutzer"], 0 if a["ssh_port"] == 22 else a["ssh_port"], str(SCHLUESSEL), gruppe)
    s.pruefen()
    return s
