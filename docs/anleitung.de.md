# Anleitung für den Einstieg

🇬🇧 [English version](guide.md) · [Zurück zur Übersicht](../README.de.md)

Diese Anleitung setzt nichts voraus. Du brauchst etwa eine halbe Stunde und beide PCs im selben WLAN oder Netzwerk.

## Welcher PC ist welcher?

| | Dein PC | Der andere PC |
|---|---|---|
| Wer sitzt davor? | du | zum Beispiel dein Kind oder deine Oma |
| Was macht FamilyTux dort? | Es ist die Schaltzentrale: Von hier aus kümmerst du dich. | Fast nichts. Dort liegt nur ein kleines eigenes Programm: ein helles Fenster mit Erklärungen, dem Kind auch seine Restzeit. |
| Welcher Knopf ist der richtige? | **PC hinzufügen** | **Koppeln** |

Auf beiden PCs läuft Fedora Workstation. Auf beiden brauchst du das Passwort eines Kontos mit Administratorrechten. Das ist meist das Konto, das beim Einrichten von Fedora angelegt wurde.

## 1. FamilyTux auf deinem PC installieren

Das machst du nur auf **deinem** PC. Den anderen versorgt FamilyTux selbst, auch bei jeder neuen Version.

Öffne die App **Terminal**. Dort tippst du Befehle ein und schickst sie mit der Eingabetaste ab. Mit <kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>V</kbd> fügst du sie ein.

Wenn nach dem Passwort gefragt wird, siehst du beim Tippen nichts, auch keine Punkte. Das ist normal.

**Du hast eine Datei bekommen, die mit `.rpm` endet?** Speichere sie im Ordner Downloads. Dann:

```bash
sudo dnf install ~/Downloads/familytux-*.rpm
```

Kommt „Datei oder Verzeichnis nicht gefunden“, liegt sie woanders. Dieser Befehl sucht sie und zeigt dir den Ort:

```bash
find ~ -name "familytux-*.rpm"
```

Setze den angezeigten Ort hinter `sudo dnf install` ein.

**Du hast keine Datei?** Dann nimm die vier Zeilen unter [Installieren](../README.de.md#installation).

Danach öffnest du **FamilyTux** über das App-Menü (Taste mit dem Logo drücken und „FamilyTux“ tippen).

## 2. Den anderen PC einladen

Das geht auch, während der andere PC noch Updates installiert. Die Einladung gilt sieben Tage.

1. Klick auf deinem PC auf **PC hinzufügen** und dann auf **Neuen PC einladen …**.
2. **Name:** Denk dir einen aus, zum Beispiel „Kinder-PC“. Er muss nicht so lauten wie das Gerät selbst und steht nur in deiner Liste.
3. **Gruppe:** Lass sie leer. Du brauchst sie erst, wenn du viele PCs hast und nach ihnen filtern willst.
4. Klick auf **Datei speichern …** und bring die Datei auf den anderen PC, zum Beispiel mit einem USB-Stick.

Beim ersten Mal fragt Fedora vielleicht nach deinem Passwort, weil noch ein Werkzeug fehlt, das die Datei baut.

## 3. Am anderen PC koppeln

Nimm die Datei aus Schritt 2, nicht die von deinem eigenen PC. Öffnest du sie versehentlich auf deinem PC, sagt Fedora, dass sie sich nicht mit FamilyTux verträgt, und es passiert nichts.

1. Doppelklick auf die Datei und auf **Installieren** klicken. Öffnet sich nichts, hilft das Terminal: `sudo dnf install`, ein Leerzeichen, dann die Datei mit der Maus ins Terminal ziehen und die Eingabetaste drücken.
2. FamilyTux öffnen und auf **Koppeln …** klicken. Das Passwort ist das eines Administrators an **diesem** PC.
3. Beide PCs zeigen jetzt eine Zahl. Ist es dieselbe, klickst du auf **deinem** PC auf **Ja, koppeln**. Ist sie verschieden, klick auf Nein.

FamilyTux muss dabei auf beiden PCs offen sein.

## 4. Bildschirmzeit für ein Kind

Nach dem Koppeln fragt FamilyTux, ob es ein Kinder-PC ist. Bei **Ja, einrichten** geht es um das Konto **des Kindes**, nicht um deins:

- **Hat das Kind schon ein eigenes Konto?** Dann wähl es aus.
- **Hat es noch keins?** Wähl **Neues Konto anlegen** und gib den Namen des Kindes und ein neues Passwort ein. Damit meldet sich das Kind künftig an.

Dein eigenes Konto auf diesem PC bleibt, wie es ist. Es hat nie eine Zeitgrenze.

Danach zeigt dir FamilyTux, was das Kind noch nicht hat: Programme, die nur für dein Konto installiert sind, und Spiele wie Prism Launcher oder Steam. Hak an, was es bekommen soll. Anmeldungen kommen nur mit, wenn du das eigens einschaltest, denn dann spielt das Kind mit **deinem** Konto. Später findest du das im Reiter **Zeit** unter **Programme und Spiele fürs Kind …**.

Am Anfang sind 90 Minuten am Tag erlaubt. Das änderst du im Reiter **Zeit**. Dort legst du auch eine **PIN** fest, mit der ein Elternteil direkt am PC des Kindes um 15 Minuten verlängern kann.

## 5. Was das Kind sieht

Nach dem Anmelden öffnet sich ein kleines helles Fenster mit der Restzeit und Antworten auf die wichtigsten Fragen.

- **Noch 15 Minuten bitte** schickt dir eine Frage. Du antwortest auf deinem PC mit Ja oder Nein, FamilyTux muss dafür offen sein.
- Fünf Minuten und eine Minute vor dem Ende kommt eine Warnung. Mit PIN bleiben danach noch zwei Minuten, um sie einzugeben.
- Schaust du mit dem Auge auf den Bildschirm, leuchtet dort oben rechts ein oranges Zeichen. Erklär es dem Kind einmal.
- **Eltern anrufen** klingelt bei dir.

## 6. Helfen und anrufen

Klick in der Übersicht auf den PC. Links stehen dann drei Knöpfe, die du dafür brauchst:

- **Auge:** Du siehst den Bildschirm des anderen PCs. Klickst du oben im Fenster auf **Steuern**, bewegst du dort auch die Maus und tippst. Am anderen PC steht dann groß, dass er ferngesteuert wird, und mit **Beenden** kann man es dort sofort stoppen. Mit **Nur ansehen** gibst du Maus und Tastatur wieder frei.
- **Telefonhörer:** Am anderen PC klingelt es. Erst wenn dort jemand auf **Annehmen** klickt, gehen auf beiden Seiten Kamera und Mikrofon an. Mit dem roten Hörer legst du auf, danach ist beides wieder aus.
- **Terminal:** Das Fenster sieht aus wie das Terminal deines eigenen PCs, aber alles darin passiert auf dem **anderen**. Das steht auch in der ersten Zeile. Mit `exit` gehst du wieder. Für den Alltag brauchst du es nicht.

## Wenn etwas nicht klappt

| Was du siehst | Was hilft |
|---|---|
| Der andere PC wird nicht gefunden | Sind beide im selben Netz, und ist FamilyTux auf beiden offen? Ein Gäste-WLAN trennt Geräte voneinander. |
| Das Kind hat keine Zeitgrenze | Ist es mit **seinem** Konto angemeldet? Hat das Konto Administratorrechte, gilt keine Regel. |
| Nach einem Update von FamilyTux fehlt am anderen PC etwas Neues | Lass FamilyTux auf deinem PC ein paar Minuten offen, während der andere an ist. Es bringt ihn von selbst auf Stand, dort musst du nichts tun. |
| Beim Blick kommt kein Bild | Am anderen PC muss jemand angemeldet sein. Den Anmeldebildschirm und die Bildschirmsperre gibt GNOME nicht weiter. Updates, Neustart und Bildschirmzeit gehen trotzdem. Steht eine Meldung im Fenster, schick sie als [Issue](https://github.com/mordu646/familytux/issues). |
| Beim Anruf fehlt Bild oder Ton | Hat der PC eine Kamera und ein Mikrofon, die auch in anderen Programmen gehen? Bei manchen MacBooks fehlt Linux dafür der Treiber. Der Anruf geht dann trotzdem, nur ohne das fehlende Stück. |
| Beim Steuern fehlen Buchstaben wie ü | Der andere PC ist auf eine Tastatur eingestellt, die sie nicht hat. Stell dort unter Einstellungen, Tastatur, „Deutsch“ ein. |
| Du kommst an nichts mehr heran | Am PC des Kindes gibt es im App-Menü den Not-Aus von **Hearthguard**. Er hebt mit dem Passwort eines Administrators alle Sperren auf. |

## Wieder loswerden

1. Auf deinem PC die Seite des anderen PCs öffnen und links auf den Papierkorb klicken (oder im Reiter **Zeit** ganz unten auf **Diesen PC ganz entkoppeln …**), dann auf **Entkoppeln**. Der andere PC muss dafür an sein. FamilyTux räumt dort alles weg, was es mitgebracht hat: die Bildschirmzeit mit allen Sperren, sein Programm, sein Konto und seinen Schlüssel. War der Fernzugang (SSH) vorher aus, ist er danach wieder aus.
2. Am Ende steht da, was entfernt wurde und was blieb. Das Konto und die Dateien des Kindes bleiben, außer du setzt vor dem Entkoppeln den Haken zum Löschen. Das lässt sich nicht rückgängig machen.
3. Willst du FamilyTux ganz loswerden, danach auf deinem PC: `sudo dnf remove familytux`

**Nur für den Notfall**, wenn dein PC weg ist oder das Entkoppeln nicht geht: Diese Befehle räumen am **anderen** PC von Hand auf. Meldet einer, dass es etwas nicht gibt, ist das in Ordnung. Die letzte Zeile lässt du weg, wenn du SSH dort selbst benutzt.

```bash
sudo hearthguard-agent uninstall
sudo dnf remove familytux familytux-client
sudo rm -f /etc/sudoers.d/familytux-konto
sudo rm -rf /etc/familytux
sudo sed -i '/^# FamilyTux Anfang/,/^# FamilyTux Ende/d' /etc/pam.d/sshd
sudo userdel -f -r familytux
sudo systemctl disable --now sshd
```
