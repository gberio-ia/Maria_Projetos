import httpx
from fastapi import APIRouter, HTTPException, Query

from app.services.sults_client import sults_get_api_v1, sults_get_all_projetos

router = APIRouter(prefix="/projetos", tags=["Projetos (SULTS)"])


@router.get("")
async def listar_projetos(
    start: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
):
    """
    SULTS (paginado):
    GET /api/v1/projeto?start=0&limit=100
    """
    try:
        return await sults_get_api_v1("/projeto", params={"start": start, "limit": limit})
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)


@router.get("/todas")
async def listar_todos_projetos():
    """
    ✅ Sempre traz tudo (todas as páginas).
    """
    try:
        data = await sults_get_all_projetos(page_size=100)
        return {"count": len(data), "data": data}
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
