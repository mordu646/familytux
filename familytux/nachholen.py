"""Merkt sich PCs, deren Updates nachgeholt werden sollen, sobald sie wieder erreichbar sind."""
import json

from .pfade import SERVERLISTE

DATEI = SERVERLISTE.with_name("nachholen.json")


def _wer(server):
    return [server.adresse, server.port, server.benutzer]


class Nachholliste:
    def __init__(self, datei=DATEI):
        """datei=None: nur im Arbeitsspeicher, für die Demo"""
        self.datei, self.liste = datei, []
        try:
            roh = json.loads(datei.read_text()) if datei else []
            self.liste = [w for w in roh if isinstance(w, list) and len(w) == 3] if isinstance(roh, list) else []
        except (OSError, ValueError):
            pass

    def __contains__(self, server):
        return _wer(server) in self.liste

    def setzen(self, server, an):
        self.liste = [w for w in self.liste if w != _wer(server)] + ([_wer(server)] if an else [])
        self._speichern()

    def behalten(self, server):
        """Vergisst PCs, die nicht mehr in der Liste stehen."""
        gibt = [_wer(s) for s in server]
        if any(w not in gibt for w in self.liste):
            self.liste = [w for w in self.liste if w in gibt]
            self._speichern()

    def _speichern(self):
        if self.datei:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            neu = self.datei.with_suffix(".neu")
            neu.write_text(json.dumps(self.liste) + "\n")
            neu.replace(self.datei)
