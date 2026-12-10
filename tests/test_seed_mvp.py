"""A carga de demonstração (scripts/seed_mvp.py) precisa terminar sem erro com as regras atuais.

Ela roda no Render a cada deploy (CARGA_DEMONSTRACAO=true) e não era coberta por nenhum teste:
quando o formulário da Macroscopia passou a exigir cassetes por amostra, a carga parou no meio
sem que a suíte acusasse. Banco temporário e AGHU simulado; só dados fictícios.
"""
import asyncio
import json
import sqlite3

import pytest
from alembic import command
from alembic.config import Config

from scripts import seed_mvp


def test_carga_de_demonstracao_completa_e_espalha_por_todas_as_filas(tmp_path, monkeypatch):
    db = tmp_path / "demo.db"
    dsn = f"sqlite+aiosqlite:///{db}"
    monkeypatch.setenv("SQLITE_DSN", dsn)
    command.upgrade(Config("alembic.ini"), "head")

    asyncio.run(seed_mvp._carga(dsn))

    with sqlite3.connect(db) as con:
        total = con.execute("SELECT COUNT(*) FROM solicitacoes_exame").fetchone()[0]
        etapas = {e for (e,) in con.execute("SELECT DISTINCT etapa_atual FROM solicitacoes_exame")}
        usuarios = {u for (u,) in con.execute("SELECT username FROM authorized_users")}
        macros = con.execute(
            "SELECT f.solicitacao_id, f.dados FROM solicitacao_fases f "
            "WHERE f.etapa = 'MACROSCOPIA' AND f.situacao = 'CONCLUIDA'"
        ).fetchall()
        urgencias = con.execute("SELECT urgente, urgencia_origem FROM solicitacoes_exame WHERE urgente = 1").fetchall()
        assert con.execute("SELECT COUNT(*) FROM solicitacoes_exame WHERE tipo_exame = 'CO' AND urgente = 0").fetchone()[0] == 0
        manuais = con.execute(
            "SELECT json_extract(a.dados_novos, '$.etapa_atual'), a.dados_novos FROM audit_logs a "
            "WHERE a.acao = 'MARCAR_URGENCIA'"
        ).fetchall()
        amostras = {}
        for sid, numero, descricao in con.execute("SELECT solicitacao_id, amostra_aghu, descricao FROM solicitacao_amostras"):
            amostras.setdefault(sid, []).append({"amostra_aghu": numero, "descricao": descricao})

    with open("data/aghu_simulado.json", encoding="utf-8") as arquivo:
        assert total == len(json.load(arquivo))  # todas as fictícias abertas
    assert set(seed_mvp.USUARIOS) <= usuarios
    # Cada fila do MVP fica com pelo menos uma solicitação para a demonstração.
    assert {"RECEPCAO", "MACROSCOPIA", "PROCESSAMENTO", "MICROSCOPIA", "IHQ", "CONGELACAO", "REVISAO"} <= etapas
    # Alerta de urgência demonstrável: Congelações sempre urgentes e duas marcações manuais auditadas.
    assert {o for _, o in urgencias} == {"TIPO_EXAME", "MANUAL"}  # o AGHU não informa urgência
    assert sorted(e for e, _ in manuais) == ["MICROSCOPIA", "RECEPCAO"]
    assert all("DEMONSTRAÇÃO (fictício)" in json.loads(n)["motivo"] for _, n in manuais)
    # Macroscopia concluída com ao menos um cassete por amostra, com letras A, B, C... na solicitação.
    assert macros
    for sid, dados in macros:
        cassetes = json.loads(dados)["cassetes"]
        assert [c["identificacao"] for c in cassetes] == [chr(65 + i) for i in range(len(cassetes))]
        assert {c["amostra_aghu"] for c in cassetes} == {str(a["amostra_aghu"]) for a in amostras[sid]}


def test_banco_ja_carregado_so_ganha_os_usuarios_que_faltam(tmp_path, monkeypatch, capsys):
    """Rodar de novo não duplica os exames, mas cria os usuários de demonstração novos."""
    db = tmp_path / "demo.db"
    dsn = f"sqlite+aiosqlite:///{db}"
    monkeypatch.setenv("SQLITE_DSN", dsn)
    command.upgrade(Config("alembic.ini"), "head")
    asyncio.run(seed_mvp._carga(dsn))
    with sqlite3.connect(db) as conn:
        total = conn.execute("SELECT COUNT(*) FROM solicitacoes_exame").fetchone()[0]
        conn.execute("DELETE FROM authorized_users WHERE username = 'demo.residente2'")
    asyncio.run(seed_mvp._carga(dsn))
    assert "já tem solicitações" in capsys.readouterr().out
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM solicitacoes_exame").fetchone()[0] == total
        assert conn.execute("SELECT active FROM authorized_users WHERE username = 'demo.residente2'").fetchone() == (1,)
