"""Das kleine Programm auf einem betreuten PC. Der Adminplatz (app.py) baut darauf auf."""
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

from . import APP_ID, __version__, kind  # noqa: E402
from .bausteine import CSS  # noqa: E402
from .betreutfenster import Betreutfenster  # noqa: E402
from .kindfenster import Kindfenster  # noqa: E402


class Klient(Adw.Application):
    def __init__(self, demo=False, fuer_kind=False):
        super().__init__(application_id=APP_ID + (".Demo" if demo else ""), flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.demo, self.fuer_kind = demo, fuer_kind

    def do_startup(self):
        Adw.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        # Aus dem Quellordner gestartet ist das Symbol noch nicht im System.
        Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(Path(__file__).resolve().parent.parent / "data"))
        Gtk.Window.set_default_icon_name(APP_ID)

    def do_activate(self):
        (next(iter(self.get_windows()), None) or self._fenster()).present()

    def _fenster(self):
        return Kindfenster(self, self.demo) if self.fuer_kind else Betreutfenster(self, self.demo)


def starten(art):
    demo = "--demo" in sys.argv
    if "--version" in sys.argv:
        print(__version__)
        return 0
    # Auf dem Konto des Kindes ist FamilyTux nur die Anzeige der Restzeit.
    fuer_kind = "--kind" in sys.argv or not demo and kind.zugang()
    return art(demo, fuer_kind).run([a for a in sys.argv if a not in ("--demo", "--kind", "--betreut", "--anmeldung")])


def main():
    return starten(Klient)
