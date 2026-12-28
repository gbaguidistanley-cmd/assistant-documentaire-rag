import json
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from assistant.decoupage import Passage, lire_dossier  # noqa: E402
from assistant.recherche import Moteur, mots  # noqa: E402

SENS = {"repas": 0, "diner": 0, "manger": 0, "hotel": 1, "nuit": 1, "dorm": 1, "mot": 2, "pass": 2}


class FauxOllama:
    """Remplace Ollama pendant les tests : réponses préparées et vecteurs fabriqués à partir de trois thèmes."""

    def __init__(self, *reponses):
        self.reponses = list(reponses)
        self.demandes = []
        self.calculs = 0

    def chat(self, **demande):
        self.demandes.append(demande)
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return {"message": {"content": reponse if isinstance(reponse, str) else json.dumps(reponse, ensure_ascii=False)}}

    def embed(self, model, input):
        self.calculs += len(input)
        vecteurs = []
        for texte in input:
            v = [0.05, 0.05, 0.05]
            for m in mots(texte):
                if m in SENS:
                    v[SENS[m]] += 1
            vecteurs.append(v)
        return {"embeddings": vecteurs}


@pytest.fixture
def faux_ollama():
    return FauxOllama


@pytest.fixture(scope="session")
def moteur():
    return Moteur(lire_dossier(RACINE / "documents"))


@pytest.fixture
def trois_passages():
    return [
        Passage("frais.md", "Repas", "Un repas est remboursé dans la limite de 20 euros."),
        Passage("frais.md", "Hôtel", "Une nuit d'hôtel est prise en charge jusqu'à 120 euros."),
        Passage("securite.md", "Mots de passe", "Un mot de passe contient au moins 14 caractères."),
    ]
