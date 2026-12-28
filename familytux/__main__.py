import sys
from importlib.util import find_spec

from . import kind

# Läuft bei jeder Anmeldung und soll auf allen Konten außer dem des Kindes sofort wieder weg sein, darum noch ohne GTK.
if "--anmeldung" in sys.argv and not kind.warten():
    sys.exit(0)

# Auf einem betreuten PC gibt es nur das kleine Programm, siehe klientpaket.py.
if find_spec(f"{__package__}.app"):
    from .app import main
else:
    from .klient import main

sys.exit(main())
