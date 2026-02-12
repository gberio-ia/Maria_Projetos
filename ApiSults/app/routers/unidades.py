import httpx
from fastapi import APIRouter, HTTPException, Query

from app.services.sults_client import sults_get_all_unidades, sults_get_unidades

router = APIRouter(prefix="/unidades", tags=["Unidades (SULTS)"])


@router.get("")
async def listar_unidades(
    start: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    ativo: bool = Query(True),
):
    """
    Wrapper do SULTS:
    GET /v1/empresas?start=0&limit=100&ativo=true
    """
    try:
        return await sults_get_unidades(params={"start": start, "limit": limit, "ativo": str(ativo).lower()})
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)


@router.get("/todas")
async def listar_todas_unidades(
    ativo: bool = Query(True),
):
    """
    Retorna TODAS as unidades (paginação automática).
    """
    try:
        data = await sults_get_all_unidades(ativo=ativo, page_size=100)
        return {"count": len(data), "data": data}
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
