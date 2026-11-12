"""Endpoints HTTP : journal."""

from fastapi import FastAPI, HTTPException, Request, Query

from fastapi import APIRouter

from app.core import charger_journal, require_admin

router = APIRouter()


# ---- Journal ----
@router.get("/api/journal")
def list_journal(request: Request):
    require_admin(request)
    return charger_journal()
