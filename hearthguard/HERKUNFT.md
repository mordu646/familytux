# Hearthguard-Agent

Dieser Ordner enthält den Dienst aus [Hearthguard](https://github.com/Woitzi/hearthguard) von [Woitzi](https://github.com/Woitzi),
Version 0.9.0, Commit `bc993c1`, unter der GPL-3.0 (siehe `LICENSE`). Danke dafür!

Übernommen sind nur der Dienst für den betreuten PC (`cmd/hearthguard-agent`) und die Pakete, die er braucht. Die Hauptanwendung fehlt hier.
Weggelassen ist auch `internal/i18n/i18n_test.go`: Der Test zählt die Texte des ganzen Projekts und passt nicht zu einem Ausschnitt.
