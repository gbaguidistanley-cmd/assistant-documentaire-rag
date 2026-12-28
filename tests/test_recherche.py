import numpy as np
import pytest

from assistant.recherche import BM25, Moteur, fusionner, mots


def test_racines_et_mots_vides():
    assert mots("Les sauvegardes sont sauvegardées") == ["sauvegard", "sauvegard"]
    assert mots("Combien de jours ?") == ["jour"]


def test_un_mot_rare_compte_plus():
    bm25 = BM25(["le serveur est au bureau", "le bureau est ouvert", "le bureau est grand"])
    assert bm25.rarete("serveur") > bm25.rarete("bureau")
    scores = bm25.scores("serveur du bureau")
    assert scores.index(max(scores)) == 0


def test_bm25_valeur_calculee_a_la_main():
    # 2 textes, « chat » dans un seul : rareté = ln(1 + 1,5/1,5) = 0,6931
    # longueur 1 pour une moyenne de 1,5 : 1 × 2,5 / (1 + 1,5 × (0,25 + 0,75 × 1/1,5)) = 1,1765
    score = BM25(["chat", "chien loup"]).scores("chat")[0]
    assert score == pytest.approx(0.6931 * 2.5 / 2.125, abs=1e-3)


def test_confiance():
    bm25 = BM25(["repas du soir", "hôtel à Paris"])
    assert bm25.confiance("repas du soir", 0) == 1
    assert bm25.confiance("repas à Paris", 0) == pytest.approx(0.5)
    assert bm25.confiance("de la", 0) == 0


def test_fusion_par_rang():
    points = fusionner([[1, 2, 3], [3, 1]])
    assert sorted(points, key=lambda n: -points[n]) == [1, 3, 2]


def test_les_vecteurs_trouvent_une_question_sans_mot_commun(trois_passages, faux_ollama, tmp_path):
    question = "Combien pour dîner ?"
    assert Moteur(trois_passages).chercher(question) == []  # aucun mot en commun
    moteur = Moteur(trois_passages, "test", faux_ollama(), tmp_path / "index")
    assert moteur.chercher(question)[0].passage.titre == "Repas"


def test_les_vecteurs_sont_gardes_sur_le_disque(trois_passages, faux_ollama, tmp_path):
    premier, second = faux_ollama(), faux_ollama()
    a = Moteur(trois_passages, "test", premier, tmp_path)
    b = Moteur(trois_passages, "test", second, tmp_path)
    assert (premier.calculs, second.calculs) == (3, 0)
    assert np.allclose(a.vecteurs.matrice, b.vecteurs.matrice)

    modifie = trois_passages[:2]
    Moteur(modifie, "test", second, tmp_path)
    assert second.calculs == 2  # documents modifiés : nouveau calcul


def test_sans_document():
    with pytest.raises(ValueError):
        Moteur([])
