import pytest
from fastapi.testclient import TestClient

from assistant.__main__ import principal
from assistant.serveur import creer_application


@pytest.fixture
def client(moteur):
    return TestClient(creer_application(moteur))


def test_question(client):
    r = client.post("/api/question", json={"question": "Quel est le plafond pour une nuit d'hôtel à Paris ?"}).json()
    assert "160 euros" in r["reponse"]
    assert r["sources"][0]["reference"].startswith("notes-de-frais.md")
    assert r["refus"] is False and r["sure"] is True


@pytest.mark.parametrize("corps", [{}, {"question": "a"}, {"question": "x" * 501}, {"question": ["a", "b"]}])
def test_question_invalide(client, corps):
    assert client.post("/api/question", json=corps).status_code == 422


def test_page_et_protections(client):
    page = client.get("/")
    assert page.status_code == 200 and "Assistant documentaire" in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert client.get("/web/app.js").status_code == 200
    assert client.get("/web/%2e%2e/serveur.py").status_code == 404  # pas de sortie du dossier web


def test_liste_des_documents(client):
    documents = client.get("/api/documents").json()
    assert len(documents) == 12
    assert sum(d["passages"] for d in documents) == 63


def test_ligne_de_commande(capsys, tmp_path):
    assert principal(["Quel numéro appeler en cas d'incident de sécurité ?"]) == 0
    sortie = capsys.readouterr().out
    assert "4444" in sortie and "incident-securite.pdf, page 1" in sortie
    assert principal(["question", "--dossier", str(tmp_path / "absent")]) == 1
