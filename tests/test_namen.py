"""Ohne GTK lassen sich die Fenster hier nicht öffnen. Ein Tippfehler im Namen einer Methode fiele sonst erst beim Klick auf:
Bis 0.18.0 blieb "Jetzt sichern" genau deshalb stehen."""
import ast
import unittest
from pathlib import Path

import familytux


class Namen(unittest.TestCase):
    def test_eigene_namen_gibt_es(self):
        da, benutzt = set(), {}
        for f in Path(familytux.__file__).parent.glob("*.py"):
            for n in ast.walk(ast.parse(f.read_text())):
                if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                    da.add(n.name)
                elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    da.add(n.id)
                elif isinstance(n, ast.Attribute):
                    if isinstance(n.ctx, ast.Store):
                        da.add(n.attr)
                    elif n.attr.startswith("_") and not n.attr.startswith("__"):
                        benutzt.setdefault(n.attr, f"{f.name}:{n.lineno}")
        self.assertEqual({k: wo for k, wo in benutzt.items() if k not in da and k != "_exit"}, {})
