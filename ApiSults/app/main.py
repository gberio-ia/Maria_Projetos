from pathlib import Path
from dotenv import load_dotenv

# Carrega o .env da raiz do projeto (um nível acima de app/)
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

import os
print("SULTS_TOKEN carregado?", bool(os.getenv("SULTS_TOKEN")))

from fastapi import FastAPI

# IMPORTS DOS ROUTERS
from app.routers.unidades import router as unidades_router
from app.routers.checklist_avaliacoes import router as checklist_avaliacoes_router
from app.routers.inteligencia_checklists import router as inteligencia_router  # <-- novo

# CRIA A APP PRIMEIRO
app = FastAPI(title="Minha API Integradora SULTS")

# DEPOIS INCLUI OS ROUTERS
app.include_router(unidades_router)
app.include_router(checklist_avaliacoes_router)
app.include_router(inteligencia_router)
