"""Läuft auf dem angerufenen PC in der Sitzung des angemeldeten Benutzers und öffnet dort das Fenster für den Anruf.

Der Adminplatz startet das über SSH. Bild, Ton und Zeichen gehen über Standardeingabe und Standardausgabe.
"""
import glob
import os
import pwd
import subprocess
import sys

BRAUCHT = ("WAYLAND_DISPLAY", "DISPLAY", "XAUTHORITY", "LANG", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "XDG_DATA_DIRS")


def umgebung(text, vorhanden):
    """Was die Sitzung am Bildschirm für neue Fenster vorgibt. vorhanden: Wayland-Anschlüsse, falls die Sitzung nichts verrät"""
    u = dict(z.split("=", 1) for z in text.splitlines() if z.partition("=")[0] in BRAUCHT and "=" in z)
    if "WAYLAND_DISPLAY" not in u and vorhanden:
        u["WAYLAND_DISPLAY"] = sorted(vorhanden)[0]
    return u


def sprache():
    """Für den Fall, dass die Sitzung ihre Sprache nicht verrät"""
    try:
        with open("/etc/locale.conf") as f:
            return next((z.strip().split("=", 1)[1].strip('"') for z in f if z.startswith("LANG=")), "")
    except OSError:
        return ""


def main():
    # Nichts außer dem Anruf darf auf die Leitung, auch keine Warnung von GTK.
    aus = os.fdopen(os.dup(1), "wb", buffering=0)
    os.dup2(2, 1)
    ein = os.fdopen(os.dup(0), "rb")
    os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
    r = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True)
    da = [os.path.basename(p) for p in glob.glob(os.environ["XDG_RUNTIME_DIR"] + "/wayland-*") if not p.endswith(".lock")]
    heim = pwd.getpwuid(os.getuid()).pw_dir      # Von sudo kommt noch der Ordner von root mit.
    for k in ("LC_ALL", "LC_MESSAGES", "LANGUAGE"):       # FamilyTux fragt PCs auf Englisch ab, das Fenster spricht die Sprache des Kindes.
        os.environ.pop(k, None)
    os.environ |= {"LANG": sprache()} | umgebung(r.stdout, da) | {"HOME": heim}
    os.chdir(heim)
    from . import anruf
    try:
        from .anruffenster import angerufen
    except (ImportError, ValueError, RuntimeError):
        aus.write(anruf.zeichen("fenster"))
        return
    angerufen(ein, aus, *sys.argv[1:4])
