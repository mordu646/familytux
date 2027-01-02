"""Der Adminplatz bringt das kleine Programm auf den betreuten PC, hält es dort auf seinem Stand und räumt beim Entkoppeln wieder auf. Ohne GTK."""
import hashlib
import time

from . import __version__, klientpaket, skripte
from .auswertung import abschnitte
from .i18n import tr
from .verbindung import Fehler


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


def ssh_umstellen(ssh, server, an):
    """SSH nur mit Schlüssel, ja oder nein. Liefert, was danach gilt. Damit sich niemand aussperrt, muss FamilyTux vorher und nachher frisch hineinkommen."""
    if an:
        try:
            ssh.schluessel_probe(server)
        except Fehler as f:
            if f.art != "schluessel":
                raise
            raise Fehler(tr("FamilyTux kommt an diesem PC gerade nicht mit einem Schlüssel hinein. Damit sich niemand aussperrt, bleibt alles, wie es ist.")) from None
    lage = (abschnitte(ssh.ausfuehren(server, skripte.ssh_nur_schluessel(an)))["ssh"] + [""])[0]
    if lage == "geht_nicht":
        raise Fehler(tr("Die Einstellungen von SSH auf diesem PC lassen das nicht zu. Es bleibt alles, wie es ist."))
    if an:
        for mal in range(4):        # sshd lädt sich gerade neu
            try:
                ssh.schluessel_probe(server)
                break
            except Fehler as f:
                if mal == 3:
                    ssh.ausfuehren(server, skripte.ssh_nur_schluessel(False))
                    raise Fehler(tr("Danach kam FamilyTux nicht mehr hinein, darum ist alles wieder wie vorher. {}").format(f)) from None
                time.sleep(1.5)
    return lage


def entkoppeln(ssh, server, schluessel, zeit=False, kinderkonto=""):
    """zeit: Der Dienst für die Bildschirmzeit löscht sich gerade. Liefert (weg, geblieben, offen) als Texte zum Anzeigen."""
    text = ssh.ausfuehren(server, skripte.entkoppeln(schluessel, zeit, kinderkonto), 400)
    a = abschnitte(text)
    weg = {"programm": tr("Das Programm FamilyTux"),
           "zeit": tr("Die Bildschirmzeit mit allen Sperren (Hearthguard)"),
           "kind": tr("Das Konto „{}“ mit allen seinen Dateien").format(kinderkonto),
           "nurschluessel": tr("Die Einstellung „SSH nur mit Schlüssel“"),
           "tunnel": tr("Der Zugang für unterwegs (WireGuard)"),
           "ssh": tr("Der Fernzugang (SSH) ist wieder aus, wie vor dem Koppeln"),
           "konto": tr("Das Konto „familytux“ mit Schlüssel und Administratorrechten")}
    bleibt = {"andere": tr("Alles andere, denn noch jemand betreut diesen PC. Entfernt ist nur dein Schlüssel."),
              "adminplatz": tr("FamilyTux selbst, denn von dort aus werden andere PCs betreut"),
              "ssh": tr("Der Fernzugang (SSH), er war schon vor dem Koppeln an")}
    offen = {"programm": tr("Das Programm FamilyTux. Dort im Terminal: {}").format("sudo dnf remove familytux familytux-client"),
             "zeit": tr("Die Bildschirmzeit. Dort im Terminal: {}").format("sudo hearthguard-agent uninstall"),
             "kind": tr("Das Konto „{}“. Dort in den Einstellungen unter „Benutzer“ löschen").format(kinderkonto),
             "tunnel": tr("Der Zugang für unterwegs. Dort im Terminal: {}").format("sudo sh /etc/familytux/tunnel/tunnel.sh weg"),
             "ssh": tr("Der Fernzugang. Dort im Terminal: {}").format("sudo systemctl disable --now sshd"),
             "konto": tr("Das Konto „familytux“. Dort im Terminal: {}").format("sudo userdel -f -r familytux")}
    return tuple([texte[k] for k in texte if f"{was} {k}" in a] for was, texte in (("weg", weg), ("bleibt", bleibt), ("offen", offen)))
