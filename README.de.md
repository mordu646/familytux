<p align="center"><img src="data/bid.mordulab.FamilyTux.svg" width="112" alt="Symbol von FamilyTux"></p>

# FamilyTux

**FamilyTux** regelt die Bildschirmzeit der Kinder und pflegt die Linux-PCs der ganzen Familie, alles von einem Platz aus. Es ist eine GTK4/Libadwaita-App für GNOME und arbeitet über normales SSH.

FamilyTux selbst braucht auf den anderen PCs keinen Dienst. Nur wer Bildschirmzeit einrichtet, bekommt dort den Dienst von [Hearthguard](https://github.com/Woitzi/hearthguard) dazu.

🇬🇧 [English version](README.md) · 🧭 [Schritt für Schritt für den Einstieg](docs/anleitung.de.md) · 📖 [Wiki](https://wiki.mordulab.bid)

[![Geschrieben in: Python + Go](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/python-go-de.svg)](https://github.com/mordu646/familytux)
[![Lizenz: GPL-3.0](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/gpl-3.0-only-de.svg)](LICENSE)
[![Buy Me a Coffee: mordu](https://raw.githubusercontent.com/mordu646/mordu646/main/assets/badges/buy-me-a-coffee.svg)](https://buymeacoffee.com/mordu)

![Alle PCs auf einen Blick](docs/screenshots/de/overview.png)

> **Gut zu wissen:** Probier FamilyTux zuerst an einem PC aus, auf den du verzichten kannst.
> Wer deinen SSH-Schlüssel und dein Passwort hat, hat die PCs in der Hand. Lies bitte den Abschnitt [Sicherheit](#sicherheit).

## Installation

> **Zum ersten Mal dabei?** Die [Anleitung für den Einstieg](docs/anleitung.de.md) führt dich mit Bildern Schritt für Schritt durch alles, ganz ohne Vorkenntnisse.

Für Fedora 45, nur auf **deinem** PC:

```bash
sudo dnf copr enable mordu/familytux
sudo dnf install familytux
```

Öffne danach **FamilyTux** im App-Menü. Neue Versionen kommen mit den normalen Updates, und die anderen PCs bringt FamilyTux selbst auf Stand. Das Paket liegt auf [COPR](https://copr.fedorainfracloud.org/coprs/mordu/familytux/), dem Ort für Zusatzpakete bei Fedora.

**Aus dem Quelltext**, für andere Systeme mit GTK 4 und Libadwaita ab 1.8. Unter Fedora:

```bash
sudo dnf install git golang python3-gobject python3-cairo gobject-introspection gtk4 libadwaita openssh-clients
git clone https://github.com/mordu646/familytux.git
cd familytux
./install.sh
```

Das Skript legt die App in `~/.local` ab, ohne `sudo`.

- **Go** (`golang`) brauchst du nur, um Bildschirmzeit einzurichten. Alles andere geht auch ohne.
- **Für Sicherungen** brauchst du zusätzlich `gnupg2`.
- **Zum Aktualisieren** im geklonten Ordner `git pull` und danach wieder `./install.sh` ausführen.

Für Sicherungen in die Cloud kommt in beiden Fällen `rclone` dazu. **Nur anschauen?** `familytux --demo` startet eine Demo mit vier erfundenen PCs, ohne Verbindung.

## Was es kann

- **Koppeln ohne Terminal:** mit einer Installationsdatei für den anderen PC oder mit einem kurzen Code
- **Übersicht:** CPU, RAM, Speicher und Netz aller PCs, filterbar nach Gruppen
- **Updates:** dnf, apt und Flatpak, mit Vorschau, was sich ändert. Suchen, Installieren und Aufräumen lassen sich einreihen und starten von selbst
- **Software:** der Store des PCs mit Symbolen, Bereichen, Altersangaben und Suche, aus Paketquellen und Flatpak
- **Aufräumen und Neustart:** sagt, wer gerade am Bildschirm sitzt, und warnt, wenn einem neuen Kernel der WLAN-Treiber fehlt
- **Ein ruhiges Fenster am anderen PC:** klein und hell, mit Erklärungen statt der ganzen App
- **Mehrere PCs auf einmal:** erst einer, und wenn das klappt, der Rest
- **Bildschirmzeit für Kinder:** Tageslimit, erlaubte Uhrzeiten, Bonuszeit, Verlängern per PIN, sofort sperren und Not-Aus, über den Dienst [Hearthguard](https://github.com/Woitzi/hearthguard) von [Woitzi](https://github.com/Woitzi)
- **Webseiten und Programme sperren:** alles außer deiner Liste oder nur deine Liste, auf Wunsch auch jede Seite mit einem Schlagwort im Namen. Nur für Kinder unter 18. Am anderen PC steht freundlich, wen man fragen kann, und du gibst mit einem Klick frei. [Was sich umgehen lässt](docs/anleitung.de.md#webseiten-und-programme-sperren), steht offen in der Anleitung
- **Bescheid, wenn etwas auffällt:** mehrmals etwas Gesperrtes oder eine falsche PIN, ein VPN, Tor oder abgeschalteter Schutz. Texte und Tasten liest FamilyTux nie, und das Kind sieht in seinem Fenster, was gemeldet wird
- **„Ich brauche Hilfe“:** Am anderen PC sagt ein Knopf Bescheid, auch ohne Worte und immer ohne Bild vom Bildschirm
- **Protokoll:** wer wann um Hilfe, eine Datei oder mehr Zeit gebeten hat, was geschickt wurde und was auffiel, für alle PCs oder einen, auch als Tabelle. Aufgehoben werden nur die Einträge, nicht die Dateien
- **Blick auf den Bildschirm:** auf Knopfdruck, auf Wunsch mit Maus und Tastatur, über SSH und ohne Zusatzdienst. Am anderen PC ist das immer zu sehen. Ob man das Steuern dort ablehnen kann, richtet sich nach einer Altersstufe
- **Dateien und Ordner:** ins Fenster mit dem Bildschirm ziehen, und sie landen dort in den Downloads, oder welche von dort holen. Auch die Zwischenablage geht auf Knopfdruck hin und her. Von dort aus geht es auch: „Papa, kannst du das ausdrucken?“ oder „Kannst du mir die Fotos schicken?“
- **Namen, die passen:** Du wählst, wer den PC benutzt und wie du dort heißt, und auf dem Knopf steht „Papa anrufen“ oder „Enkel anrufen“
- **Videoanruf:** in beide Richtungen, direkt zwischen den PCs, im Vollbild und unübersehbar. Kamera und Mikrofon gehen erst an, wenn jemand annimmt, und ob sich ein Anruf ablehnen lässt, richtet sich nach derselben Altersstufe
- **Sicherungen:** Dokumente, Bilder und andere Ordner jedes Kontos, ausgewählt per Haken und verschlüsselt in einen lokalen Ordner, zu OneDrive oder Google Drive. Zurück kommt auf Wunsch nur, was fehlt
- **Umziehen auf einen neuen PC:** FamilyTux sichert sich mit einem Klick selbst, samt PCs, Regeln und Schlüssel. Auf dem neuen PC geht es weiter, ohne neu zu koppeln. [So geht es](docs/anleitung.de.md#9-familytux-auf-einen-neuen-pc-mitnehmen)
- **Von unterwegs:** Erreiche deine PCs auch aus einem fremden Netz, durch einen verschlüsselten Tunnel über deinen eigenen kleinen Server. Hindurch geht nur FamilyTux. [So geht es](docs/anleitung.de.md#von-unterwegs)
- **Zugang absichern:** eine Passphrase für deinen Schlüssel und je PC ein Schalter, der die Anmeldung per Passwort über das Netz abstellt. [So geht es](docs/anleitung.de.md#10-den-zugang-besser-schützen)

Unterstützt werden Fedora (dnf 5), Debian und Ubuntu. Atomare Systeme wie Silverblue werden vorerst nur angezeigt. Auf echten Geräten erprobt ist bisher nur Fedora Workstation 45 mit GNOME, mehr dazu unter [Grenzen je nach Zielsystem](docs/anleitung.de.md#grenzen-je-nach-zielsystem).

![Der Store eines PCs](docs/screenshots/de/software.png)

## Einen PC eintragen

Am einfachsten geht es mit einer Installationsdatei für genau einen PC. Der PC, der sie macht, und der andere brauchen dafür Fedora:

1. In FamilyTux auf **+** klicken, dann auf **Neuen PC einladen …**, und die Installationsdatei speichern, zum Beispiel auf einem USB-Stick
2. Auf dem anderen PC per Doppelklick installieren, FamilyTux öffnen und auf **Koppeln** klicken
3. Beide PCs zeigen eine Zahl. Ist es dieselbe, bestätige sie auf deinem

![Einen PC einladen: Name eingeben, Datei speichern und die nächsten Schritte](docs/screenshots/de/invite.png)

Die Datei gilt sieben Tage und nur einmal, ein Geheimnis steht nicht darin. FamilyTux muss dabei auf beiden PCs offen sein.

Du installierst FamilyTux nur auf **deinem** PC. Die Datei bringt auf den anderen ein eigenes kleines Programm (`familytux-client`): Restzeit, Koppeln und Anruf, sonst nichts. Unter Fedora hält FamilyTux es von deinem PC aus auf Stand.

Ist FamilyTux auf dem anderen PC schon installiert, geht es auch per Code:

1. Auf dem anderen PC FamilyTux öffnen und auf **Diesen PC betreuen lassen** klicken. Er zeigt dir einen Code
2. In FamilyTux auf **+** klicken, den PC auswählen und den Code eintippen

![Der andere PC zeigt den Code](docs/screenshots/de/pairing.png)

Danach fragt FamilyTux, wer den PC benutzt und wie du dort heißt. Ist es ein Kind, geht es gleich weiter: Es legt auf Wunsch ein Konto ohne Administratorrechte an und richtet die Bildschirmzeit ein.

Beide PCs müssen im selben Netz sein. Der Code gilt zehn Minuten und nur einmal. Beide PCs prüfen damit gegenseitig, dass niemand dazwischensitzt, und tauschen dann nur öffentliche Schlüssel aus. Wie das geht, steht in [`koppeln.py`](familytux/koppeln.py).

Server und PCs mit eigenem SSH-Zugang gehen auch ohne Code:

1. Auf dem anderen PC: `sudo systemctl enable --now sshd`
2. Auf deinem: `ssh-copy-id BENUTZER@ADRESSE` (ohne Schlüssel vorher `ssh-keygen`)
3. In FamilyTux auf **+** klicken, **Ohne Code eintragen …** wählen und Name, Adresse und einen Benutzer mit Administratorrechten eintragen

Auf diesen PCs fragt FamilyTux für Updates, Software und Neustart einmal nach dem Passwort dieses Benutzers. Es bleibt im Arbeitsspeicher, bis du die App schließt, und steht nie in einer Befehlszeile. Alles, was auf den PCs ausgeführt wird, steht in [`skripte.py`](familytux/skripte.py).

## Bildschirmzeit

![Der Reiter Regeln mit einer Bitte um 15 Minuten](docs/screenshots/de/time.png)

Auf der Seite eines PCs im Reiter **Regeln** auf **Bildschirmzeit einrichten …** klicken und das Konto des Kindes wählen, nicht deins, oder ein neues anlegen. Danach fragt FamilyTux, welche Programme und Spiele das Kind von einem anderen Konto bekommen soll. Anmeldungen kommen nur mit, wenn du das einschaltest. Nur dafür kommt ein Dienst auf den PC: der Agent von Hearthguard, leicht erweitert und aus [`hearthguard/`](hearthguard/HERKUNFT.md) gebaut. Er zählt und sperrt auch, wenn dein Gerät aus ist. Administratoren sperrt er nie, und ohne ein zweites Konto mit Administratorrechten richtet er sich nicht ein. Der Not-Aus geht auch am PC selbst.

Das Kind sieht nach dem Anmelden seine Restzeit (unter Fedora) und kann per Knopf um 15 Minuten mehr bitten. Du antwortest mit Ja oder Nein, direkt aus der Benachrichtigung. Bist du unterwegs, kann ein Elternteil dort per PIN um 15 Minuten verlängern, auch wenn dein Gerät aus ist. Die PIN legst du vorher im Reiter **Regeln** fest. Anschauen: `familytux --demo --kind`.

<img src="docs/screenshots/de/child.png" width="300" alt="Das Fenster auf dem PC des Kindes mit der Restzeit">

## Blick auf den Bildschirm

![Der Bildschirm des Kinder-PCs in der Demo](docs/screenshots/de/view.png)

Auf der Seite eines PCs links auf das Auge klicken. Du siehst den Bildschirm, solange das Fenster offen ist. FamilyTux benutzt dafür die Bildschirmfreigabe von GNOME: Oben rechts leuchtet am anderen PC das orange Zeichen, und ein Klick darauf beendet den Blick. Ist gerade niemand angemeldet, wartet das Fenster und beginnt von selbst, sobald sich dort jemand anmeldet. Was dort läuft, steht in [`blick_helfer.py`](familytux/blick_helfer.py). Der andere PC braucht GNOME, Fedora Workstation bringt alles Nötige mit.

Mit **Steuern** oben im Fenster übernimmst du Maus und Tastatur. Beim Einrichten wählst du, wer den anderen PC benutzt, und das entscheidet, ob man dort ablehnen kann: unter 12 nicht, von 12 bis 17 zweimal am Tag und beim dritten Mal geht es trotzdem, ab 18 gilt ein Nein. Am anderen PC steht in einfachen Worten, welche Regel gilt, und die Stufe änderst du später im Reiter **Regeln** oder mit dem Knopf in diesem Fenster. Hinweis: Das orange Zeichen von GNOME lässt die andere Seite immer beenden, du kannst aber einfach neu starten.

**Dateien und Zwischenablage:** Zieh Dateien oder ganze Ordner in dieses Fenster oder klick auf den Knopf dafür. Sie landen in den Downloads des Kontos, das dort angemeldet ist, und gehören ihm. Der Knopf daneben holt welche von dort, aus dem persönlichen Ordner dieses Kontos. Mit dem dritten Knopf schickst du hinüber, was du kopiert hast, oder holst, was dort kopiert wurde: Text, Links, Bilder oder Dateien. Am anderen PC steht jedes Mal ein Hinweis, und Erwachsene müssen zustimmen, bevor du ihre Dateien siehst oder ihre Zwischenablage holst. Was ein Passwortmanager als geheim kennzeichnet, holt FamilyTux nicht. Was dort läuft, steht in [`datei_helfer.py`](familytux/datei_helfer.py).

![Nachrichten vom anderen PC: Hilfe, eine Datei und eine Bitte](docs/screenshots/de/mail.png)

**Nachrichten vom anderen PC:** Im kleinen Fenster dort gibt es **Ich brauche Hilfe**, **Datei schicken …** und **Um eine Datei bitten …**, jeweils mit einer kurzen Nachricht. Bei dir steht sie unten im Fenster, bis du sie beantwortest. Ist dein FamilyTux zu, wartet sie. Was dort läuft, steht in [`post.py`](familytux/post.py).

## Videoanruf

![Ein Videoanruf in der Demo](docs/screenshots/de/call.png)

Auf der Seite eines PCs links auf den Hörer klicken. Der Anruf erscheint am anderen PC im Vollbild und ist nicht zu übersehen. Er richtet sich nach derselben Altersstufe wie das Steuern: unter 12 geht er sofort auf, von 12 bis 17 kann man zweimal am Tag ablehnen, ab 18 gilt ein Nein. Kamera und Mikrofon am anderen PC gehen erst nach einem deutlichen **Annehmen** an und mit dem Auflegen wieder aus. Auch von dort aus kann man dich anrufen: Kinder in ihrem Fenster, wenn die Bildschirmzeit eingerichtet ist, Erwachsene, wenn sie dort FamilyTux öffnen. Auf dem Knopf steht dein Name, zum Beispiel **Papa anrufen**. FamilyTux muss dafür bei dir offen sein. Bild und Ton laufen nur über die SSH-Verbindung. Der andere PC braucht dafür Fedora.

## Sicherungen

![Der Reiter Sicherung mit den persönlichen Ordnern](docs/screenshots/de/backup.png)

Links in der Leiste unter **Sicherungen** legst du einmal fest, wohin gesichert wird. Danach klickst du im Reiter **Sicherung** eines PCs auf ein Konto und hakst an, was dir wichtig ist. Gesichert wird, wenn du auf **Jetzt sichern** klickst, nicht nach Zeitplan. Beim Wiederherstellen holt **Nur zurückholen, was fehlt** gelöschte Dateien zurück und lässt alles andere, wie es ist. Schritt für Schritt steht das in der [Anleitung](docs/anleitung.de.md#8-bilder-und-dokumente-sichern).

Die Archive sind mit AES-256 verschlüsselt. **Ohne das Passwort kommt niemand mehr heran, auch du nicht.** Schreib es auf und bewahre es getrennt von deinem PC auf.

## Sicherheit

- FamilyTux ruft das normale `ssh` auf. Schlüssel, Agent und `~/.ssh/config` gelten wie im Terminal. Für gekoppelte PCs legt es einen eigenen Schlüssel an: `~/.ssh/familytux`.
- Beim Koppeln entsteht auf dem anderen PC ein Administratorkonto namens `familytux`. Es hat kein Passwort und geht nur mit deinem Schlüssel. Wer den hat, steuert den PC. Verschlüssele also dein Gerät und sperre deinen Bildschirm.
- Mit **Schlüssel schützen …** links in der Leiste bekommt der Schlüssel eine Passphrase. Auf der Platte liegt er dann nur noch verschlüsselt. Solange FamilyTux läuft, hält ein eigener `ssh-agent` ihn im Arbeitsspeicher bereit und endet mit ihm. Ohne Passphrase genügt eine Kopie der Datei, um auf alle gekoppelten PCs zu kommen. Sechs Zeichen sind das Minimum, empfohlen sind drei oder vier zufällige Wörter: Eine kurze ist schnell durchprobiert, wenn jemand die Datei hat.
- Der Schalter **SSH nur mit Schlüssel** legt auf dem anderen PC `/etc/ssh/sshd_config.d/00-familytux.conf` an. Vorher und nachher prüft FamilyTux, ob es selbst noch hineinkommt, sonst nimmt es die Änderung zurück. Ausschalten oder Entkoppeln entfernt die Datei wieder.
- Dein Passwort für andere PCs bleibt im Arbeitsspeicher, bis du die App schließt. Der Cloud-Zugang liegt in `~/.config/familytux/rclone.conf`.
- Beim Koppeln wird auf dem anderen PC SSH eingeschaltet und in der Firewall freigegeben. Das Entkoppeln schaltet es wieder aus, wenn es vorher aus war.
- FamilyTux hält seine Verbindung offen. Damit GNOME nicht bei jedem Neustart vor einer Fernsitzung warnt, melden drei Zeilen in `/etc/pam.d/sshd` sie als Hintergrunddienst an. Anmeldungen mit anderen Konten bleiben sichtbar. Was dort passiert, steht in [`fernsitzung.sh`](familytux/fernsitzung.sh).
- Mit einer Liste für Webseiten laufen die Verbindungen des Kinderkontos über den Dienst von Hearthguard auf demselben PC. Er liest nur den Namen der Seite, entschlüsselt nichts und meldet nur, was gesperrt war. Schlagwörter vergleicht er nur mit diesem Namen.
- Bei Kindern unter 18 meldet der Dienst außerdem, ob ein VPN an ist, ob das Kind Tor benutzt und ob die PIN mehrmals falsch war. Das geht nur an deinen PC und lässt sich im Reiter **Regeln** abschalten.
- Nachrichten vom anderen PC warten dort im Konto des Absenders, bis dein FamilyTux sie über SSH abholt. Dateien kommen erst, wenn du auf **Annehmen** klickst.
- Die Sicherung von FamilyTux selbst enthält auch den Schlüssel zu deinen PCs. Darum gibt es sie nur mit Passwort verschlüsselt (AES-256 über `gpg`). Wer Datei und Passwort hat, kommt mit Administratorrechten auf alle PCs.
- Das Protokoll liegt nur auf deinem PC in `~/.local/state/familytux/protokoll.db`, für andere Konten nicht lesbar. Nach einem Jahr fallen Einträge weg, leeren kannst du es jederzeit.
- Alle Befehle, die auf den PCs laufen, stehen in [`skripte.py`](familytux/skripte.py).

Eine Sicherheitslücke gefunden? Bitte vertraulich melden, siehe [SECURITY.md](SECURITY.md).

## Entfernen

1. Auf der Seite jedes gekoppelten PCs links auf den Papierkorb und dann auf **Entkoppeln** klicken. Das räumt dort alles weg: Bildschirmzeit mit allen Sperren, Programm, Konto und Schlüssel. Danach steht da, was entfernt wurde und was blieb. Das Konto des Kindes löscht es nur, wenn du das eigens anhakst. Mach das zuerst, dafür brauchst du FamilyTux noch
2. PCs ohne Kopplung: im Reiter **Regeln** auf **Bildschirmzeit von diesem PC entfernen …** klicken, falls du sie eingerichtet hast. Auf PCs, die vor 0.9.0 gekoppelt wurden, löschst du außerdem in `~/.ssh/authorized_keys` die Zeile, die auf `familytux` endet
3. FamilyTux selbst entfernen. Hast du es aus dem Quelltext installiert, nimm stattdessen `./uninstall.sh` im geklonten Ordner:

```bash
sudo dnf remove familytux
sudo dnf copr remove mordu/familytux
```

Geräteliste und Einstellungen in `~/.config/familytux`, Verlauf und Protokoll in `~/.local/state/familytux` und der Schlüssel `~/.ssh/familytux` bleiben erhalten.

## Hilfe bei Problemen

**Der andere PC taucht nicht auf.** Beide müssen im selben Netz sein, und FamilyTux muss auf beiden offen sein. Beim Koppeln per Code muss der andere PC ihn gerade anzeigen, und du kannst auch seine Adresse eintippen.

**Der Schlüssel wird abgelehnt.** Prüfe den Benutzer und frage danach mit <kbd>F5</kbd> neu ab.

**Kein Bild beim Blick auf den Bildschirm.** Dort muss jemand angemeldet sein, und der PC braucht GNOME. Steht eine Meldung im Fenster, nimm sie bitte in ein Issue auf.

**Nach einem Update fehlt am anderen PC etwas.** Lass FamilyTux auf deinem PC ein paar Minuten offen, während der andere an ist. Es bringt ihn von selbst auf Stand.

**Der andere PC lässt sich nicht mehr entkoppeln.** Die Befehle zum Aufräumen von Hand stehen in der [Anleitung](docs/anleitung.de.md#wieder-loswerden).

**Grafikfehler.** Starte die App mit `GSK_RENDERER=cairo familytux`. Vulkan-Warnungen im Terminal sind harmlos.

**Etwas anderes?** Melde es gern als [Issue](https://github.com/mordu646/familytux/issues), am besten mit der Ausgabe aus dem Terminal. Entferne vorher Adressen und Namen.

## Geplant

Das ist noch nicht gebaut, steht aber auf der Liste:

- **Von unterwegs ohne Server:** direkt von PC zu PC, mit einem DNS-Anbieter deiner Wahl. Das geht dann nicht in jedem Netz

## Was stammt von wem?

| Woher | Was davon in FamilyTux steckt |
|---|---|
| [**Kleeblatt**](https://github.com/mordu646/kleeblatt) von mordu | Die Grundlage der App, Stand 0.7.0: Übersicht mit Messwerten und Verlauf, Verbindung über SSH, Dienste, Paketliste, Updates mit apt, Benachrichtigungen und der Kern der Sicherungen (Verschlüsseln, Prüfen, Cloud, Wiederherstellen). Rund ein Viertel der Programmzeilen der App stammt unverändert von dort |
| [**Hearthguard**](https://github.com/Woitzi/hearthguard) von [Woitzi](https://github.com/Woitzi) | Der Dienst für die Bildschirmzeit, Version 0.9.0: Er zählt die Zeit, setzt Tageslimit und Uhrzeiten durch, sperrt und bringt den Not-Aus mit. Er liegt in [`hearthguard/`](hearthguard/), die Hauptanwendung von Hearthguard ist nicht dabei |
| [**Tuxync**](https://github.com/pacmanics/tuxync) von [pacmanics](https://github.com/pacmanics) | Kein Code, sondern der Anstoß zu diesem Projekt |
| **Neu in FamilyTux** | Koppeln und Einladen, das Programm am anderen PC, dnf und Flatpak, der Store, mehrere PCs auf einmal, Blick und Steuern, Videoanruf, Dateien, Zwischenablage, Nachrichten, Hilfe-Knopf und Protokoll, der Umzug auf einen neuen PC, die Passphrase für den Schlüssel, Altersstufen und Namen, die Oberfläche für die Bildschirmzeit und die Auswahl der persönlichen Ordner. Im Dienst von Hearthguard: Bitte um mehr Zeit, PIN, Klingeln, die Sperren für Webseiten und Programme und das Erkennen von VPN und Tor |

Was am Dienst genau geändert ist, steht in [`HERKUNFT.md`](hearthguard/HERKUNFT.md).

## Widmung

Für **[pacmanics](https://github.com/pacmanics)** und [Tuxync](https://github.com/pacmanics/tuxync), das den Funken gezündet hat, und für **[Woitzi](https://github.com/Woitzi)** und [Hearthguard](https://github.com/Woitzi/hearthguard), das zeigt, wie Kinderschutz unter Linux geht. Danke, dass ihr euren Code teilt.

## Lizenz

[GPL-3.0](LICENSE). FamilyTux ist aus [Kleeblatt](https://github.com/mordu646/kleeblatt) entstanden ([MIT](LICENSES/Kleeblatt-MIT.txt)).

---
by **mordu** · [wiki.mordulab.bid](https://wiki.mordulab.bid)
