"""Creation de compte et mot de passe oublie envoient un code par email : sans
Internet, ces operations sont refusees proprement (503 INTERNET_INDISPONIBLE)."""

import smtplib
import socket
import threading
import time
import uuid

import pytest

from app.routers import auth as routes_auth
from app.services import emailing

MOT_DE_PASSE = "MotDePasse-Solide-1"


def _demander_inscription(client):
    username = "hors_ligne_%s" % uuid.uuid4().hex[:8]
    return client.post("/api/auth/register/envoyer-code", json={
        "username": username, "email": "%s@exemple.com" % username, "password": MOT_DE_PASSE})


@pytest.fixture
def sans_internet(monkeypatch):
    monkeypatch.setattr(routes_auth, "internet_disponible", lambda: False)
    envois = []
    monkeypatch.setattr(routes_auth, "envoyer_email_reel", lambda *a, **k: envois.append(a))
    return envois


def test_etat_de_la_connexion_lisible_sans_session(client, sans_internet):
    reponse = client.get("/api/auth/connexion-internet", headers={"Authorization": ""})

    assert reponse.status_code == 200
    assert reponse.json() == {"internet": False}


def test_creation_de_compte_refusee_sans_internet(client, sans_internet):
    reponse = _demander_inscription(client)

    assert reponse.status_code == 503
    assert reponse.json()["code"] == "INTERNET_INDISPONIBLE"
    assert sans_internet == [], "aucun email ne doit etre tente"


def test_mot_de_passe_oublie_refuse_sans_internet(client, sans_internet):
    reponse = client.post("/api/auth/forgot-password/envoyer-code",
                          json={"username": "admin", "email": "admin@exemple.com"})

    assert reponse.status_code == 503
    assert reponse.json()["code"] == "INTERNET_INDISPONIBLE"
    assert sans_internet == []


@pytest.mark.parametrize("erreur", [
    socket.gaierror(11001, "getaddrinfo failed"),
    TimeoutError("timed out"),
    ConnectionRefusedError(),
    smtplib.SMTPServerDisconnected("Connection unexpectedly closed"),
])
def test_coupure_pendant_l_envoi_du_code(client, monkeypatch, erreur):
    signalements = []
    monkeypatch.setattr(routes_auth, "signaler_internet_indisponible", lambda: signalements.append(True))

    def envoi_en_echec(*args, **kwargs):
        raise erreur

    monkeypatch.setattr(routes_auth, "envoyer_email_reel", envoi_en_echec)

    reponse = _demander_inscription(client)

    assert reponse.status_code == 503
    assert reponse.json()["code"] == "INTERNET_INDISPONIBLE"
    assert signalements == [True]


def test_identifiants_smtp_refuses_ne_sont_pas_une_coupure(client, monkeypatch):
    def refus(*args, **kwargs):
        raise smtplib.SMTPAuthenticationError(535, b"BadCredentials")

    monkeypatch.setattr(routes_auth, "envoyer_email_reel", refus)

    reponse = _demander_inscription(client)

    assert reponse.status_code == 400
    assert "code" not in reponse.json()


def test_le_test_internet_vise_le_serveur_email_et_est_memorise(monkeypatch):
    essais = []

    def reseau_coupe(hote, port, delai, *args):
        essais.append((hote, port))
        raise OSError("Network is unreachable")

    monkeypatch.setattr(emailing, "connexion_tcp", reseau_coupe)
    monkeypatch.setattr(emailing, "_INTERNET", {"ok": None, "date": float("-inf")})

    assert emailing.internet_disponible() is False
    assert emailing.internet_disponible() is False
    assert essais == [(emailing.EMAIL_SMTP_HOST_FIXE, emailing.EMAIL_SMTP_PORT_FIXE)]


def test_internet_detecte_quand_le_serveur_email_repond(monkeypatch):
    class Connexion:
        def close(self):
            pass

    monkeypatch.setattr(emailing, "connexion_tcp", lambda hote, port, delai, *args: Connexion())
    monkeypatch.setattr(emailing, "_INTERNET", {"ok": None, "date": float("-inf")})

    assert emailing.internet_disponible() is True


# --- Connexion au serveur email (connexion_tcp) : fini les faux "pas d'Internet" ---------

@pytest.fixture
def ecoute_locale():
    serveur = socket.socket()
    serveur.bind(("127.0.0.1", 0))
    serveur.listen(5)
    yield serveur
    serveur.close()


def _info(ip, port):
    return (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, port))


def test_une_adresse_injoignable_ne_bloque_plus_la_connexion(monkeypatch, ecoute_locale):
    """Avant : la 1re adresse (ex. IPv6 non routee) consommait tout le delai, d'ou un faux 'pas d'Internet'."""
    port = ecoute_locale.getsockname()[1]
    # 192.0.2.1 (TEST-NET-1) n'est attribuee a personne : les paquets s'y perdent.
    monkeypatch.setattr(emailing, "_resoudre", lambda *a: [_info("192.0.2.1", port), _info("127.0.0.1", port)])

    debut = time.monotonic()
    connexion = emailing.connexion_tcp("smtp.exemple.test", port, 8)
    duree = time.monotonic() - debut

    try:
        assert connexion.getpeername() == ("127.0.0.1", port)
        assert connexion.gettimeout() == 8
    finally:
        connexion.close()
    assert duree < 3, duree


def test_connexion_restee_sans_reponse_relancee(monkeypatch, ecoute_locale):
    """Reseau qui perd tous les paquets d'une connexion alors que la suivante passe (mesure sur
    le poste : 6 connexions sur 14 sans reponse pendant 21 s) : une nouvelle tentative part."""
    port = ecoute_locale.getsockname()[1]
    tentatives = []

    class SocketReseauInstable(socket.socket):
        def connect(self, adresse):
            tentatives.append(adresse)
            if len(tentatives) == 1:
                adresse = ("192.0.2.1", adresse[1])  # la 1re connexion ne recoit jamais de reponse
            return super().connect(adresse)

    monkeypatch.setattr(emailing, "_resoudre", lambda *a: [_info("127.0.0.1", port)])
    monkeypatch.setattr(emailing.socket, "socket", SocketReseauInstable)

    debut = time.monotonic()
    connexion = emailing.connexion_tcp("smtp.exemple.test", port, 8)
    duree = time.monotonic() - debut
    connexion.close()

    assert len(tentatives) == 2
    assert emailing.RELANCE_ESSAIS_CONNEXION - 0.1 < duree < 3, duree


def test_dns_en_echec_les_dernieres_adresses_connues_sont_tentees(monkeypatch, ecoute_locale):
    port = ecoute_locale.getsockname()[1]
    vrai_getaddrinfo = socket.getaddrinfo

    def dns_en_panne(hote, *args, **kwargs):
        if hote == "smtp.exemple.test":
            raise socket.gaierror(11002, "Non-authoritative host not found")
        return vrai_getaddrinfo(hote, *args, **kwargs)

    monkeypatch.setattr(emailing.socket, "getaddrinfo", dns_en_panne)
    monkeypatch.setitem(emailing._ADRESSES_CONNUES, ("smtp.exemple.test", port), [_info("127.0.0.1", port)])

    emailing.connexion_tcp("smtp.exemple.test", port, 5).close()

    monkeypatch.delitem(emailing._ADRESSES_CONNUES, ("smtp.exemple.test", port))
    with pytest.raises(OSError):
        emailing.connexion_tcp("smtp.exemple.test", port, 5)


def test_toutes_les_adresses_refusees_leve_une_erreur_reseau(monkeypatch):
    libre = socket.socket()
    libre.bind(("127.0.0.1", 0))
    port = libre.getsockname()[1]
    libre.close()  # port ferme : connexion refusee
    monkeypatch.setattr(emailing, "_resoudre", lambda *a: [_info("127.0.0.1", port)])

    with pytest.raises(OSError) as erreur:
        emailing.connexion_tcp("smtp.exemple.test", port, 6)

    assert not isinstance(erreur.value, smtplib.SMTPException)  # -> 503 INTERNET_INDISPONIBLE


class FauxServeurSMTP(threading.Thread):
    """Serveur SMTP minimal : accepte un message ; peut couper la ligne juste apres l'avoir accepte."""

    def __init__(self, couper_apres_message=False):
        super().__init__(daemon=True)
        self.ecoute = socket.socket()
        self.ecoute.bind(("127.0.0.1", 0))
        self.ecoute.listen(1)
        self.port = self.ecoute.getsockname()[1]
        self.couper_apres_message = couper_apres_message
        self.commandes, self.message = [], b""

    def run(self):
        try:
            conn, _ = self.ecoute.accept()
            with conn, conn.makefile("rb") as lecture:
                conn.sendall(b"220 faux.smtp ESMTP\r\n")
                for ligne in lecture:
                    verbe = ligne[:4].decode("ascii").upper()
                    self.commandes.append(verbe)
                    if verbe == "DATA":
                        conn.sendall(b"354 suite\r\n")
                        for ligne_message in lecture:
                            if ligne_message == b".\r\n":
                                break
                            self.message += ligne_message
                        conn.sendall(b"250 accepte\r\n")
                        if self.couper_apres_message:
                            return
                    elif verbe == "QUIT":
                        conn.sendall(b"221 au revoir\r\n")
                        return
                    else:
                        conn.sendall(b"250 faux.smtp\r\n")
        finally:
            self.ecoute.close()


def _reglages_smtp_local(port):
    return dict(emailing.EMAIL_SETTINGS_DEFAUT, actif=True, smtpHost="127.0.0.1", smtpPort=port,
                smtpChiffrement="AUCUN", smtpUser="", emailEntreprise="nyvorastock@gmail.com",
                motDePasseChiffre=emailing._chiffrer("secret-de-test"))


@pytest.mark.parametrize("couper_apres_message", [False, True])
def test_envoi_reel_par_la_nouvelle_connexion(couper_apres_message):
    """Chemin complet d'envoi (notifications, rapports, codes) ; une ligne coupee APRES que
    le serveur a accepte le message n'est pas un echec : l'email est bien parti."""
    serveur = FauxServeurSMTP(couper_apres_message)
    serveur.start()

    resultat = emailing.envoyer_email_reel("client@exemple.com", "Code de vérification", "Votre code : 123456",
                                           _reglages_smtp_local(serveur.port))
    serveur.join(5)

    assert resultat == {"ok": True}
    assert serveur.commandes[:4] == ["EHLO", "MAIL", "RCPT", "DATA"]
    assert b"Subject:" in serveur.message and b"client@exemple.com" in serveur.message
    assert ("QUIT" in serveur.commandes) is not couper_apres_message


def test_smtp_ssl_chiffre_la_socket_de_la_nouvelle_connexion(monkeypatch):
    socket_brute = object()
    monkeypatch.setattr(emailing, "connexion_tcp", lambda hote, port, delai, source=None: socket_brute)
    smtp = emailing._SMTP_SSL()
    smtp._host = "smtp.exemple.test"  # pose par SMTP.connect() avant l'appel a _get_socket
    monkeypatch.setattr(smtp.context, "wrap_socket", lambda s, server_hostname=None: ("chiffree", s, server_hostname))

    assert smtp._get_socket("smtp.exemple.test", 465, 5) == ("chiffree", socket_brute, "smtp.exemple.test")
