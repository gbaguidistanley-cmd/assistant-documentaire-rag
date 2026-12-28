# Assistant documentaire (RAG)

Pose une question sur les documents d'une entreprise : l'assistant répond avec la source exacte, et refuse quand il ne trouve pas.

> **English summary.** A local retrieval-augmented assistant for company documents (Markdown, text, PDF). It splits documents by heading, ranks passages with a hand-written BM25 and, optionally, local embeddings, then shows the passage or a sentence written by a local LLM. Any answer containing a number that is not in the cited passage is rejected. Evaluated on 64 labelled questions, with separate tuning and test sets.

![Une réponse avec ses sources](docs/reponse.png)

## Le problème

Dans une entreprise, l'information existe mais elle est dispersée : règles de télétravail, notes de frais, consignes de sécurité. Un modèle de langage seul ne connaît pas ces documents et peut inventer une réponse. Un RAG (*retrieval-augmented generation*) cherche d'abord les bons passages, puis répond à partir d'eux.

## Comment ça marche

```mermaid
flowchart TB
    subgraph chercher [1. Chercher]
        direction LR
        P[Documents découpés par titre] --> M[Par mots : BM25] & S[Par le sens : facultatif]
        Q[Question] --> M & S
        M & S --> F[Fusion des classements]
    end
    subgraph repondre [2. Répondre ou refuser]
        direction LR
        C{{Confiance suffisante ?}} -- oui --> L[Phrase du modèle local]
        L --> V{{Sources et nombres vérifiés ?}}
        V -- oui --> OK[Réponse rédigée]
        V -- non --> E[Extrait avec sa source]
        C -- oui --> E
        C -- non --> R[Refus et passages proches]
    end
    chercher --> repondre --> A[Affichage avec les sources et le niveau de confiance]
```

- **Découpage par titre.** Mon premier essai, un flux n8n, coupait les PDF tous les 1 000 caractères, au milieu des phrases. Ici, un passage correspond à une idée et garde son titre et sa page.
- **BM25 écrit à la main.** La formule tient en quelques lignes, avec un test dont le résultat est calculé sur papier.
- **Trois niveaux de réponse.** « Réponse trouvée », « à vérifier » ou refus, selon la confiance.
- **Réponses contrôlées.** Une phrase du modèle est écartée si elle ne cite pas de source ou si elle contient un nombre absent des passages cités.

## Installation

Python 3.11 ou plus.

```
git clone https://github.com/gbaguidistanley-cmd/assistant-documentaire-rag
cd assistant-documentaire-rag
pip install -r requirements.txt
```

## Utilisation

Interface web, sur l'ordinateur seulement :

```
python -m assistant --serveur
```

Une question dans le terminal :

```
> python -m assistant "Quel numéro appeler en cas d'incident de sécurité ?"
Appeler le numéro d'urgence 4444, ouvert jour et nuit. [...]

Sources :
- incident-securite.pdf, page 1, « Procédure en cas d'incident de sécurité : 1. Donner l'alerte »
```

Avec ses propres documents : `--dossier mes_documents`.

Avec [Ollama](https://ollama.com), pour chercher aussi par le sens et rédiger la réponse :

```
ollama pull embeddinggemma
ollama pull qwen2.5:3b
python -m assistant --serveur --vecteurs embeddinggemma --modele qwen2.5:3b
```

L'API accepte une question en JSON : `POST /api/question` avec `{"question": "..."}`.

## Résultats mesurés

64 questions, dont 16 sans réponse dans les documents. 22 servent à régler les seuils, les 42 autres au test. Sur ces 42, avec la recherche par mots :

| Recherche de la bonne source | En 1re place | Dans les 3 premières |
| --- | --- | --- |
| Mots exacts | 72 % | 91 % |
| Racines des mots (« sauvegardé » = « sauvegarde ») | **81 %** | 88 % |
| dont questions reprenant les mots du document | 100 % | 100 % |
| dont questions reformulées | 62 % | 75 % |

| Décision de répondre | Résultat |
| --- | --- |
| Réponses affichées sans réserve | 16 justes sur 19 |
| Questions sans réponse refusées | 4 sur 10 |
| Questions avec réponse refusées à tort | 5 sur 32 |

**Ce qu'il faut en retenir.** La recherche par mots suffit quand la question reprend le vocabulaire du document, mais baisse dès qu'elle est reformulée. Elle refuse mal les questions pièges : « combien de jours de congé paternité ? » ressemble trop à la règle sur le report des congés. C'est la raison d'être de la recherche par le sens et du modèle, qui se mesurent avec la même commande :

```
python evaluation/evaluer.py --vecteurs embeddinggemma --modele qwen2.5:3b
```

Deux essais n'ont rien amélioré et n'ont pas été gardés : un glossaire de synonymes, puis un dictionnaire général de 36 000 mots.

## Limites

- Les documents et les questions sont inventés, et les questions ont été écrites avec le projet : les résultats seraient différents avec de vrais utilisateurs.
- Un PDF scanné n'est pas lu, et les tableaux perdent leur mise en forme.
- Le contrôle porte sur les nombres et les sources, pas sur le sens de chaque phrase.
- Pas de gestion des droits : toute personne qui utilise l'assistant voit tous les documents du dossier.

## Tests

```
pip install -r requirements-dev.txt
python -m pytest
```

37 tests, dont un qui empêche une modification de dégrader les résultats ci-dessus.

## À propos

Projet de Stanley GBAGUIDI, élève ingénieur en informatique à CY Tech, développé avec l'aide d'un assistant IA (Claude). L'entreprise, ses règles et ses numéros sont inventés.

Code sous [licence MIT](LICENSE).
