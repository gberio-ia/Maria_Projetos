import json
from datetime import datetime, timezone
from typing import Any, List, Optional, Tuple

import pandas as pd
import requests
import streamlit as st


def extract_list(payload):
    """Aceita {"data":[...]} ou lista direto."""
    if payload is None:
        return []
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
        return payload["data"]
    return []


def parse_iso_any(s: str):
    """
    Aceita:
      - 2026-01-30T19:27:28Z
      - 2026-01-30T19:27:28.123Z
      - 2026-01-30T19:27:28+00:00
      - 2026-01-30T19:27:28-03:00
      - 2026-01-30T19:27:28 (sem tz) -> assume UTC
    """
    if not s or not isinstance(s, str):
        return None
    s = s.strip()
    try:
        s2 = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s2)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def month_range_utc(ano: int, mes: int):
    start = datetime(ano, mes, 1, 0, 0, 0, tzinfo=timezone.utc)
    if mes == 12:
        nxt = datetime(ano + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    else:
        nxt = datetime(ano, mes + 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    return start, nxt


def get_grupo_nome(u: dict):
    """Pega o primeiro nome do array grupo[] (se existir)."""
    grupo = u.get("grupo")
    if isinstance(grupo, list) and len(grupo) > 0 and isinstance(grupo[0], dict):
        return grupo[0].get("nome")
    return None


@st.cache_data(ttl=60)
def fetch_json(url: str, params: Optional[dict] = None) -> Any:
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    return r.json()


def carregar_dados_api(api_base: str, ano: int, mes: int) -> Tuple[List[dict], List[dict]]:
    un_url = f"{api_base.rstrip('/')}/unidades/todas"
    unidades_payload = fetch_json(un_url)

    ck_url = f"{api_base.rstrip('/')}/checklist/avaliacoes/mes"
    checklists_payload = fetch_json(ck_url, params={"ano": ano, "mes": mes})

    return extract_list(unidades_payload), extract_list(checklists_payload)


def carregar_dados_upload(unidade_file, checklist_file) -> Tuple[List[dict], List[dict]]:
    un_payload = json.load(unidade_file)
    ck_payload = json.load(checklist_file)
    return extract_list(un_payload), extract_list(ck_payload)


# ---------------- UI ----------------

st.set_page_config(page_title="Unidades sem checklist", layout="wide")
st.title("Unidades sem checklist no mês (comparando IDs)")

now_utc = datetime.now(timezone.utc)

top1, top2, top3, top4 = st.columns([1.4, 2.4, 1.1, 1.1])
with top1:
    fonte = st.selectbox("Fonte dos dados", ["API (recomendado)", "Upload de JSON"], index=0)
with top2:
    api_base = st.text_input("API Base URL", value="http://127.0.0.1:8000", help="Ex: http://127.0.0.1:8000")
with top3:
    ano = st.number_input("Ano", 2000, 2100, value=now_utc.year, step=1)
with top4:
    mes = st.number_input("Mês", 1, 12, value=now_utc.month, step=1)

op1, op2, op3, op4 = st.columns([1.2, 1.5, 1.7, 2.2])
with op1:
    filtrar_mes = st.checkbox(
        "Filtrar por mês",
        value=True,
        help="No modo API, normalmente já vem filtrado por mês. Aqui é um 'seguro'.",
    )
with op2:
    campo_data = st.selectbox("Campo de data do checklist", ["dtFim", "dtInicio"], index=0)
with op3:
    somente_ativas = st.checkbox("Somente unidades ativas", value=False)
with op4:
    filtro_situacao = st.selectbox(
    "Filtrar situação da unidade",
    [
        "Somente Operando (1)",
        "Somente Implantação (3)",
        "Operando + Implantação (1 e 3)"
    ],
    index=0  # padrão: somente operando
)

st.caption(
    "Comparação: unidade -> **id**  VS  checklist -> **unidade.id**. "
    "Mostra **grupo_nome** (primeiro item de grupo[])."
)

# Upload (se escolhido)
unidade_file = None
checklist_file = None
if fonte == "Upload de JSON":
    u1, u2 = st.columns(2)
    with u1:
        unidade_file = st.file_uploader("Upload unidade.json", type=["json"])
    with u2:
        checklist_file = st.file_uploader("Upload checklist.json", type=["json"])

if st.button("Carregar e comparar", type="primary"):
    # --- Carregar dados
    try:
        if fonte == "API (recomendado)":
            unidades, checklists = carregar_dados_api(api_base, int(ano), int(mes))
        else:
            if not unidade_file or not checklist_file:
                st.error("Faça upload de unidade.json e checklist.json.")
                st.stop()
            unidades, checklists = carregar_dados_upload(unidade_file, checklist_file)
    except requests.HTTPError as e:
        st.error(f"Erro ao chamar API: {e}")
        st.stop()
    except Exception as e:
        st.error(f"Erro ao carregar dados: {e}")
        st.stop()

    dt_inicio, dt_prox = month_range_utc(int(ano), int(mes))

    # --- Unidades consideradas
    rows_un = []
    ids_unidades = set()

    for u in unidades:
        situacao_id = u.get("situacaoId")

    # Aplicar filtro escolhido
        if filtro_situacao == "Somente Operando (1)":
            if situacao_id != 1:
                continue

        elif filtro_situacao == "Somente Implantação (3)":
            if situacao_id != 3:
                continue

        elif filtro_situacao == "Operando + Implantação (1 e 3)":
            if situacao_id not in (1, 3):
                continue
                
        uid = u.get("id")
        if uid is None:
            continue
        try:
            uid = int(uid)
        except Exception:
            continue

        if somente_ativas and (u.get("ativo") is False):
            continue

        ids_unidades.add(uid)
        rows_un.append(
            {
                "unidade_id": uid,
                "nomeFantasia": u.get("nomeFantasia"),
                "grupo_nome": get_grupo_nome(u),
                "cnpj": u.get("cnpj"),
                "ativo": u.get("ativo"),
                "situacaoId": situacao_id,
                "razaoSocial": u.get("razaoSocial") or u.get("nome"),
            }
        )

    df_un = pd.DataFrame(rows_un)

    # --- IDs com checklist
    ids_com_checklist = set()
    ck_total = 0
    ck_no_periodo = 0
    ck_sem_unidade_id = 0
    ck_data_invalida = 0

    for c in checklists:
        ck_total += 1

        bloco_un = c.get("unidade") or {}
        uid = bloco_un.get("id")

        if uid is None:
            ck_sem_unidade_id += 1
            continue

        try:
            uid = int(uid)
        except Exception:
            ck_sem_unidade_id += 1
            continue

        if not filtrar_mes:
            ids_com_checklist.add(uid)
            continue

        dt = parse_iso_any(c.get(campo_data))
        if not dt:
            ck_data_invalida += 1
            continue

        if dt_inicio <= dt < dt_prox:
            ck_no_periodo += 1
            ids_com_checklist.add(uid)

    # --- Unidades sem checklist
    ids_sem = ids_unidades - ids_com_checklist
    df_sem = df_un[df_un["unidade_id"].isin(ids_sem)].copy()
    df_sem = df_sem.sort_values(["ativo", "nomeFantasia"], ascending=[False, True])

    # --- Resumo
    st.subheader(f"Resumo ({int(mes):02d}/{int(ano)})")
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Unidades consideradas", len(df_un))
    r2.metric("Checklists carregados", ck_total)
    r3.metric("Unidades com checklist (após filtro)", len(ids_com_checklist))
    r4.metric("Unidades SEM checklist", len(df_sem))

    with st.expander("Diagnóstico"):
        st.write(f"Checklists no mês (por {campo_data}): **{ck_no_periodo}**" if filtrar_mes else "Sem filtro por mês")
        st.write(f"Checklists sem unidade.id ou inválido: **{ck_sem_unidade_id}**")
        st.write(f"Checklists com data inválida (não parseou {campo_data}): **{ck_data_invalida}**")

    st.divider()
    st.subheader("Unidades SEM checklist")
    st.dataframe(df_sem, use_container_width=True, height=520)

    st.download_button(
        "Baixar CSV",
        data=df_sem.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"unidades_sem_checklist_{int(ano)}_{int(mes):02d}.csv",
        mime="text/csv",
    )

    # --- Debug por ID
    st.divider()
    st.subheader("Debug por Unidade ID")

    test_id = st.number_input("Digite um unidade_id para validar (ex: 514)", min_value=0, value=514, step=1)
    test_id = int(test_id)

    existe_un = test_id in ids_unidades
    existe_ck_geral = any(
        isinstance(c.get("unidade"), dict) and str(c.get("unidade", {}).get("id")) == str(test_id)
        for c in checklists
    )

    linhas = []
    for c in checklists:
        u = c.get("unidade") or {}
        try:
            uid = int(u.get("id"))
        except Exception:
            continue
        if uid != test_id:
            continue

        dt_raw = c.get(campo_data)
        dt_parsed = parse_iso_any(dt_raw)
        no_mes = None
        if filtrar_mes:
            no_mes = bool(dt_parsed and (dt_inicio <= dt_parsed < dt_prox))

        linhas.append(
            {
                "checklist_id": c.get("id"),
                "unidade_id": uid,
                "unidade_nomeFantasia": u.get("nomeFantasia"),
                campo_data: dt_raw,
                "dt_parsed_utc": dt_parsed.isoformat() if dt_parsed else None,
                "entra_no_mes": no_mes if filtrar_mes else "(sem filtro)",
                "situacao": (c.get("situacao") or {}).get("id") if isinstance(c.get("situacao"), dict) else c.get("situacao"),
            }
        )

    d1, d2, d3 = st.columns(3)
    d1.write(f"✅ Existe nas unidades (após filtros)? **{existe_un}**")
    d2.write(f"✅ Aparece no checklist carregado? **{existe_ck_geral}**")
    d3.write(f"✅ Conta como 'com checklist' (após filtro)? **{test_id in ids_com_checklist}**")

    if linhas:
        st.dataframe(pd.DataFrame(linhas), use_container_width=True, height=240)
    else:
        st.info("Nenhum checklist encontrado para esse unidade_id no checklist carregado.")
