import pytest
from reportlab.pdfgen import canvas

from assistant.decoupage import TAILLE_MAX, decouper_par_taille, decouper_texte, lire_dossier
from tests.conftest import RACINE


def test_un_passage_par_titre_avec_rappel_du_document():
    passages = decouper_texte("# Congés\nIntroduction.\n## Report\nCinq jours.\n## Maladie\nPrévenir.", "conges.md")
    assert [(p.titre, p.texte) for p in passages] == [
        ("Congés", "Introduction."), ("Congés : Report", "Cinq jours."), ("Congés : Maladie", "Prévenir.")]


def test_un_long_passage_est_coupe_sans_couper_une_phrase():
    phrase = "Cette phrase contient exactement ce qu'il faut pour remplir un passage. "
    passages = decouper_texte("# Long\n" + phrase * 40, "long.md")
    assert len(passages) > 1
    assert all(len(p.texte) <= TAILLE_MAX and p.texte.endswith(".") for p in passages)
    assert sum(p.texte.count("Cette phrase") for p in passages) == 40  # rien n'est perdu


def test_le_decoupage_naif_coupe_les_phrases():
    blocs = decouper_par_taille("Le plafond est de 160 euros à Paris.", "x.md", taille=20)
    assert not any("160 euros" in b.texte for b in blocs)


def test_pdf_avec_numero_de_page():
    passages = [p for p in lire_dossier(RACINE / "documents") if p.document == "incident-securite.pdf"]
    rancon = next(p for p in passages if "rançon" in p.titre)
    assert rancon.page == 2
    assert rancon.titre == "Procédure en cas d'incident de sécurité : 4. En cas de demande de rançon"
    assert "\n" not in rancon.texte


def test_un_pdf_sans_texte_est_signale(tmp_path):
    c = canvas.Canvas(str(tmp_path / "scan.pdf"))
    c.rect(50, 50, 200, 200)
    c.save()
    with pytest.raises(ValueError, match="sans doute un scan"):
        lire_dossier(tmp_path)


def test_dossier_absent(tmp_path):
    with pytest.raises(FileNotFoundError):
        lire_dossier(tmp_path / "rien")
