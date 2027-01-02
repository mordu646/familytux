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

Gib diese beiden Zeilen nacheinander ein. Die erste trägt den Ort ein, von dem FamilyTux kommt:

```bash
sudo dnf copr enable mordu/familytux
```

Fedora stellt dabei bis zu zwei Fragen, zum Teil auf Englisch:

- **Is this ok** oder **Ist dies in Ordnung?** Fedora weist darauf hin, dass das Paket nicht von Fedora selbst kommt. Tipp **j** (oder **y**, wenn dort `y` steht) und drück die Eingabetaste
- **Enter your choice [1-4, default 4]:** Es geht darum, ob Pakete von dort andere ersetzen dürfen. Drück einfach die Eingabetaste

Die zweite installiert es:

```bash
sudo dnf install familytux
```

Hier fragt Fedora, ob es installieren und beim ersten Mal auch den Schlüssel (**OpenPGP**) übernehmen soll, mit dem es die Pakete prüft. Antworte beide Male mit **j**.

Das war es. Neue Versionen kommen ab jetzt zusammen mit den normalen Updates deines PCs. Hattest du FamilyTux vorher aus einer Datei installiert, reicht die erste Zeile.

Danach öffnest du **FamilyTux** über das App-Menü (Taste mit dem Logo drücken und „FamilyTux“ tippen).

Alle Bilder in dieser Anleitung zeigen eine Demo mit erfundenen PCs und Personen.

## 2. Den anderen PC einladen

Das geht auch, während der andere PC noch Updates installiert. Die Einladung gilt sieben Tage.

1. Klick auf deinem PC auf **PC hinzufügen** und dann auf **Neuen PC einladen …**.
2. **Name:** Denk dir einen aus, zum Beispiel „Kinder-PC“. Er muss nicht so lauten wie das Gerät selbst und steht nur in deiner Liste.
3. **Gruppe:** Lass sie leer. Du brauchst sie erst, wenn du viele PCs hast und nach ihnen filtern willst.
4. Klick auf **Datei speichern …** und bring die Datei auf den anderen PC, zum Beispiel mit einem USB-Stick.

![Links Name eingeben und Datei speichern, rechts die drei nächsten Schritte](screenshots/de/invite.png)

Beim ersten Mal fragt Fedora vielleicht nach deinem Passwort, weil noch ein Werkzeug fehlt, das die Datei baut.

## 3. Am anderen PC koppeln

Nimm die Datei aus Schritt 2, nicht die von deinem eigenen PC. Öffnest du sie versehentlich auf deinem PC, sagt Fedora, dass sie sich nicht mit FamilyTux verträgt, und es passiert nichts.

1. Doppelklick auf die Datei und auf **Installieren** klicken. Öffnet sich nichts, hilft das Terminal: `sudo dnf install`, ein Leerzeichen, dann die Datei mit der Maus ins Terminal ziehen und die Eingabetaste drücken.
2. FamilyTux öffnen und auf **Koppeln …** klicken. Das Passwort ist das eines Administrators an **diesem** PC.

   <img src="screenshots/de/other.png" width="300" alt="FamilyTux am anderen PC mit dem Knopf Koppeln">

3. Beide PCs zeigen jetzt eine Zahl. Ist es dieselbe, klickst du auf **deinem** PC auf **Ja, koppeln**. Ist sie verschieden, klick auf Nein.

   ![Links die Zahl am anderen PC, rechts dieselbe Zahl auf deinem](screenshots/de/numbers.png)

FamilyTux muss dabei auf beiden PCs offen sein.

## 4. Bildschirmzeit für ein Kind

Nach dem Koppeln fragt FamilyTux, wer den PC benutzt und wie du dort heißt. Klick auf einen Vorschlag wie „Papa“ oder tipp etwas Eigenes ein. Am anderen PC steht dann zum Beispiel **Papa anrufen**. Ändern kannst du das später in der **Übersicht** des PCs unter **Wer benutzt diesen PC?**.

<img src="screenshots/de/who.png" width="420" alt="Wer benutzt den PC, wie alt ist das Kind und wie heißt du dort">

Sitzen dort deine Eltern, Großeltern, dein Partner, eine Freundin oder jemand anderes, bist du hier fertig. Bildschirmzeit gibt es für sie nicht, und ein Nein gilt bei ihnen immer. Weiter geht es dann bei [Schritt 6](#6-helfen-und-anrufen).

Hast du **Ein Kind** gewählt, geht es jetzt um das Konto **des Kindes**, nicht um deins:

- **Hat das Kind schon ein eigenes Konto?** Dann wähl es aus.
- **Hat es noch keins?** Wähl **Neues Konto anlegen** und gib den Namen des Kindes und ein neues Passwort ein. Damit meldet sich das Kind künftig an.

Darunter wählst du, **wie alt** das Kind ist. Davon hängt ab, ob es ablehnen kann, wenn du seinen PC steuerst oder anrufst, siehe [Schritt 6](#6-helfen-und-anrufen).

<img src="screenshots/de/account.png" width="420" alt="Konto und Alter des Kindes wählen">

Dein eigenes Konto auf diesem PC bleibt, wie es ist. Es hat nie eine Zeitgrenze.

Danach zeigt dir FamilyTux, was das Kind noch nicht hat: Programme, die nur für dein Konto installiert sind, und Spiele wie Prism Launcher oder Steam. Hak an, was es bekommen soll. Anmeldungen kommen nur mit, wenn du das eigens einschaltest, denn dann spielt das Kind mit **deinem** Konto. Später findest du das im Reiter **Regeln** unter **Programme und Spiele fürs Kind …**.

Am Anfang sind 90 Minuten am Tag erlaubt. Das änderst du im Reiter **Regeln**. Dort legst du auch eine **PIN** fest, mit der ein Elternteil direkt am PC des Kindes um 15 Minuten verlängern kann.

![Der Reiter Regeln: Restzeit, Knöpfe für mehr Zeit und die Bitte des Kindes](screenshots/de/time.png)

### Webseiten und Programme sperren

Das geht nur bei Kindern **unter 18** und nur in ihrem Konto. Ab 18 ist nichts gesperrt. Klick im Reiter **Regeln** unter **Webseiten und Programme** auf das, was du ändern willst. Jede Änderung gilt sofort, ein Speichern gibt es nicht.

**Webseiten:** Du hast drei Möglichkeiten.

- **Alle Webseiten sind offen:** So ist es am Anfang.
- **Alle außer denen auf der Liste:** Du sperrst einzelne Seiten. Klick auf einen Vorschlag wie „youtube.com“ oder tipp eine Adresse ein und drück die Eingabetaste.
- **Nur die auf der Liste:** Alles andere bleibt zu. Das passt für jüngere Kinder. Fehlen auf einer erlaubten Seite Bilder, kommen sie von einer anderen Adresse. Die steht dann unter **Zuletzt gesperrt**, und du klickst dort auf **Freigeben**.

<img src="screenshots/de/sites.png" width="380" alt="Webseiten: drei Möglichkeiten, die Liste und was zuletzt gesperrt war">

**Schlagwörter:** Steht so ein Wort im **Namen** einer Webseite, bleibt sie zu, und du bekommst gleich Bescheid. Tipp ein Wort ein und drück die Eingabetaste, oder klick auf **Übliche Wörter für Erwachsenenseiten**. Trifft es einmal eine harmlose Seite, klickst du unter **Zuletzt gesperrt** auf **Freigeben**. Geprüft wird nur der Name der Seite, nicht was darauf steht und nicht was jemand schreibt.

**Programme:** Schalte aus, was das Kind nicht öffnen soll. Es verschwindet aus seinem App-Menü. Läuft es gerade, schließt es sich sofort, sag also vorher Bescheid. Mit **Neue Programme erst nach deiner Freigabe** bleibt alles zu, was später dazukommt.

<img src="screenshots/de/apps.png" width="380" alt="Programme mit je einem Schalter">

Will das Kind etwas Gesperrtes öffnen, liest es diesen Hinweis:

<img src="screenshots/de/notice.png" width="420" alt="Hinweis am PC des Kindes: nicht freigegeben, frag nach: Papa">

Du siehst, **welche gesperrte** Seite oder welches gesperrte Programm es war. Was das Kind sonst besucht oder schreibt, sieht FamilyTux nicht. Das steht auch im Fenster des Kindes.

**Was sich umgehen lässt:** Die Listen helfen im Alltag, sie sind aber kein Tresor und ersetzen kein Gespräch.

- Ein VPN, der Tor Browser oder ein ähnlicher Umweg führt an den Webseiten vorbei. Sperr solche Programme, oder nimm **Neue Programme erst nach deiner Freigabe**, und lass in Schritt 4 **Abriegeln** an. Merkt FamilyTux ein VPN oder Tor, sagt es dir Bescheid. Verschleierte oder umbenannte Umwege kann es übersehen.
- Ein gesperrtes Programm gibt es oft auch als Webseite, zum Beispiel Discord. Sperr dann beides.
- Kopiert oder benennt das Kind ein Programm um, erkennt FamilyTux es nicht immer. Spiele innerhalb von Steam sperrst du nur zusammen mit Steam.
- „Nur die auf der Liste“ gilt für Browser. Andere Programme, zum Beispiel Spiele, kommen weiter ins Netz.
- FamilyTux kennt nur deine Liste und deine Schlagwörter. Viele schlechte Seiten haben harmlose Namen, und was auf einer offenen Seite steht, prüft es nicht.
- Verschleiert eine Seite ihren Namen, kann sie durchrutschen.
- Handy, Tablet, Konsole und andere PCs sind nicht dabei.

Bei verschlüsselten Seiten zeigt der Browser selbst nur „Verbindung unterbrochen“ oder etwas Ähnliches. Die Erklärung steht dann im Hinweis oben am Bildschirm.

### Wenn etwas auffällt

FamilyTux meldet sich bei dir, wenn am PC des Kindes etwas davon passiert:

- dreimal am selben Tag dieselbe gesperrte Seite oder dasselbe gesperrte Programm, bei einem Schlagwort schon beim ersten Mal
- dreimal hintereinander eine falsche PIN
- ein VPN ist an, oder das Kind benutzt Tor
- jemand schaltet dort den Not-Aus ein, das Kind bekommt Administratorrechte, oder der Dienst antwortet nicht mehr

Dieselbe Sache kommt höchstens einmal am Tag. Alles steht im Reiter **Regeln** oben unter **Aufgefallen**, bis du auf **Gelesen** klickst. Ganz abschalten kannst du es dort mit **Bescheid geben, wenn etwas auffällt**.

![Oben im Reiter Regeln steht, was aufgefallen ist](screenshots/de/noticed.png)

**Bleib gelassen.** Ein VPN kann für die Schule sein, und auf eine gesperrte Seite kommt man auch durch Werbung. Frag erst nach. FamilyTux liest keine Chats, keine Mails und keine Tasten und macht keine Bilder. Was gemeldet wird, liest das Kind in seinem Fenster unter **Was erfahren meine Eltern?**.

## 5. Was das Kind sieht

Nach dem Anmelden öffnet sich ein kleines helles Fenster mit der Restzeit und Antworten auf die wichtigsten Fragen.

<img src="screenshots/de/child.png" width="300" alt="Das Fenster des Kindes mit der Restzeit">

- **Noch 15 Minuten bitte** schickt dir eine Frage. Du antwortest auf deinem PC mit Ja oder Nein, FamilyTux muss dafür offen sein.
- Fünf Minuten und eine Minute vor dem Ende kommt eine Warnung. Mit PIN bleiben danach noch zwei Minuten, um sie einzugeben.
- Schaust du mit dem Auge auf den Bildschirm, leuchtet dort oben rechts ein oranges Zeichen. Erklär es dem Kind einmal.
- **Papa anrufen** (oder wie du dort heißt) klingelt bei dir. FamilyTux muss dafür bei dir offen sein.
- **Ich brauche Hilfe**, **Datei schicken …** und **Um eine Datei bitten …** schicken dir eine kurze Nachricht.

### Der Knopf „Ich brauche Hilfe“

Zeig ihn dem Kind einmal in Ruhe. Es kann einen Satz anklicken wie „Jemand schreibt mir komische Sachen“, selbst etwas schreiben oder nur auf **Schicken** klicken.

<img src="screenshots/de/help.png" width="340" alt="Ich brauche Hilfe: Sätze zum Anklicken, Platz für eigene Worte">

Geschickt wird nur der Text, nie ein Bild vom Bildschirm. Das ist Absicht: Bilder, die Kinder sexuell zeigen, darf auch ein Elternteil nicht speichern oder weiterschicken.

**Wenn so eine Nachricht kommt:**

1. Bleib ruhig, geh hin oder ruf an, und danke dem Kind, dass es Bescheid sagt. Keine Vorwürfe und keine Strafe, sonst sagt es beim nächsten Mal nichts.
2. Hat ein Fremder dem Kind geschrieben, Fotos verlangt oder will es treffen: nicht antworten, nichts löschen und zur Polizei gehen, bei Gefahr 110. Notier dir Namen, Uhrzeit und Programm.
3. Kostenlos und anonym helfen auch die [Nummer gegen Kummer](https://www.nummergegenkummer.de) (Kinder: 116 111, montags bis samstags 14 bis 20 Uhr, Eltern: 0800 111 0550, montags bis freitags) und das [Hilfe-Telefon Sexueller Missbrauch](https://www.hilfe-portal-missbrauch.de/hilfe-telefon) (0800 22 55 530).

Ist dein FamilyTux gerade zu, wartet die Nachricht, bis du es öffnest. **Für einen Notfall ist der Knopf nicht gedacht**, da ist das Telefon schneller.

## 6. Helfen und anrufen

Klick in der Übersicht auf den PC. Links stehen dann drei Knöpfe, die du dafür brauchst:

- **Auge:** Du siehst den Bildschirm des anderen PCs. Ist dort gerade niemand angemeldet, lass das Fenster einfach offen: Es beginnt von selbst, sobald sich jemand anmeldet. Klickst du oben im Fenster auf **Steuern**, bewegst du dort auch die Maus und tippst. Am anderen PC steht dann immer, dass er ferngesteuert wird. Mit **Nur ansehen** gibst du Maus und Tastatur wieder frei.
- **Telefonhörer:** Am anderen PC füllt der Anruf den ganzen Bildschirm. Die Kamera und das Mikrofon dort gehen immer erst an, wenn jemand auf **Annehmen** klickt. Mit dem roten Hörer legst du auf, danach ist beides wieder aus.
- **Terminal:** Das Fenster sieht aus wie das Terminal deines eigenen PCs, aber alles darin passiert auf dem **anderen**. Das steht auch in der ersten Zeile. Mit `exit` gehst du wieder. Für den Alltag brauchst du es nicht.

![Du steuerst den anderen PC. Die Leiste oben ist dann orange](screenshots/de/view.png)

**Kann man dort ablehnen?** Das richtet sich nach dem Alter, das du gewählt hast:

| | Steuern | Anruf |
|---|---|---|
| Unter 12 | beginnt sofort | geht sofort auf, du bist zu sehen und zu hören |
| 12 bis 17 | wird gefragt, zweimal am Tag geht ein Nein, danach beginnt es trotzdem | klingelt, zweimal am Tag geht ein Nein, danach geht er sofort auf |
| Ab 18 | wird gefragt, und ein Nein gilt | klingelt, und ein Nein gilt |

Reagiert bei 12 bis 17 niemand, geht es nach 30 Sekunden los. Ein Nein zählt nur für den Tag, und sobald du einmal steuern oder anrufen konntest, wird wieder von vorn gezählt. Andere Konten auf dem PC des Kindes werden immer wie Erwachsene gefragt. Ändern kannst du die Stufe im Reiter **Regeln** oder im Fenster mit dem Bildschirm (Knopf mit den Personen).

**Dateien und Ordner schicken und holen:** Zieh eine Datei oder einen ganzen Ordner von deinem PC in das Fenster mit dem Bildschirm und lass los. Oder klick oben auf den Knopf mit dem Blatt, für Ordner auf den kleinen Pfeil daneben. Alles liegt dann dort in den **Downloads**. Mit dem nächsten Knopf holst du etwas von dort in deine Downloads: Ein Klick auf eine Datei holt sie, das Zeichen rechts an einem Ordner holt ihn ganz. Am anderen PC steht jedes Mal ein Hinweis, und Erwachsene werden vorher gefragt, ob du ihre Dateien sehen darfst.

<img src="screenshots/de/files.png" width="420" alt="Etwas holen: die Ordner am anderen PC">

**Zwischenablage:** Kopieren mit Strg+C auf dem einen PC, einfügen mit Strg+V auf dem anderen. Dazwischen klickst du einmal auf den Knopf mit dem Klemmbrett:

![Das Menü mit dem Klemmbrett: hinüberschicken oder von dort holen](screenshots/de/clipboard.png)

- **Meine Zwischenablage hinüberschicken:** Kopier etwas bei dir und klick darauf. Drüben fügst du es mit Strg+V ein
- **Zwischenablage von dort holen:** Umgekehrt, was dort zuletzt kopiert wurde, fügst du bei dir ein

Es geht mit Text, Links und Bildern. Hast du Dateien kopiert, gehen sie mit und liegen danach in den Downloads. Von selbst wandert nichts hin und her. Am anderen PC steht jedes Mal ein Hinweis, Erwachsene werden vor dem Holen gefragt, und Passwörter aus einem Passwortmanager holt FamilyTux nicht.

**Dateien vom anderen PC aus:** Dort geht es auch ohne dich los. Mit **Datei schicken …** kommt zum Beispiel die Hausaufgabe zum Ausdrucken zu dir, mit **Um eine Datei bitten …** fragt jemand nach den Fotos vom Zoo. Bei dir erscheint unten im Fenster eine Leiste. Klick auf **Ansehen**, dann auf **Annehmen** oder **Datei wählen …**. Die Datei liegt danach in den Downloads. Öffne nur, was du erwartest. Erwachsene finden die Knöpfe, wenn sie dort FamilyTux öffnen.

![Unten im Fenster stehen die Nachrichten vom anderen PC](screenshots/de/mail.png)

**Angerufen werden:** Auch Erwachsene können dich anrufen. Sie öffnen dort FamilyTux und klicken auf **Enkel anrufen**, oder wie du dort heißt.

So sieht ein Anruf beim Kind aus, bevor es annimmt. Es sieht und hört dich schon, du siehst und hörst noch nichts von dort:

![Der Anruf am PC des Kindes mit dem Knopf Annehmen](screenshots/de/called.png)

### Nachsehen, was war

Klick links in der Leiste auf die Uhr. In der Übersicht zeigt sie das **Protokoll** aller PCs, auf der Seite eines PCs nur seins. Dort steht, wer wann um Hilfe, um eine Datei oder um mehr Zeit gebeten hat, welche Dateien hin und her gingen, wer angerufen hat und was aufgefallen ist. Rechts siehst du, was daraus wurde.

<img src="screenshots/de/log.png" width="460" alt="Das Protokoll mit Hilferuf, Dateien und Bitten, nach Tagen sortiert">

Mit dem Knopf links oben speicherst du es als Tabelle, die zum Beispiel LibreOffice öffnet. Aufgehoben werden nur die Einträge, nie die Dateien selbst. Es liegt nur auf deinem PC, und nach einem Jahr fallen Einträge von selbst weg. Mit dem Papierkorb daneben leerst du es.

## 7. Updates und Aufräumen

Im Reiter **Updates** suchst und installierst du Updates für den anderen PC und räumst dort auf. Du musst nicht warten, bis eins fertig ist: Klick einfach auf das Nächste. Oben steht dann **Danach** und was noch kommt, und es startet von selbst. Mit **Doch nicht** nimmst du es zurück.

## 8. Bilder und Dokumente sichern

Geht ein PC kaputt oder löscht jemand aus Versehen etwas, holst du es aus einer Sicherung zurück. Sag Erwachsenen vorher, dass du ihre Ordner sicherst, denn du kannst die Dateien danach öffnen.

**Einmal vorbereiten:**

1. Klick links in der Leiste auf **Sicherungen**, dann auf **Ziel hinzufügen …**. Am einfachsten ist ein Ordner auf einer externen Festplatte. Für OneDrive oder Google Drive brauchst du noch ein kleines Programm: `sudo dnf install rclone`
2. Wähle dort ein **Passwort für Sicherungen** mit mindestens zehn Zeichen. **Schreib es auf Papier und heb es gut auf.** Ohne das Passwort bekommt niemand die Dateien zurück, auch du nicht

**Sichern:**

1. Öffne den anderen PC in FamilyTux und klick auf den Reiter **Sicherung**. Wähle bei **Ziel**, wohin gesichert wird
2. Klick unter **Persönliche Ordner** auf das Konto. Die üblichen Ordner wie Dokumente und Bilder sind beim ersten Mal schon angehakt
3. Mit dem kleinen Pfeil siehst du in einen Ordner hinein und kannst einzelne weglassen. Ein Strich statt eines Hakens heißt: nur ein Teil davon. Klick auf **Übernehmen**
4. Klick auf **Jetzt sichern** und lass FamilyTux offen, bis unten „fertig“ steht

<img src="screenshots/de/folders.png" width="380" alt="Ordner von Lena mit Haken, der Ordner Bildschirmfotos ist weggelassen">

FamilyTux sichert nur, wenn du klickst. Mach es am besten regelmäßig, zum Beispiel jeden ersten Sonntag im Monat. Spielstände liegen oft in versteckten Ordnern, die zeigt der Schalter unten im Fenster. **Erweitert** ist für Server gedacht, das brauchst du zu Hause nicht.

**Etwas zurückholen:** Klick im selben Reiter unter **Vorhandene Sicherungen** auf **Wiederherstellen …**. FamilyTux prüft das Archiv und fragt dann, wie:

<img src="screenshots/de/restore.png" width="300" alt="Wiederherstellen: nur was fehlt, in einen neuen Ordner oder an den ursprünglichen Ort">

- **Nur zurückholen, was fehlt:** Das ist fast immer richtig. Gelöschte Dateien kommen zurück, alles andere bleibt, wie es ist
- **In einen neuen Ordner:** zum Nachsehen, dort kommt nur ein Administrator heran
- **An den ursprünglichen Ort:** Vorsicht, das ersetzt neuere Fassungen durch die alten aus der Sicherung

Liegt die Sicherung woanders, klick rechts oben auf **Andere Sicherung …**. Dort wählst du eine Datei auf deinem PC oder eins deiner Ziele, zum Beispiel OneDrive, und siehst alle Sicherungen darin, auch die von anderen PCs.

## 9. FamilyTux auf einen neuen PC mitnehmen

Geht **dein** PC kaputt, ist auch FamilyTux weg, und du müsstest jeden PC neu koppeln. Mit einer Sicherung von FamilyTux selbst sparst du dir das.

**Jetzt gleich, solange alles läuft:**

1. Klick in der Übersicht links in der Leiste auf **FamilyTux sichern und umziehen …**. Das ist der Knopf direkt unter den beiden für die Geräteliste

   <img src="screenshots/de/move.png" width="400" alt="Das Fenster mit Sicherung speichern und Sicherung zurückholen">

2. Klick auf **Sicherung speichern …** und denk dir ein Passwort mit mindestens zehn Zeichen aus. **Schreib es auf Papier.** Es darf dasselbe sein wie bei deinen anderen Sicherungen
3. Speichere die Datei auf einem USB-Stick und heb ihn gut auf. Die Datei ist winzig

Kommt später ein PC dazu, mach das noch einmal. Ob das nötig ist, steht im selben Fenster.

**Auf dem neuen PC:**

1. Installiere FamilyTux wie in [Schritt 1](#1-familytux-auf-deinem-pc-installieren) und öffne es
2. Klick auf **Von einer Sicherung zurückholen …**, wähle die Datei und gib das Passwort ein

   ![Die leere Startseite mit dem Knopf Von einer Sicherung zurückholen](screenshots/de/empty.png)

3. FamilyTux zeigt, welche PCs darin sind. Klick auf **Zurückholen**. Es startet neu, und alle PCs sind wieder da

Benutz FamilyTux danach nur noch auf dem neuen PC. Arbeiten zwei gleichzeitig, überschreiben sie sich gegenseitig die Regeln. Willst du den alten PC weggeben, lösche ihn vorher ganz, denn der Schlüssel zu deinen PCs liegt noch darauf.

Mit dabei sind Geräte, Regeln, Einstellungen, das Protokoll und der Zugang zu OneDrive oder Google Drive. Nicht dabei sind die Sicherungen der anderen PCs und das **Passwort für Sicherungen**, das gibst du auf dem neuen PC noch einmal ein.

> **Wer die Datei und das Passwort hat, kommt auf alle deine PCs.** Sind beide in falsche Hände geraten, entkopple die PCs und kopple sie neu.

## 10. Den Zugang besser schützen

FamilyTux öffnet die anderen PCs mit einem **Schlüssel**, einer kleinen Datei auf deinem PC. Beides hier ist freiwillig und in einer Minute erledigt.

### Von unterwegs

So erreichst du deine PCs, wenn du oder sie nicht zuhause sind, zum Beispiel wenn dein Kind bei einer Freundin ist. Am Router musst du nichts einstellen, und eine feste Adresse zuhause brauchst du nicht.

Klick dafür in der Übersicht links in der Leiste auf **Von unterwegs …**, den Knopf mit dem Schild. Dort wählst du den Weg und kannst ihn jederzeit wechseln:

| | Über meinen Server | Direkt |
|---|---|---|
| Was du brauchst | einen kleinen Linux-Server im Internet, auf den du per SSH mit einem Schlüssel kommst | ein kostenloses Konto bei einem DNS-Anbieter |
| Wo es geht | fast überall | meistens zwischen zwei Anschlüssen zuhause und am Handy-Hotspot. Oft nicht in Hotels und Schulen |

**Über meinen Server**

1. Gib beim Anbieter des Servers **UDP 51820** für eingehende Verbindungen frei. Bei Oracle geht das in der Web-Oberfläche beim Netzwerk unter **Security Lists**
2. Wähl **Über meinen Server**, trag Adresse und Benutzer ein und klick auf **Einrichten**. Fedora fragt einmal nach deinem Passwort, den Rest macht FamilyTux

**Direkt**

Die Internet-Adressen deiner Geräte ändern sich. Darum meldet jedes Gerät seine Adresse unter einem festen Namen bei einem DNS-Anbieter. Welcher das ist, entscheidest du.

1. Wähl **Direkt** und deinen Anbieter
   - **deSEC** ist am einfachsten: Leg dort einmal ein Konto an und gib E-Mail und Passwort ein. Die Namen legt FamilyTux selbst an. Das Passwort wird nicht gespeichert, die Geräte bekommen ein Token, das nur die Adressen dieser einen Domain ändern darf
   - Bei den anderen legst du für jedes Gerät einen eigenen Namen an und trägst ihn ein. Der kurze Name reicht, zum Beispiel `papa`. Die Endung deines Anbieters steht darüber und lässt sich ändern, wenn du dort eine andere gewählt hast. Dazu kommt, was es beim Anbieter zum Kopieren gibt:

   | Anbieter | Was du einfügst |
   |---|---|
   | DDNSS.de | den Update-Key oder die ganze Update-URL, nicht das Passwort der Webseite |
   | dynv6 | das HTTP Token oder die ganze Update-URL |
   | DuckDNS | das Token oder die ganze Update-URL |
   | IPv64.net | die fertige Update-URL aus dem [DynDNS-Helfer](https://ipv64.net/dyndns_helper) oder den Key daraus |
   | spDYN | für jeden Namen sein eigenes Update-Token |
   | STRATO | eine Domain aus deinem Paket als Benutzer und dein Passwort für DynDNS |
   | Anderer Anbieter | die Update-URL, am besten die für eine FritzBox, und Benutzer und Passwort, falls nötig |

   Aus einer ganzen Update-URL liest FamilyTux den Key und die Endung selbst heraus. IONOS geht nicht, weil dort in der Update-URL kein Name steht
2. Klick auf **Einrichten**. Fedora fragt einmal nach deinem Passwort

Kommt später ein PC dazu, steht das im selben Fenster. Klick dann auf **Fertigstellen**.

**Bei beiden Wegen** kommt jeder gekoppelte PC von selbst dazu, sobald dein Gerät ihn im Heimnetz erreicht. Ab dann nimmt FamilyTux zuhause das Heimnetz und unterwegs den Tunnel. Neben dem PC steht dann **Unterwegs** statt **LAN**. Den Weg wechselst du am besten zuhause: PCs, die gerade woanders sind, kommen erst wieder dazu, wenn sie zurück sind.

**Was durch den Tunnel läuft:** nur FamilyTux, und nur von deinem Gerät zu den PCs. Surfen, Spiele und Videos gehen überall ihren normalen Weg. Verschlüsselt ist doppelt, mit WireGuard und darin SSH. Dein Server sieht, wer wann wie viel überträgt, aber keine Inhalte. Der DNS-Anbieter erfährt nur die Internet-Adressen deiner Geräte. Wer die Namen kennt, kann sie auch nachschlagen, also gib sie nicht weiter.

**Klappt es gerade nicht?** Öffne **Von unterwegs …** und klick auf **Jetzt prüfen**. Dort steht für jedes Gerät, ob es antwortet und woran es liegen kann. Der andere PC muss an sein und Internet haben. Lässt ein Netz den Tunnel nicht zu, hilft ein anderes Netz oder der Weg über deinen Server. Nach einem Netzwechsel dauert es beim direkten Weg bis zu drei Minuten, nach einer neuen Adresse vom Anbieter auch einmal fünf. So lange steht auf der Startseite und im Fenster, der wievielte Versuch gerade läuft. Will es gar nicht klappen, kopiert **Protokoll** im selben Fenster, was bei jedem Versuch passiert ist, ohne Adressen und Schlüssel.

**Was ist mit dem Handy-Hotspot?** Viele Mobilfunknetze ändern die Portnummer, unter der ein Gerät im Internet ankommt. FamilyTux kommt damit in den meisten Fällen zurecht:

1. Haben beide Seiten IPv6, geht es darüber
2. Sonst fragt das Gerät nach, mit welcher Portnummer es ankommt, und teilt sie der anderen Seite über deinen DNS-Anbieter mit
3. Reicht das nicht oder ist die Nummer für jedes Ziel eine andere, probieren beide Geräte kurz viele Portnummern durch, bis sich zwei treffen. Dabei gehen für knapp 20 Sekunden viele kleine Pakete ins Netz. Das kann ein paar Minuten dauern

Nicht möglich ist es, wenn beide Geräte in so einem Netz sind und eines kein IPv6 hat, oder wenn ein Netz den Tunnel ganz sperrt. Das steht dann im Fenster.

Für Schritt 2 fragt FamilyTux bei Cloudflare und Google nach (STUN), nur beim direkten Weg und nur, solange keine Verbindung steht. Beide sehen dabei nur deine Internet-Adresse. Beim DNS-Anbieter steht die Portnummer im Feld für IPv6, als Adresse, die mit `100::` beginnt. Schritt 2 und 3 brauchen darum einen Anbieter, der IPv6 kennt. Mit spDYN gehen sie nicht.

**Wieder abschalten:** Wähl **Aus** und dann **Tunnel überall abbauen**. Mach das auch, bevor du FamilyTux von deinem PC löschst. Namen, die du selbst bei einem Anbieter angelegt hast, löschst du dort.

### Eine Passphrase für deinen Schlüssel

Eine Passphrase ist ein zusätzliches Passwort. Kopiert jemand die Datei, kann er ohne sie nichts damit anfangen.

1. Klick in der Übersicht links in der Leiste auf **Schlüssel schützen …**, den Knopf mit dem Schlüssel

   <img src="screenshots/de/key.png" width="400" alt="Das Fenster Schlüssel schützen mit Passphrase, Wiederholen und dem Schalter für den Schlüsselbund">

2. Denk dir eine aus. Sechs Zeichen genügen, wir empfehlen aber drei oder vier zufällige Wörter hintereinander. Das ist leicht zu merken und schwer zu erraten. Eine kurze ist schnell durchprobiert, wenn jemand die Datei kopiert hat. **Schreib sie auf Papier.**
3. Lass **Im Schlüsselbund merken** an, dann fragt FamilyTux nicht bei jedem Start. Der Schlüsselbund ist der Ort, an dem dein Fedora Passwörter aufhebt, und geht auf, wenn du dich anmeldest

Mit demselben Knopf änderst du sie später oder nimmst sie wieder weg. Hast du eine Sicherung von FamilyTux aus [Schritt 9](#9-familytux-auf-einen-neuen-pc-mitnehmen), speichere sie danach neu.

Die Passphrase schützt ab jetzt. Glaubst du, dass jemand die Datei schon vorher kopiert hat, entkopple die PCs und kopple sie neu.

**Passphrase vergessen?** Dann hilft eine Sicherung von FamilyTux aus der Zeit davor. Ohne sie koppelst du alle PCs neu.

### Am anderen PC: SSH nur mit Schlüssel

SSH ist der Weg, über den FamilyTux auf den anderen PC kommt. Fedora lässt darüber auch Passwörter zu. Wer im selben Netz ist und eins errät, käme also hinein. So stellst du das ab:

1. Öffne den anderen PC in FamilyTux und scroll in der **Übersicht** ganz nach unten
2. Schalte **SSH nur mit Schlüssel** ein

![Der Schalter SSH nur mit Schlüssel in der Übersicht eines PCs](screenshots/de/ssh.png)

Wer vor dem PC sitzt, merkt davon nichts und meldet sich an wie immer. FamilyTux prüft vorher und nachher, ob es selbst noch hineinkommt. Klappt das nicht, bleibt alles beim Alten. Beim Entkoppeln nimmt es die Einstellung wieder zurück.

Meldest du dich selbst manchmal im Terminal mit `ssh` und Passwort an diesem PC an? Das geht danach nicht mehr, dafür brauchst du dort dann einen eigenen Schlüssel.

## Wenn etwas nicht klappt

| Was du siehst | Was hilft |
|---|---|
| Der andere PC wird nicht gefunden | Sind beide im selben Netz, und ist FamilyTux auf beiden offen? Ein Gäste-WLAN trennt Geräte voneinander. |
| Das Kind hat keine Zeitgrenze | Ist es mit **seinem** Konto angemeldet? Hat das Konto Administratorrechte, gilt keine Regel. |
| Nach einem Update von FamilyTux fehlt am anderen PC etwas Neues | Lass FamilyTux auf deinem PC ein paar Minuten offen, während der andere an ist. Es bringt ihn von selbst auf Stand, dort musst du nichts tun. |
| Beim Blick kommt kein Bild | Am anderen PC muss jemand angemeldet sein. Den Anmeldebildschirm und die Bildschirmsperre gibt GNOME nicht weiter. Lass das Fenster offen, dann geht es danach von selbst los. Updates, Neustart und Bildschirmzeit gehen trotzdem. Steht eine Meldung im Fenster, schick sie als [Issue](https://github.com/mordu646/familytux/issues). |
| Beim Anruf fehlt Bild oder Ton | Hat der PC eine Kamera und ein Mikrofon, die auch in anderen Programmen gehen? Bei manchen MacBooks fehlt Linux dafür der Treiber. Der Anruf geht dann trotzdem, nur ohne das fehlende Stück. |
| Beim Steuern fehlen Buchstaben wie ü | Der andere PC ist auf eine Tastatur eingestellt, die sie nicht hat. Stell dort unter Einstellungen, Tastatur, „Deutsch“ ein. |
| Eine Seite geht beim Kind nicht auf, obwohl sie soll | Reiter **Regeln**, **Webseiten**: Steht sie unter **Zuletzt gesperrt**, klick auf **Freigeben**. Danach dort die Seite neu laden. |
| Eine Seite geht trotz Sperre noch auf | War sie schon offen? Schließ dort den Browser einmal ganz. Meldet der Reiter **Regeln** oben ein Problem, schick es als [Issue](https://github.com/mordu646/familytux/issues). |
| Bei **Persönliche Ordner** steht kein Konto oder „nicht geladen“ | Ist der andere PC an? Ist er ohne Kopplung eingetragen, fehlt FamilyTux das Recht zum Lesen. Wie du es gibst, steht in der Hilfe (F1) unter „Rechte auf den PCs“. |
| Einfügen am anderen PC bringt etwas Altes | Die Zwischenablage geht nur auf Knopfdruck hinüber. Klick im Fenster mit dem Bildschirm auf das Klemmbrett und dann auf **Meine Zwischenablage hinüberschicken**. |
| Nach dem Umzug ist ein PC nicht erreichbar | Beide müssen im selben Netz sein. PCs, die du ohne Koppeln eingetragen hast, brauchen auf dem neuen PC noch deinen eigenen SSH-Schlüssel. |
| „Der Schlüssel zu deinen PCs ist noch gesperrt“ | Öffne den PC, klick oben auf **Entsperren …** und gib deine Passphrase ein. |
| Eine Nachricht vom anderen PC kommt nicht an | Ist FamilyTux auf deinem PC offen und der andere PC an? Dann dauert es höchstens eine Minute. Bei PCs, die ohne Kopplung eingetragen sind, geht es nicht. |
| Du kommst an nichts mehr heran | Am PC des Kindes gibt es im App-Menü den Not-Aus von **Hearthguard**. Er hebt mit dem Passwort eines Administrators alle Sperren auf. |

## Grenzen je nach Zielsystem

FamilyTux ist jung. Hier steht ehrlich, was wo ausprobiert ist, Stand 0.23.9:

| System des anderen PCs | Wie geprüft | Was |
|---|---|---|
| Fedora Workstation 45 mit GNOME | **auf echten Geräten** | Koppeln, Entkoppeln, Updates, Einreihen von Aktionen, Bildschirmzeit, Blick, Steuern, Videoanruf, Sichern in einen Ordner, zu OneDrive und Google Drive, Zurückholen aus einem Ordner, Hinweise bei Auffälligem, Schlagwörter, Hilfe-Knopf, Nachrichten und Dateien vom anderen PC aus, das Protokoll, Dateien und Ordner schicken und holen, die Zwischenablage, das Warten auf die Anmeldung, FamilyTux sichern und zurückholen, die Passphrase für den Schlüssel, SSH nur mit Schlüssel, von unterwegs auf dem direkten Weg über einen Handy-Hotspot, mit Blick, Steuern und Videoanruf (ein Mobilfunknetz, DNS-Anbieter DDNSS.de) |
| Fedora Workstation 45 mit GNOME | nur in einer Testumgebung | von unterwegs über den eigenen Server, der direkte Weg mit anderen DNS-Anbietern, Sperrlisten für Webseiten (mit Firefox geprüft) und Programme, eigene Namen auf dem Anrufknopf, der Umzug auf einen wirklich anderen PC |
| Ubuntu 26.04 | nur in einer Testumgebung ohne Bildschirm | Auslastung, Updates, Installieren, Entfernen und Aufräumen |
| Debian, andere Ubuntu-Versionen, andere Fedora-Versionen | **ungetestet** | Updates und Software sind dafür vorgesehen |
| Andere Oberflächen als GNOME, zum Beispiel KDE | **ungetestet** | Blick und Steuern gehen dort nicht, sie brauchen GNOME |
| Silverblue und andere atomare Systeme | **ungetestet** | werden nur angezeigt, nicht gepflegt |

Einladungsdatei, das kleine Programm am anderen PC und der Videoanruf brauchen dort Fedora.

Diese Grenzen kennen wir:

- **Anmeldebildschirm und Bildschirmsperre:** Dort geht das Auge nicht, und die Zwischenablage auch nicht. GNOME gibt das absichtlich nicht weiter.
- **Oranges Zeichen:** Ein Klick darauf beendet Blick und Steuern immer, auch unter 12. Das ist von GNOME so gewollt, du kannst aber gleich wieder beginnen.
- **Andere Tastatur:** Beim Steuern fehlen Zeichen, die es auf der Tastatur des anderen PCs nicht gibt, zum Beispiel ü bei einer englischen.
- **Sperrlisten:** Sie lassen sich umgehen, siehe [Schritt 4](#webseiten-und-programme-sperren). Für Webseiten braucht der andere PC `nftables`, bei Fedora Workstation ist es dabei.
- **Kamera:** Bei manchen älteren MacBooks bringt Linux keinen Treiber für die Kamera mit. Der Anruf geht dann ohne Bild von dort.

**Du hast ein anderes System?** Erzähl uns, was geht und was nicht: [Rückmeldung zu deinem System](https://github.com/mordu646/familytux/issues/new?template=system_report.yml). Du kannst auch selbst etwas verbessern und einen [Pull Request](https://github.com/mordu646/familytux/pulls) schicken. Schreib dort bitte **keine Passwörter, PINs, privaten Adressen oder Namen** hinein, denn das kann jeder lesen.

## Wieder loswerden

1. Auf deinem PC die Seite des anderen PCs öffnen und links auf den Papierkorb klicken (oder im Reiter **Regeln** ganz unten auf **Diesen PC ganz entkoppeln …**), dann auf **Entkoppeln**. Der andere PC muss dafür an sein. FamilyTux räumt dort alles weg, was es mitgebracht hat: die Bildschirmzeit mit allen Sperren, sein Programm, sein Konto und seinen Schlüssel. War der Fernzugang (SSH) vorher aus, ist er danach wieder aus.
2. Am Ende steht da, was entfernt wurde und was blieb. Das Konto und die Dateien des Kindes bleiben, außer du setzt vor dem Entkoppeln den Haken zum Löschen. Das lässt sich nicht rückgängig machen.

   <img src="screenshots/de/unpair.png" width="340" alt="Die Liste nach dem Entkoppeln: entfernt und geblieben">

3. Willst du FamilyTux ganz loswerden, danach auf deinem PC: `sudo dnf remove familytux`

**Nur für den Notfall**, wenn dein PC weg ist oder das Entkoppeln nicht geht: Diese Befehle räumen am **anderen** PC von Hand auf. Meldet einer, dass es etwas nicht gibt, ist das in Ordnung. Die letzte Zeile lässt du weg, wenn du SSH dort selbst benutzt.

```bash
sudo hearthguard-agent uninstall
sudo dnf remove familytux familytux-client
sudo rm -f /etc/sudoers.d/familytux-konto
sudo rm -rf /etc/familytux
sudo rm -f /etc/ssh/sshd_config.d/00-familytux.conf
sudo systemctl try-reload-or-restart sshd
sudo sed -i '/^# FamilyTux Anfang/,/^# FamilyTux Ende/d' /etc/pam.d/sshd
sudo userdel -f -r familytux
sudo systemctl disable --now sshd
```
