"""API et page web locales. Lancement : python -m assistant --serveur"""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .recherche import Moteur
from .reponse import repondre

WEB = Path(__file__).with_name("web")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


def creer_application(moteur: Moteur, modele: str | None = None, client=None) -> FastAPI:
    application = FastAPI(title="Assistant documentaire", docs_url=None, redoc_url=None)

    @application.middleware("http")
    async def en_tetes(requete: Request, suite):
        reponse = await suite(requete)
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        reponse.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        return reponse

    @application.post("/api/question")
    def poser_question(corps: Question) -> dict:
        r = repondre(moteur, corps.question, modele, client)
        return {
            "reponse": r.texte,
            "refus": r.refus,
            "sure": r.sure,
            "redigee": r.redigee,
            "avertissement": r.avertissement,
            "sources": [{"reference": s.passage.reference, "extrait": s.passage.texte} for s in r.sources],
        }

    @application.get("/api/documents")
    def lister_documents() -> list[dict]:
        compte = {}
        for passage in moteur.passages:
            compte[passage.document] = compte.get(passage.document, 0) + 1
        return [{"document": nom, "passages": n} for nom, n in compte.items()]

    @application.get("/", include_in_schema=False)
    def accueil() -> FileResponse:
        return FileResponse(WEB / "index.html")

    application.mount("/web", StaticFiles(directory=WEB), name="web")
    return application
