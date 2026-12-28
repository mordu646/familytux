"""Der Adminplatz bringt das kleine Programm auf den betreuten PC, hält es dort auf seinem Stand und räumt beim Entkoppeln wieder auf. Ohne GTK."""
import hashlib

from . import __version__, klientpaket, skripte
from .auswertung import abschnitte
from .i18n import tr


def _zahlen(version):
    return tuple(int(t) if t.isdigit() else 0 for t in version.split("."))


def braucht_neues(ssh, server, kinder_pc=False):
    """Fehlt dem PC das kleine Programm in dieser Version? Ohne FamilyTux dort nur, wenn er ein Kinder-PC ist, sonst will es niemand."""
    a = abschnitte(ssh.ausfuehren(server, skripte.KLIENT_LAGE))
    if "keins" in a["paket"] or "ja" in a["adminplatz"]:
        return False
    da = dict(z.split() for z in a["paket"] if z)
    if klientpaket.NAME in da:
        return _zahlen(da[klientpaket.NAME]) < _zahlen(__version__)
    return bool(da) or kinder_pc


def einspielen(ssh, server):
    roh = klientpaket.paket()
    ort = ssh.ablegen(server, roh, hashlib.sha256(roh).hexdigest())
    ssh.ausfuehren(server, skripte.klient_einspielen(ort), 600)


def entkoppeln(ssh, server, schluessel, zeit=False, kinderkonto=""):
    """zeit: Der Dienst für die Bildschirmzeit löscht sich gerade. Liefert (weg, geblieben, offen) als Texte zum Anzeigen."""
    text = ssh.ausfuehren(server, skripte.entkoppeln(schluessel, zeit, kinderkonto), 400)
    a = abschnitte(text)
    weg = {"programm": tr("Das Programm FamilyTux"),
           "zeit": tr("Die Bildschirmzeit mit allen Sperren (Hearthguard)"),
           "kind": tr("Das Konto „{}“ mit allen seinen Dateien").format(kinderkonto),
           "ssh": tr("Der Fernzugang (SSH) ist wieder aus, wie vor dem Koppeln"),
           "konto": tr("Das Konto „familytux“ mit Schlüssel und Administratorrechten")}
    bleibt = {"andere": tr("Alles andere, denn noch jemand betreut diesen PC. Entfernt ist nur dein Schlüssel."),
              "adminplatz": tr("FamilyTux selbst, denn von dort aus werden andere PCs betreut"),
              "ssh": tr("Der Fernzugang (SSH), er war schon vor dem Koppeln an")}
    offen = {"programm": tr("Das Programm FamilyTux. Dort im Terminal: {}").format("sudo dnf remove familytux familytux-client"),
             "zeit": tr("Die Bildschirmzeit. Dort im Terminal: {}").format("sudo hearthguard-agent uninstall"),
             "kind": tr("Das Konto „{}“. Dort in den Einstellungen unter „Benutzer“ löschen").format(kinderkonto),
             "ssh": tr("Der Fernzugang. Dort im Terminal: {}").format("sudo systemctl disable --now sshd"),
             "konto": tr("Das Konto „familytux“. Dort im Terminal: {}").format("sudo userdel -f -r familytux")}
    return tuple([texte[k] for k in texte if f"{was} {k}" in a] for was, texte in (("weg", weg), ("bleibt", bleibt), ("offen", offen)))
