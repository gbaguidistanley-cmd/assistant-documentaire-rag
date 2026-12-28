import pytest

from assistant.reponse import REFUS, nombres, repondre

QUESTION = "Combien de jours de télétravail par semaine sont autorisés ?"


def redaction(texte, extraits=(1,), trouve=True):
    return {"trouve": trouve, "reponse": texte, "extraits": list(extraits)}


def test_extrait_avec_sa_source(moteur):
    r = repondre(moteur, QUESTION)
    assert "deux jours par semaine" in r.texte
    assert r.sources[0].passage.reference == "teletravail.md, « Télétravail : Nombre de jours »"
    assert r.sure and not r.refus and not r.redigee


def test_refus_quand_rien_ne_correspond(moteur, faux_ollama):
    client = faux_ollama()
    r = repondre(moteur, "Quelle est la capitale du Japon ?", "test", client)
    assert r.refus and r.texte == REFUS
    assert client.demandes == []  # le modèle n'est même pas interrogé


def test_reponse_redigee_acceptee(moteur, faux_ollama):
    r = repondre(moteur, QUESTION, "test", faux_ollama(redaction("Tu peux télétravailler 2 jours par semaine.")))
    assert r.redigee and not r.avertissement  # « deux » dans le document, « 2 » dans la réponse
    assert len(r.sources) == 1


@pytest.mark.parametrize("proposition, raison", [
    (redaction("Tu peux télétravailler trois jours par semaine."), "nombre absent des extraits cités : 3"),
    (redaction("Tu peux télétravailler deux jours.", extraits=[]), "source valable"),
    (redaction("Tu peux télétravailler deux jours.", extraits=[9]), "source valable"),
    (redaction("  "), "vide"),
])
def test_reponse_douteuse_remplacee_par_l_extrait(moteur, faux_ollama, proposition, raison):
    r = repondre(moteur, QUESTION, "test", faux_ollama(proposition))
    assert raison in r.avertissement
    assert "deux jours par semaine au maximum" in r.texte
    assert not r.redigee


def test_le_modele_peut_refuser(moteur, faux_ollama):
    r = repondre(moteur, "Combien de jours de congé paternité ?", "test", faux_ollama(redaction("", [], trouve=False)))
    assert r.refus


@pytest.mark.parametrize("panne", [ConnectionError("serveur éteint"), "pas du JSON"])
def test_modele_en_panne(moteur, faux_ollama, panne):
    r = repondre(moteur, QUESTION, "test", faux_ollama(panne))
    assert "deux jours par semaine" in r.texte
    assert "Le modèle n'a pas répondu" in r.avertissement


def test_les_extraits_sont_delimites(moteur, faux_ollama):
    client = faux_ollama(redaction("Deux jours."), redaction("Deux jours."))
    repondre(moteur, QUESTION, "test", client)
    repondre(moteur, QUESTION, "test", client)
    premier, second = (d["messages"][1]["content"].split(" ")[0] for d in client.demandes)
    assert premier.startswith("<extrait-") and premier != second  # balise imprévisible


def test_nombres():
    assert nombres("Deux jours, 1 200 euros et 70 %, un an") == {"2", "1200", "70"}
    assert nombres("9 h 30") == {"9", "30"}


def test_question_vide(moteur):
    with pytest.raises(ValueError):
        repondre(moteur, "   ")
