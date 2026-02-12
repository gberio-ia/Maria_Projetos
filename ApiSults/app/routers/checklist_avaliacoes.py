import httpx
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query

from app.services.sults_client import sults_get_api_v1, sults_get_all_avaliacoes

router = APIRouter(prefix="/checklist/avaliacoes", tags=["Checklist - Avaliações (SULTS)"])

# Windows pode precisar: pip install tzdata
try:
    SAO_PAULO = ZoneInfo("America/Sao_Paulo")
except Exception:
    SAO_PAULO = timezone(timedelta(hours=-3))


def to_utc_iso_z(dt_local: datetime) -> str:
    dt_utc = dt_local.astimezone(timezone.utc)
    return dt_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def month_start_and_next(year: int, month: int) -> tuple[datetime, datetime]:
    start = datetime(year, month, 1, 0, 0, 0, tzinfo=SAO_PAULO)
    if month == 12:
        next_month = datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=SAO_PAULO)
    else:
        next_month = datetime(year, month + 1, 1, 0, 0, 0, tzinfo=SAO_PAULO)
    return start, next_month


@router.get("")
async def listar_avaliacoes(
    start: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
):
    """
    Mantém o endpoint paginado (útil pra debug/uso manual).
    """
    try:
        return await sults_get_api_v1("/checklist/avaliacao", params={"start": start, "limit": limit})
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)


@router.get("/mes")
async def listar_avaliacoes_mes(
    ano: int = Query(..., ge=2000, le=2100),
    mes: int = Query(..., ge=1, le=12),
    situacao: int | None = Query(None, description="Opcional: 1=concluído, 2=em andamento, etc."),
    unidadeId: int | None = Query(None, description="Opcional: filtra por unidadeId"),
):
    """
    ✅ Só ano + mes (e filtros opcionais) e SEMPRE retorna TUDO (todas as páginas).
    - dtFimStart = primeiro dia do mês 00:00:00 (SP) convertido pra UTC Z
    - dtFimEnd = último dia 23:59:59 (SP) OU agora se for mês vigente
    """
    start_local, next_month_local = month_start_and_next(ano, mes)
    now_local = datetime.now(tz=SAO_PAULO)

    # mês vigente -> até agora; mês fechado -> último segundo do mês
    if now_local.year == ano and now_local.month == mes:
        end_local = now_local
    else:
        end_local = next_month_local - timedelta(seconds=1)

    extra_params = {
        "dtFimStart": to_utc_iso_z(start_local),
        "dtFimEnd": to_utc_iso_z(end_local),
    }
    if situacao is not None:
        extra_params["situacao"] = situacao
    if unidadeId is not None:
        extra_params["unidadeId"] = unidadeId

    try:
        data = await sults_get_all_avaliacoes(page_size=100, extra_params=extra_params)
        return {"count": len(data), "data": data, "filtro": extra_params}
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)


@router.get("/{avaliacao_id}/checkout")
async def obter_checkout(avaliacao_id: int):
    try:
        return await sults_get_api_v1(f"/checklist/avaliacao/{avaliacao_id}/checkout")
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)


@router.get("/{avaliacao_id}/respostas")
async def listar_respostas(avaliacao_id: int):
    try:
        return await sults_get_api_v1(f"/checklist/avaliacao/{avaliacao_id}/resposta")
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
