"""Retrouve les passages utiles à une question.

Deux méthodes, qui peuvent être combinées :
- BM25 : compte les mots en commun, en donnant plus de poids aux mots rares ;
- vecteurs : compare le sens, avec un modèle local (Ollama). Facultatif.
"""

import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import ollama
import snowballstemmer

from .decoupage import Passage

RACINE = snowballstemmer.stemmer("french")
# Seuils de confiance choisis par evaluation/evaluer.py : au-dessous de « refus », pas de réponse ;
# au-dessus de « sur », la réponse est affichée sans réserve ; entre les deux, elle est « à vérifier ».
SEUILS = json.loads(Path(__file__).with_name("seuils.json").read_text(encoding="utf-8"))

# Mots trop fréquents pour aider à trouver un passage
MOTS_VIDES = set("""
a ai aie ait au aucun aucune aux avaient avais avait avec avez avoir avons c ce ceci cela ces cet cette ceux chaque chez
ci combien comme comment d dans de des dois doit doivent donc dont du elle elles en encore entre es est et etaient etait
ete etes etre eu eux existe faire fait fallait faut fois font il ils j je jusqu l la là le les leur leurs lors lorsque lui
m ma mais me même mêmes mes moi mon n ne ni nos notre nous on ont ou où par pas pendant peut peuvent peux plus possible
pour pourquoi pouvoir puis qu quand que quel quelle quelles quelqu quelque quelques quels qui quoi s sa sans se sera ses
si soi sommes son sont sous suis sur t ta te tes toi ton tous tout toute toutes très tu un une va vais vers veut veux vos
votre voudrais vous y à été étaient était étais êtes être
""".split())


def sans_accent(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c))


def mots(texte: str, racines: bool = True) -> list[str]:
    """Mots utiles d'un texte, réduits à leur racine : « sauvegardées » et « sauvegarde » deviennent identiques."""
    resultat = [m for m in re.findall(r"\w+", texte.lower()) if m not in MOTS_VIDES]
    if racines:
        resultat = RACINE.stemWords(resultat)
    return [sans_accent(m) for m in resultat]


@dataclass
class Trouve:
    passage: Passage
    score: float
    confiance: float  # entre 0 et 1 : sert à décider s'il faut répondre ou refuser


class BM25:
    """Formule de Robertson et Spärck Jones, utilisée par la plupart des moteurs de recherche."""

    def __init__(self, textes: list[str], racines: bool = True, k1: float = 1.5, b: float = 0.75):
        self.racines, self.k1, self.b = racines, k1, b
        self.comptes = [Counter(mots(t, racines)) for t in textes]
        self.longueurs = [sum(c.values()) for c in self.comptes]
        self.moyenne = sum(self.longueurs) / max(1, len(textes))
        self.presence = Counter(m for c in self.comptes for m in c)

    def rarete(self, mot: str) -> float:
        """Un mot présent dans peu de passages est plus utile qu'un mot présent partout."""
        n = self.presence[mot]
        return math.log(1 + (len(self.comptes) - n + 0.5) / (n + 0.5))

    def scores(self, question: str) -> list[float]:
        demandes = set(mots(question, self.racines))
        resultat = []
        for compte, longueur in zip(self.comptes, self.longueurs):
            score = 0.0
            for mot in demandes & compte.keys():
                frequence = compte[mot]
                usure = self.k1 * (1 - self.b + self.b * longueur / self.moyenne)
                score += self.rarete(mot) * frequence * (self.k1 + 1) / (frequence + usure)
            resultat.append(score)
        return resultat

    def confiance(self, question: str, numero: int) -> float:
        """Part de la question retrouvée dans un passage, en donnant plus de poids aux mots rares."""
        demandes = set(mots(question, self.racines))
        total = sum(map(self.rarete, demandes))
        return sum(map(self.rarete, demandes & self.comptes[numero].keys())) / total if total else 0.0


# Certains modèles attendent une phrase d'introduction : (devant la question, devant un passage)
PREFIXES = {
    "embeddinggemma": ("task: search result | query: ", "title: {titre} | text: "),
    "nomic-embed-text": ("search_query: ", "search_document: {titre}. "),
}


class Vecteurs:
    """Compare le sens des textes avec un modèle d'Ollama. Les vecteurs déjà calculés sont gardés dans .index/."""

    def __init__(self, passages: list[Passage], modele: str, client=None, dossier=".index"):
        self.modele, self.client = modele, client or ollama.Client(timeout=120)
        self.devant_question, devant_passage = PREFIXES.get(modele.split(":")[0], ("", "{titre}. "))
        textes = [devant_passage.replace("{titre}", p.titre) + p.texte for p in passages]
        empreinte = hashlib.sha256("\0".join([modele, *textes]).encode()).hexdigest()[:16]
        fichier = Path(dossier) / f"{empreinte}.npy"

        if fichier.exists():
            self.matrice = np.load(fichier)
        else:
            self.matrice = self.calculer(textes)
            fichier.parent.mkdir(parents=True, exist_ok=True)
            np.save(fichier, self.matrice)

    def calculer(self, textes: list[str]) -> np.ndarray:
        morceaux = [self.client.embed(model=self.modele, input=textes[i:i + 32])["embeddings"] for i in range(0, len(textes), 32)]
        matrice = np.array([v for m in morceaux for v in m], dtype=np.float32)
        return matrice / np.linalg.norm(matrice, axis=1, keepdims=True)

    def scores(self, question: str) -> list[float]:
        return (self.matrice @ self.calculer([self.devant_question + question])[0]).tolist()


def fusionner(classements: list[list[int]], k: int = 60) -> dict[int, float]:
    """Fusion par rang (RRF) : combine deux classements sans comparer des scores d'échelles différentes."""
    points = Counter()
    for classement in classements:
        for rang, numero in enumerate(classement):
            points[numero] += 1 / (k + rang + 1)
    return dict(points)


class Moteur:
    def __init__(self, passages: list[Passage], modele_vecteurs: str | None = None, client=None, dossier=".index", **options):
        if not passages:
            raise ValueError("Aucun document à consulter.")
        self.passages = passages
        # Le titre est répété : un mot du titre compte plus qu'un mot du texte
        textes = [f"{p.titre}. {p.titre}. {p.texte}" for p in passages]
        self.bm25 = BM25(textes, **options)
        self.vecteurs = Vecteurs(passages, modele_vecteurs, client, dossier) if modele_vecteurs else None
        self.seuils = SEUILS.get(modele_vecteurs or "mots", {"refus": 0.5, "sur": 0.7})

    def chercher(self, question: str, nombre: int = 3) -> list[Trouve]:
        scores = dict(enumerate(self.bm25.scores(question)))
        classement = sorted((n for n, s in scores.items() if s > 0), key=lambda n: -scores[n])

        if self.vecteurs is None:
            return [Trouve(self.passages[n], scores[n], self.bm25.confiance(question, n)) for n in classement[:nombre]]

        sens = self.vecteurs.scores(question)
        proches = sorted(range(len(sens)), key=lambda n: -sens[n])
        scores = fusionner([classement[:20], proches[:20]])
        classement = sorted(scores, key=lambda n: -scores[n])
        return [Trouve(self.passages[n], scores[n], sens[n]) for n in classement[:nombre]]
