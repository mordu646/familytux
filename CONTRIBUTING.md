# Contributing

🇩🇪 [Deutsch](#mithelfen)

Thanks for wanting to help with FamilyTux! English and German are both fine.

- **Found a bug or have an idea?** Open an [issue](https://github.com/mordu646/familytux/issues/new/choose). The form asks for everything I need.
- **Security problem?** Please report it privately, see [SECURITY.md](SECURITY.md).
- **Want to change something?** Small fixes can go straight into a pull request. For anything bigger, please open an issue first, so you don't work for nothing.

## Pull requests

- One topic per pull request, with a sentence on what changes and why.
- Try it without other PCs: `python3 -m familytux --demo`. Run `LANG=de_DE.UTF-8 python3 -m unittest discover -s tests` before you open a pull request; GitHub runs it too. For changes in `hearthguard/`, also run `go test ./...` there. Interface texts are German in the code and need an English translation in `familytux/i18n.py`; a test checks that none is missing.
- `hearthguard/` is a slightly changed copy of the service by Woitzi ([what differs](hearthguard/HERKUNFT.md)). Improvements that are not specific to FamilyTux are better offered to [Hearthguard](https://github.com/Woitzi/hearthguard) itself.
- If the usage changes, update both `README.md` and `README.de.md`.
- If users will notice the change, add a line under "Unreleased" at the top of [CHANGELOG.md](CHANGELOG.md). Create that section if it is missing.

Your contribution is published under the license of this project ([GPL-3.0](LICENSE)).

## Mithelfen

Schön, dass du bei FamilyTux mithelfen willst! Deutsch und Englisch sind beide in Ordnung.

- **Fehler gefunden oder eine Idee?** Öffne ein [Issue](https://github.com/mordu646/familytux/issues/new/choose). Das Formular fragt alles Nötige ab.
- **Sicherheitslücke?** Bitte vertraulich melden, siehe [SECURITY.md](SECURITY.md).
- **Du willst etwas ändern?** Kleine Korrekturen gern direkt als Pull Request. Bei Größerem bitte zuerst ein Issue öffnen, damit du dir keine Arbeit umsonst machst.

### Pull Requests

- Ein Thema pro Pull Request, mit einem Satz dazu, was sich ändert und warum.
- Ohne andere PCs ausprobieren: `python3 -m familytux --demo`. Vor einem Pull Request bitte `LANG=de_DE.UTF-8 python3 -m unittest discover -s tests` ausführen, GitHub macht das ebenfalls. Bei Änderungen in `hearthguard/` dort auch `go test ./...`. Texte der Oberfläche stehen auf Deutsch im Code und brauchen eine englische Übersetzung in `familytux/i18n.py`. Ein Test prüft, dass keine fehlt.
- `hearthguard/` ist eine leicht geänderte Kopie des Dienstes von Woitzi ([was anders ist](hearthguard/HERKUNFT.md)). Verbesserungen, die nicht nur FamilyTux betreffen, bietest du besser direkt [Hearthguard](https://github.com/Woitzi/hearthguard) an.
- Ändert sich die Bedienung, bitte `README.md` und `README.de.md` anpassen.
- Merken Nutzer etwas von der Änderung, bitte oben in [CHANGELOG.md](CHANGELOG.md) eine Zeile unter „Unreleased“ ergänzen. Fehlt der Abschnitt, leg ihn an.

Dein Beitrag erscheint unter der Lizenz dieses Projekts ([GPL-3.0](LICENSE)).
