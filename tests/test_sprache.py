import ast
import re
import unittest
from pathlib import Path

from familytux import hilfe, i18n
from familytux.verbindung import Server, als_text, aus_text


class Sprache(unittest.TestCase):
    def texte(self):
        for f in Path(i18n.__file__).parent.glob("*.py"):
            for n in ast.walk(ast.parse(f.read_text())):
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr":
                    for c in ast.walk(n.args[0]):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str) and not isinstance(n.args[0], (ast.Subscript, ast.Name)):
                            yield f.name, c.value

    def test_alles_uebersetzt(self):
        fehlt = [t for t in self.texte() if t[1] not in i18n.EN]
        self.assertEqual(fehlt, [])

    def test_platzhalter_passen(self):
        for de, en in i18n.EN.items():
            self.assertEqual(len(re.findall(r"\{\}", de)), len(re.findall(r"\{\}", en)), de)

    def test_anleitung_gleich_lang(self):
        self.assertEqual(len(hilfe.DE), len(hilfe.EN))


class Import(unittest.TestCase):
    def test_hin_und_zurueck(self):
        liste = [Server("a", "10.0.0.1", "u", 2222), Server("ü", "host")]
        self.assertEqual(aus_text(als_text(liste)), liste)

    def test_fremdes_wird_abgelehnt(self):
        for t in ("", "5", "{}x", '[1]', '[{"name":"a"}]', '[{"name":"a","adresse":"-oProxyCommand=x"}]',
                  '[{"name":"a","adresse":"b","port":"22"}]', '[{"name":"a","adresse":5}]'):
            with self.assertRaises(ValueError, msg=t):
                aus_text(t)


if __name__ == "__main__":
    unittest.main()


class Zusammenspiel(unittest.TestCase):
    """Die Fenster laufen in den Tests nicht mit. Ein Name, den es im anderen Modul nicht mehr gibt, soll trotzdem auffallen."""
    def test_namen_aus_anderen_modulen_gibt_es(self):
        ordner = Path(i18n.__file__).parent
        baeume = {p.stem: ast.parse(p.read_text()) for p in ordner.glob("*.py")}
        kennt = {}
        for m, baum in baeume.items():
            kennt[m] = {n.id for n in ast.walk(baum) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | \
                {n.name for n in baum.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | \
                {a.asname or a.name for n in baum.body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        fehlt = []
        for m, baum in baeume.items():
            module = set()
            for n in ast.walk(baum):
                if isinstance(n, ast.ImportFrom) and n.level == 1 and n.module:
                    fehlt += [(m, n.module, a.name) for a in n.names if a.name not in kennt[n.module]]
                elif isinstance(n, ast.ImportFrom) and n.level == 1:
                    module |= {a.name for a in n.names if a.name in baeume}
            for n in ast.walk(baum):
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in module and n.attr not in kennt[n.value.id] | {"__file__"}:
                    fehlt.append((m, n.value.id, n.attr))
        self.assertEqual(fehlt, [])
