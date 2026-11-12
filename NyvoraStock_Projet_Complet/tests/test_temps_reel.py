"""Synchronisation instantanee entre postes : GET /api/sync/attendre repond des qu'une ecriture
est enregistree (sur n'importe quel poste), au lieu d'une verification toutes les 4 secondes."""

import asyncio
import threading
import time
import uuid

import httpx

import db
from app import core
from app import main as app_main
from app.routers import systeme as routes_systeme
from conftest import JETON_ADMIN

ENTETES = {"Authorization": f"Bearer {JETON_ADMIN}"}


def _scenario(action, avant_action=0.3, limite=10):
    """Lance une attente, execute `action` (coroutine recevant le client) puis mesure le delai de reponse."""
    async def deroule():
        transport = httpx.ASGITransport(app=app_main.app, client=("127.0.0.1", 50003))
        async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30) as c:
            version = (await c.get("/api/sync/etat", headers=ENTETES)).json()["version"]
            attente = asyncio.create_task(c.get(f"/api/sync/attendre?version={version}", headers=ENTETES))
            await asyncio.sleep(avant_action)
            en_attente = not attente.done()
            debut = time.monotonic()
            await action(c)
            reponse = await asyncio.wait_for(attente, limite)
            return version, en_attente, reponse, time.monotonic() - debut
    return asyncio.run(deroule())


def test_un_ajout_reveille_aussitot_les_autres_postes(client):
    async def ajouter_client(c):
        r = await c.post("/api/clients", json={"nom": "Temps reel %s" % uuid.uuid4().hex[:6]}, headers=ENTETES)
        assert r.status_code == 200

    version, en_attente, reponse, delai = _scenario(ajouter_client)

    assert en_attente, "sans changement, la requete reste en attente"
    assert reponse.status_code == 200 and reponse.json()["version"] > version
    assert delai < 0.5, delai


def test_une_ecriture_hors_requete_est_vue_par_le_filet_de_securite(client):
    async def notification_de_fond(c):
        threading.Thread(target=core.creer_notification, args=("SYSTEME", "sauvegarde-ok", "Sauvegarde", "Test")).start()

    version, en_attente, reponse, delai = _scenario(notification_de_fond)

    assert en_attente and reponse.json()["version"] > version
    assert delai < 2.5, delai


def test_sans_changement_la_requete_rend_la_main_au_bout_du_delai(client, monkeypatch):
    monkeypatch.setattr(routes_systeme, "DELAI_ATTENTE_CHANGEMENT", 0.4)
    version = client.get("/api/sync/etat").json()["version"]

    debut = time.monotonic()
    reponse = client.get(f"/api/sync/attendre?version={version}")

    assert reponse.json()["version"] == version
    assert 0.35 < time.monotonic() - debut < 3


def test_sans_version_connue_reponse_immediate(client):
    debut = time.monotonic()
    reponse = client.get("/api/sync/attendre")

    assert reponse.status_code == 200 and "version" in reponse.json()
    assert time.monotonic() - debut < 1


def test_une_restauration_n_attend_pas_les_postes_en_attente(client, monkeypatch):
    monkeypatch.setattr(db, "restauration_en_attente", lambda: True)
    version = client.get("/api/sync/etat").json()["version"]

    debut = time.monotonic()
    client.get(f"/api/sync/attendre?version={version}")

    assert time.monotonic() - debut < 1
