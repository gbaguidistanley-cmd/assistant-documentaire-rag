"""Mesure la recherche et le refus de répondre, sur 64 questions dont la bonne source est connue.

Un tiers des questions (« reglage ») sert à choisir les seuils de confiance.
Les deux autres tiers (« test ») servent aux résultats publiés : ils ne servent jamais à régler quoi que ce soit.

python evaluation/evaluer.py                              recherche par mots
python evaluation/evaluer.py --vecteurs embeddinggemma    ajoute la recherche par le sens (Ollama)
python evaluation/evaluer.py --modele qwen2.5:3b          ajoute les réponses rédigées (Ollama)
Ajouter --enregistrer pour garder les résultats et les seuils de confiance.
"""

import argparse
import json
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))

from assistant.decoupage import lire_dossier  # noqa: E402
from assistant.recherche import Moteur, mots  # noqa: E402
from assistant.reponse import repondre  # noqa: E402

QUESTIONS = json.loads((ICI / "questions.json").read_text(encoding="utf-8"))


def choisir(jeu: str, avec_reponse: bool) -> list[dict]:
    return [q for q in QUESTIONS if q["jeu"] == jeu and bool(q["sections"]) == avec_reponse]


def rang(moteur: Moteur, question: dict) -> int | None:
    """Rang de la bonne source : 1 si elle est proposée en premier, None si elle est absente des 10 premières."""
    for position, trouve in enumerate(moteur.chercher(question["question"], 10), 1):
        if trouve.passage.titre in question["sections"]:
            return position
    return None


def mesurer_recherche(moteur: Moteur, questions: list[dict]) -> dict:
    rangs = [rang(moteur, q) for q in questions]
    n = len(questions)
    return {
        "premier": round(100 * sum(r == 1 for r in rangs) / n),
        "trois_premiers": round(100 * sum(r is not None and r <= 3 for r in rangs) / n),
        "mrr": round(sum(1 / r for r in rangs if r) / n, 2),
        "questions": n,
    }


def confiance(moteur: Moteur, question: dict) -> float:
    trouves = moteur.chercher(question["question"], 1)
    return trouves[0].confiance if trouves else 0.0


def choisir_seuils(moteur: Moteur) -> dict:
    """Choisit les deux seuils avec les seules questions de réglage.

    refus : sépare le mieux les questions qui ont une réponse des autres.
    sur : premier niveau où plus aucune question sans réponse ne passe.
    """
    oui = [confiance(moteur, q) for q in choisir("reglage", True)]
    non = [confiance(moteur, q) for q in choisir("reglage", False)]

    def exactitude(seuil):
        return sum(c >= seuil for c in oui) / len(oui) + sum(c < seuil for c in non) / len(non)

    candidats = [s / 100 for s in range(5, 100, 5)]
    meilleure = max(map(exactitude, candidats))
    bons = [s for s in candidats if exactitude(s) == meilleure]
    refus = bons[len(bons) // 2]
    return {"refus": refus, "sur": max(refus, next((s for s in candidats if s > max(non)), 0.95))}


def contient_le_fait(texte: str, faits: list[str]) -> bool:
    """Vrai si tous les mots utiles d'un des faits attendus sont dans la réponse."""
    presents = set(mots(texte))
    return any(set(mots(fait)) <= presents for fait in faits)


def mesurer_reponses(moteur: Moteur, modele: str | None) -> dict:
    """Qualité de la réponse complète : recherche, refus et, s'il y en a un, modèle."""
    oui, non = choisir("test", True), choisir("test", False)
    debut = time.perf_counter()
    bonnes = [repondre(moteur, q["question"], modele) for q in oui]
    vides = [repondre(moteur, q["question"], modele) for q in non]
    juste = lambda r, q: not r.refus and contient_le_fait(r.texte, q["fait"])  # noqa: E731
    sures = [juste(r, q) for r, q in zip(bonnes, oui) if r.sure] + [False for r in vides if r.sure]
    return {
        "modele": modele or "aucun (extrait)",
        "sans_reserve": f"{sum(sures)} justes sur {len(sures)}",
        "reponses_justes": f"{sum(juste(r, q) for r, q in zip(bonnes, oui))} sur {len(oui)}",
        "refus_justifies": f"{sum(r.refus for r in vides)} sur {len(non)}",
        "refus_a_tort": f"{sum(r.refus for r in bonnes)} sur {len(oui)}",
        "reponses_ecartees_par_le_controle": sum("écartée" in r.avertissement for r in bonnes + vides),
        "secondes": round((time.perf_counter() - debut) / (len(oui) + len(non)), 2),
    }


if __name__ == "__main__":
    parseur = argparse.ArgumentParser()
    parseur.add_argument("--vecteurs", help="modèle de vecteurs d'Ollama")
    parseur.add_argument("--modele", help="modèle de langage d'Ollama")
    parseur.add_argument("--jeu", default="test", choices=["test", "reglage"])
    parseur.add_argument("--details", action="store_true", help="montre les questions mal résolues")
    parseur.add_argument("--enregistrer", action="store_true", help="garde les résultats et les seuils choisis")
    options = parseur.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    passages = lire_dossier(ICI.parent / "documents")
    moteurs = {
        "Mots exacts": Moteur(passages, racines=False),
        "+ racines des mots": Moteur(passages),
    }
    if options.vecteurs:
        moteurs[f"+ sens ({options.vecteurs})"] = Moteur(passages, options.vecteurs)

    questions = choisir(options.jeu, True)
    resultats = {"passages": len(passages), "recherche": {}}
    print(f"{len(passages)} passages, {len(questions)} questions ({options.jeu})\n")
    print(f"{'Méthode':32}{'1re place':>10}{'3 premières':>13}{'MRR':>7}{'ms':>7}")
    for nom, moteur in moteurs.items():
        debut = time.perf_counter()
        mesure = mesurer_recherche(moteur, questions)
        mesure["ms"] = round(1000 * (time.perf_counter() - debut) / len(questions), 1)
        resultats["recherche"][nom] = mesure
        print(f"{nom:32}{mesure['premier']:>8} %{mesure['trois_premiers']:>11} %{mesure['mrr']:>7}{mesure['ms']:>7}")

    moteur = list(moteurs.values())[-1]
    for type_question in ("directe", "reformulée"):
        mesure = mesurer_recherche(moteur, [q for q in questions if q["type"] == type_question])
        resultats[type_question] = mesure
        print(f"  dont {type_question:27}{mesure['premier']:>8} %{mesure['trois_premiers']:>11} %{mesure['mrr']:>7}")

    moteur.seuils = resultats["seuils"] = choisir_seuils(moteur)
    print(f"\nSeuils choisis sur les questions de réglage : {moteur.seuils}")
    if options.jeu == "test":
        resultats["reponses"] = [mesurer_reponses(moteur, m) for m in dict.fromkeys([None, options.modele])]
        for r in resultats["reponses"]:
            print(f"\nRéponses, modèle {r['modele']} :")
            print(f"  affichées sans réserve : {r['sans_reserve']}")
            print(f"  justes {r['reponses_justes']}, refus justifiés {r['refus_justifies']}, refus à tort {r['refus_a_tort']}, "
                  f"écartées par le contrôle {r['reponses_ecartees_par_le_controle']}, {r['secondes']} s par question")

    if options.details:
        for q in questions:
            r = rang(moteur, q)
            if r != 1:
                print(f"- rang {r} : {q['question']}\n    proposé : {[t.passage.titre for t in moteur.chercher(q['question'], 1)]}\n    attendu : {q['sections']}")

    if options.enregistrer and options.jeu == "test":
        nom = (options.vecteurs or "mots").replace(":", "_").replace("/", "_")
        fichier = ICI / "resultats" / f"{nom}.json"
        fichier.parent.mkdir(exist_ok=True)
        fichier.write_text(json.dumps(resultats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        seuils = ICI.parent / "assistant" / "seuils.json"
        valeurs = json.loads(seuils.read_text(encoding="utf-8")) | {options.vecteurs or "mots": moteur.seuils}
        lignes = ",\n".join(f"  {json.dumps(nom)}: {json.dumps(v)}" for nom, v in valeurs.items())
        seuils.write_text("{\n" + lignes + "\n}\n", encoding="utf-8")
        print(f"\nEnregistré dans evaluation/resultats/{fichier.name}")
