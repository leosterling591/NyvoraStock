"""Endpoints HTTP : dashboard."""

import db

from fastapi import APIRouter

router = APIRouter()


@router.get("/api/dashboard")
def dashboard():
    return db.obtenir_stats_dashboard()
