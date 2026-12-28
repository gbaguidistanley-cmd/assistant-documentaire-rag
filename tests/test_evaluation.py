"""Empêche une modification de dégrader les résultats publiés dans le README."""

from evaluation.evaluer import QUESTIONS, choisir, mesurer_recherche, mesurer_reponses


def test_les_deux_jeux_de_questions_sont_separes():
    reglage = {q["question"] for q in QUESTIONS if q["jeu"] == "reglage"}
    test = {q["question"] for q in QUESTIONS if q["jeu"] == "test"}
    assert (len(reglage), len(test)) == (22, 42)
    assert not reglage & test


def test_resultats_publies(moteur):
    recherche = mesurer_recherche(moteur, choisir("test", True))
    assert (recherche["premier"], recherche["trois_premiers"]) == (81, 88)
    reponses = mesurer_reponses(moteur, None)
    assert reponses["sans_reserve"] == "16 justes sur 19"
    assert reponses["refus_justifies"] == "4 sur 10"
