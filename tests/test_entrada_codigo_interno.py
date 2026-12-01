"""Entrada da solicitação no SAP: conferência, marco de abertura, código interno gerado uma única vez
e as três datas (pedido no AGHU, recebimento no AGHU e abertura no SAP).

Banco SQLite migrado em pasta temporária e AGHU fictício; nunca acessa dados reais.
"""
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.auth.auth import auth_handler
from src.controllers import solicitacao_controller
from src.dependencies import get_aghu_solicitacao_provider
from src.helpers.aghu_csv_helper import agrupar_solicitacoes, data_hora_iso
from src.main import app
from src.providers.interfaces.aghu_solicitacao_provider_interface import AghuSolicitacaoProviderInterface


def _h(username: str, role: str) -> Dict[str, str]:
    """Cabeçalho de autorização de um usuário de teste."""
    token = auth_handler.create_access_token({"username": username, "role": role, "groups": ["Users"]})
    return {"Authorization": f"Bearer {token}"}


REC = _h("ana.recepcao", "RECEPCAO")

#: Solicitações fictícias: uma com as duas datas do AGHU, uma só com o pedido e uma sem datas.
AGHU = {
    "700001": {"data_solicitacao": "2026-03-10", "data_recebimento": "2026-03-11T08:30:00"},
    "700002": {"data_solicitacao": "2026-03-12"},
    "700003": {},
}


class AghuFicticio(AghuSolicitacaoProviderInterface):
    """AGHU fictício, somente leitura."""

    async def buscar_solicitacao(self, solicitacao_aghu: str) -> Optional[Dict[str, Any]]:
        if solicitacao_aghu not in AGHU:
            return None
        return {"solicitacao_aghu": int(solicitacao_aghu), "paciente_codigo_aghu": 1, "paciente_nome": "PACIENTE FICTICIO",
                "prontuario_aghu": "10000001", "tipo_exame": "HP", **AGHU[solicitacao_aghu]}

    async def listar_amostras(self, solicitacao_aghu: str) -> List[Dict[str, Any]]:
        return [{"amostra_aghu": "1", "descricao": "Amostra fictícia"}]


@pytest.fixture
def api(tmp_path, monkeypatch):
    """App com banco migrado, Recepção cadastrada e AGHU fictício."""
    db = tmp_path / "entrada.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db}")
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(solicitacao_controller, "_ano_local", lambda: 2026)
    app.dependency_overrides[get_aghu_solicitacao_provider] = lambda: AghuFicticio()
    try:
        with TestClient(app) as client:
            with sqlite3.connect(db) as conn:
                conn.execute(
                    "INSERT INTO authorized_users (username, role, active, created_at) VALUES (?, ?, 1, ?)",
                    ("ana.recepcao", "RECEPCAO", datetime.now(timezone.utc).isoformat()),
                )
            yield client, db
    finally:
        app.dependency_overrides.pop(get_aghu_solicitacao_provider, None)


def _abrir(client: TestClient, numero: str):
    return client.post("/api/solicitacoes", json={"solicitacao_aghu": numero}, headers=REC)


def test_conferencia_mostra_as_datas_do_aghu_sem_abrir_nem_gerar_codigo(api):
    client, db = api
    previa = client.get("/api/solicitacoes/aghu/solicitacao/700001", headers=REC)
    assert previa.status_code == 200, previa.text
    corpo = previa.json()
    assert corpo["data_solicitacao"] == "2026-03-10"
    assert corpo["data_recebimento"] == "2026-03-11T08:30:00"
    assert corpo["solicitacao_existente"] is None
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM solicitacoes_exame").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM solicitacao_sequencias").fetchone()[0] == 0  # nenhum número reservado


def test_abertura_distingue_pedido_recebimento_no_aghu_e_abertura_no_sap(api):
    client, db = api
    antes = datetime.now(timezone.utc).isoformat()
    resposta = _abrir(client, "700001")
    assert resposta.status_code == 201, resposta.text
    aberta = resposta.json()
    assert aberta["pedido_aghu_em"] == "2026-03-10"
    assert aberta["recebido_aghu_em"] == "2026-03-11T08:30:00"
    assert aberta["criado_em"] >= antes  # marco de abertura = aceite no SAP, não uma data do AGHU

    lista = client.get("/api/solicitacoes", params={"situacao": "NAO_RETIRADO"}, headers=REC).json()["items"]
    assert (lista[0]["pedido_aghu_em"], lista[0]["recebido_aghu_em"]) == ("2026-03-10", "2026-03-11T08:30:00")

    with sqlite3.connect(db) as con:
        novos = json.loads(con.execute(
            "SELECT dados_novos FROM audit_logs WHERE acao = 'ABRIR_SOLICITACAO'").fetchone()[0])
        movimentacao = con.execute(
            "SELECT criado_em FROM solicitacao_movimentacoes WHERE tipo = 'ABERTURA'").fetchone()[0]
    assert novos["aberto_em"] == aberta["criado_em"] == movimentacao
    assert novos["pedido_aghu_em"] == "2026-03-10"
    assert novos["recebido_aghu_em"] == "2026-03-11T08:30:00"


def test_detalhe_traz_o_responsavel_como_a_lista(api):
    client, _ = api
    aberta = _abrir(client, "700001").json()
    assert aberta["responsavel"] == "ana.recepcao"  # quem abriu fica com o material até a retirada
    detalhe = client.get(f"/api/solicitacoes/{aberta['id']}", headers=REC).json()
    lista = client.get("/api/solicitacoes", params={"situacao": "TODAS"}, headers=REC).json()["items"]
    assert detalhe["responsavel"] == lista[0]["responsavel"] == "ana.recepcao"


def test_datas_que_o_aghu_nao_informa_ficam_vazias(api):
    client, _ = api
    so_pedido = _abrir(client, "700002").json()
    assert (so_pedido["pedido_aghu_em"], so_pedido["recebido_aghu_em"]) == ("2026-03-12", None)
    sem_datas = _abrir(client, "700003").json()
    assert (sem_datas["pedido_aghu_em"], sem_datas["recebido_aghu_em"]) == (None, None)


def test_codigo_interno_gerado_uma_unica_vez(api):
    client, db = api
    primeira = _abrir(client, "700001")
    assert primeira.json()["identificador_interno"] == "HP-0001/26"

    # Nova tentativa (duplo clique, outra estação): informa o código existente e não gera outro.
    repetida = _abrir(client, "700001")
    assert repetida.status_code == 409
    assert "HP-0001/26" in repetida.json()["detail"]
    previa = client.get("/api/solicitacoes/aghu/solicitacao/700001", headers=REC).json()
    assert previa["solicitacao_existente"] == "HP-0001/26"

    # A tentativa repetida não consumiu número: a próxima solicitação recebe o seguinte, sem lacuna.
    assert _abrir(client, "700002").json()["identificador_interno"] == "HP-0002/26"
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT ultimo FROM solicitacao_sequencias WHERE sigla = 'HP' AND ano = 2026").fetchone()[0] == 2


def test_banco_bloqueia_alterar_o_codigo_interno(api):
    client, db = api
    sid = _abrir(client, "700001").json()["id"]
    with sqlite3.connect(db) as con:
        with pytest.raises(sqlite3.IntegrityError, match="gerado uma unica vez"):
            con.execute("UPDATE solicitacoes_exame SET identificador_interno = 'HP-9999/26' WHERE id = ?", (sid,))
        # Outras colunas continuam atualizáveis pela aplicação (ex.: etapa, retirada).
        con.execute("UPDATE solicitacoes_exame SET atualizado_em = atualizado_em WHERE id = ?", (sid,))
        assert con.execute("SELECT identificador_interno FROM solicitacoes_exame WHERE id = ?", (sid,)).fetchone()[0] == "HP-0001/26"


def test_conflito_de_numeracao_nao_repete_codigo_nem_abre(api):
    client, db = api
    assert _abrir(client, "700001").json()["identificador_interno"] == "HP-0001/26"
    with sqlite3.connect(db) as con:  # numeração fora de sincronia (ex.: restauração parcial do banco)
        con.execute("UPDATE solicitacao_sequencias SET ultimo = 0")
    resposta = _abrir(client, "700002")
    assert resposta.status_code == 409
    assert "Nenhuma solicitação foi aberta" in resposta.json()["detail"]
    with sqlite3.connect(db) as con:
        codigos = [r[0] for r in con.execute("SELECT identificador_interno FROM solicitacoes_exame")]
        assert codigos == ["HP-0001/26"]
        assert con.execute("SELECT ultimo FROM solicitacao_sequencias").fetchone()[0] == 0  # reserva desfeita


def test_csv_le_recebimento_opcional_e_usa_o_primeiro_item_vigente():
    base = {
        "codigo_solicitacao": "800100", "cod_status_item": "AE", "status_item_exame": "AREA EXECUTORA",
        "data_solicitacao": "10/03/2026", "nome_paciente": "P.F.", "prontuario": "1", "especialidade": "X",
        "convenio": "SUS", "origem": "Ambulatório", "unidade": "U", "codigo_lab": "207", "sigla_exame": "APECR",
        "nome_exame": "PEÇA", "descricao_material": "M",
    }
    linhas = [
        {**base, "numero_amostra": "1", "data_recebimento": "12/03/2026 09:15"},
        {**base, "numero_amostra": "2", "data_recebimento": "11/03/2026 14:00"},
        {**base, "numero_amostra": "3", "data_recebimento": "01/03/2026 07:00", "cod_status_item": "CA"},  # cancelada
    ]
    solicitacao = agrupar_solicitacoes(linhas)["solicitacoes"]["800100"]
    assert solicitacao["data_solicitacao"] == "2026-03-10"
    assert solicitacao["data_recebimento"] == "2026-03-11T14:00:00"
    assert [a["data_recebimento"] for a in solicitacao["amostras"]][:2] == ["2026-03-12T09:15:00", "2026-03-11T14:00:00"]

    sem_coluna = agrupar_solicitacoes([{**base, "numero_amostra": "1"}])["solicitacoes"]["800100"]
    assert sem_coluna["data_recebimento"] is None  # o leiaute atual não tem a coluna: nada é inventado


def test_data_hora_iso_aceita_data_ou_data_e_hora():
    assert data_hora_iso("11/03/2026") == "2026-03-11"
    assert data_hora_iso("11/03/2026 08:30") == "2026-03-11T08:30:00"
    assert data_hora_iso("11/03/2026 08:30:15") == "2026-03-11T08:30:15"
    assert data_hora_iso("") is None
    assert data_hora_iso("2026-13-40") is None


def test_migracao_cria_e_remove_datas_e_trigger(tmp_path, monkeypatch):
    db = tmp_path / "migracao.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db}")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")

    def estado():
        with sqlite3.connect(db) as con:
            colunas = {r[1] for r in con.execute("PRAGMA table_info(solicitacoes_exame)")}
            trigger = con.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger' AND name = 'solicitacoes_exame_codigo_imutavel'"
            ).fetchone()[0]
        return {"pedido_aghu_em", "recebido_aghu_em"} <= colunas, trigger

    assert estado() == (True, 1)
    command.downgrade(cfg, "20261130_ocorrencias")
    assert estado() == (False, 0)
    command.upgrade(cfg, "head")
    assert estado() == (True, 1)
