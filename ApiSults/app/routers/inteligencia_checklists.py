import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, HTTPException, Query

from app.services.sults_client import sults_get_api_v1, sults_get_unidades

router = APIRouter(prefix="/inteligencia", tags=["Inteligência (SULTS)"])

# Fuso SP (recomendado instalar tzdata no Windows: pip install tzdata)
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


async def listar_todas_unidades_ativas(page_size: int = 100, ativo: bool = True) -> list[dict]:
    """Paginação do /v1/empresas até acabar (endpoint retorna LISTA)."""
    unidades: list[dict] = []
    start = 0

    while True:
        page = await sults_get_unidades(
            params={"start": start, "limit": page_size, "ativo": str(ativo).lower()}
        )
        if not isinstance(page, list) or len(page) == 0:
            break
        unidades.extend(page)
        if len(page) < page_size:
            break
        start += 1

    return unidades


async def tem_checklist_no_mes(unidade_id: int, ano: int, mes: int) -> bool:
    """Consulta SULTS com limit=1 só para saber se existe pelo menos 1 checklist no mês."""
    start_local, next_month_local = month_start_and_next(ano, mes)
    now_local = datetime.now(tz=SAO_PAULO)

    # mês vigente -> até agora, mês fechado -> último segundo do mês
    if now_local.year == ano and now_local.month == mes:
        end_local = now_local
    else:
        end_local = next_month_local - timedelta(seconds=1)

    params = {
        "start": 0,
        "limit": 1,  # só precisamos saber se existe
        "unidadeId": unidade_id,  # parâmetro existe na doc
        "dtFimStart": to_utc_iso_z(start_local),
        "dtFimEnd": to_utc_iso_z(end_local),
    }

    resp = await sults_get_api_v1("/checklist/avaliacao", params=params)

    # Pela doc, a resposta vem em { data: [...], size: n, ... } :contentReference[oaicite:3]{index=3}
    data = resp.get("data", [])
    return isinstance(data, list) and len(data) > 0


@router.get("/unidades/meses-sem-checklist")
async def meses_sem_checklist_por_unidade(
    ano: int = Query(..., ge=2000, le=2100),
    mes_inicio: int = Query(1, ge=1, le=12),
    mes_fim: int = Query(12, ge=1, le=12),
    ativo: bool = Query(True, description="Busca unidades ativas/inativas"),
    concorrencia: int = Query(8, ge=1, le=30, description="Limita chamadas simultâneas à SULTS"),
):
    """
    Retorna, por unidade, os meses do ano (intervalo) em que NÃO existe checklist concluído (ou qualquer avaliação)
    dentro do período (dtFimStart/dtFimEnd) para aquela unidadeId.
    """
    if mes_inicio > mes_fim:
        raise HTTPException(status_code=400, detail="mes_inicio não pode ser maior que mes_fim")

    try:
        unidades = await listar_todas_unidades_ativas(ativo=ativo)
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=e.response.text)

    meses = list(range(mes_inicio, mes_fim + 1))
    sem = asyncio.Semaphore(concorrencia)

    async def analisar_unidade(u: dict):
        unidade_id = u.get("id")
        nome = u.get("nomeFantasia") or u.get("nome") or ""
        faltando = []

        if not isinstance(unidade_id, int):
            return {
                "unidadeId": unidade_id,
                "nome": nome,
                "mesesSemChecklist": ["id_invalido_no_retorno_de_unidades"],
            }

        for m in meses:
            async with sem:
                existe = await tem_checklist_no_mes(unidade_id, ano, m)
            if not existe:
                faltando.append(m)

        return {"unidadeId": unidade_id, "nome": nome, "mesesSemChecklist": faltando}

    # roda em paralelo (limitado pelo semáforo)
    resultados = await asyncio.gather(*(analisar_unidade(u) for u in unidades))

    # opcional: só as unidades com pelo menos 1 mês faltando
    somente_com_falta = [r for r in resultados if isinstance(r["mesesSemChecklist"], list) and len(r["mesesSemChecklist"]) > 0]

    return {
        "ano": ano,
        "mes_inicio": mes_inicio,
        "mes_fim": mes_fim,
        "total_unidades": len(unidades),
        "unidades_com_faltas": len(somente_com_falta),
        "data": somente_com_falta,
    }
