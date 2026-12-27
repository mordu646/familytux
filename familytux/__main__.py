import sys

from . import kind

# Läuft bei jeder Anmeldung und soll auf allen Konten außer dem des Kindes sofort wieder weg sein, darum noch ohne GTK.
if "--anmeldung" in sys.argv and not kind.warten():
    sys.exit(0)

from .app import main  # noqa: E402

sys.exit(main())
