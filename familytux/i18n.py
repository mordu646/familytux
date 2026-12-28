"""Sprache und Einstellungen. Deutsch steht im Code, hier stehen die englischen Texte."""
import json
import os

from .pfade import EINSTELLUNGEN

EN = {
    # Status und Marken
    "Verbinde …": "Connecting …", "Online": "Online", "Nicht erreichbar": "Unreachable", "Problem": "Problem",
    "{} Update": "{} update", "{} Updates": "{} updates", ", {} Sicherheit": ", {} security",
    "Neustart nötig": "Restart needed", "{} Dienst fehlgeschlagen": "{} service failed",
    "{} Dienste fehlgeschlagen": "{} services failed", "Kein Ping ins Internet": "No ping to the internet",
    "Alles aktuell": "Up to date",
    # PC-Seite
    "Übersicht": "Overview", "Updates": "Updates", "Software": "Software", "Dienste": "Services", "Speicher": "Storage",
    "Empfang ↓": "Download ↓", "Versand ↑": "Upload ↑", "System": "System", "CPU": "CPU", "RAM": "RAM",
    "Terminal öffnen": "Open terminal", "Bearbeiten …": "Edit …", "Entfernen …": "Remove …", "Menü": "Menu",
    "PC neu starten": "Restart PC", "Neu abfragen": "Refresh", "Nicht geladen": "Not loaded",
    "Paket suchen": "Search packages", "Dienst suchen": "Search services",
    "Betriebssystem": "Operating system", "Kernel": "Kernel", "Laufzeit": "Uptime", "Last": "Load",
    "Verbindung zu diesem Gerät": "Connection to this device", "Internet vom PC aus": "Internet from the PC",
    "Neustart": "Restart", "Fehlgeschlagene Dienste": "Failed services",
    "{} (1, 5, 15 Min.) bei {} Kernen": "{} (1, 5, 15 min) on {} cores", ", Swap {} von {}": ", swap {} of {}",
    "{} von {}": "{} of {}", "Über Zwischenserver": "Via jump host", "Nicht messbar, ping fehlt": "Not measurable, ping is missing",
    "Keine Antwort auf Ping": "No reply to ping", "Erreichbar, {} ms": "Reachable, {} ms", "Nicht nötig": "Not needed",
    "Keine": "None", "Aktiv": "Active", "Fehlgeschlagen": "Failed", "Inaktiv": "Inactive", "Startet": "Starting",
    "Update da": "Update", "Unvollständig": "Incomplete", "vor {} Min.": "{} min ago", "jetzt": "now",
    "Updates installieren": "Install updates", "Updates mit Paket-Entfernung": "Updates with package removal",
    "Nach Updates suchen": "Check for updates", "Neu starten …": "Restart …", "Sicherheit": "Security",
    "Neue Hauptversion, kein normales Update. FamilyTux installiert sie nicht. Vor dem Umstieg ein Backup machen "
    "und prüfen, ob deine Dienste die neue Version unterstützen.":
        "A new major release, not a normal update. FamilyTux does not install it. Before switching, make a backup "
        "and check that your services support the new release.",
    "Ubuntu {} ist verfügbar": "Ubuntu {} is available",
    "Paketlisten zuletzt geladen vor {}.": "Package lists last loaded {} ago.",
    "Die Paketlisten wurden noch nie geladen.": "The package lists have never been loaded.",
    " Zurückgehalten: {}.": " Held back: {}.",
    "\nBeide Update-Knöpfe bleiben bei {}. Der mit Paket-Entfernung ist nur nötig, wenn nach "
    "„Updates installieren“ noch etwas offen bleibt.":
        "\nBoth update buttons stay on {}. The one with package removal is only needed if something is still "
        "open after “Install updates”.",
    "Alles installiert, keine Updates offen. ": "Everything is installed, no updates open. ",
    "Aufräumen …": "Clean up …", "Aufräumen": "Clean up", "Räumt auf …": "Cleaning up …", "„{}“ aufräumen?": "Clean up “{}”?",
    "Der laufende Kernel würde entfernt. Bitte den PC zuerst neu starten.":
        "The running kernel would be removed. Please restart the PC first.",
    "Es gibt nichts aufzuräumen.": "There is nothing to clean up.",
    "Nicht mehr benötigte Pakete ({}): {}": "Packages no longer needed ({}): {}",
    "Heruntergeladene Paketdateien: {}": "Downloaded package files: {}",
    "Alle": "All", "Selbst installiert": "Installed by you", "Dazu nötig": "Dependencies", "Vom System": "From the system",
    "10 Minuten": "10 minutes", "24 Stunden": "24 hours", "7 Tage": "7 days", "30 Tage": "30 days",
    "Speicher (vollstes Dateisystem)": "Storage (fullest file system)",
    "Aufgezeichnet wird nur, solange FamilyTux läuft. Lücken sind Zeiten ohne Messung.":
        "Values are only recorded while FamilyTux is running. Gaps are times without readings.",
    # Zertifikate
    "Zertifikate": "Certificates", "Zertifikat abgelaufen": "Certificate expired", "Zertifikat läuft ab": "Certificate expiring",
    "Auf den üblichen Web-Ports keine gefunden": "None found on the usual web ports",
    "{} ist abgelaufen": "{} has expired", "{}: noch {} Tage gültig": "{}: valid for {} more days",
    "{}: noch 1 Tag gültig": "{}: valid for 1 more day",
    # Benachrichtigungen
    "Benachrichtigungen": "Notifications", "{} ist nicht erreichbar": "{} is unreachable",
    "{} ist wieder erreichbar": "{} is reachable again", "Kein PC ist erreichbar": "No PC is reachable",
    "Vielleicht liegt es am Netz dieses Geräts.": "It may be this device's network.",
    "Dienst auf {} fehlgeschlagen": "Service failed on {}", "Speicher auf {} fast voll": "Storage on {} almost full",
    "{} % belegt": "{} % used", "Zertifikat auf {}": "Certificate on {}",
    # Sicherung
    "Sicherungen": "Backups", "Sicherungen …": "Backups …", "Keiner": "None",
    "Details": "Details", "Schließen": "Close", "Schritt {} von 3": "Step {} of 3", "Antworten …": "Answer …", "Wartet auf deine Antwort": "Waiting for your answer",
    "„{}“ wiederherstellen": "Restore “{}”", "Aus dieser Sicherung wird gerade wiederhergestellt.": "A restore from this backup is in progress.",
    "Trotzdem schließen?": "Close anyway?", "Abbrechen und schließen": "Cancel and close", "Weiterlaufen lassen": "Keep running",
    "Das läuft noch: {}. Beim Schließen wird es abgebrochen, und es bleibt keine Sicherung zurück.":
        "Still running: {}. Closing cancels it, and no backup is left behind.",
    "Ziele": "Destinations", "Ziel hinzufügen …": "Add destination …", "Ziel entfernen": "Remove destination", "Bitte wählen": "Please choose",
    "Welches Ziel und welche Ordner ein PC benutzt, wählst du bei ihm unter „Sicherung“.":
        "You choose the destination and folders of each PC on its page under “Backup”.",
    "{} frei": "{} free", "Freier Platz unbekannt": "Free space unknown",
    "Die Sicherungen dort bleiben liegen. PCs, die hierhin gesichert haben, brauchen danach ein neues Ziel.":
        "The backups there stay. PCs that were backed up to it will need a new destination.",
    "Eine Sicherung läuft": "A backup is running", "Der Platz könnte nicht reichen": "There may not be enough space",
    "Trotzdem versuchen": "Try anyway", "Die Ordner sind ungepackt {} groß.": "The folders take up {} unpacked.",
    "Am Ziel ({}) sind nur {} frei.": "The destination ({}) only has {} free.",
    "Auf diesem Gerät sind nur {} für den Zwischenspeicher frei.": "This device only has {} free for the temporary copy.",
    "Gepackt werden sie kleiner, oft aber nicht viel. Reicht der Platz nicht, bricht FamilyTux ab und lädt nichts hoch.":
        "Packing makes them smaller, but often not by much. If the space runs out, FamilyTux stops and uploads nothing.",
    "Am Ziel ist nicht genug Platz: mehr als {} nötig, {} frei.": "Not enough space at the destination: more than {} needed, {} free.",
    "Auf diesem Gerät ist nicht genug Platz für den Zwischenspeicher.": "This device does not have enough space for the temporary copy.",
    "Achtung: Auf dem PC sind nur {} frei.": "Warning: the PC only has {} free.",
    "Gilt für alle PCs. Ein neues Passwort gilt nur für neue Sicherungen. Für ältere brauchst du weiter das alte.":
        "Applies to all PCs. A new password only applies to new backups. Older ones still need the old one.",
    "Im Schlüsselbund dieses Geräts gespeichert": "Saved in this device's keyring",
    "Nicht gespeichert, wird bei jeder Sicherung abgefragt": "Not saved, asked for at every backup",
    "Passwort-Hinweis": "Password hint", "Hinweis": "Hint", "Hinweis (freiwillig)": "Hint (optional)", "Dein Hinweis": "Your hint",
    "Hilft dir später, dich zu erinnern. Er liegt unverschlüsselt bei den Sicherungen, jeder mit Zugang zum Ziel kann ihn lesen.":
        "Helps you remember later. It is stored unencrypted next to the backups, anyone with access to the destination can read it.",
    "Der Hinweis enthält das Passwort. Er liegt unverschlüsselt bei den Sicherungen.":
        "The hint contains the password. It is stored unencrypted next to the backups.",
    "Auch zu vorhandenen Sicherungen legen": "Also add to existing backups",
    "Nur zu denen, die noch keinen Hinweis haben. Ausschalten, falls sie ein anderes Passwort haben.":
        "Only to those without a hint. Turn off if they use a different password.",
    "Der Hinweis liegt nicht bei allen vorhandenen Sicherungen: {}": "The hint is not next to all existing backups: {}",
    "Hinweis gespeichert, zu {} vorhandenen Sicherungen gelegt.": "Hint saved and added to {} existing backups.",
    "Hinweis gespeichert.": "Hint saved.",
    "Hinweis entfernt. Bei vorhandenen Sicherungen bleibt er liegen.": "Hint removed. It stays next to existing backups.",
    "Der Passwort-Hinweis ließ sich nicht daneben ablegen.": "The password hint could not be stored next to it.",
    "Sicherung": "Backup", "Sicherung {} Tage alt": "Backup {} days old", "Jetzt sichern": "Back up now", "Ziel": "Destination",
    "Ändern …": "Change …", "Ordner": "Folders", "Gesichert wird alles darin, mit Eigentümern und Rechten.":
        "Everything inside is backed up, including owners and permissions.",
    "Vorhandene Sicherungen": "Existing backups", "Aus Datei …": "From file …",
    "Ein heruntergeladenes Archiv auf diesem PC wiederherstellen": "Restore a downloaded archive to this PC",
    "Letzte Sicherung von diesem Gerät aus: {}.": "Last backup from this device: {}.",
    "Von diesem Gerät aus noch nie gesichert.": "Never backed up from this device.",
    "FamilyTux sichert nur, wenn du auf den Knopf klickst.": "FamilyTux only backs up when you click the button.",
    
    "Nicht mehr sichern": "Stop backing up", "Ordner hinzufügen, zum Beispiel /etc/nginx": "Add a folder, for example /etc/nginx",
    "Wähle zuerst ein Ziel.": "Choose a destination first.", "Lade …": "Loading …",
    "Noch keine Sicherung von diesem PC": "No backup of this PC yet", "Von anderen PCs ({})": "From other PCs ({})",
    "Zum Umziehen oder nach einer Neuinstallation unter anderem Namen": "For moving, or after a reinstall under another name",
    "Wiederherstellen …": "Restore …", "Wiederherstellen": "Restore", "Sicherung löschen": "Delete backup", "Sicherung löschen?": "Delete backup?",
    "{}, {}. Sie landet im Papierkorb des Ziels und belegt dort Platz, bis er geleert wird.":
        "{}, {}. It goes to the destination's trash and takes up space there until that is emptied.",
    "Löschen": "Delete", "Sicherung gelöscht.": "Backup deleted.",
    "In der Demo sind die Ziele fest eingestellt.": "The destinations are fixed in the demo.",
    "In der Demo gibt es nichts wiederherzustellen.": "There is nothing to restore in the demo.",
    "Unerwarteter Fehler: {}": "Unexpected error: {}", "Hat nicht geklappt": "That did not work", "OK": "OK",
    "„{}“ sichern": "Back up “{}”", "Sichert …": "Backing up …", "Stellt wieder her …": "Restoring …", "Sicherung fertig": "Backup finished",
    "{} Dateien ({}) sind als {} verschlüsselt gespeichert. Das Archiv wurde vorher vollständig geprüft.":
        "{} files ({}) are stored as {}, encrypted. The archive was fully verified first.",
    "Einige Dateien haben sich während der Sicherung geändert und können darin einen Zwischenstand haben. "
    "Für einen sauberen Stand die betroffenen Dienste oder Spielserver vorher anhalten.":
        "Some files changed during the backup and may be in an intermediate state. "
        "For a clean state, stop the affected services or game servers first.",
    "Wiederhergestellt": "Restored", "Alles liegt auf „{}“ unter {}.": "Everything is on “{}” in {}.",
    "Auf „{}“ zurückgespielt: {}. Starte die Dienste neu, die diese Ordner benutzen.":
        "Restored to “{}”: {}. Restart the services that use these folders.",
    "In einen neuen Ordner": "Into a new folder", "An den ursprünglichen Ort": "To the original location",
    "Überschreibt gleichnamige Dateien. Dateien, die nur auf dem PC liegen, bleiben. Dienste, die diese Ordner benutzen, vorher stoppen.":
        "Overwrites files of the same name. Files that only exist on the PC stay. Stop services that use these folders first.",
    "Auf „{}“ wiederherstellen?": "Restore to “{}”?",
    "Sicherung: {}\n{} Dateien, entpackt {}. Das Archiv ist vollständig und unbeschädigt.":
        "Backup: {}\n{} files, {} unpacked. The archive is complete and undamaged.",
    "Beginne …": "Starting …", "FamilyTux: Passwort der Sicherungen": "FamilyTux: backup password",
    "Damit wird jede Sicherung verschlüsselt. Ohne dieses Passwort kommt niemand mehr an die Daten, auch du nicht. "
    "Bewahr es an einem Ort auf, den du auch ohne diesen Computer erreichst.":
        "Every backup is encrypted with it. Without this password nobody can get at the data, not even you. "
        "Keep it somewhere you can reach without this computer.",
    "Mit welchem Passwort wurde dieses Archiv verschlüsselt?": "Which password was this archive encrypted with?",
    "Passwort": "Password", "Passwort wiederholen": "Repeat password", "Passwort für Sicherungen": "Backup password", "Weiter": "Continue",
    "Im Schlüsselbund dieses Geräts merken": "Remember in this device's keyring",
    "Bitte mindestens {} Zeichen verwenden.": "Please use at least {} characters.",
    "Die beiden Eingaben sind verschieden.": "The two entries differ.",
    "Das Passwort ließ sich nicht im Schlüsselbund speichern.": "The password could not be saved in the keyring.",
    "Wohin sichern?": "Where to back up?", "Hochgeladen werden nur verschlüsselte Archive, in einen Ordner namens FamilyTux.":
        "Only encrypted archives are uploaded, into a folder called FamilyTux.",
    "{} verbinden": "Connect {}", "{} ist verbunden.": "{} is connected.", "Neu verbinden": "Reconnect", "Verbinden": "Connect",
    "Dieser Ort ist nicht als Ordner eingebunden.": "This location is not mounted as a folder.",
    "Zum Beispiel eine externe Platte oder eine eingebundene Netzwerkfreigabe": "For example an external disk or a mounted network share",
    "Anmeldung im Browser": "Sign in with the browser",
    "Braucht einmalig einen eigenen, kostenlosen Zugang bei Google (etwa 10 Minuten)": "Needs your own free Google access once (about 10 minutes)",
    "Für die Cloud fehlt rclone": "The cloud needs rclone",
    "Das Programm überträgt die Archive. Installiere es einmal im Terminal und öffne diesen Dialog danach neu:":
        "This program transfers the archives. Install it once in a terminal, then reopen this dialog:",
    "Unter Debian und Ubuntu: {}": "On Debian and Ubuntu: {}", "Kopieren": "Copy", "Kopiert.": "Copied.",
    "Eigener Zugang": "Your own access",
    "Google verlangt inzwischen, dass jeder einen eigenen Zugang anlegt. Die Anleitung von rclone führt Schritt für Schritt durch. "
    "Wichtig: die App dort am Ende veröffentlichen (Publish App), sonst läuft die Anmeldung nach 7 Tagen ab.":
        "Google now requires everyone to create their own access. The rclone guide walks you through it step by step. "
        "Important: publish the app at the end (Publish App), otherwise the sign-in expires after 7 days.",
    "Anleitung öffnen": "Open guide", "FamilyTux bekommt damit nur Zugriff auf Dateien, die es selbst hochgeladen hat.":
        "FamilyTux only gets access to files it uploaded itself.",
    "Client-ID": "Client ID", "Client-Schlüssel (Client Secret)": "Client secret", "Google Drive verbinden": "Connect Google Drive",
    "Bitte beide Werte eintragen. Die Client-ID endet auf .apps.googleusercontent.com.":
        "Please enter both values. The client ID ends in .apps.googleusercontent.com.",
    "Ordner auf diesem Gerät": "Folder on this device", "Google Drive": "Google Drive", "OneDrive": "OneDrive",
    "Abgebrochen.": "Cancelled.", "Bitte einen vollständigen Pfad eingeben, zum Beispiel /etc/nginx.": "Please enter a full path, for example /etc/nginx.",
    "{} lässt sich nicht sinnvoll sichern. Bitte einzelne Ordner wählen.": "{} cannot be backed up sensibly. Please choose individual folders.",
    "{} ist schon in {} enthalten.": "{} is already included in {}.",
    "Dem Benutzer fehlt das Recht, diese Ordner zu lesen oder zu schreiben. In der sudo-Regel auf dem PC muss auch "
    "/usr/bin/tar stehen, siehe Anleitung (F1) unter „Rechte auf den PCs“.":
        "The user is not allowed to read or write these folders. The sudo rule on the PC must also contain "
        "/usr/bin/tar, see the guide (F1) under “Permissions on the PCs”.",
    "Ordner nicht gefunden: {}": "Folder not found: {}", "tar meldet: {}": "tar reports: {}", "Die Verbindung ist abgerissen.": "The connection was lost.",
    "Auf diesem Gerät fehlt das Programm {}.": "The program {} is missing on this device.", "Prüfe das Archiv …": "Verifying the archive …",
    "Das Passwort passt nicht zu diesem Archiv.": "The password does not match this archive.",
    "Das Archiv ist beschädigt oder unvollständig.": "The archive is damaged or incomplete.",
    "Es ist noch kein Ordner ausgewählt.": "No folder selected yet.", "Prüfe die Ordner …": "Checking the folders …",
    "Packe und verschlüssele: {} (ungepackt {})": "Packing and encrypting: {} ({} unpacked)", "Verschlüsseln fehlgeschlagen: {}": "Encryption failed: {}",
    "Im Archiv fehlen: {}": "Missing from the archive: {}",
    "Das ist nur ein Verweis auf einen anderen Ort, bitte den echten Ordner wählen: {}":
        "This is only a link to another location, please choose the real folder: {}",
    "Frage den freien Platz ab …": "Checking free space …", "Am Ziel ist nicht genug Platz: {} nötig, {} frei.":
        "Not enough space at the destination: {} needed, {} free.",
    "Schreibe auf den PC …": "Writing to the PC …",
    "Die Wiederherstellung ist unvollständig. Du kannst sie einfach noch einmal starten.": "The restore is incomplete. You can simply start it again.",
    "Der Zielordner ist nicht da: {}": "The destination folder is not there: {}", "Speichere am Ziel …": "Saving to the destination …",
    "Speichern am Ziel fehlgeschlagen: {}": "Saving to the destination failed: {}", "Hole das Archiv …": "Fetching the archive …",
    "Das Archiv lässt sich nicht holen: {}": "Could not fetch the archive: {}", "Löschen fehlgeschlagen: {}": "Deleting failed: {}",
    "Die Anmeldung beim Cloud-Speicher gilt nicht mehr. Bitte links in der Leiste unter „Sicherungen“ neu verbinden.":
        "The cloud storage sign-in is no longer valid. Please reconnect under “Backups” in the toolbar on the left.",
    "Der Cloud-Speicher ist voll.": "The cloud storage is full.",
    "Der Cloud-Speicher ist nicht erreichbar. Besteht eine Internetverbindung?": "The cloud storage is unreachable. Is there an internet connection?",
    "rclone meldet: {}": "rclone reports: {}", "Der Cloud-Speicher antwortet nicht rechtzeitig.": "The cloud storage did not answer in time.",
    "Lade hoch zu {} …": "Uploading to {} …", "Bitte im Browser anmelden und zustimmen …": "Please sign in and agree in the browser …",
    "Prüfe den Zugang …": "Checking access …",
    "Die Anmeldung hat geklappt, aber Microsoft gibt das OneDrive nicht frei ({}). Öffne einmal onedrive.com mit diesem "
    "Konto und verbinde dann neu.":
        "Sign-in worked, but Microsoft does not grant access to the OneDrive ({}). Open onedrive.com once with this "
        "account, then reconnect.",
    "Die Anmeldung hat geklappt, aber die Abfrage des OneDrive nicht: {}": "Sign-in worked, but querying the OneDrive did not: {}",
    "Gerade wird auf einen PC geschrieben. Bitte warten, bis das fertig ist.": "A PC is being written to. Please wait until that is done.",
    # Fenster und Aktionen
    "Demo, keine echten PCs": "Demo, no real PCs", "PC hinzufügen": "Add PC",
    "Alle neu abfragen": "Refresh all", "Noch keine PCs": "No PCs yet",
    # Koppeln
    "Diesen PC betreuen lassen …": "Have this PC looked after …",
    "Diesen PC betreuen lassen": "Have this PC looked after",
    "Willst du von hier aus andere PCs pflegen, oder soll dieser PC betreut werden?":
        "Do you want to look after other PCs from here, or should this PC be looked after?",
    "Der andere PC hat nicht richtig geantwortet.": "The other PC did not answer properly.",
    "Der andere PC antwortet nicht. Zeigt er den Code noch an, und sind beide im selben Netz?":
        "The other PC does not answer. Is it still showing the code, and are both on the same network?",
    "Der Code stimmt nicht. Schau noch mal auf den anderen PC.": "The code is wrong. Please check the other PC again.",
    "Der Code gilt nicht mehr. Lass dir am anderen PC einen neuen zeigen.": "The code is no longer valid. Get a new one on the other PC.",
    "Der andere PC konnte den Zugang nicht einrichten. Dort steht, warum.": "The other PC could not set up access. The reason is shown there.",
    "Der andere PC kennt den Code nicht. Ich habe nichts eingetragen.": "The other PC does not know the code. Nothing was added.",
    "Der Schlüssel {} lässt sich nicht lesen.": "The key {} cannot be read.",
    "PCs in deinem Netz": "PCs on your network",
    "Suche PCs, die gerade einen Code zeigen …": "Looking for PCs that are showing a code …",
    "Nicht dabei? Adresse, die am anderen PC steht": "Not listed? Address shown on the other PC",
    "Code vom anderen PC": "Code from the other PC",
    "Name, zum Beispiel Kinder-PC": "Name, for example Kids’ PC",
    "Ohne Code eintragen …": "Add without a code …",
    "Auf „Diesen PC betreuen lassen“ klicken": "Click “Have this PC looked after”",
    "Das steht auch links unten in den Einstellungen.": "It is also in the settings at the bottom left.",
    "Den Code hier eintippen": "Type the code here",
    "Auf diesem PC gibt es schon ein anderes Konto oder einen Ordner mit dem Namen familytux.": "This PC already has another account or a folder named familytux.",
    "Auf diesem PC fehlt das Programm sudo.": "The program sudo is missing on this PC.",
    "Das Konto für FamilyTux ließ sich nicht anlegen.": "The account for FamilyTux could not be created.",
    "Wird entkoppelt …": "Unpairing …",
    "„{}“ entkoppeln?": "Unpair “{}”?",
    "Entkoppeln": "Unpair",
    "Der SSH-Dienst ließ sich nicht installieren.": "The SSH service could not be installed.",
    "Der SSH-Dienst ließ sich nicht starten.": "The SSH service could not be started.",
    "Der Schlüssel ließ sich nicht eintragen.": "The key could not be added.",
    "Das hat nicht geklappt.": "That did not work.",
    "Ohne Administratorrechte geht es nicht.": "This needs administrator rights.",
    "Kein Administratorkonto": "No administrator account",
    "Auf diesem PC hat kein Konto Administratorrechte. Leg in den Systemeinstellungen unter „Benutzer“ zuerst eins an.":
        "No account on this PC has administrator rights. Create one in the system settings under “Users” first.",
    "Code anzeigen": "Show code",
    "Wer den Code eingibt, kann diesen PC danach aus der Ferne pflegen: Updates, Software, Neustart und Sicherungen. Gib ihn also nur jemandem, dem du vertraust.":
        "Whoever enters the code can then look after this PC remotely: updates, software, restarts and backups. So only give it to someone you trust.",
    "Einen Moment …": "One moment …",
    "Gleich fragt der PC nach dem Passwort eines Administrators.": "The PC will now ask for an administrator’s password.",
    "Dieser PC heißt": "This PC is called",
    "Adresse, falls er nicht gefunden wird": "Address, in case it is not found",
    "Dein Code": "Your code",
    "Tipp ihn am anderen PC in FamilyTux unter „PC hinzufügen“ ein. Lass dieses Fenster so lange offen.":
        "Type it on the other PC in FamilyTux under “Add PC”. Keep this window open until then.",
    "Gilt noch {} Minuten": "Valid for {} more minutes",
    "Gerade hat jemand einen falschen Code eingegeben.": "Someone just entered a wrong code.",
    "Der Code wurde zu oft falsch eingegeben. Das hier ist ein neuer.": "The code was entered wrongly too often. This is a new one.",
    "Verbunden": "Connected",
    "Dieser PC wird jetzt betreut. FamilyTux kannst du hier schließen.": "This PC is now being looked after. You can close FamilyTux here.",
    "Fertig": "Done",
    "kein Netz": "no network",
    "Bitte warten, bis der laufende Vorgang fertig ist.": "Please wait until the running task has finished.",
    "„{}“ entfernen?": "Remove “{}”?", "Entfernen": "Remove", "Abbrechen": "Cancel",
    "Der Eintrag verschwindet nur aus FamilyTux. Am PC ändert sich nichts.":
        "The entry only disappears from FamilyTux. Nothing changes on the PC.",
    "Prüfe …": "Checking …", "Es gibt nichts zu installieren.": "There is nothing to install.",
    "Aktualisiert: {}": "Updated: {}", "Neu installiert: {}": "Newly installed: {}", "Entfernt: {}": "Removed: {}",
    "Dienste können dabei kurz neu starten.": "Services may restart briefly.", "{} auf „{}“?": "{} on “{}”?",
    "Installieren": "Install", "Installiert Updates …": "Installing updates …", "Sucht Updates …": "Checking for updates …",
    "Fertig.": "Done.",
    "„{}“ neu starten?": "Restart “{}”?", "Neu starten": "Restart", "Startet neu …": "Restarting …",
    "{} startet neu.": "{} is restarting.", "Der PC ist für kurze Zeit nicht erreichbar.":
        "The PC will be unreachable for a short time.",
    "Updates unklar": "Updates unknown",
    "Der PC erreicht die Paketquellen von Fedora gerade nicht. Ob Updates offen sind, ist darum unklar.":
        "The PC cannot reach Fedora's package sources right now, so it is unclear whether updates are open.",
    "Updates vorgemerkt": "Updates scheduled", "Updates nachholen": "Update when back", "Doch nicht": "Never mind", "Eingeben …": "Enter …",
    "Updates kommen, sobald er wieder da ist.": "Updates will follow once it is back.",
    "„{}“ ist wieder da. Für die vorgemerkten Updates fehlt noch das Passwort.": "“{}” is back. The scheduled updates still need the password.",
    "Nicht erreichbar, wird nachgeholt": "Unreachable, will be updated later",
    "Vorgemerkt. Die Updates kommen, sobald die PCs wieder da sind.": "Scheduled. The updates will follow once the PCs are back.",
    "Im Hintergrund weiter": "Continue in background", "Anzeigen": "Show", "{} von {} PCs fertig": "{} of {} PCs done",
    "Gerade ist kein PC bereit.": "No PC is ready right now.",
    "Suche nach Updates abgeschlossen.": "Finished checking for updates.",
    "Suche nach Updates fehlgeschlagen bei: {}": "Checking for updates failed on: {}",
    # Menü
    "PC hinzufügen …": "Add PC …", "Überall nach Updates suchen": "Check all for updates",
    "Geräteliste exportieren …": "Export PC list …", "Geräteliste importieren …": "Import PC list …",
    "Gruppen": "Groups", "Neue Gruppe …": "New group …", "Neue Gruppe": "New group", "Name, zum Beispiel Familie": "Name, for example Family",
    "Nach Gruppen kannst du die Übersicht filtern und Sammelaktionen starten.": "You can filter the overview by group and start actions for a whole group.",
    "Trag zuerst einen PC ein.": "Add a PC first.", "Bisher in „{}“": "Currently in “{}”",
    "Gruppe auflösen, die PCs bleiben": "Dissolve the group, the PCs stay",
    "Größe der Leiste": "Toolbar size", "Klein": "Small", "Mittel": "Medium", "Groß": "Large",
    "Darstellung": "Appearance", "Automatisch": "Automatic", "Hell": "Light", "Dunkel": "Dark", "Sprache": "Language",
    "Tastenkürzel": "Keyboard shortcuts", "Anleitung": "Guide", "Über FamilyTux": "About FamilyTux",
    "Geräteliste exportiert. Sie enthält Adressen, aber keine Schlüssel.": "PC list exported. It contains addresses, but no keys.",
    "Export fehlgeschlagen: {}": "Export failed: {}", "Import fehlgeschlagen: {}": "Import failed: {}",
    "Das ist keine Geräteliste von FamilyTux.": "This is not a FamilyTux PC list.",
    "{} PCs übernommen, {} schon vorhanden.": "{} PCs added, {} already there.",
    "In der Demo bleibt die Geräteliste, wie sie ist.": "The PC list cannot be changed in the demo.",
    "Zurück": "Back", "Allgemein": "General",
    # Über
    "Wofür ist das?": "What is it for?", "Gebaut mit": "Built with", "Lizenz": "License", "Impressum": "Imprint",
    "Systeminfo": "System info", "von mordu": "by mordu", "Kopieren": "Copy", "Kopiert.": "Copied.",
    "Die Linux-PCs der Familie von einem Platz aus pflegen: Zustand, Updates, Software und Sicherungen. "
    "Ohne Agenten, nur mit SSH und den Schlüsseln dieses Geräts.":
        "Look after the family's Linux PCs from one place: health, updates, software and backups. "
        "No agents, just SSH and this device's keys.",
    "Widmung": "Dedication",
    "Gewidmet pacmanics für Tuxync, das den Funken gezündet hat, und Woitzi für Hearthguard, das zeigt, wie "
    "Kinderschutz unter Linux geht. Danke, dass ihr euren Code teilt.":
        "Dedicated to pacmanics for Tuxync, which lit the spark, and to Woitzi for Hearthguard, which shows how "
        "parental controls work on Linux. Thank you for sharing your code.",
    "Enthält Kleeblatt (MIT License, (c) 2026 mordu).": "Contains Kleeblatt (MIT License, (c) 2026 mordu).",
    # PC-Dialog
    "PC bearbeiten": "Edit PC", "Speichern": "Save", "Name": "Name", "Benutzer": "User", "Port": "Port",
    "Adresse (Name, IP oder Host aus ~/.ssh/config)": "Address (hostname, IP or host from ~/.ssh/config)",
    "Leer lassen, dann gilt, was SSH auch im Terminal nimmt.": "Leave empty to use what SSH uses in the terminal.",
    "Pfad zum privaten Schlüssel": "Path to the private key", "Aus ~/.ssh/config": "From ~/.ssh/config",
    "Übernehmen": "Use", "Nichts": "Nothing", "Der Port muss eine Zahl sein.": "The port must be a number.",
    "Bitte einen Namen eingeben.": "Please enter a name.",
    "Die Adresse ist kein gültiger Hostname und keine IP.": "The address is not a valid hostname or IP.",
    "Der Benutzername enthält ungültige Zeichen.": "The user name contains invalid characters.",
    "Der Port muss zwischen 1 und 65535 liegen.": "The port must be between 1 and 65535.",
    # Fehler
    "Achtung: Der PC meldet sich mit einem anderen Host-Schlüssel als bisher. Kläre erst, warum, bevor du dich verbindest.":
        "Warning: the PC presents a different host key than before. Find out why before you connect.",
    "Der PC ist diesem Gerät noch nicht bekannt. Verbinde dich einmal im Terminal und bestätige dort den "
    "Fingerabdruck. Danach auf Neu abfragen klicken.":
        "This device does not know the PC yet. Connect once in the terminal and confirm the fingerprint there. Then click Refresh.",
    "Der PC lehnt den SSH-Schlüssel ab. Stimmen Benutzer und Schlüssel? Danach auf Neu abfragen klicken.":
        "The PC rejects the SSH key. Are user and key correct? Then click Refresh.",
    "Dafür fehlen dem Benutzer die Rechte. Mehr dazu steht in der Anleitung (F1) unter „Rechte auf den PCs“.":
        "The user is not allowed to do this. The guide (F1) explains more under “Permissions on the PCs”.",
    "Dieser Benutzer darf auf dem PC keine Verwaltungsaufgaben ausführen. Trag einen Benutzer mit Administratorrechten ein.":
        "This user may not perform administrative tasks on the PC. Enter a user with administrator rights.",
    "Das Passwort stimmt nicht.": "The password is wrong.",
    "Passwort für Verwaltungsaufgaben": "Password for administrative tasks",
    "Das Anmeldepasswort deines Benutzers auf: {}. FamilyTux merkt es sich nur, bis du die App schließt.":
        "Your user's login password on: {}. FamilyTux only remembers it until you close the app.",
    # Werkzeugleiste
    "Einstellungen": "Settings", "Aus FamilyTux entfernen …": "Remove from FamilyTux …",
    "Weiter oben": "Scroll up", "Weiter unten": "Scroll down",
    # Store
    "Spielen": "Play", "Lernen": "Learn", "Erstellen": "Create", "Arbeiten": "Work", "Kontakte und Internet": "Social and internet",
    "Entwickeln": "Develop", "Werkzeuge": "Tools", "Entdecken": "Explore", "Store": "Store", "Apps suchen": "Search apps",
    "Paket hinzufügen …": "Add package …", "In allen Paketen suchen …": "Search all packages …",
    "Hole den App-Katalog dieses PCs. Beim ersten Mal kann das eine Minute dauern.":
        "Fetching this PC's app catalogue. The first time this can take a minute.",
    "Kein App-Katalog": "No app catalogue",
    "Auf diesem System kann FamilyTux noch keine Software installieren.": "FamilyTux cannot install software on this system yet.",
    "Auf diesem PC liegen keine Daten für einen Store. Das ist auf Servern normal. Pakete lassen sich trotzdem suchen.":
        "This PC has no data for a store. That is normal on servers. You can still search for packages.",
    "Spielen und lernen, für jedes Alter": "Play and learn, for all ages", "Neu und aktualisiert": "New and updated",
    "Alle {} Apps zeigen": "Show all {} apps", "Alle Apps": "All apps", "„{}“: {} Treffer": "“{}”: {} results", "Quelle": "Source",
    "Entfernen …": "Remove …", "Für jedes Alter": "All ages", "Ab {} Jahren": "Ages {} and up", "Keine Altersangabe": "No age rating",
    "Version {}": "Version {}", "Webseite": "Website", "Bildschirmfoto von {}": "Screenshot of {}",
    "Die Altersangabe stammt vom Projekt selbst. Auch Chat oder Käufe in der App heben sie an.":
        "The age rating comes from the project itself. Chat or purchases in the app raise it too.",
    "Für den App-Katalog von Debian und Ubuntu fehlt auf diesem Gerät das Paket python3-pyyaml.":
        "The app catalogue of Debian and Ubuntu needs the package python3-pyyaml on this device.",
    "Der App-Katalog hat sich beim Laden geändert. Bitte noch einmal versuchen.": "The app catalogue changed while loading. Please try again.",
    "Der App-Katalog lässt sich nicht lesen: {}": "Cannot read the app catalogue: {}", "Die Datei ist größer als erwartet.": "The file is larger than expected.",
    "Das ist die Demo. Auf einem echten PC stehen hier Beschreibung, Symbol und Bilder aus dessen Katalog.":
        "This is the demo. On a real PC you see the description, icon and pictures from its catalogue here.",
    # Software
    "Software hinzufügen: {}": "Add software: {}", "Hinzufügen …": "Add …",
    "Name oder Stichwort, dann Eingabetaste": "Name or keyword, then press Enter", "Software suchen": "Search software",
    "Gesucht wird im Katalog dieses PCs: Pakete der Distribution und, falls eingerichtet, Flatpak-Programme.":
        "This searches the PC's own catalogue: distribution packages and, if set up, Flatpak apps.",
    "Bitte mindestens zwei Zeichen eingeben": "Please enter at least two characters", "Nichts gefunden": "Nothing found",
    "Die Beschreibungen sind meist englisch, zum Beispiel „game“ statt „Spiel“.": "Descriptions are mostly in English, for example “game”.",
    "Installiert": "Installed", "Installieren …": "Install …", "Installiert …": "Installing …", "Entfernt …": "Removing …",
    "„{}“ auf „{}“ installieren?": "Install “{}” on “{}”?", "„{}“ von „{}“ entfernen?": "Remove “{}” from “{}”?",
    "Ein Flatpak-Programm, für alle Benutzer dieses PCs.": "A Flatpak app, for all users of this PC.",
    "Dabei würde {} entfernt. Ohne das käme FamilyTux nicht mehr auf den PC.":
        "This would remove {}. Without it, FamilyTux could no longer reach the PC.",
    "Es gibt nichts zu tun.": "There is nothing to do.", "Flatpak-Programme: {}": "Flatpak apps: {}",
    "Diese Distribution wird noch nicht unterstützt.": "This distribution is not supported yet.",
    "Der Normalfall: installiert alle offenen Updates": "The normal case: installs all open updates",
    "Entfernt auch Pakete, wenn ein Update das verlangt": "Also removes packages if an update requires it",
    "Lädt die Paketlisten neu": "Reloads the package lists",
    "Entfernt nicht mehr benötigte Pakete und alte Downloads": "Removes packages that are no longer needed and old downloads",
    "Am Bildschirm": "At the screen", "Niemand": "Nobody",
    "Achtung: Dem neuen Kernel fehlt der Netzwerktreiber {}. Nach dem Neustart wäre der PC wahrscheinlich nicht "
    "mehr zu erreichen. Warte lieber, bis der Treiber gebaut ist.":
        "Warning: the new kernel lacks the network driver {}. After a restart the PC would probably be unreachable. "
        "Better wait until the driver has been built.",
    "Gerade angemeldet: {}. Nicht gespeicherte Arbeit und laufende Spiele gehen verloren.":
        "Currently signed in: {}. Unsaved work and running games will be lost.",
    # Mehrere PCs
    "Gruppe (freiwillig), zum Beispiel Familie": "Group (optional), for example Family",
    "Mehrere PCs auf einmal": "Several PCs at once", "Mehrere PCs auf einmal …": "Several PCs at once …", "Aktion": "Action", "PCs": "PCs",
    "Programm installieren": "Install a program", "Paketname oder Flatpak-Kennung": "Package name or Flatpak ID",
    "Erst einer, dann der Rest": "One first, then the rest",
    "Klappt es auf dem ersten PC nicht, bleiben die anderen, wie sie sind.": "If it fails on the first PC, the others stay as they are.",
    "Alle updaten": "Update all",
    "Installiert alle offenen Updates, ohne vorher jede Liste einzeln zu zeigen. Die Version der Distribution bleibt gleich.":
        "Installs all open updates without showing each list first. The version of the distribution stays the same.",
    "Auf allen PCs unter demselben Namen. Bei gemischten Distributionen kann er verschieden sein.":
        "The same name on all PCs. It may differ between distributions.",
    "PCs, an denen gerade jemand sitzt oder deren neuem Kernel ein Netzwerktreiber fehlt, werden ausgelassen.":
        "PCs with someone signed in, or whose new kernel lacks a network driver, are skipped.",
    "Auf {} PC starten": "Start on {} PC", "Auf {} PCs starten": "Start on {} PCs", "Wartet": "Waiting", "Läuft …": "Running …",
    "Nach den laufenden anhalten": "Stop after the running ones", "{}: {} von {} geklappt.": "{}: {} of {} succeeded.",
    "Nicht mehr gestartet": "Not started any more", "Fehler (Code {}): {}": "Error (code {}): {}",
    "Dem neuen Kernel fehlt der Netzwerktreiber {}": "The new kernel lacks the network driver {}", "Gerade angemeldet: {}": "Currently signed in: {}",
    "Neu gestartet und wieder da.": "Restarted and back.", "Nach dem Neustart nicht wieder erreichbar.": "Not reachable again after the restart.",
    "Eine Aktion auf mehreren PCs läuft noch. Was schon begonnen hat, läuft dort zu Ende, die übrigen PCs kommen nicht mehr dran.":
        "An action on several PCs is still running. What has started finishes there, the remaining PCs are left out.",
    "Der PC ist nicht erreichbar.": "The PC is unreachable.", "Unbekannter Fehler.": "Unknown error.",
    "Kein Terminal gefunden.": "No terminal found.", "Der PC antwortet nicht rechtzeitig.": "The PC did not answer in time.",
    "Die Verbindung ist abgerissen. Der Vorgang läuft auf dem PC wahrscheinlich weiter.":
        "The connection was lost. The task is probably still running on the PC.",
    "In der Demo gibt es kein Terminal.": "There is no terminal in the demo.",
    "Antwort nicht verstanden: {}": "Could not understand the answer: {}", "Unbekannt": "Unknown",
    "Der PC hat unvollständig geantwortet.": "The PC's answer was incomplete.",
    "Ein installiertes Update verlangt einen Neustart.": "An installed update requires a restart.",
    "Neuer Kernel {} ist installiert, aktiv ist noch {}.": "New kernel {} is installed, {} is still running.",
    "{} Tag, {} Std.": "{} day, {} h", "{} Tage, {} Std.": "{} days, {} h", "{} Std., {} Min.": "{} h, {} min", "{} Min.": "{} min",
    # Blick auf den Bildschirm
    "Gerade ist an diesem PC niemand angemeldet.": "Nobody is logged in to this PC right now.",
    "Gerade ist an diesem PC niemand angemeldet. Den Anmeldebildschirm und die Bildschirmsperre gibt GNOME nicht weiter.":
        "Nobody is logged in to this PC right now. GNOME does not share the login screen or the lock screen.",
    "Auf diesem PC geht der Blick nicht. Er braucht GNOME, wie in Fedora Workstation.": "Viewing does not work on this PC. It needs GNOME, as in Fedora Workstation.",
    "Auf dem PC fehlen Pakete. Fedora: pipewire-gstreamer und gstreamer1-plugins-good. Debian und Ubuntu: gstreamer1.0-pipewire, gstreamer1.0-plugins-good und gir1.2-gstreamer-1.0.": "The PC lacks packages. Fedora: pipewire-gstreamer and gstreamer1-plugins-good. Debian and Ubuntu: gstreamer1.0-pipewire, gstreamer1.0-plugins-good and gir1.2-gstreamer-1.0.",
    "Der Blick hat nicht geklappt.": "Viewing did not work.",
    "Der Blick wurde am PC beendet.": "Viewing was stopped on the PC.",
    "Auf den Bildschirm schauen?": "View the screen?",
    "Auf den Bildschirm schauen": "View the screen",
    "Du siehst den Bildschirm von „{}“, solange das Fenster offen ist. Am PC dort leuchtet dann oben rechts ein oranges Zeichen, und ein Klick darauf beendet den Blick.\n\nErklär deinem Kind vorher einmal, was das Zeichen bedeutet. FamilyTux zeigt es ihm auf seinem PC auch selbst.": "You see the screen of “{}” as long as the window is open. An orange sign then lights up at the top right of that PC, and a click on it stops the viewing.\n\nTell your child once beforehand what the sign means. FamilyTux also shows them on their own PC.",
    "Blick auf {}": "View of {}",
    "Noch einmal": "Try again",
    "Kein Bild": "No picture",
    "Nächster Bildschirm": "Next screen",
    "Vollbild (F11)": "Full screen (F11)",
    "Nur ansehen": "View only",
    "Am anderen PC leuchtet gerade das orange Zeichen.": "The orange sign is lit on the other PC right now.",
    "Gut zu wissen": "Good to know",
    "Manchmal schauen deine Eltern kurz auf deinen Bildschirm, zum Beispiel um dir zu helfen. Dann siehst du oben rechts dieses orange Zeichen. Ohne das Zeichen schaut niemand zu. Wenn du darauf klickst, ist der Blick vorbei.": "Sometimes your parents take a quick look at your screen, for example to help you. Then you see this orange sign at the top right. Without the sign nobody is watching. If you click it, the viewing is over.",
    "Verstanden": "Got it",
    # Einladung
    "In deinem FamilyTux fehlt die Datei {}. Installier es noch einmal.": "Your FamilyTux lacks the file {}. Please install it again.",
    "Installationsdateien baut FamilyTux nur unter Fedora. Nimm hier den Code.": "FamilyTux only builds install files on Fedora. Use the code here.",
    "Das Paket rpm-build ließ sich nicht installieren.": "The package rpm-build could not be installed.",
    "Die Installationsdatei ließ sich nicht bauen: {}": "The install file could not be built: {}",
    "Die Datei ließ sich nicht speichern: {}": "The file could not be saved: {}",
    "Der eingeladene PC antwortet nicht.": "The invited PC does not answer.",
    "Neuen PC einladen": "Invite a new PC",
    "Neuen PC einladen …": "Invite a new PC …",
    "FamilyTux macht dir eine Installationsdatei für genau einen PC, zum Beispiel auf einem USB-Stick. Dort reicht ein Doppelklick, und er meldet sich nur bei dir.": "FamilyTux makes an install file for exactly one PC, for example on a USB stick. A double-click is enough there, and it only reports to you.",
    "Datei speichern …": "Save file …",
    "Offene Einladungen": "Open invitations",
    "Gilt bis {}": "Valid until {}",
    "Zurückziehen": "Withdraw",
    "Installationsdatei speichern": "Save install file",
    "Die Installationsdatei wird gebaut.": "The install file is being built.",
    "Die Datei für „{}“ ist fertig": "The file for “{}” is ready",
    "Am anderen PC doppelklicken und installieren": "Double-click it on the other PC and install",
    "Oder im Terminal: {}": "Or in a terminal: {}",
    "FamilyTux dort öffnen und auf „Koppeln“ klicken": "Open FamilyTux there and click “Pair”",
    "Beide PCs müssen dafür im selben Netz sein.": "Both PCs have to be on the same network for this.",
    "Hier die Zahl vergleichen und bestätigen": "Compare the number here and confirm",
    "Die Frage kommt von allein, solange FamilyTux läuft. Die Datei gilt sieben Tage und nur einmal.": "The question appears by itself while FamilyTux is running. The file is valid for seven days and only once.",
    "„{}“ möchte sich koppeln": "“{}” would like to pair",
    "Steht dort dieselbe Zahl? Dann ist es wirklich der eingeladene PC.": "Does it show the same number? Then it really is the invited PC.",
    "Ja, koppeln": "Yes, pair",
    "Diesen PC koppeln": "Pair this PC",
    "„{}“ möchte diesen PC betreuen": "“{}” would like to look after this PC",
    "Koppeln": "Pair",
    "Von dort aus kommen dann Updates, Software und auf Wunsch die Bildschirmzeit. Klick nur auf Koppeln, wenn die Installationsdatei von jemandem kommt, dem du vertraust.": "Updates, software and, if wanted, screen time then come from there. Only click Pair if the install file comes from someone you trust.",
    "Suche „{}“ …": "Looking for “{}” …",
    "Dort muss FamilyTux offen sein, und beide PCs müssen im selben Netz sein. Lass dieses Fenster so lange offen.": "FamilyTux has to be open there, and both PCs have to be on the same network. Keep this window open until then.",
    "Nicht gekoppelt": "Not paired",
    "Vergleiche die Zahl": "Compare the number",
    "Steht auf „{}“ dieselbe Zahl? Dann bestätige sie dort.": "Does “{}” show the same number? Then confirm it there.",
    "Am Adminplatz wurde nicht bestätigt.": "It was not confirmed on the other side.",
    "Vergleiche die Zahl in FamilyTux.": "Compare the number in FamilyTux.",
    "Am einfachsten: eine Installationsdatei, die genau zu dir gehört. Der andere PC braucht nur einen Doppelklick.": "The easiest way: an install file that belongs to you. The other PC only needs a double-click.",
    "Oder mit einem Code": "Or with a code",
    "Wenn FamilyTux am anderen PC schon installiert ist:": "If FamilyTux is already installed on the other PC:",
    "FamilyTux dort öffnen": "Open FamilyTux there",
    # Bildschirmzeit
    "Per PIN heute: {} Min.": "By PIN today: {} min",
    "Verlängern am PC des Kindes": "More time at the child's PC",
    "Mit einer PIN kann ein Elternteil dort um 15 Minuten verlängern, auch wenn dein Gerät aus ist. Das Kind braucht dafür FamilyTux auf seinem PC.": "With a PIN, a parent can add 15 minutes there, even while your device is off. The child's PC needs FamilyTux for this.",
    "PIN": "PIN",
    "Festlegen …": "Set …",
    "Noch auf dem PC, sie wird beim nächsten Kontakt gelöscht.": "Still on the PC, it will be deleted at the next contact.",
    "Nicht festgelegt": "Not set",
    "Noch nicht auf dem PC angekommen": "Has not reached the PC yet",
    "Der Dienst auf dem PC ist zu alt dafür. Erneuere ihn weiter unten.": "The service on the PC is too old for this. Renew it further down.",
    "Auf dem PC angekommen": "Has reached the PC",
    "zuletzt benutzt am {}": "last used on {}",
    "falsche Versuche: {}": "wrong attempts: {}",
    "PIN zum Verlängern": "PIN for more time",
    "4 bis 8 Ziffern. Gib sie nur Erwachsenen weiter. Nach drei falschen Versuchen gibt es am PC eine Pause, die immer länger wird.": "4 to 8 digits. Only pass it on to adults. After three wrong attempts, the PC makes you wait, longer each time.",
    "Zu viele falsche Versuche. Ab {} geht es wieder.": "Too many wrong attempts. Try again from {}.",
    "Die PIN stimmt nicht.": "The PIN is wrong.",
    "Der PC ist für heute gesperrt. Das hebt nur FamilyTux am Gerät der Eltern auf.": "The PC is locked for today. Only FamilyTux on the parents' device can lift that.",
    "Mit PIN geht es gerade nicht.": "The PIN does not work right now.",
    "Mit PIN verlängern …": "More time with PIN …",
    "15 Minuten mehr": "15 more minutes",
    "Für Eltern: Gib die PIN ein.": "For parents: enter the PIN.",
    "Verlängern": "Add time",
    "Die Zeit ist um. Um {} wirst du abgemeldet.": "Time is up. You will be logged out at {}.",
    "Aus diesem Namen lässt sich kein Konto bilden. Nimm einen mit Buchstaben von a bis z.": "No account can be made from this name. Use one with letters from a to z.",
    "Ist „{}“ ein Kinder-PC?": "Is “{}” a child's PC?",
    "Dann legst du jetzt gleich fest, wie lange dein Kind am Tag daran darf. Das geht auch später im Reiter „Zeit“.": "Then decide right now how long your child may use it per day. You can also do this later in the “Time” tab.",
    "Ja, einrichten": "Yes, set up",
    "Neues Konto anlegen": "Create a new account",
    "Name des Kindes": "Child's name",
    "Deine Frage ist unterwegs. Deine Eltern sehen sie, sobald sie FamilyTux offen haben.": "Your question is on its way. Your parents see it once they have FamilyTux open.",
    "Ja! Du hast {} Minuten mehr bekommen.": "Yes! You got {} more minutes.",
    "Diesmal haben deine Eltern Nein gesagt.": "This time your parents said no.",
    "Meine Zeit": "My time",
    "Noch {} Minuten bitte": "{} more minutes, please",
    "Minute übrig": "minute left",
    "Minuten übrig": "minutes left",
    "Heute verbraucht: {} Min.": "Used today: {} min.",
    "Gerade gilt keine Zeitgrenze.": "There is no time limit right now.",
    "Deine Zeit wird gleich angezeigt.": "Your time will appear in a moment.",
    "Um {} ist Schluss.": "It ends at {}.",
    "{} möchte noch {} Minuten": "{} would like {} more minutes",
    "Ansehen": "Show",
    "Ja": "Yes",
    "Nein": "No",
    "gefragt um {}": "asked at {}",
    "Dienst auf diesem PC erneuern": "Renew the service on this PC",
    "Zeit": "Time",
    "Für diesen PC ({}) fehlt der Dienst für die Bildschirmzeit in deinem FamilyTux.": "Your FamilyTux lacks the screen time service for this PC ({}).",
    "Der Not-Aus ist nicht angekommen.": "The emergency off did not arrive.",
    "FamilyTux meldet sich auf diesem PC direkt als root an, das geht danach nicht mehr. Stell zuerst unter „Bearbeiten“ ein Konto mit Administratorrechten ein.": "FamilyTux logs in to this PC directly as root, which will no longer work afterwards. First choose an account with administrator rights under “Edit”.",
    "Der Dienst hat das Entfernen nicht bestätigt.": "The service did not confirm the removal.",
    "Der Dienst für die Bildschirmzeit antwortet nicht richtig.": "The screen time service does not answer properly.",
    "Unter dieser Adresse meldet sich ein anderer PC. Richte die Bildschirmzeit dort neu ein.": "A different PC answers at this address. Set up screen time there again.",
    "Auf dem PC läuft eine zu alte Version des Dienstes ({}).": "The PC runs a version of the service that is too old ({}).",
    "Spiel {}": "Game {}",
    "−15 Min.": "−15 min",
    "Minuten am Tag": "Minutes per day",
    "Bildschirmzeit entfernen?": "Remove screen time?",
    "Alle Sperren werden aufgehoben, und der Dienst löscht sich vom PC. Die gezählten Zeiten sind dann weg. Der PC bleibt gekoppelt.": "All locks are lifted and the service deletes itself from the PC. The counted times are gone then. The PC stays paired.",
    "Bildschirmzeit einrichten …": "Set up screen time …",
    "Regeln für jeden Tag": "Rules for every day",
    "Nur zu bestimmten Uhrzeiten": "Only at certain times",
    "Heute gespielt": "Played today",
    "Erkannt werden Spiele, die über Steam laufen.": "Games that run through Steam are recognised.",
    "Die letzten sieben Tage in Minuten": "The last seven days in minutes",
    "Erlaubt von {} bis {}": "Allowed from {} to {}",
    "Dieser PC": "This PC",
    "Ausschalten": "Shut down",
    "Jetzt": "Now",
    "Abriegeln": "Lock down",
    "Software installieren und Systemeinstellungen ändern geht nur noch mit dem Passwort eines Administrators.": "Installing software and changing system settings needs an administrator's password.",
    "Not-Aus": "Emergency off",
    "Hebt alle Sperren auf, bis du ihn wieder ausschaltest. Am PC selbst geht das auch: im App-Menü unter „Hearthguard“.": "Lifts all locks until you turn it off again. It also works on the PC itself: look for “Hearthguard” in the app menu.",
    "Bildschirmzeit von diesem PC entfernen …": "Remove screen time from this PC …",
    "Diesen PC ganz entkoppeln …": "Unpair this PC completely …",
    "Not-Aus ist an": "Emergency off is on",
    "Sperre aufheben": "Unlock",
    "Jetzt sperren": "Lock now",
    "Noch nicht auf dem PC angekommen. FamilyTux schickt es, sobald er erreichbar ist.": "Not on the PC yet. FamilyTux sends it as soon as the PC is reachable.",
    "Jetzt sperren?": "Lock now?",
    "Das Kind wird sofort abgemeldet, nicht gespeicherte Arbeit geht verloren. Die Sperre gilt bis Mitternacht.": "The child is logged out at once and unsaved work is lost. The lock lasts until midnight.",
    "Sperren": "Lock",
    "Nicht gespeicherte Arbeit geht verloren.": "Unsaved work will be lost.",
    "Bildschirmzeit einrichten": "Set up screen time",
    "Einrichten": "Set up",
    "Konto des Kindes": "Child's account",
    "Administratorrechte entziehen": "Remove administrator rights",
    "Dieses Konto hat welche. Mit ihnen gilt keine Regel, und das Kind könnte alles abschalten.": "This account has them. With them no rule applies, and the child could turn everything off.",
    "Die Bildschirmzeit ist eingerichtet. Erlaubt sind erst einmal 90 Minuten am Tag.": "Screen time is set up. For now 90 minutes per day are allowed.",
    "{} Std. {} Min.": "{} h {} min",
    "{} Std.": "{} h",
    "Bildschirmzeit": "Screen time",
    "Lege fest, wie lange und wann ein Kind an diesem PC sein darf. Dafür kommt der kleine Dienst von Hearthguard auf den PC. Er zählt auch weiter, wenn dieses Gerät aus ist.": "Decide how long and when a child may use this PC. The small Hearthguard service is put on the PC for this. It keeps counting when this device is off.",
    "Ab": "From",
    "Bis": "Until",
    "Gesperrt": "Locked",
    "{} von {} verbraucht": "{} of {} used",
    "Das Konto {} hat Administratorrechte. Für Administratoren gilt keine Regel.": "The account {} has administrator rights. No rule applies to administrators.",
    "In {} Min.": "In {} min",
    "Den Namen darfst du dir ausdenken. Er steht nur hier in deiner Liste und muss nicht so lauten wie der PC selbst. Eine Gruppe brauchst du erst, wenn du viele PCs hast und nach ihnen filtern oder sie gemeinsam aktualisieren willst.": "You can make up the name. It only appears in your list here and does not have to match the name of the PC itself. You only need a group once you have many PCs and want to filter or update them together.",
    "Später": "Later",
    "Bisher nur für ein Konto installiert": "Installed for one account only so far",
    "Angehakte Programme installiert FamilyTux für alle Konten dieses PCs, auch für das Kind.": "FamilyTux installs the selected programs for all accounts on this PC, including the child's.",
    "Spiele und Spielstände": "Games and saved games",
    "Es wird kopiert, das alte Konto behält alles.": "Everything is copied, the old account keeps it all.",
    "Programme für {} …": "Programs for {} …",
    "Programme für {}": "Programs for {}",
    "Alles, was auf dem PC für alle installiert ist, hat {} schon, zum Beispiel Firefox, dort noch ohne Lesezeichen und Passwörter. Hier geht es um den Rest.": "Everything installed for all users of this PC is already there for {}, Firefox for example, still without bookmarks and passwords. This is about the rest.",
    "{}: auch die Anmeldung": "{}: the sign-in as well",
    "von {}, {}": "from {}, {}",
    "Das Kind meldet sich in Steam selbst an, am besten mit einem eigenen Konto in eurer Steam-Familie.": "The child signs in to Steam itself, ideally with an account of its own in your Steam Family.",
    "Welten und Einstellungen kommen mit, anmelden muss sich das Kind selbst.": "Worlds and settings come along, the child has to sign in itself.",
    "{} hat jetzt die ausgewählten Programme und Spiele.": "{} now has the selected programs and games.",
    "bisher nur für {}": "only for {} so far",
    "Achtung: Das Kind spielt dann mit dem Konto von {} und kann es benutzen wie du.": "Careful: the child then plays with the account of {} and can use it just like you.",
    "Es gibt nichts zu übernehmen. Was für alle installiert ist, hat {} schon.": "There is nothing to take over. {} already has everything that is installed for all users.",
    "Fragen und Antworten": "Questions and answers",
    "Der Bildschirm ließ sich nicht übertragen. Diese Meldung hilft beim Suchen: {}": "The screen could not be transmitted. This message helps to find the cause: {}",
    "Terminal auf dem anderen PC öffnen": "Open a terminal on the other PC",
    "Du bist jetzt auf „{}“. Was du hier eintippst, passiert dort und nicht auf deinem PC. Mit „exit“ gehst du wieder.":
        "You are now on “{}”. What you type here happens there and not on your PC. Type “exit” to leave.",
    "Dieser PC wird gerade ferngesteuert": "This PC is being controlled remotely",
    "Steuern": "Control",
    "Maus und Tastatur übernehmen": "Take over mouse and keyboard",
    "Übersicht am anderen PC öffnen": "Open the overview on the other PC",
    "Du steuerst diesen PC": "You are controlling this PC",
    "Maus und Tastatur wieder freigeben": "Release mouse and keyboard",
    "Am anderen PC steht, dass er ferngesteuert wird. F11 schaltet das Vollbild um.": "The other PC shows that it is being controlled remotely. F11 toggles full screen.",
    "Beenden": "Stop",
    "Ablehnen": "Decline",
    "Am anderen PC ließ sich kein Fenster öffnen.": "No window could be opened on the other PC.",
    "Annehmen": "Accept",
    "Anruf beendet": "Call ended",
    "Anrufen geht gerade nicht": "Calling does not work right now",
    "Auf diesem PC fehlen Pakete für Bild und Ton: gstreamer1-plugins-good und gstreamer1-plugins-base.":
        "This PC lacks packages for picture and sound: gstreamer1-plugins-good and gstreamer1-plugins-base.",
    "Auflegen": "Hang up",
    "Dein Mikrofon ist an": "Your microphone is on",
    "Dein eigenes Bild": "Your own picture",
    "Deine Eltern können gerade nicht sprechen. Versuch es später noch einmal.":
        "Your parents cannot talk right now. Try again later.",
    "Deine Familie": "Your family",
    "Deine Kamera ist an": "Your camera is on",
    "Deine Kamera und dein Mikrofon sind an": "Your camera and microphone are on",
    "Der Anruf ist beendet.": "The call has ended.",
    "Der Anruf wurde abgelehnt.": "The call was declined.",
    "Die Maus bewegt sich von allein": "The mouse moves by itself",
    "Dieser PC hat kein Mikrofon.": "This PC has no microphone.",
    "Dieser PC hat keine Kamera.": "This PC has no camera.",
    "Du hast den Anruf verpasst. Ruf einfach zurück.": "You missed the call. Just call back.",
    "Eltern anrufen": "Call parents",
    "Es geht niemand ran": "Nobody answers",
    "Es ist niemand rangegangen.": "Nobody answered.",
    "Es klingelt bei deinen Eltern …": "Your parents’ computer is ringing …",
    "Es klingelt …": "Ringing …",
    "Gerade geht es nicht": "Not right now",
    "Hat gerade keine Kamera an": "Has no camera on right now",
    "Kamera ausschalten": "Turn off camera",
    "Kamera einschalten": "Turn on camera",
    "Kamera und Mikrofon gehen erst an, wenn du annimmst.": "Camera and microphone only turn on when you accept.",
    "Kamera und Mikrofon sind aus": "Camera and microphone are off",
    "Kamera und Mikrofon sind noch aus. Sie gehen erst an, wenn du annimmst.":
        "Camera and microphone are still off. They only turn on when you accept.",
    "Kamera und Mikrofon sind wieder aus.": "Camera and microphone are off again.",
    "Kann jemand meinen PC steuern?": "Can somebody control my PC?",
    "Mikrofon ausschalten": "Turn off microphone",
    "Mikrofon drüben ist aus": "Microphone on the other side is off",
    "Mikrofon einschalten": "Turn on microphone",
    "Noch kein Bild": "No picture yet",
    "Sag deinen Eltern Bescheid. Vielleicht braucht FamilyTux auf ihrem Computer ein Update.":
        "Tell your parents. Maybe FamilyTux on their computer needs an update.",
    "Videoanruf": "Video call",
    "Videoanruf mit {}": "Video call with {}",
    "Videoanruf starten": "Start a video call",
    "Vielleicht ist der Computer deiner Eltern aus. Versuch es später noch einmal.":
        "Maybe your parents’ computer is off. Try again later.",
    "Was passiert bei einem Videoanruf?": "What happens in a video call?",
    "Wenn sie annehmen, öffnet sich ein Fenster, und deine Kamera und dein Mikrofon gehen an. Bis dahin sind sie aus.":
        "When they accept, a window opens and your camera and microphone turn on. Until then they are off.",
    "Wie rufe ich meine Eltern an?": "How do I call my parents?",
    "ruft dich an": "is calling you",
    "{} ruft an": "{} is calling",
    "Ob es Updates für Flatpak-Programme gibt, ließ sich gerade nicht herausfinden.": "Could not find out right now whether there are updates for Flatpak programs.",
    "nur für {}": "only for {}",
    "Der Dienst für die Bildschirmzeit auf „{}“ ist jetzt aktuell.": "The screen time service on “{}” is now up to date.",
    "Programme und Spiele fürs Kind …": "Programs and games for the child …",
    "Gemeint ist das Konto, mit dem sich das Kind an diesem PC anmeldet, nicht deins. Nur dafür gelten die Zeiten. Hat das Kind noch kein eigenes, wähle „Neues Konto anlegen“. Dein Konto bleibt, wie es ist, und wird nie gesperrt.": "This means the account the child uses to log in to this PC, not yours. The times apply to it only. If the child has no account yet, choose “Create a new account”. Your account stays as it is and is never locked.",
    "Neues Passwort fürs Kind, mindestens 4 Zeichen": "New password for the child, at least 4 characters",
    "heute {} mehr": "{} more today",
    "heute {} weniger": "{} less today",
    "Was ist das hier?": "What is this?",
    "Hier siehst du, wie lange du heute noch an den Computer darfst. Der Ring wird kleiner, je mehr Zeit vorbei ist. Grün heißt: noch viel Zeit. Gelb: bald ist Schluss. Rot: jetzt speichern!": "Here you can see how long you may still use the computer today. The ring gets smaller as time goes by. Green means: plenty of time. Yellow: almost over. Red: save now!",
    "Ich brauche mehr Zeit": "I need more time",
    "Klick auf „Noch 15 Minuten bitte“. Deine Eltern bekommen dann eine Nachricht und sagen Ja oder Nein. Sind sie gerade bei dir, können sie auch ihre PIN eintippen.": "Click “15 more minutes, please”. Your parents then get a message and say yes or no. If they are with you, they can also type in their PIN.",
    "Was passiert, wenn die Zeit um ist?": "What happens when the time is up?",
    "Vorher kommen Warnungen: fünf Minuten und eine Minute vor dem Ende. Speichere dann dein Spiel oder dein Bild. Danach meldet dich der Computer ab. Morgen hast du wieder neue Zeit.": "You get warnings first: five minutes and one minute before the end. Save your game or your picture then. After that the computer logs you out. Tomorrow you have new time.",
    "Schaut mir jemand zu?": "Is somebody watching me?",
    "Nur wenn du oben rechts dieses orange Zeichen siehst. Dann schaut jemand kurz auf deinen Bildschirm, zum Beispiel um dir zu helfen. Klickst du darauf, ist der Blick vorbei.": "Only if you see this orange sign at the top right. Then somebody is having a quick look at your screen, for example to help you. If you click it, the look is over.",
    "Ich möchte ein neues Programm": "I would like a new program",
    "Frag deine Eltern. Sie können es von ihrem Computer aus für dich installieren, du musst nichts tun.": "Ask your parents. They can install it for you from their computer, you don't have to do anything.",
    "Etwas klappt nicht": "Something doesn't work",
    "Du kannst hier nichts kaputt machen. Hol deine Eltern oder starte den Computer einmal neu.": "You can't break anything here. Get your parents or restart the computer once.",
    "Was heißt das?": "What does that mean?",
    "Jemand aus der Familie hält diesen PC von seinem eigenen aus in Ordnung: Updates, Programme, Aufräumen und auf Wunsch die Bildschirmzeit eines Kindes. Du musst dafür nichts tun und kannst den PC benutzen wie immer.": "Somebody in the family keeps this PC in good order from their own one: updates, programs, cleaning up and, if wanted, a child's screen time. You don't have to do anything and can use the PC as always.",
    "Nur wenn oben rechts dieses orange Zeichen steht. Dann ist dein Bildschirm auf dem anderen PC zu sehen, zum Beispiel wenn du Hilfe brauchst. Ein Klick darauf beendet das sofort.": "Only if this orange sign is at the top right. Then your screen can be seen on the other PC, for example when you need help. One click on it ends that immediately.",
    "Für wen gilt die Bildschirmzeit?": "Who does the screen time apply to?",
    "Nur für das Konto des Kindes. Dein eigenes Konto hat keine Zeitgrenze. Meldet sich das Kind an, sieht es hier seine Restzeit.": "Only to the child's account. Your own account has no time limit. When the child logs in, it sees the time left here.",
    "Updates und neue Programme": "Updates and new programs",
    "Die kommen vom anderen PC aus. Selbst installieren kannst du trotzdem, mit dem Passwort eines Administrators.": "They come from the other PC. You can still install things yourself with the password of an administrator.",
    "Was hat sich auf diesem PC geändert?": "What has changed on this PC?",
    "Der Fernzugang (SSH) ist an, und es gibt ein eigenes Konto namens „familytux“. Es steht nicht im Anmeldebildschirm und hat kein Passwort, nur der Schlüssel des anderen PCs passt.": "Remote access (SSH) is on, and there is a separate account called “familytux”. It does not appear on the login screen and has no password, only the key of the other PC fits.",
    "Wie beende ich die Betreuung?": "How do I end this?",
    "Beide PCs müssen dafür im selben Netz sein, und am anderen muss FamilyTux offen sein.": "Both PCs have to be in the same network, and FamilyTux has to be open on the other one.",
    "Dieser PC wird betreut": "This PC is looked after",
    "Alles ist eingerichtet. Du kannst dieses Fenster schließen.": "Everything is set up. You can close this window.",
    "Koppeln …": "Pair …",
    "Von hier aus andere PCs betreuen …": "Look after other PCs from here …",
    "{} ist gerade angemeldet": "{} is logged in right now",
    "Geplant um {}": "Planned for {}",
    "Läuft gerade": "Running now",
    "{} jetzt ausschalten?": "Shut down {} now?",
    "Der Dienst wird auf den PC gebracht.": "The service is being put on the PC.",
    "+{} Min.": "+{} min",
    "Jetzt keine Zeit": "Not allowed right now",
    "Zeit ist um": "Time is up",
    "Die Bildschirmzeit ist von diesem PC entfernt.": "Screen time has been removed from this PC.",
    "Noch {}": "{} left",
    "Mo": "Mon",
    "Di": "Tue",
    "Mi": "Wed",
    "Do": "Thu",
    "Fr": "Fri",
    "Sa": "Sat",
    "So": "Sun",
    "Das Programm FamilyTux": "The FamilyTux program",
    "Die Bildschirmzeit mit allen Sperren (Hearthguard)": "Screen time with all its limits (Hearthguard)",
    "Der Fernzugang (SSH) ist wieder aus, wie vor dem Koppeln": "Remote access (SSH) is off again, as before pairing",
    "Das Konto „familytux“ mit Schlüssel und Administratorrechten": "The “familytux” account with its key and administrator rights",
    "Alles andere, denn noch jemand betreut diesen PC. Entfernt ist nur dein Schlüssel.": "Everything else, because somebody else looks after this PC too. Only your key is removed.",
    "FamilyTux selbst, denn von dort aus werden andere PCs betreut": "FamilyTux itself, because that PC looks after other PCs",
    "Der Fernzugang (SSH), er war schon vor dem Koppeln an": "Remote access (SSH), it was already on before pairing",
    "Das Konto „{}“ mit allen seinen Dateien": "The account “{}” with all its files",
    "Das Programm FamilyTux. Dort im Terminal: {}": "The FamilyTux program. In a terminal there: {}",
    "Die Bildschirmzeit. Dort im Terminal: {}": "Screen time. In a terminal there: {}",
    "Das Konto „{}“. Dort in den Einstellungen unter „Benutzer“ löschen": "The account “{}”. Delete it there in Settings under “Users”",
    "Der Fernzugang. Dort im Terminal: {}": "Remote access. In a terminal there: {}",
    "Das Konto „familytux“. Dort im Terminal: {}": "The “familytux” account. In a terminal there: {}",
    "Auf dem anderen PC fehlt das kleine Programm von FamilyTux. Unter Fedora kommt es von selbst dorthin, sobald der PC ein paar Minuten online ist.": "The small FamilyTux program is missing on the other PC. On Fedora it gets there by itself once the PC has been online for a few minutes.",
    "FamilyTux räumt dort alles wieder weg: das Programm, die Bildschirmzeit, sein Konto und seinen Schlüssel. Das dauert bis zu zwei Minuten. Danach kommst du von hier nicht mehr an den PC.": "FamilyTux removes everything it brought there: the program, screen time, its account and its key. This takes up to two minutes. After that you can no longer reach the PC from here.",
    "Der PC ist gerade nicht erreichbar. Der Eintrag verschwindet nur hier, aufgeräumt wird dort nichts. Schalte ihn zum Entkoppeln besser erst ein.": "The PC cannot be reached right now. The entry only disappears here, nothing is cleaned up there. To unpair it, better turn it on first.",
    "Das ging nicht, bitte dort von Hand": "This did not work, please do it there by hand",
    "Entfernt": "Removed",
    "Geblieben": "Kept",
    "Bringt FamilyTux auf Stand …": "Updating FamilyTux there …",
    "Updates und Programme, die du dort installiert hast": "Updates and programs you installed there",
    "„{}“ ist entkoppelt": "“{}” is unpaired",
    "Auch das Konto „{}“ löschen, mit allen Dateien darin. Das lässt sich nicht rückgängig machen.": "Also delete the account “{}” with all the files in it. This cannot be undone.",
    "Das Konto „{}“ mit allen Dateien": "The account “{}” with all its files",
    "FamilyTux auf „{}“ ließ sich nicht auf Stand bringen: {}": "FamilyTux on “{}” could not be updated: {}",
    "FamilyTux auf „{}“ ist jetzt auf demselben Stand wie hier.": "FamilyTux on “{}” is now the same version as here.",
    "Am anderen PC in FamilyTux die Seite dieses PCs öffnen, ihn dort entfernen und „Entkoppeln“ wählen. Dabei verschwinden Konto, Schlüssel und dieses Programm von diesem PC, deine Dateien bleiben.": "On the other PC, open the page of this PC in FamilyTux, remove it there and choose “Unpair”. The account, the key and this program then disappear from this PC, your files stay.",
    "Dieser PC wird noch nicht betreut": "Nobody looks after this PC yet",
    "Wer ihn betreuen will, braucht FamilyTux auf seinem eigenen PC und den Code von hier. Mit einer Einladung geht es ohne Code.": "Whoever wants to look after it needs FamilyTux on their own PC and the code from here. With an invitation it works without a code.",
    # Steuern und Anrufen nach Alter
    "Wer sitzt an diesem PC?": "Who uses this PC?",
    "Wer sitzt an „{}“?": "Who uses “{}”?",
    "Wie alt ist das Kind?": "How old is the child?",
    "Unter 12": "Under 12",
    "12 bis 17": "12 to 17",
    "Ab 18": "18 and older",
    "Steuern und Anrufe beginnen sofort und lassen sich dort nicht ablehnen.": "Control and calls start at once and cannot be declined there.",
    "Dort wird vorher gefragt. Zweimal am Tag geht ein Nein, beim dritten Mal geht es trotzdem los.": "It asks first there. A no works twice a day, the third time it goes ahead anyway.",
    "Dort wird vorher gefragt. Ein Nein gilt, und ohne Antwort passiert nichts.": "It asks first there. A no counts, and without an answer nothing happens.",
    "Davon hängt ab, ob man dort ablehnen kann, wenn du Maus und Tastatur übernimmst oder anrufst. Zu sehen ist beides am anderen PC immer, und Kamera und Mikrofon gehen dort in jedem Fall erst nach „Annehmen“ an.": "This decides whether it can be declined there when you take over mouse and keyboard or call. Both are always visible on the other PC, and its camera and microphone only turn on after “Accept”.",
    "Am anderen PC wird gefragt …": "Asking on the other PC …",
    "Dort steht jetzt, dass du steuern möchtest. Eine Antwort kommt in höchstens {} Sekunden.": "It now shows there that you want to take control. An answer comes within {} seconds.",
    "Am anderen PC wurde das Steuern abgelehnt.": "Taking control was declined on the other PC.",
    "Am anderen PC hat niemand auf die Frage geantwortet. Ohne ein Ja beginnt das Steuern dort nicht.": "Nobody on the other PC answered the question. Without a yes, control does not start there.",
    "Ein Nein ist heute noch frei.": "One no is still free today.",
    "Beim nächsten Mal geht es dort ohne Frage los.": "Next time it starts there without asking.",
    # was am betreuten PC steht
    "Jemand aus deiner Familie bewegt gerade Maus und Tastatur, zum Beispiel um dir zu helfen.": "Someone in your family is moving the mouse and keyboard right now, for example to help you.",
    "Gleich bist du wieder dran.": "You will be back in control soon.",
    "Willst du das nicht, klick auf „Beenden“.": "If you do not want this, click “Stop”.",
    "Du hast heute schon zweimal abgelehnt, darum geht es diesmal ohne Frage los.": "You already said no twice today, so this time it goes ahead without asking.",
    "„Beenden“ zählt als Ablehnen.": "“Stop” counts as a no.",
    "Darf jemand aus deiner Familie steuern?": "May someone in your family take control?",
    "Es geht um Maus und Tastatur. Passt es gerade nicht, klick auf „Ablehnen“.": "It is about mouse and keyboard. If now is not a good time, click “Decline”.",
    "Es geht um Maus und Tastatur, zum Beispiel um dir zu helfen. Ohne dein Ja passiert nichts.": "It is about mouse and keyboard, for example to help you. Without your yes, nothing happens.",
    "Ohne Antwort geht es in {} Sekunden los.": "Without an answer it starts in {} seconds.",
    "Das geht heute noch einmal.": "You can do this once more today.",
    "Das geht heute noch zweimal.": "You can do this twice more today.",
    "Zulassen": "Allow",
    # Anruf nach Alter
    # kleine Erklärungen am betreuten PC, je nach Alter
    # Warteschlange
    "Danach: {}": "Then: {}",
    "Kamera und Mikrofon sind noch aus. Sie gehen an, sobald der Anruf drüben aufgeht.": "Camera and microphone are still off. They turn on as soon as the call opens on the other side.",
    "Man sieht und hört dich dort schon. Kamera und Mikrofon drüben gehen erst mit „Annehmen“ an.": "They can already see and hear you. The camera and microphone over there only turn on with “Accept”.",
    "Noch nicht angenommen": "Not accepted yet",
    "{} ruft dich an. Klick auf „Annehmen“, dann gehen deine Kamera und dein Mikrofon an, und ihr könnt reden.": "{} is calling you. Click “Accept” to turn on your camera and microphone, then you can talk.",
    "{} legt auf, wenn ihr fertig seid.": "{} hangs up when you are done.",
    "Startet von selbst, sobald der laufende Vorgang fertig ist.": "Starts by itself as soon as the running task is done.",
    "Das steht schon an.": "That is already queued.",
    "Sobald der laufende Vorgang fertig ist, entfernt FamilyTux nicht mehr benötigte Pakete und alte Downloads.": "As soon as the running task is done, FamilyTux removes packages that are no longer needed and old downloads.",
    "Anrufen": "Call",
    "„{}“ kommt auf „{}“ als Nächstes von selbst dran.": "“{}” on “{}” is next and starts by itself.",
    "„{}“ danach aufräumen?": "Clean up “{}” afterwards?",
    "„{}“ ist nicht mehr erreichbar. Die eingereihten Aktionen starten nicht.": "“{}” is no longer reachable. The queued actions will not start.",
    "Passt es gerade nicht, klick auf „Ablehnen“.": "If now is not a good time, click “Decline”.",
    "Ohne Antwort geht der Anruf nach {} Sekunden auf.": "Without an answer, the call opens after {} seconds.",
    "Noch nicht gewählt": "Not chosen yet",
    "Das geht sofort los, ohne vorher zu fragen. Oben steht dabei immer ein Hinweis, und gleich bist du wieder dran.": "This starts right away, without asking first. A notice at the top always shows it, and soon it is your turn again.",
    "Vorher wirst du gefragt. Zweimal am Tag kannst du ablehnen oder auf „Beenden“ klicken, beim dritten Mal geht es trotzdem los. Oben steht dabei immer ein Hinweis.": "You are asked first. Twice a day you can decline or click “Stop”, the third time it starts anyway. A notice at the top always shows it.",
    "Vorher wirst du gefragt, und ohne dein Ja passiert nichts. Oben steht dabei immer ein Hinweis, und mit „Beenden“ ist sofort Schluss.": "You are asked first, and nothing happens without your yes. A notice at the top always shows it, and “Stop” ends it at once.",
    "Dann geht ein großes Fenster auf, und du siehst und hörst, wer anruft.": "Then a big window opens, and you see and hear who is calling.",
    "Dann klingelt es im ganzen Bildschirm. Zweimal am Tag kannst du ablehnen, beim dritten Mal geht der Anruf trotzdem auf.": "Then it rings across the whole screen. Twice a day you can decline, the third time the call opens anyway.",
    "Dann klingelt es im ganzen Bildschirm, und du entscheidest, ob du annimmst.": "Then it rings across the whole screen, and you decide whether to accept.",
    "Deine Kamera und dein Mikrofon gehen immer erst an, wenn du auf „Annehmen“ klickst, und mit dem Ende des Anrufs wieder aus.": "Your camera and microphone only ever turn on when you click “Accept”, and turn off again when the call ends.",
    "Dann hilft dir gerade jemand aus deiner Familie von einem anderen Computer aus.": "Then someone in your family is helping you from another computer.",
    "Klick auf „Eltern anrufen“. Dann klingelt es auf ihrem Computer. Wenn sie annehmen, könnt ihr euch sehen und hören.": "Click “Call parents”. Their computer rings. When they accept, you can see and hear each other.",
    "Was passiert, wenn mich jemand anruft?": "What happens when someone calls me?",
    "Ja, jemand aus deiner Familie, zum Beispiel um dir zu helfen.": "Yes, someone in your family, for example to help you.",
}

FARBEN = ("auto", "hell", "dunkel")


def _laden():
    try:
        d = json.loads(EINSTELLUNGEN.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


_werte = _laden()


def sprache():
    s = _werte.get("sprache")
    if s in ("de", "en"):
        return s
    umgebung = next((os.environ[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(k)), "")
    return "de" if umgebung.lower().startswith("de") else "en"


def leiste():
    g = _werte.get("leiste")
    return g if g in ("klein", "mittel", "gross") else "mittel"


def farbe():
    f = _werte.get("farbe")
    return f if f in FARBEN else "auto"


def melden():
    return _werte.get("melden") is not False


def wert(name):
    return _werte.get(name)


def merken(**neu):
    _werte.update(neu)
    EINSTELLUNGEN.parent.mkdir(parents=True, exist_ok=True)
    EINSTELLUNGEN.write_text(json.dumps(_werte, indent=2) + "\n")


def tr(s):
    return EN.get(s, s) if sprache() == "en" else s


def zahl(s):
    """Dezimalkomma im Deutschen."""
    return s.replace(".", ",") if sprache() == "de" else s
