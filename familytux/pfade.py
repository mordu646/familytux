import os
from pathlib import Path

ORDNER = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "familytux"
SERVERLISTE = ORDNER / "server.json"
EINSTELLUNGEN = ORDNER / "einstellungen.json"
ARCHIV = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "familytux" / "verlauf.db"
PROTOKOLL = ARCHIV.with_name("protokoll.db")
SICHERUNG = SERVERLISTE.with_name("sicherung.json")
RCLONE_CONF = SERVERLISTE.with_name("rclone.conf")
ZWISCHENLAGER = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "familytux"
