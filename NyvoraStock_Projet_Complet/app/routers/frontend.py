"""Endpoints HTTP : frontend."""

from fastapi.responses import FileResponse, Response, JSONResponse

from fastapi import APIRouter

from app.config import RESOURCE_DIR

router = APIRouter()


@router.get("/")
def serve_frontend():
    """Sert l'interface web directement depuis l'API (meme origine, pas de CORS a gerer)."""
    return FileResponse(RESOURCE_DIR / "frontend.html")
