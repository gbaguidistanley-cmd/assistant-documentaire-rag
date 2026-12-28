"""Crée incident-securite.pdf, pour montrer la lecture d'un PDF de plusieurs pages.

Usage : python outils/generer_pdf.py
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

PAGES = [
    [("Procédure en cas d'incident de sécurité", None),
     ("1. Donner l'alerte", "Appeler le numéro d'urgence 4444, ouvert jour et nuit. Un incident se signale même en cas de doute. "
      "Aucune sanction n'est prise contre une personne qui signale sa propre erreur."),
     ("2. Isoler l'appareil", "Débrancher le câble réseau et couper le Wi-Fi. Ne pas éteindre l'ordinateur : "
      "sa mémoire contient des traces utiles à l'enquête.")],
    [("3. Noter les faits", "Écrire l'heure, le message affiché et les dernières actions effectuées. Prendre une photo de l'écran avec un téléphone."),
     ("4. En cas de demande de rançon", "Ne jamais payer et ne jamais répondre aux pirates. La décision revient à la direction, avec l'aide de la police.")],
    [("5. Communiquer", "Seul le service communication parle aux clients et aux journalistes. Ne rien publier sur les réseaux sociaux."),
     ("6. Tirer les leçons", "Une réunion a lieu dans les dix jours qui suivent la fin de l'incident. Le compte rendu est accessible à tous les salariés.")],
]

if __name__ == "__main__":
    styles = getSampleStyleSheet()
    contenu = []
    for numero, page in enumerate(PAGES):
        if numero:
            contenu.append(PageBreak())
        for titre, texte in page:
            contenu.append(Paragraph(titre, styles["Heading2" if texte else "Title"]))
            if texte:
                contenu += [Paragraph(texte, styles["BodyText"]), Spacer(1, 10)]
    chemin = Path(__file__).resolve().parent.parent / "documents" / "incident-securite.pdf"
    SimpleDocTemplate(str(chemin), pagesize=A4, title="Procédure en cas d'incident", invariant=1).build(contenu)
    print("incident-securite.pdf créé.")
