"""Conferência e medição reproduzíveis da demonstração local do SAP (RNF008)."""
import asyncio
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from scripts.seed_mvp import _carga
from src.auth.auth import auth_handler
from src.config import settings
from src.main import app

PAINEL = "/api/dashboard/resumo"
BUSCA = "/api/solicitacoes"


def medir(client: TestClient, rota: str, parametros: dict, repeticoes: int = 60) -> tuple[float, float]:
    """Mede a resposta autenticada completa em ms, após cinco chamadas de aquecimento."""
    tempos = []
    for indice in range(5 + repeticoes):
        inicio = perf_counter_ns()
        resposta = client.get(rota, params=parametros)
        duracao = (perf_counter_ns() - inicio) / 1_000_000
        assert resposta.status_code == 200, resposta.text
        if indice >= 5:
            tempos.append(duracao)
    return median(tempos), sorted(tempos)[ceil(0.95 * repeticoes) - 1]


def test_demonstracao_painel_e_busca(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Confere o painel contra as listas e mede a busca pelos três códigos em SQLite temporário."""
    dsn = f"sqlite+aiosqlite:///{tmp_path / 'demonstracao.db'}"
    monkeypatch.setenv("SQLITE_DSN", dsn)
    monkeypatch.setenv("POSTGRES_DSN", "")
    monkeypatch.setattr(settings, "AGHU_SIMULADO_PATH", str(Path(__file__).parents[1] / "data/aghu_simulado.json"))
    monkeypatch.setattr(settings, "SAP_PRAZOS_EXAME_HORAS", "{}")
    command.upgrade(Config("alembic.ini"), "head")
    asyncio.run(_carga(dsn))
    token = auth_handler.create_access_token({"username": "demo.chefia", "role": "CHEFIA", "groups": ["Users"]})
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
        resumo = client.get(PAINEL).json()
        filas = resumo["filas"]
        recepcao = client.get(BUSCA, params={"situacao": "NAO_RETIRADO", "limite": 100}).json()
        assert len(recepcao["items"]) == recepcao["total"] == filas["nao_retiradas"]
        urgentes = sum(item["urgente"] for item in recepcao["items"])
        assert urgentes == filas["nao_retiradas_urgentes"]
        revisoes = client.get("/api/laudos/revisoes").json()
        por_fase = Counter(r["etapa_atual"] for r in revisoes if r["situacao_revisao"] == "EM_REVISAO")
        for fase in filas["fases"]:
            etapa = fase["etapa"]
            fila = client.get(f"/api/fases/{etapa}/fila", params={"limite": 100}).json()
            assert len(fila["items"]) == fila["total"]
            pendentes = [item for item in fila["items"] if item["pendente"]]
            assert len(pendentes) == fase["pendentes"]
            assert sum(item["urgente"] for item in pendentes) == fase["urgentes"]
            urgentes += fase["urgentes"]
            if fase["aguardando_patologista"] is not None:
                assert fase["aguardando_patologista"] == por_fase[etapa]
        assert filas["urgentes"] == urgentes
        assert filas["aguardando_patologista"] == sum(por_fase.values())
        qualidade = resumo["gerencial"]
        # Quatro devoluções fictícias: três já reapresentadas e uma aguardando o material corrigido.
        assert qualidade["rejeicoes_por_motivo"] == [
            {"motivo": "Etiqueta, identificação do paciente na peça ou requisição ilegível", "quantidade": 2},
            {"motivo": "Acondicionamento inadequado ou sem fixador", "quantidade": 1},
            {"motivo": "Lateralidade divergente ou não informada", "quantidade": 1},
            {"motivo": "Quantidade de frascos não confere com o descrito no AGHU", "quantidade": 1},
        ]
        assert qualidade["total_rejeicoes"] == 4
        assert qualidade["total_inconsistencias"] == 1
        assert sum(item["devolvida"] for item in recepcao["items"]) == 1
        assert qualidade["total_erros_transcricao"] is None
        assert resumo["operacional"]["solicitacoes_atrasadas"] is None
        print(f"Exames={resumo['operacional']['total_solicitacoes']}, recepção={recepcao['total']}, "
              f"urgentes={urgentes}, em revisão={sum(por_fase.values())}")
        print("Filas:", {f["etapa"]: f["pendentes"] for f in filas["fases"]})
        alvo = recepcao["items"][0]
        for campo in ("identificador_interno", "solicitacao_aghu", "prontuario_aghu"):
            parametros = {"situacao": "TODAS", "busca": alvo[campo]}
            resultado = client.get(BUSCA, params=parametros).json()
            assert alvo["id"] in [item["id"] for item in resultado["items"]]
            p50, p95 = medir(client, BUSCA, parametros)
            print(f"{campo}: p50={p50:.2f} ms, p95={p95:.2f} ms")
        p50, p95 = medir(client, PAINEL, {})
        print(f"painel: p50={p50:.2f} ms, p95={p95:.2f} ms")
