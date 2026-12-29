#!/bin/sh
# ssh-add und ssh-keygen rufen das auf, wenn sie eine Passphrase brauchen. FamilyTux gibt sie über die Standardeingabe weiter,
# so steht sie nie in einer Befehlszeile oder Umgebung, die andere Konten sehen könnten.
IFS= read -r p || exit 1
printf '%s\n' "$p"
