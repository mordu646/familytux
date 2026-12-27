<p align="center"><img src="data/bid.mordulab.FamilyTux.svg" width="112" alt="Symbol von FamilyTux"></p>

# FamilyTux

**FamilyTux** regelt die Bildschirmzeit der Kinder und pflegt die Linux-PCs der ganzen Familie, alles von einem Platz aus. Es ist eine GTK4/Libadwaita-App für GNOME und arbeitet über normales SSH.

FamilyTux selbst braucht auf den anderen PCs keinen Dienst. Nur wer Bildschirmzeit einrichtet, bekommt dort den Dienst von [Hearthguard](https://github.com/Woitzi/hearthguard) dazu.

🇬🇧 [English version](README.md)

![Alle PCs auf einen Blick](docs/screenshots/de/overview.png)

> **Prototyp.** Probier ihn zuerst an einem PC aus, auf den du verzichten kannst.

## Was es kann

- **Koppeln per Code:** Der andere PC zeigt einen Code, du tippst ihn ein, fertig. Ohne Terminal
- **Übersicht:** CPU, RAM, Speicher und Netz aller PCs, filterbar nach Gruppen
- **Updates:** dnf, apt und Flatpak, mit Vorschau, was sich ändert
- **Software:** der Store des PCs mit Symbolen, Bereichen, Altersangaben und Suche, aus Paketquellen und Flatpak
- **Aufräumen und Neustart:** sagt, wer gerade am Bildschirm sitzt, und warnt, wenn einem neuen Kernel der WLAN-Treiber fehlt
- **Mehrere PCs auf einmal:** erst einer, und wenn das klappt, der Rest
- **Bildschirmzeit für Kinder:** Tageslimit, erlaubte Uhrzeiten, Bonuszeit, sofort sperren und Not-Aus, über den Dienst [Hearthguard](https://github.com/Woitzi/hearthguard) von [Woitzi](https://github.com/Woitzi)
- **Blick auf den Bildschirm:** auf Knopfdruck, über SSH und ohne Zusatzdienst. GNOME zeigt am anderen PC immer ein oranges Zeichen
- **Sicherungen:** Ordner verschlüsselt in einen lokalen Ordner, zu OneDrive oder Google Drive

Unterstützt werden Fedora (dnf 5), Debian und Ubuntu. Atomare Systeme wie Silverblue werden vorerst nur angezeigt.

![Der Store eines PCs](docs/screenshots/de/software.png)

## Geplant

- Maus, Tastatur und Dateien über mehrere PCs mit [Tuxync](https://github.com/pacmanics/tuxync) von [pacmanics](https://github.com/pacmanics)

## Ausprobieren

```sh
sudo dnf install python3-gobject python3-cairo gobject-introspection gtk4 libadwaita
git clone https://github.com/mordu646/familytux && cd familytux
python3 -m familytux --demo   # vier erfundene PCs, nichts wird verbunden
./install.sh                  # nur für deinen Benutzer, entfernen mit ./uninstall.sh
```

Ein RPM für COPR ist vorbereitet (`familytux.spec`), aber noch nicht veröffentlicht.

## Einen PC eintragen

1. Auf dem anderen PC FamilyTux installieren, öffnen und auf **Diesen PC betreuen lassen** klicken. Er zeigt dir einen Code
2. In FamilyTux auf **+** klicken, den PC auswählen und den Code eintippen

![Der andere PC zeigt den Code](docs/screenshots/de/pairing.png)

Ist es ein Kinder-PC, fragt FamilyTux danach gleich weiter: Es legt auf Wunsch ein Konto ohne Administratorrechte an und richtet die Bildschirmzeit ein.

Beide PCs müssen im selben Netz sein. Der Code gilt zehn Minuten und nur einmal. Beide PCs prüfen damit gegenseitig, dass niemand dazwischensitzt, und tauschen dann nur öffentliche Schlüssel aus. Wie das geht, steht in [`koppeln.py`](familytux/koppeln.py).

Server und PCs mit eigenem SSH-Zugang gehen auch ohne Code:

1. Auf dem anderen PC: `sudo systemctl enable --now sshd`
2. Auf deinem: `ssh-copy-id BENUTZER@ADRESSE` (ohne Schlüssel vorher `ssh-keygen`)
3. In FamilyTux auf **+** klicken, **Ohne Code eintragen …** wählen und Name, Adresse und einen Benutzer mit Administratorrechten eintragen

Für Updates, Software und Neustart fragt FamilyTux einmal nach dem Passwort dieses Benutzers. Es bleibt im Arbeitsspeicher, bis du die App schließt, und steht nie in einer Befehlszeile. Alles, was auf den PCs ausgeführt wird, steht in [`skripte.py`](familytux/skripte.py).

## Bildschirmzeit

![Der Reiter Zeit mit einer Bitte um 15 Minuten](docs/screenshots/de/time.png)

Auf der Seite eines PCs im Reiter **Zeit** auf **Bildschirmzeit einrichten …** klicken und das Konto des Kindes wählen oder ein neues anlegen. Nur dafür kommt ein Dienst auf den PC: der Agent von Hearthguard, leicht erweitert und aus [`hearthguard/`](hearthguard/HERKUNFT.md) gebaut. Er zählt und sperrt auch, wenn dein Gerät aus ist. Administratoren sperrt er nie, und ohne ein zweites Konto mit Administratorrechten richtet er sich nicht ein. Der Not-Aus geht auch am PC selbst.

Ist FamilyTux auch dort installiert, sieht das Kind nach dem Anmelden seine Restzeit und kann per Knopf um 15 Minuten mehr bitten. Du antwortest mit Ja oder Nein, direkt aus der Benachrichtigung. Anschauen: `python3 -m familytux --demo --kind`.

<img src="docs/screenshots/de/child.png" width="300" alt="Das Fenster auf dem PC des Kindes mit der Restzeit">

## Blick auf den Bildschirm

![Der Bildschirm des Kinder-PCs in der Demo](docs/screenshots/de/view.png)

Auf der Seite eines PCs links auf das Auge klicken. Du siehst den Bildschirm, solange das Fenster offen ist, steuern kannst du ihn nicht. FamilyTux benutzt dafür die Bildschirmfreigabe von GNOME: Oben rechts leuchtet am anderen PC das orange Zeichen, und ein Klick darauf beendet den Blick. Was dort läuft, steht in [`blick_helfer.py`](familytux/blick_helfer.py). Der andere PC braucht GNOME, Fedora Workstation bringt alles Nötige mit.

## Widmung

Für **[pacmanics](https://github.com/pacmanics)** und [Tuxync](https://github.com/pacmanics/tuxync), das den Funken gezündet hat, und für **[Woitzi](https://github.com/Woitzi)** und [Hearthguard](https://github.com/Woitzi/hearthguard), das zeigt, wie Kinderschutz unter Linux geht. Danke, dass ihr euren Code teilt.

## Lizenz

[GPL-3.0](LICENSE). FamilyTux ist aus [Kleeblatt](https://github.com/mordu646/kleeblatt) entstanden ([MIT](LICENSES/Kleeblatt-MIT.txt)).
