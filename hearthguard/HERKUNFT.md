# Hearthguard-Agent

Dieser Ordner enthält den Dienst aus [Hearthguard](https://github.com/Woitzi/hearthguard) von [Woitzi](https://github.com/Woitzi),
Version 0.9.0, Commit `bc993c1`, unter der GPL-3.0 (siehe `LICENSE`). Danke dafür!

Für FamilyTux geändert (28.12.2026, Version `0.9.0-familytux.2`):

- `internal/agent/session.go` ist neu: ein zweiter Anschluss nur für das Konto des Kindes. Darüber sieht es seine Restzeit und kann um mehr bitten, sonst nichts
- Die Nachrichten zwischen Hauptgerät und Dienst kennen dafür die Frage (`ask`) und die Antwort (`answer_ask`), ältere Fassungen ignorieren sie
- `internal/agent/pin.go` ist neu: Eltern können am PC des Kindes mit einer PIN um 15 Minuten verlängern, auch ohne das Hauptgerät. Der Dienst kennt nur den gesalzenen Prüfwert

Übernommen sind nur der Dienst für den betreuten PC (`cmd/hearthguard-agent`) und die Pakete, die er braucht. Die Hauptanwendung fehlt hier.
Weggelassen ist auch `internal/i18n/i18n_test.go`: Der Test zählt die Texte des ganzen Projekts und passt nicht zu einem Ausschnitt.
