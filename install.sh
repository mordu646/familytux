#!/usr/bin/bash
# FamilyTux nur für den eigenen Benutzer installieren, ohne sudo. Entfernen: ./uninstall.sh
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
python3 -c 'import gi; gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1"); from gi.repository import Adw; import cairo' 2>/dev/null || {
    echo "Es fehlt etwas. Bitte ausführen: sudo dnf install python3-gobject python3-cairo gobject-introspection gtk4 libadwaita"; exit 1; }
daten="${XDG_DATA_HOME:-$HOME/.local/share}"
install -d "$daten/familytux/familytux" "$HOME/.local/bin"
install -m 644 familytux/*.py "$daten/familytux/familytux/"
install -m 755 familytux/einrichten.sh familytux/passphrase.sh "$daten/familytux/familytux/"
install -m 644 familytux/fernsitzung.sh "$daten/familytux/familytux/"
# Daraus baut FamilyTux die Installationsdatei für einen eingeladenen PC.
install -d "$daten/familytux/data" "$daten/familytux/LICENSES"
install -m 644 data/bid.mordulab.* "$daten/familytux/data/"
install -m 644 LICENSES/*.txt "$daten/familytux/LICENSES/"
install -m 644 LICENSE "$daten/familytux/"
# Der Dienst für die Bildschirmzeit. Ohne Go geht alles außer dem Einrichten eines Kinder-PCs.
if command -v go >/dev/null; then
    for arch in amd64 arm64; do (cd hearthguard && CGO_ENABLED=0 GOARCH=$arch go build -trimpath -ldflags "-s -w" -o "$daten/familytux/bau/hearthguard-agent-$arch" ./cmd/hearthguard-agent); done
else
    echo "Hinweis: Für die Bildschirmzeit fehlt Go (sudo dnf install golang), danach ./install.sh noch einmal ausführen."
fi
install -Dm 644 data/bid.mordulab.FamilyTux.svg "$daten/icons/hicolor/scalable/apps/bid.mordulab.FamilyTux.svg"
# Ohne neuen Zeitstempel bemerkt die laufende GNOME-Sitzung das Symbol nicht und zeigt einen Platzhalter.
touch "$daten/icons/hicolor"
install -d "$daten/applications"
sed "s|^Exec=.*|Exec=$HOME/.local/bin/familytux|" data/bid.mordulab.FamilyTux.desktop > "$daten/applications/bid.mordulab.FamilyTux.desktop"
printf '#!/bin/sh\nPYTHONPATH="%s" exec python3 -m familytux "$@"\n' "$daten/familytux" > "$HOME/.local/bin/familytux"
chmod 755 "$HOME/.local/bin/familytux"
echo "Fertig. FamilyTux steht jetzt in der App-Übersicht. Zum Ausprobieren ohne andere PCs: familytux --demo"
