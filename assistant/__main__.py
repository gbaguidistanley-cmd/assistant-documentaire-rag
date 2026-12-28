"""Utilisation :
python -m assistant "Combien de jours de télétravail ?"
python -m assistant --serveur --vecteurs embeddinggemma --modele qwen2.5:3b
"""

import argparse
import sys
from pathlib import Path

from .decoupage import lire_dossier
from .recherche import Moteur
from .reponse import repondre


def principal(arguments=None) -> int:
    parseur = argparse.ArgumentParser(prog="python -m assistant", description="Répond à partir d'un dossier de documents.")
    parseur.add_argument("question", nargs="?", help="question posée")
    parseur.add_argument("--dossier", type=Path, default=Path(__file__).resolve().parent.parent / "documents", help="documents MD, TXT ou PDF")
    parseur.add_argument("--vecteurs", help="modèle de vecteurs d'Ollama, pour chercher aussi par le sens")
    parseur.add_argument("--modele", help="modèle de langage d'Ollama, pour rédiger la réponse")
    parseur.add_argument("--serveur", action="store_true", help="ouvre l'interface web sur cet ordinateur")
    parseur.add_argument("--port", type=int, default=8000)
    options = parseur.parse_args(arguments)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not options.question and not options.serveur:
        parseur.error("écris une question ou ajoute --serveur")

    try:
        moteur = Moteur(lire_dossier(options.dossier), options.vecteurs)
    except (FileNotFoundError, ValueError) as erreur:
        print(f"Erreur : {erreur}", file=sys.stderr)
        return 1
    except Exception as erreur:
        print(f"Erreur : le modèle « {options.vecteurs} » ne répond pas. Ollama est-il lancé ? ({erreur})", file=sys.stderr)
        return 1

    if options.serveur:
        import uvicorn

        from .serveur import creer_application

        print(f"{len(moteur.passages)} passages chargés. Ouvre http://127.0.0.1:{options.port}")
        uvicorn.run(creer_application(moteur, options.modele), host="127.0.0.1", port=options.port, log_level="warning")
        return 0

    reponse = repondre(moteur, options.question, options.modele)
    if reponse.avertissement:
        print(f"({reponse.avertissement})\n")
    print(reponse.texte)
    if not reponse.refus and not reponse.sure:
        print("\nÀ vérifier : la question et ce passage ont peu de mots en commun.")
    print("\nPassages proches :" if reponse.refus and reponse.sources else "\nSources :" if reponse.sources else "")
    for source in reponse.sources:
        print(f"- {source.passage.reference}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
