"""Animated exercise figures of the clinical library, one per drawing key (backend/library/figures.json, app/figures.py).

Public like the pack feed: the figures are stick drawings with no patient data, so the GIF links can be shared on
WhatsApp and printed. GET /library/figures (all, for apps that refresh their copy), /library/figures/{key},
/library/figures/{key}.gif.
"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from .. import figures

router = APIRouter(prefix="/library/figures", tags=["library"])
CACHE = {"Cache-Control": "public, max-age=86400"}


def _figure(key: str) -> dict:
    fig = figures.library().get(key)
    if fig is None:
        raise HTTPException(404, "No figure for this drawing key")
    return fig


@router.get("")
def all_figures():
    return {"version": figures.source()["version"], "figures": figures.library()}


@router.get("/{key}.gif")
def figure_gif(key: str, size: int = 240):
    return FileResponse(figures.cached_gif(_figure(key), size), media_type="image/gif", filename=f"{key}.gif",
                        content_disposition_type="inline", headers=CACHE)


@router.get("/{key}")
def figure(key: str):
    return {"key": key, "version": figures.source()["version"], "figure": _figure(key), "gif_url": f"/api/library/figures/{key}.gif"}
