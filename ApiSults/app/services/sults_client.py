import os
from typing import Any, Dict, List, Optional

import httpx


def _require_token() -> str:
    token = os.getenv("SULTS_TOKEN")
    if not token:
        raise RuntimeError("Defina SULTS_TOKEN no .env (nunca coloque token no código).")
    return token


def _api_v1_base_url() -> str:
    return os.getenv("SULTS_API_V1_BASE_URL", "https://api.sults.com.br/api/v1")


def _unidades_base_url() -> str:
    return os.getenv("SULTS_UNIDADES_BASE_URL", "https://api.sults.com.br")


def headers_json() -> Dict[str, str]:
    # Checklist endpoints pedem Authorization + Content-Type JSON
    return {
        "Authorization": _require_token(),
        "Content-Type": "application/json;charset=UTF-8",
    }


def headers_auth_only() -> Dict[str, str]:
    # Unidades (empresas) na doc mostra apenas Authorization
    return {"Authorization": _require_token()}


async def sults_get_api_v1(path: str, params: Optional[dict] = None) -> Any:
    url = f"{_api_v1_base_url()}{path}"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=headers_json(), params=params)
    resp.raise_for_status()
    return resp.json()


async def sults_get_unidades(params: Optional[dict] = None) -> Any:
    url = f"{_unidades_base_url()}/v1/empresas"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=headers_auth_only(), params=params)
    resp.raise_for_status()
    return resp.json()


# -------------------------
# ✅ FUNÇÕES "TRAZ TUDO"
# -------------------------

async def sults_get_all_unidades(ativo: bool = True, page_size: int = 100) -> List[dict]:
    """
    Retorna TODAS as unidades, paginando automaticamente.
    """
    todas: List[dict] = []
    start = 0

    while True:
        page = await sults_get_unidades(
            params={"start": start, "limit": page_size, "ativo": str(ativo).lower()}
        )

        # endpoint de unidades retorna LISTA
        if not isinstance(page, list) or len(page) == 0:
            break

        todas.extend(page)

        if len(page) < page_size:
            break

        start += 1

    return todas


async def sults_get_all_avaliacoes(page_size: int = 100, extra_params: Optional[dict] = None) -> List[dict]:
    """
    Retorna TODAS as avaliações de checklist, paginando automaticamente.
    extra_params: filtros opcionais (ex: unidadeId, dtFimStart, dtFimEnd, situacao, etc.)
    """
    todas: List[dict] = []
    start = 0
    extra_params = extra_params or {}

    while True:
        params = {"start": start, "limit": page_size, **extra_params}
        resp = await sults_get_api_v1("/checklist/avaliacao", params=params)

        # formato comum: {"data":[...], ...}
        if isinstance(resp, dict) and "data" in resp:
            page = resp.get("data") or []
        # fallback (se vier lista direto)
        elif isinstance(resp, list):
            page = resp
        else:
            page = []

        if not isinstance(page, list) or len(page) == 0:
            break

        todas.extend(page)

        if len(page) < page_size:
            break

        start += 1

    return todas
