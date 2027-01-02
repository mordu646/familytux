# Hearthguard-Agent

Dieser Ordner enthält den Dienst aus [Hearthguard](https://github.com/Woitzi/hearthguard) von [Woitzi](https://github.com/Woitzi),
Version 0.9.0, Commit `bc993c1`, unter der GPL-3.0 (siehe `LICENSE`). Danke dafür!

Für FamilyTux geändert (02.01.2027, Version `0.9.0-familytux.7`):

- `internal/agent/session.go` ist neu: ein zweiter Anschluss nur für das Konto des Kindes. Darüber sieht es seine Restzeit und kann um mehr bitten, sonst nichts
- Die Nachrichten zwischen Hauptgerät und Dienst kennen dafür die Frage (`ask`) und die Antwort (`answer_ask`), ältere Fassungen ignorieren sie
- `internal/agent/pin.go` ist neu: Eltern können am PC des Kindes mit einer PIN um 15 Minuten verlängern, auch ohne das Hauptgerät. Der Dienst kennt nur den gesalzenen Prüfwert
- `internal/agent/wait.go` ist neu: Mit `wait` und `rev` antwortet der Dienst erst, wenn sich etwas geändert hat. So kommen Fragen und Änderungen sofort an. Außerdem prüft er genau dann wieder, wenn die Zeit abläuft
- `internal/agent/lockdown.go`: GNOME darf beim abgeriegelten Konto die eigene Kindersicherung lesen. Ohne Antwort blendet es alle Programme aus
- `internal/agent/system.go`: Bleibt eine Sitzung nach dem Abmelden länger als acht Sekunden offen, werden ihre Programme beendet
- `internal/agent/call.go` ist neu: Das Kind kann beim Hauptgerät klingeln. Der Dienst gibt nur weiter, dass es klingelt und wie die Antwort lautet, Bild und Ton laufen nie darüber
- `internal/agent/filter.go`, `sites.go` und `apps.go` sind neu: Webseiten und Programme, die im Konto des Kindes nicht offen sind. Die Verbindungen dieses Kontos gehen über den Dienst, er liest nur den Namen der Seite und entschlüsselt nichts. Gemeldet wird nur, was gesperrt war
- Hinweise am PC des Kindes tragen den Namen FamilyTux
- `internal/agent/detour.go` ist neu: Der Dienst merkt, wenn ein VPN an ist oder das Kind Tor benutzt, und sagt es dem Hauptgerät. Er verhindert es nicht. Den Tunnel, über den FamilyTux den PC von unterwegs erreicht, zählt er nicht mit
- `internal/agent/sites.go` und `filter.go`: Webseiten lassen sich auch über ein Wort in ihrem Namen sperren, und jeder Versuch zählt, damit das Hauptgerät bei mehreren Bescheid geben kann

Übernommen sind nur der Dienst für den betreuten PC (`cmd/hearthguard-agent`) und die Pakete, die er braucht. Die Hauptanwendung fehlt hier.
Weggelassen ist auch `internal/i18n/i18n_test.go`: Der Test zählt die Texte des ganzen Projekts und passt nicht zu einem Ausschnitt.
