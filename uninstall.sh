#!/usr/bin/bash
# Entfernt FamilyTux. Die Geräteliste in ~/.config/familytux bleibt liegen.
set -euo pipefail
daten="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -f -- "$daten"/familytux/familytux/*.py "$daten/familytux/familytux/einrichten.sh" "$daten/familytux/familytux/fernsitzung.sh" "$daten"/familytux/bau/hearthguard-agent-* \
    "$daten"/familytux/data/bid.mordulab.* "$daten/familytux/LICENSES/Kleeblatt-MIT.txt" "$daten/familytux/LICENSE" "$daten"/familytux/familytux/__pycache__/*.pyc
rmdir -- "$daten/familytux/familytux/__pycache__" "$daten/familytux/familytux" "$daten/familytux/bau" "$daten/familytux/data" "$daten/familytux/LICENSES" "$daten/familytux" 2>/dev/null || true
rm -f -- "$daten/icons/hicolor/scalable/apps/bid.mordulab.FamilyTux.svg" \
    "$daten/applications/bid.mordulab.FamilyTux.desktop" "$HOME/.local/bin/familytux"
[ ! -d "$daten/icons/hicolor" ] || touch "$daten/icons/hicolor"
echo "Entfernt."
