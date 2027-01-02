"""Texte der Anleitung (DE/EN)."""
from .i18n import sprache

FEDORA = "BENUTZER ALL=(root) NOPASSWD:SETENV: /usr/bin/dnf, /usr/bin/flatpak, /usr/bin/systemctl reboot"
DEBIAN = "BENUTZER ALL=(root) NOPASSWD:SETENV: /usr/bin/apt-get, /usr/bin/flatpak, /usr/bin/systemctl reboot"

DE = [
    ("Wofür ist FamilyTux?",
     "FamilyTux zeigt dir, wie es deinen PCs geht, und hält sie aktuell. Es arbeitet über SSH mit den Schlüsseln "
     "dieses Geräts. Auf den PCs läuft dafür kein eigener Dienst.\n\n"
     "Gedacht ist es für Fedora, Debian und Ubuntu. Überwacht wird nur, solange die App läuft."),
    ("Schnellstart",
     "1. Hier in FamilyTux auf + klicken (Strg+N), dann auf „Neuen PC einladen …“, und die Installationsdatei speichern\n"
     "2. Auf dem anderen PC installieren, FamilyTux öffnen, auf „Koppeln“ klicken und hier die Zahl bestätigen\n"
     "3. Karte anklicken: Details, Updates, Software und Dienste\n\n"
     "Beide PCs müssen dafür im selben Netz sein. FamilyTux schaltet auf dem anderen PC SSH ein "
     "und hinterlegt dort einen eigenen Schlüssel dieses Geräts.\n\n"
     "Ist FamilyTux am anderen PC schon installiert, geht es auch per Code: dort auf „Diesen PC betreuen lassen“ klicken und den Code hier eintippen. Er gilt zehn Minuten und nur einmal.\n\n"
     "Server und PCs mit eigenem SSH-Zugang trägst du über „Ohne Code eintragen …“ ein."),
    ("Übersicht lesen",
     "• Grüner Punkt: Der PC antwortet\n"
     "• Gelber Punkt: Er ist da, aber die Anmeldung klappt nicht\n"
     "• Roter Punkt: Er ist nicht erreichbar\n\n"
     "Balken werden ab 80 % gelb und ab 92 % rot. „Speicher“ zeigt das vollste Dateisystem.\n\n"
     "LAN, WAN oder VPN sagt, über welchen Weg dieses Gerät den PC erreicht."),
    ("Updates",
     "• Nach Updates suchen: lädt die Paketlisten neu\n"
     "• Updates installieren: der Normalfall, auch für Flatpak-Programme\n"
     "• Updates mit Paket-Entfernung (nur Debian und Ubuntu): nur nötig, wenn danach noch etwas offen bleibt\n\n"
     "Vor dem Installieren siehst du, was neu dazukommt oder entfernt wird. „Im Hintergrund weiter“ schließt das Fenster, "
     "der Vorgang steht dann unten und du kannst weiterarbeiten. Bricht die Verbindung ab, "
     "läuft der Vorgang auf dem PC weiter. Deine geänderten Konfigurationsdateien bleiben erhalten.\n\n"
     "Ist ein PC gerade aus, tippst du auf seiner Seite auf „Updates nachholen“. FamilyTux beginnt damit, sobald er wieder da ist und "
     "FamilyTux läuft. Braucht der PC ein Passwort, fragt es vorher danach.\n\n"
     "Aufräumen entfernt Pakete, die nichts mehr braucht, zum Beispiel alte Kernel, und löscht heruntergeladene "
     "Paketdateien. Auch hier siehst du vorher, was wegfällt.\n\n"
     "Eine neue Ubuntu-Version zeigt FamilyTux nur an und installiert sie nie."),
    ("Neustart",
     "FamilyTux meldet, wenn ein Update einen Neustart verlangt oder ein neuer Kernel noch nicht aktiv ist. "
     "Vor dem Neustart fragt es nach und sagt dir, ob gerade jemand am Bildschirm sitzt. Danach ist der PC für kurze Zeit rot.\n\n"
     "Manche WLAN-Karten, zum Beispiel in älteren MacBooks, brauchen einen Treiber, der für jeden neuen Kernel erst gebaut wird. "
     "Fehlt er noch, warnt FamilyTux, denn ohne WLAN wäre der PC nach dem Neustart nicht mehr zu erreichen."),
    ("Software",
     "„Entdecken“ zeigt den Store des PCs mit Symbolen, Bereichen und Suche. Die Daten kommen aus demselben Katalog, den auch das "
     "Softwarecenter auf dem PC benutzt, bei Fedora also aus dessen Paketquellen und Flatpak. Gibt es eine App in beiden, wählst du "
     "die Quelle unter dem Knopf. Bildschirmfotos lädt FamilyTux von den Seiten der Projekte.\n\n"
     "„Installiert“ listet alles auf, was schon da ist, und findet über „Paket hinzufügen …“ auch Pakete ohne eigenes Fenster. Der Papierkorb entfernt, was jemand selbst installiert hat. Vorher siehst du immer, was noch mitkommt oder mitgeht.\n\n"
     "Flatpak-Programme, die ein Benutzer nur für sich installiert hat, stehen hier nicht. Updates für sie findet FamilyTux trotzdem, und für ein Kind kannst du sie im Reiter „Regeln“ übernehmen."),
    ("Mehrere PCs auf einmal",
     "Über den Knopf „Gruppen“ links in der Leiste legst du Gruppen an, zum Beispiel Familie, und hakst an, welche PCs dazugehören. In der Übersicht kannst du dann danach filtern.\n\n"
     "„Alle updaten“ in der Leiste spielt auf allen PCs die offenen Updates ein, ausgeschaltete holen sie später nach. Auf eine neue Version der Distribution springt dabei kein PC.\n\n"
     "Strg+M öffnet die Sammelaktion: Updates suchen oder installieren, ein Programm installieren, neu starten. Höchstens vier PCs "
     "sind gleichzeitig dran. Mit „Erst einer, dann der Rest“ geht es erst weiter, wenn der erste PC es geschafft hat. "
     "Beim Neustart werden PCs ausgelassen, an denen gerade jemand sitzt."),
    ("Zertifikate",
     "FamilyTux fragt auf dem PC die üblichen Web-Ports ab und zeigt, wie lange das ausgelieferte TLS-Zertifikat noch gilt. "
     "Ab drei Wochen vor dem Ablauf warnt es. Let's Encrypt erneuert normalerweise schon 30 Tage vorher, "
     "eine Warnung heißt also: Die Erneuerung klappt nicht.\n\n"
     "Liefert ein Webserver mehrere Seiten aus, siehst du nur das Standardzertifikat."),
    ("Einen PC einladen",
     "Mit „Neuen PC einladen …“ (über + oder Strg+N) macht dir FamilyTux eine Installationsdatei für genau einen PC. "
     "Den Namen denkst du dir aus, er muss nicht so lauten wie der PC selbst. Die Gruppe kannst du leer lassen.\n\n"
     "Darin steckt nur das kleine Programm für den anderen PC, nicht das ganze FamilyTux. Dort installieren, öffnen, auf „Koppeln“ klicken und hier bestätigen, dass beide dieselbe Zahl zeigen.\n\n"
     "• Beide PCs müssen im selben Netz sein, und FamilyTux muss auf beiden laufen\n"
     "• Die Datei gilt sieben Tage und nur einmal. Zurückziehen kannst du sie im selben Fenster\n"
     "• Sind die Zahlen verschieden, sag Nein: Dann ist es nicht der eingeladene PC\n"
     "• Ein Geheimnis steht nicht in der Datei, sie darf also ruhig auf einem USB-Stick liegen"),
    ("Verlauf und Benachrichtigungen",
     "Die Kurven reichen bis zu 30 Tage zurück. Aufgezeichnet wird auf diesem Gerät und nur, solange FamilyTux läuft.\n\n"
     "FamilyTux meldet sich, wenn ein PC verschwindet, ein Dienst ausfällt, der Speicher zu 90 % voll ist oder ein "
     "Zertifikat abläuft. Was beim Start schon so war, steht nur auf der Karte. Abschalten kannst du das links unten in den Einstellungen."),
    ("Woher kommt ein Paket?",
     "• Selbst installiert: von dir oder einem Installationsskript ausdrücklich gewünscht\n"
     "• Dazu nötig: kam als Abhängigkeit davon mit\n"
     "• Vom System: war von Anfang an da oder gehört zu den Grundpaketen\n\n"
     "Fedora merkt sich das selbst. Bei Debian und Ubuntu schließt FamilyTux es aus mehreren Hinweisen, einzelne Pakete können falsch einsortiert sein, "
     "vor allem auf PCs, die älter als ein Jahr sind."),
    ("Sicherung und Wiederherstellung",
     "Links in der Leiste unter „Sicherungen“ legst du Ziele an: Ordner auf diesem Gerät, OneDrive oder Google Drive. Beim PC wählst du unter „Sicherung“ eins davon, klickst auf ein Konto und hakst seine Ordner an. Ein Haken gilt für alles darin, auch für das, was später dazukommt. Systemordner stehen unter „Erweitert“. "
     "FamilyTux packt die Ordner auf dem PC, verschlüsselt sie auf diesem Gerät (AES-256), prüft das Archiv und lädt es hoch. "
     "Der PC bekommt keine Zugangsdaten zur Cloud.\n\n"
     "Dafür muss auf diesem Gerät kurz so viel Platz frei sein, wie das Archiv groß ist. Reicht er hier oder am Ziel vielleicht nicht, fragt FamilyTux vorher. Sicherungen laufen im Hintergrund, den Fortschritt siehst du unten im Fenster. Der betroffene PC ist so lange für Updates und Neustart gesperrt, die anderen kannst du weiter bedienen. FamilyTux muss dabei offen bleiben. Solange eine Sicherung läuft, geht das Gerät nicht von selbst in Bereitschaft. Zuklappen solltest du es trotzdem nicht. Für die Cloud brauchst du außerdem rclone.\n\n"
     "Beim Wiederherstellen holt „Nur zurückholen, was fehlt“ gelöschte Dateien zurück und lässt alles andere, wie es ist. „An den ursprünglichen Ort“ ersetzt auch neuere Fassungen durch die alten.\n\n"
     "Der Passwort-Hinweis liegt unverschlüsselt neben jedem Archiv, damit du ihn auch ohne dieses Gerät findest.\n\n"
     "Spielserver und Datenbanken am besten vorher anhalten, sonst kann eine Datei mitten in einer Änderung gesichert werden."),
    ("Wenn ein PC verloren ist",
     "1. Neuen PC aufsetzen und in FamilyTux eintragen\n"
     "2. Die Programme installieren, die die Ordner benutzen, und ihre Dienste stoppen\n"
     "3. Unter „Sicherung“ das Archiv wählen, auch unter „Von anderen PCs“, und an den ursprünglichen Ort wiederherstellen\n"
     "4. Dienste starten\n\n"
     "Gesichert sind nur die Ordner, keine Programme und kein ganzes System.\n\n"
     "Ohne FamilyTux geht es auch, die Archive sind normale Linux-Dateien:\n\ngpg -d DATEI.tar.gz.gpg | tar -xz"),
    ("FamilyTux auf einen neuen PC mitnehmen",
     "Der Knopf „FamilyTux sichern und umziehen …“ links in der Leiste speichert Geräte, Regeln, Einstellungen, das Protokoll und den Schlüssel zu deinen PCs in eine Datei, "
     "verschlüsselt mit einem Passwort. Heb sie nicht nur auf diesem PC auf.\n\n"
     "Auf dem neuen PC installierst du FamilyTux, klickst auf „Von einer Sicherung zurückholen …“ und wählst die Datei. Danach sind alle PCs wieder da, ohne neu zu koppeln.\n\n"
     "• Benutz FamilyTux danach nur noch auf dem neuen PC\n"
     "• Kommt ein PC dazu, speichere die Sicherung neu\n"
     "• Wer Datei und Passwort hat, kommt auf alle deine PCs. Ist beides in falschen Händen, entkopple die PCs und kopple sie neu\n"
     "• Die Sicherungen der anderen PCs und ihr Passwort sind nicht darin"),
    ("Bildschirmzeit",
     "Auf der Seite eines PCs gibt es den Reiter „Regeln“. Dort legst du bei Bedarf ein Konto ohne Administratorrechte an und richtest dafür ein, wie viele Minuten am Tag "
     "und zu welchen Uhrzeiten es an den PC darf. Gemeint ist immer das Konto des Kindes, deins bleibt frei. Fünf Minuten und eine Minute vor dem Ende kommt dort ein Hinweis, danach wird das Kind abgemeldet.\n\n"
     "• „Programme und Spiele fürs Kind …“ holt von einem anderen Konto, was das Kind noch nicht hat. Anmeldungen kommen nur mit, wenn du das einschaltest\n"
     "• „Webseiten und Programme“ legt fest, was für ein Kind unter 18 offen ist: alles außer deiner Liste oder nur deine Liste. Dort steht dann, wen man fragen kann. "
     "Du siehst nur, was gesperrt war, nicht, was sonst besucht wird. Ein VPN oder ein kopiertes Programm kann daran vorbeiführen\n"
     "• Bonuszeit gilt nur für heute und hebt „Jetzt sperren“ auf\n"
     "• Administratoren werden nie gesperrt, und ohne ein zweites Konto mit Administratorrechten richtet sich nichts ein\n"
     "• Der Not-Aus hebt alle Sperren auf, auch am PC selbst, falls dein Gerät einmal nicht da ist\n"
     "• Ist der PC aus, merkt sich FamilyTux die Änderung und schickt sie, sobald er erreichbar ist und FamilyTux läuft\n\n"
     "Auf dem PC des Kindes geht nach dem Anmelden ein kleines Fenster mit der Restzeit und Antworten auf einfache Fragen auf. Unter Fedora bringt FamilyTux dieses kleine Programm selbst dorthin und hält es auf Stand. "
     "Legst du im Reiter „Regeln“ eine PIN fest, kann ein Elternteil dort um 15 Minuten verlängern, auch wenn dein Gerät aus ist. Das geht, solange das Kind angemeldet ist, "
     "und noch zwei Minuten nach dem Ende. „Jetzt sperren“ hebt die PIN nicht auf.\n\n"
     "Mit einem Knopf kann das Kind um 15 Minuten mehr bitten. Du bekommst dann eine Benachrichtigung und sagst Ja oder Nein. Dafür muss FamilyTux bei dir laufen. "
     "Fragen geht, solange das Kind angemeldet ist, und höchstens alle zehn Minuten.\n\n"
     "Das Zählen und Sperren übernimmt der Dienst von Hearthguard, den Woitzi geschrieben hat. Er läuft auf dem PC des Kindes auch ohne dein Gerät weiter. "
     "Die Namen der Spiele fragt FamilyTux beim Steam-Shop ab und schickt dafür nur die Nummer des Spiels."),
    ("Blick auf den Bildschirm",
     "Das Auge links auf der Seite eines PCs zeigt dir seinen Bildschirm, und zwar nur, solange das Fenster offen ist. "
     "Am anderen PC leuchtet dabei immer das orange Zeichen von GNOME, das lässt sich nicht abschalten. Ein Klick darauf beendet den Blick.\n\n"
     "Steuern: Oben im Fenster übernimmst du Maus und Tastatur. Am anderen PC steht dabei immer ein Hinweis. "
     "Den Knopf mit den Punkten brauchst du statt der Super-Taste, die bleibt bei dir. Zeichen, die es auf der Tastatur des anderen PCs nicht gibt, kommen nicht an, zum Beispiel ü bei einer englischen.\n\n"
     "Ob man es dort ablehnen kann, hängt davon ab, wer an dem PC sitzt. Das wählst du beim Einrichten der Bildschirmzeit oder beim ersten Steuern, ändern kannst du es in der Übersicht des PCs oder mit dem Knopf mit den Personen über dem Bild:\n\n"
     "• Unter 12: Es beginnt sofort und lässt sich nicht ablehnen\n"
     "• 12 bis 17: Es wird gefragt. Zweimal am Tag geht ein Nein, beim dritten Mal beginnt es trotzdem\n"
     "• Ab 18: Es wird gefragt, und ein Nein gilt\n\n"
     "Die Stufe gilt für das Konto des Kindes, alle anderen Konten auf dem PC werden wie Erwachsene gefragt. Ein Klick auf das orange Zeichen beendet auch das Steuern, bei Jugendlichen zählt er als Nein.\n\n"
     "• Es muss jemand angemeldet sein, und der PC braucht GNOME\n"
     "• Hat er mehrere Bildschirme, wechselst du mit dem Knopf oben rechts\n"
     "• Vollbild mit F11, zurück und schließen mit Esc\n\n"
     "Dateien: Zieh sie in dieses Fenster, oder klick auf den Knopf mit dem Pfeil. Sie landen dort in den Downloads des angemeldeten Kontos, auch ganze Ordner. Der Knopf daneben holt etwas von dort. Der Knopf mit dem Klemmbrett schickt deine Zwischenablage hinüber oder holt die von dort. Am anderen PC steht jedes Mal ein Hinweis, und Erwachsene werden gefragt, bevor du ihre Dateien siehst.\n\n"
     "Die Bilder kommen über die SSH-Verbindung, gespeichert wird nichts."),
    ("Videoanruf",
     "Der Hörer links auf der Seite eines PCs ruft dort an, im Fenster mit dem Bildschirm gibt es ihn auch. Am anderen PC füllt der Anruf den ganzen Bildschirm. "
     "Kamera und Mikrofon dort gehen immer erst an, wenn jemand auf „Annehmen“ klickt.\n\n"
     "Ob man ablehnen kann, richtet sich nach derselben Altersstufe wie beim Steuern. Unter 12 Jahren geht der Anruf sofort auf, bei Jugendlichen nach dem zweiten Nein oder wenn niemand reagiert. Dann sieht und hört man dich dort schon, du aber noch nichts von drüben.\n\n"
     "• Oben im Bild steht immer, ob deine Kamera und dein Mikrofon an sind. Beides lässt sich einzeln ausschalten\n"
     "• Auflegen können beide Seiten, danach ist alles wieder aus. Ging der Anruf ungefragt auf, legst nur du auf\n"
     "• Von dort aus kann man dich auch anrufen, solange FamilyTux bei dir offen ist: ein Kind in seinem Fenster, wenn die Bildschirmzeit eingerichtet ist, Erwachsene, wenn sie dort FamilyTux öffnen\n"
     "• Wie du dort heißt, zum Beispiel „Papa anrufen“, legst du in der Übersicht des PCs unter „Wer benutzt diesen PC?“ fest\n"
     "• Der andere PC braucht Fedora. Das kleine Programm dafür kommt von hier, dort musst du nichts installieren\n"
     "• Hört ihr euch doppelt, hilft das Paket gstreamer1-plugins-bad-free oder ein Kopfhörer\n\n"
     "Bild und Ton laufen nur über die SSH-Verbindung zwischen den beiden PCs, gespeichert wird nichts."),
    ("Nachrichten vom anderen PC",
     "Am anderen PC gibt es im kleinen Fenster „Ich brauche Hilfe“, „Datei schicken …“ und „Um eine Datei bitten …“. Die Nachricht steht hier unten im Fenster, bis du sie beantwortest. Ist FamilyTux zu, wartet sie dort.\n\n"
     "• Dateien kommen erst, wenn du auf „Annehmen“ klickst, und liegen dann in deinen Downloads\n"
     "• Bei „Ich brauche Hilfe“ kommt nur Text, nie ein Bild vom Bildschirm. Bleib ruhig und frag nach. Bei Gefahr ruf die Polizei\n"
     "• Es geht nur bei gekoppelten PCs\n\n"
     "Was war, steht im Protokoll: Klick links auf die Uhr. In der Übersicht zeigt sie alle PCs, auf der Seite eines PCs nur ihn. Speichern lässt es sich als Tabelle."),
    ("Wenn etwas auffällt",
     "Bei Kindern unter 18 sagt FamilyTux Bescheid, wenn jemand dreimal am Tag dasselbe Gesperrte öffnet, dreimal eine falsche PIN eingibt, ein VPN oder Tor benutzt oder den Schutz abschaltet. Bei einer Webseite mit einem Schlagwort im Namen kommt der Hinweis sofort.\n\n"
     "Es steht im Reiter „Regeln“ unter „Aufgefallen“, und dort lässt es sich auch abschalten. Chats, Mails und Tasten liest FamilyTux nie. Schlagwörter legst du unter „Webseiten“ fest, sie gelten nur für den Namen der Seite."),
    ("Rechte auf den PCs",
     "Gekoppelte PCs bekommen ein eigenes Konto namens familytux. Es hat kein Passwort, steht nicht im Anmeldebildschirm und lässt sich nur mit dem Schlüssel "
     "dieses Geräts benutzen. Damit darf es dort alles. Verschlüssle also dein Gerät und sperr den Bildschirm, wenn du weggehst. "
     "Entfernst du den PC aus FamilyTux, verschwindet das Konto wieder.\n\n"
     "Für PCs, die du ohne Koppeln einträgst, gilt: Anzeigen geht mit einem normalen Benutzer. Für Updates, Software und Neustart braucht er Administratorrechte. "
     "FamilyTux fragt dann nach seinem Passwort und merkt es sich nur, bis du die App schließt.\n\n"
     "Wer das Passwort nicht jedes Mal eingeben will, kann es für diese Befehle abschalten. Auf dem PC ausführen:\n\n"
     "sudo visudo -f /etc/sudoers.d/familytux\n\n"
     f"und die passende Zeile eintragen, BENUTZER ersetzen. Fedora:\n\n{FEDORA}\n\nDebian und Ubuntu:\n\n{DEBIAN}\n\n"
     "Sicherungen von Systemordnern und von persönlichen Ordnern anderer Konten gehen im Moment nur so, dafür hängst du noch an:\n\n, /usr/bin/tar\n\n"
     "Wer diese Programme als root starten darf, kann damit praktisch alles auf dem PC. "
     "Pass auf den SSH-Schlüssel also gut auf."),
    ("Den Zugang absichern",
     "Von unterwegs: Der Knopf mit dem Schild links in der Leiste öffnet einen Tunnel, über den du deine PCs auch aus einem fremden Netz erreichst. Du wählst, ob er über deinen eigenen kleinen Server läuft oder direkt von Gerät zu Gerät, mit einem DNS-Anbieter deiner Wahl. Direkt geht es nicht in jedem Netz. Hindurch geht nur FamilyTux, und im Fenster siehst du jedes Gerät und ob der Weg gerade geht.\n\n"
     "Schlüssel schützen: Der Knopf mit dem Schlüssel links in der Leiste gibt dem Schlüssel zu deinen PCs eine Passphrase. Dann nützt eine Kopie der Datei allein niemandem etwas. "
     "Mit „Im Schlüsselbund merken“ fragt FamilyTux nicht bei jedem Start. Schreib sie dir auf: Vergisst du sie, musst du alle PCs neu koppeln.\n\n"
     "SSH nur mit Schlüssel: Der Schalter steht in der Übersicht eines PCs ganz unten. Danach kommt dort niemand mehr mit einem Passwort über das Netz hinein. "
     "Am PC selbst ändert sich nichts. FamilyTux prüft vorher und nachher, ob es noch hineinkommt, und das Entkoppeln nimmt die Einstellung zurück."),
    ("Mehrere Geräte",
     "In der Übersicht kannst du links in der Leiste die Geräteliste exportieren und auf einem anderen Gerät importieren. "
     "Sie enthält Adressen und Benutzer, aber keine Schlüssel. Jedes Gerät braucht seinen eigenen Schlüssel auf den PCs."),
    ("Tipps und Fehlerbehebung",
     "• Schlüssel abgelehnt: Stimmt der Benutzer? Auf Oracle-VMs heißt er oft ubuntu\n"
     "• Nach einer Ablehnung wartet FamilyTux auf „Neu abfragen“ (F5), damit fail2ban dich nicht sperrt\n"
     "• PC unbekannt: einmal im Terminal verbinden\n"
     "• Vulkan-Warnungen beim Start im Terminal sind harmlos\n"
     "• Grafikfehler: mit GSK_RENDERER=cairo starten"),
    ("Dateien und Pfade",
     "~/.config/familytux/server.json – Geräteliste\n"
     "~/.config/familytux/einladungen.json – offene Einladungen\n"
     "~/.config/familytux/nachholen.json – PCs mit vorgemerkten Updates\n"
     "~/.config/familytux/zeiten.json – Regeln und gezählte Bildschirmzeit\n"
     "~/.config/familytux/einstellungen.json – Sprache, Darstellung und Größe der Leiste\n"
     "~/.config/familytux/sicherung.json – Ordner und Ziel der Sicherungen\n"
     "~/.config/familytux/rclone.conf – Zugang zum Cloud-Speicher, geheim halten\n"
     "~/.local/state/familytux/verlauf.db – Verlauf der Messwerte, höchstens 90 Tage\n"
     "~/.local/state/familytux/protokoll.db – Protokoll, höchstens ein Jahr\n"
     "~/.ssh/familytux – der Schlüssel für gekoppelte PCs, geheim halten\n"
     "~/.ssh/ – deine anderen Schlüssel, FamilyTux überlässt sie ganz dem ssh-Programm"),
]

EN = [
    ("What is FamilyTux for?",
     "FamilyTux shows how your PCs are doing and keeps them up to date. It works over SSH with this device's keys. "
     "No extra service runs on the PCs.\n\n"
     "It is made for Fedora, Debian and Ubuntu. Monitoring only happens while the app is running."),
    ("Quick start",
     "1. Here in FamilyTux, click + (Ctrl+N), then “Invite a new PC …”, and save the install file\n"
     "2. Install it on the other PC, open FamilyTux, click “Pair” and confirm the number here\n"
     "3. Click its card: details, updates, software and services\n\n"
     "Both PCs have to be on the same network. FamilyTux turns on SSH on the other PC "
     "and stores a key of this device there.\n\n"
     "If FamilyTux is already installed on the other PC, a code works too: click “Have this PC looked after” there and type the code here. It is valid for ten minutes and only once.\n\n"
     "Servers and PCs with their own SSH access go in through “Add without a code …”."),
    ("Reading the overview",
     "• Green dot: the PC answers\n"
     "• Yellow dot: it is there, but signing in fails\n"
     "• Red dot: it is unreachable\n\n"
     "Bars turn yellow at 80 % and red at 92 %. “Storage” shows the fullest file system.\n\n"
     "LAN, WAN or VPN tells you which route this device takes to the PC."),
    ("Updates",
     "• Check for updates: reloads the package lists\n"
     "• Install updates: the normal case, also for Flatpak apps\n"
     "• Updates with package removal (Debian and Ubuntu only): only needed if something is still open afterwards\n\n"
     "Before installing you see what gets added or removed. “Continue in background” closes the window, "
     "the task then sits at the bottom and you can carry on. If the connection drops, "
     "the task keeps running on the PC. Your changed configuration files are kept.\n\n"
     "If a PC is switched off, choose “Update when back” on its page. FamilyTux starts as soon as the PC is back and FamilyTux is running. "
     "If the PC needs a password, it asks for it first.\n\n"
     "Clean up removes packages nothing needs any more, such as old kernels, and deletes downloaded package files. "
     "Here too you see beforehand what goes.\n\n"
     "FamilyTux only points out a new Ubuntu release and never installs it."),
    ("Restart",
     "FamilyTux tells you when an update requires a restart or a new kernel is not active yet. "
     "It asks before restarting and tells you if someone is at the screen. The PC will then be red for a short time.\n\n"
     "Some Wi-Fi cards, for example in older MacBooks, need a driver that has to be built for every new kernel. "
     "If it is still missing, FamilyTux warns you, because without Wi-Fi the PC would be unreachable after the restart."),
    ("Software",
     "“Explore” shows the PC's store with icons, categories and search. The data comes from the same catalogue that the software centre "
     "on the PC uses, on Fedora that is its package sources and Flatpak. If an app is in both, you choose the source below the button. "
     "FamilyTux loads screenshots from the projects' websites.\n\n"
     "“Installed” lists what is already there, and “Add package …” also finds packages without a window. The bin removes what someone installed on purpose. You always see beforehand what else comes or goes.\n\n"
     "Flatpak apps that a user installed only for themselves are not listed here. FamilyTux still finds updates for them, and you can take them over for a child in the “Rules” tab."),
    ("Several PCs at once",
     "The “Groups” button in the toolbar on the left creates groups, for example Family, and lets you tick the PCs in them. You can then filter the overview by it.\n\n"
     "“Update all” in the toolbar installs the open updates on all PCs, PCs that are off catch up later. "
     "No PC jumps to a new version of its distribution.\n\n"
     "Ctrl+M opens the action for several PCs: check for or install updates, install a program, restart. At most four PCs "
     "run at the same time. With “One first, then the rest”, the others only start once the first PC has succeeded. "
     "Restarting skips PCs with someone at the screen."),
    ("Certificates",
     "FamilyTux checks the usual web ports on the PC and shows how long the TLS certificate in use is still valid. "
     "It warns from three weeks before expiry. Let's Encrypt normally renews 30 days ahead, "
     "so a warning means that the renewal is not working.\n\n"
     "If a web server hosts several sites, you only see the default certificate."),
    ("Inviting a PC",
     "“Invite a new PC …” (through + or Ctrl+N) makes an install file for exactly one PC. "
     "You make up the name, it does not have to match the name of the PC itself. You can leave the group empty.\n\n"
     "It only contains the small program for the other PC, not the whole FamilyTux. Install it there, open it, click “Pair” and confirm here that both show the same number.\n\n"
     "• Both PCs have to be on the same network, and FamilyTux has to run on both\n"
     "• The file is valid for seven days and only once. You can withdraw it in the same window\n"
     "• If the numbers differ, say no: then it is not the invited PC\n"
     "• The file contains no secret, so it may well sit on a USB stick"),
    ("History and notifications",
     "The charts go back up to 30 days. Values are recorded on this device and only while FamilyTux is running.\n\n"
     "FamilyTux notifies you when a PC disappears, a service fails, storage is 90 % full or a certificate is expiring. "
     "Anything that was already the case at startup is only shown on the card. You can turn this off in the settings at the bottom left."),
    ("Where does a package come from?",
     "• Installed by you: explicitly requested by you or an install script\n"
     "• Dependencies: came along with those\n"
     "• From the system: there from the start or part of the base packages\n\n"
     "Fedora keeps track of this itself. On Debian and Ubuntu, FamilyTux infers it from several hints, so single packages can be sorted wrongly, "
     "especially on PCs older than a year."),
    ("Backup and restore",
     "Under “Backups” in the toolbar on the left you add destinations: folders on this device, OneDrive or Google Drive. On the PC's page under “Backup” you pick one of them, click an account and tick its folders. A tick covers everything inside, including what is added later. System folders are under “Advanced”. "
     "FamilyTux packs the folders on the PC, encrypts them on this device (AES-256), verifies the archive and uploads it. "
     "The PC never gets your cloud credentials.\n\n"
     "This device briefly needs as much free space as the archive takes. If space may run out here or at the destination, FamilyTux asks first. Backups run in the background, with progress shown at the bottom of the window. Updates and restarts are locked for that PC meanwhile, the others stay usable. FamilyTux has to stay open. While a backup is running, the device does not go to sleep on its own. Still, do not close the lid. The cloud also needs rclone.\n\n"
     "When restoring, “Only bring back what is missing” returns deleted files and leaves everything else as it is. “To the original location” also replaces newer versions with the old ones.\n\n"
     "The password hint is stored unencrypted next to every archive, so you can find it without this device.\n\n"
     "Best stop game servers and databases first, otherwise a file may be saved in the middle of a change."),
    ("If a PC is lost",
     "1. Set up a new PC and add it to FamilyTux\n"
     "2. Install the programs that use the folders and stop their services\n"
     "3. Under “Backup” pick the archive, also under “From other PCs”, and restore it to the original location\n"
     "4. Start the services\n\n"
     "Only the folders are backed up, not programs or a whole system.\n\n"
     "It also works without FamilyTux, the archives are ordinary Linux files:\n\ngpg -d FILE.tar.gz.gpg | tar -xz"),
    ("Taking FamilyTux to a new PC",
     "The button “Back up and move FamilyTux …” in the toolbar on the left saves PCs, rules, settings, the log and the key to your PCs in one file, "
     "encrypted with a password. Do not keep it on this PC only.\n\n"
     "On the new PC, install FamilyTux, click “Bring back from a backup …” and choose the file. All PCs are back then, without pairing again.\n\n"
     "• Only use FamilyTux on the new PC afterwards\n"
     "• When a PC is added, save the backup again\n"
     "• Whoever has the file and the password can get into all your PCs. If both are in the wrong hands, unpair the PCs and pair them again\n"
     "• The backups of the other PCs and their password are not in it"),
    ("Screen time",
     "The page of a PC has a “Rules” tab. There you create an account without administrator rights if needed, and decide for it how many minutes per day "
     "and at what times it may use the PC. This always means the child's account, yours stays free. Five minutes and one minute before the end a notice appears there, then the child is logged out.\n\n"
     "• “Programs and games for the child …” brings what the child does not have yet from another account. Sign-ins only come along if you turn that on\n"
     "• “Websites and programs” decides what is open for a child under 18: everything except your list, or only your list. The other PC then says who to ask. "
     "You only see what was blocked, not what else is visited. A VPN or a copied program can lead past it\n"
     "• Bonus time only counts for today and lifts “Lock now”\n"
     "• Administrators are never locked, and nothing is set up without a second account that has administrator rights\n"
     "• The emergency off lifts all locks, also on the PC itself in case your device is not around\n"
     "• If the PC is off, FamilyTux remembers the change and sends it once the PC is reachable and FamilyTux is running\n\n"
     "On the child's PC, a small window with the time left and answers to simple questions opens after logging in. On Fedora, FamilyTux brings this small program there itself and keeps it up to date. "
     "If you set a PIN in the “Rules” tab, a parent can add 15 minutes there, even while your device is off. This works while the child is logged in "
     "and for two more minutes after the end. The PIN does not lift “Lock now”.\n\n"
     "With a button the child can ask for 15 more minutes. You then get a notification and say yes or no. FamilyTux has to be running on your side for this. "
     "Asking works while the child is logged in, and at most every ten minutes.\n\n"
     "Counting and locking is done by the Hearthguard service, written by Woitzi. It keeps running on the child's PC without your device. "
     "FamilyTux looks up the names of games in the Steam store and only sends the number of the game."),
    ("View the screen",
     "The eye on the left of a PC's page shows you its screen, but only as long as the window is open. "
     "GNOME's orange sign is always lit on the other PC while you do, it cannot be turned off. A click on it stops the viewing.\n\n"
     "Control: at the top of the window you take over mouse and keyboard. The other PC always shows a notice meanwhile. "
     "Use the button with the dots instead of the Super key, which stays with you. Characters that the other PC's keyboard does not have do not arrive, for example ü on an English one.\n\n"
     "Whether it can be declined there depends on who uses the PC. You choose that when setting up screen time or when you first take control, and change it in the PC's Overview or with the button with the people above the picture:\n\n"
     "• Under 12: it starts at once and cannot be declined\n"
     "• 12 to 17: it asks. A no works twice a day, the third time it starts anyway\n"
     "• 18 and older: it asks, and a no counts\n\n"
     "The tier applies to the child's account, all other accounts on the PC are asked like adults. A click on the orange sign ends the control too, for teenagers it counts as a no.\n\n"
     "• Somebody has to be logged in, and the PC needs GNOME\n"
     "• If it has several screens, switch with the button at the top right\n"
     "• Full screen with F11, back and close with Esc\n\n"
     "Files: drag them into this window, or click the button with the arrow. They land in the Downloads of the account logged in there, whole folders, too. The button next to it gets something from there. The button with the clipboard sends yours over or gets the one from there. The other PC shows a notice each time, and adults are asked before you see their files.\n\n"
     "The pictures come over the SSH connection, nothing is stored."),
    ("Video call",
     "The receiver on the left of a PC's page calls that PC, and it is also in the window with the screen. On the other PC, the call fills the whole screen. "
     "The camera and microphone there only ever turn on when somebody clicks “Accept”.\n\n"
     "Whether it can be declined follows the same age tier as taking control. Under 12 the call opens at once, for teenagers after the second no or if nobody reacts. They can then already see and hear you, but you get nothing from there yet.\n\n"
     "• The top of the picture always says whether your camera and microphone are on. You can turn off each of them\n"
     "• Both sides can hang up, and then everything is off again. If the call opened without being accepted, only you hang up\n"
     "• They can call you from there, too, while FamilyTux is open on your PC: a child in its window if screen time is set up, adults after opening FamilyTux there\n"
     "• What you are called there, such as “Call Dad”, is set in the PC's Overview under “Who uses this PC?”\n"
     "• The other PC needs Fedora. The small program for this comes from here, there is nothing to install there\n"
     "• If you hear yourselves twice, the package gstreamer1-plugins-bad-free or headphones help\n\n"
     "Picture and sound only travel over the SSH connection between the two PCs, nothing is stored."),
    ("Messages from the other PC",
     "The small window on the other PC has “I need help”, “Send a file …” and “Ask for a file …”. The message stays at the bottom of the window here until you answer it. If FamilyTux is closed, it waits there.\n\n"
     "• Files only come when you click “Accept”, and are then in your Downloads\n"
     "• “I need help” only sends text, never a picture of the screen. Stay calm and ask. If there is danger, call the police\n"
     "• It only works with paired PCs\n\n"
     "The log shows what happened: click the clock on the left. In the overview it shows all PCs, on the page of a PC only that one. It can be saved as a table."),
    ("When something stands out",
     "For children under 18, FamilyTux tells you when somebody opens the same blocked thing three times a day, types a wrong PIN three times, uses a VPN or Tor, or turns the protection off. For a website with a keyword in its name, you are told right away.\n\n"
     "It is in the “Rules” tab under “Noticed”, and can be turned off there, too. FamilyTux never reads chats, mails or keys. You set keywords under “Websites”, they only apply to the name of the site."),
    ("Permissions on the PCs",
     "Paired PCs get an account of their own called familytux. It has no password, does not show up on the login screen and only works with this device's key. "
     "It may do anything there. So encrypt your device and lock its screen when you leave. "
     "If you remove the PC from FamilyTux, the account goes away again.\n\n"
     "For PCs you add without pairing: viewing works with a normal user. Updates, software and restarts need administrator rights. "
     "FamilyTux then asks for that user's password and only remembers it until you close the app.\n\n"
     "If you do not want to enter the password every time, you can turn it off for these commands. Run this on the PC:\n\n"
     "sudo visudo -f /etc/sudoers.d/familytux\n\n"
     f"and add the matching line, replacing USER. Fedora:\n\n{FEDORA.replace('BENUTZER', 'USER')}\n\n"
     f"Debian and Ubuntu:\n\n{DEBIAN.replace('BENUTZER', 'USER')}\n\n"
     "Backing up system folders and the personal folders of other accounts currently only works this way, append this for it:\n\n, /usr/bin/tar\n\n"
     "Anyone who may run these programs as root can do practically anything on the PC. "
     "So take good care of the SSH key."),
    ("Securing access",
     "On the go: the button with the shield in the toolbar on the left opens a tunnel that reaches your PCs from another network, too. You choose whether it runs over a small server of your own or straight from device to device, with a DNS provider of your choice. The direct way does not work in every network. Only FamilyTux goes through it, and the window shows every device and whether the way works right now.\n\n"
     "Protect the key: the button with the key in the toolbar on the left gives the key to your PCs a passphrase. A copy of the file alone is then of no use to anybody. "
     "With “Remember in the keyring”, FamilyTux does not ask at every start. Write it down: if you forget it, you have to pair all PCs again.\n\n"
     "SSH with a key only: the switch is at the very bottom of a PC's overview. After that, nobody gets in there over the network with a password. "
     "Nothing changes at the PC itself. FamilyTux checks before and after that it can still get in, and unpairing takes the setting back."),
    ("Several devices",
     "The toolbar on the left of the overview lets you export the PC list and import it on another device. "
     "It contains addresses and users, but no keys. Each device needs its own key on the PCs."),
    ("Tips and troubleshooting",
     "• Key rejected: is the user correct? On Oracle VMs it is often ubuntu\n"
     "• After a rejection FamilyTux waits for “Refresh” (F5), so fail2ban does not lock you out\n"
     "• Unknown PC: connect once in the terminal\n"
     "• Vulkan warnings when starting from a terminal are harmless\n"
     "• Rendering glitches: start with GSK_RENDERER=cairo"),
    ("Files and paths",
     "~/.config/familytux/server.json – PC list\n"
     "~/.config/familytux/einladungen.json – open invitations\n"
     "~/.config/familytux/nachholen.json – PCs with scheduled updates\n"
     "~/.config/familytux/zeiten.json – rules and counted screen time\n"
     "~/.config/familytux/einstellungen.json – language, appearance and toolbar size\n"
     "~/.config/familytux/sicherung.json – backup folders and destination\n"
     "~/.config/familytux/rclone.conf – cloud storage access, keep it secret\n"
     "~/.local/state/familytux/verlauf.db – history of readings, 90 days at most\n"
     "~/.local/state/familytux/protokoll.db – the log, one year at most\n"
     "~/.ssh/familytux – the key for paired PCs, keep it secret\n"
     "~/.ssh/ – your other keys, FamilyTux leaves them entirely to the ssh program"),
]


def kapitel():
    return EN if sprache() == "en" else DE
