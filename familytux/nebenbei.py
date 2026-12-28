"""Langsames in einem eigenen Thread erledigen, damit das Fenster nicht stehen bleibt."""
import threading

from gi.repository import GLib


def im_hintergrund(arbeit, fertig):
    """arbeit() im Thread, danach fertig(ergebnis, fehler) im Hauptprogramm."""
    def lauf():
        try:
            r, f = arbeit(), None
        except Exception as e:
            r, f = None, e
        GLib.idle_add(lambda: fertig(r, f) and False)
    threading.Thread(target=lauf, daemon=True).start()
