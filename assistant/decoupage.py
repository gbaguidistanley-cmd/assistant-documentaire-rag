"""Lit les documents et les découpe en passages : une idée par passage, avec son titre et sa page."""

import re
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

import pdfplumber

TAILLE_MAX = 1200  # caractères : au-delà, un passage est coupé entre deux paragraphes


@dataclass(frozen=True)
class Passage:
    document: str
    titre: str
    texte: str
    page: int | None = None

    @property
    def reference(self) -> str:
        page = f", page {self.page}" if self.page else ""
        return f"{self.document}{page}, « {self.titre} »"


def lire_dossier(dossier) -> list[Passage]:
    dossier = Path(dossier)
    if not dossier.is_dir():
        raise FileNotFoundError(f"Dossier introuvable : {dossier}")

    passages = []
    for fichier in sorted(dossier.rglob("*")):
        if fichier.suffix.lower() in (".md", ".txt"):
            passages += decouper_texte(fichier.read_text(encoding="utf-8-sig"), fichier.name)
        elif fichier.suffix.lower() == ".pdf":
            passages += decouper_pdf(fichier)
    return passages


def decouper_texte(texte: str, document: str, page: int | None = None, titre: str = "") -> list[Passage]:
    """Coupe à chaque titre Markdown (#, ##...). Le titre du document est rappelé dans chaque passage."""
    principal = titre
    courant, lignes, passages = titre, [], []

    def terminer():
        contenu = "\n".join(lignes).strip()
        for morceau in limiter(contenu):
            passages.append(Passage(document, courant or Path(document).stem, morceau, page))
        lignes.clear()

    for ligne in texte.splitlines():
        m = re.match(r"(#{1,6})\s+(.+)", ligne)
        if not m:
            lignes.append(ligne)
            continue
        terminer()
        if len(m.group(1)) == 1:
            principal = courant = m.group(2).strip()
        else:
            courant = f"{principal} : {m.group(2).strip()}" if principal else m.group(2).strip()

    terminer()
    return passages


def decouper_pdf(fichier: Path) -> list[Passage]:
    """Un PDF n'a pas de titres balisés : on reconnaît les lignes écrites plus gros que le texte courant."""
    passages, principal = [], ""

    with pdfplumber.open(fichier) as pdf:
        tailles = Counter(round(c["size"]) for page in pdf.pages for c in page.chars)
        if not tailles:
            raise ValueError(f"{fichier.name} ne contient pas de texte : c'est sans doute un scan.")
        normale = tailles.most_common(1)[0][0]

        for numero, page in enumerate(pdf.pages, 1):
            lignes = []
            for ligne in page.extract_text_lines():
                taille = round(ligne["chars"][0]["size"])
                niveau = "# " if taille >= normale + 6 else "## " if taille >= normale + 2 else ""
                lignes.append(niveau + ligne["text"])

            for passage in decouper_texte("\n".join(lignes), fichier.name, numero, principal):
                passages.append(replace(passage, texte=" ".join(passage.texte.split())))
            principal = next((l[2:] for l in reversed(lignes) if l.startswith("# ")), principal)

    return passages


def limiter(texte: str) -> list[str]:
    """Coupe un texte trop long entre deux paragraphes, sans jamais couper une phrase."""
    if not texte:
        return []

    morceaux, courant = [], ""
    for bloc in re.split(r"\n\s*\n", texte):
        phrases = [bloc] if len(bloc) <= TAILLE_MAX else re.split(r"(?<=[.!?])\s+", bloc)
        for phrase in phrases:
            if courant and len(courant) + len(phrase) > TAILLE_MAX:
                morceaux.append(courant.strip())
                courant = ""
            courant += ("\n" if courant else "") + phrase
    return morceaux + ([courant.strip()] if courant.strip() else [])


def decouper_par_taille(texte: str, document: str, taille: int = 1000) -> list[Passage]:
    """Découpage naïf, tous les 1 000 caractères : sert de comparaison dans l'évaluation."""
    return [Passage(document, f"bloc {i // taille + 1}", texte[i:i + taille]) for i in range(0, len(texte), taille)]
