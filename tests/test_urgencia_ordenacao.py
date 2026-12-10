"""Urgência e ordenação das filas.

- Congelação é sempre urgente (na abertura, na API e no banco).
- Marcação manual de urgência: perfis da matriz, justificativa obrigatória e auditoria com antes/depois.
- Filas: urgentes no topo e, dentro de cada prioridade, a data da solicitação mais antiga primeiro
  (pedido no AGHU ou, sem ele, a abertura no SAP).
- Alerta de urgência da fila, independente dos filtros.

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
from src.helpers.matriz_permissoes import capacidades_do_perfil
from src.main import app
from src.providers.interfaces.aghu_solicitacao_provider_interface import AghuSolicitacaoProviderInterface

#: Solicitações fictícias. A ordem das chaves é a ordem de abertura no SAP, diferente da ordem dos pedidos.
AGHU = {
    "800001": {"tipo_exame": "HP", "data_solicitacao": "2026-03-12"},
    "800002": {"tipo_exame": "HP", "data_solicitacao": "2026-03-10"},
    "800003": {"tipo_exame": "HP"},  # sem data do pedido: vale a abertura no SAP
    "800004": {"tipo_exame": "HP", "data_solicitacao": "2026-03-15", "urgente": True},  # campo ignorado pelo SAP
    "800005": {"tipo_exame": "CO", "data_solicitacao": "2026-03-14", "urgente": False},  # Congelação
    "800006": {"tipo_exame": "HP", "data_solicitacao": "2026-03-11"},
}
ORDEM_ABERTURA = list(AGHU)


class AghuFicticio(AghuSolicitacaoProviderInterface):
    """AGHU fictício, somente leitura."""

    async def buscar_solicitacao(self, solicitacao_aghu: str) -> Optional[Dict[str, Any]]:
        if solicitacao_aghu not in AGHU:
            return None
        return {"solicitacao_aghu": int(solicitacao_aghu), "paciente_codigo_aghu": 1, "paciente_nome": "PACIENTE FICTICIO",
                "prontuario_aghu": "10000001", "urgente": False, **AGHU[solicitacao_aghu]}

    async def listar_amostras(self, solicitacao_aghu: str) -> List[Dict[str, Any]]:
        return [{"amostra_aghu": "1", "descricao": "Amostra fictícia"}]


def _h(username: str, role: str) -> Dict[str, str]:
    """Cabeçalho de autorização de um usuário de teste."""
    token = auth_handler.create_access_token({"username": username, "role": role, "groups": ["Users"]})
    return {"Authorization": f"Bearer {token}"}


USUARIOS = {"ana.recepcao": "RECEPCAO", "bia.lab": "LABORATORIO", "caio.res": "RESIDENTE",
            "dora.pat": "PRECEPTORIA", "eva.chefia": "CHEFIA"}
REC, LAB, RES, PAT, CHE = (_h(u, p) for u, p in USUARIOS.items())
CREDENCIAL = {"username": "ana.recepcao", "password": "admin"}


@pytest.fixture
def api(tmp_path, monkeypatch):
    """App com banco migrado, um usuário por perfil e as seis solicitações fictícias abertas."""
    db = tmp_path / "urgencia.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db}")
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(solicitacao_controller, "_ano_local", lambda: 2026)
    app.dependency_overrides[get_aghu_solicitacao_provider] = lambda: AghuFicticio()
    try:
        with TestClient(app) as client:
            with sqlite3.connect(db) as conn:
                for usuario, perfil in USUARIOS.items():
                    conn.execute("INSERT INTO authorized_users (username, role, active, created_at) VALUES (?, ?, 1, ?)",
                                 (usuario, perfil, datetime.now(timezone.utc).isoformat()))
            ids = {}
            for numero in ORDEM_ABERTURA:
                resposta = client.post("/api/solicitacoes", json={"solicitacao_aghu": numero}, headers=REC)
                assert resposta.status_code == 201, resposta.text
                ids[numero] = resposta.json()["id"]
            # 800004 já estava urgente por uma marcação anterior no SAP (sem trilha neste teste):
            # é a urgente "antiga" que as ordenações abaixo usam.
            with sqlite3.connect(db) as conn:
                conn.execute("UPDATE solicitacoes_exame SET urgente = 1, urgencia_origem = 'MANUAL', "
                             "urgencia_motivo = 'Marcação anterior (fictícia)' WHERE id = ?", (ids["800004"],))
            yield client, db, ids
    finally:
        app.dependency_overrides.pop(get_aghu_solicitacao_provider, None)


def _urgencia(client: TestClient, sid: int, urgente: bool, motivo: str = "Paciente oncológico (fictício)", headers=REC):
    return client.put(f"/api/solicitacoes/{sid}/urgencia", json={"urgente": urgente, "motivo": motivo}, headers=headers)


def _auditoria(db, acao: str) -> List[sqlite3.Row]:
    with sqlite3.connect(db) as con:
        con.row_factory = sqlite3.Row
        return con.execute("SELECT * FROM audit_logs WHERE acao = ? ORDER BY id", (acao,)).fetchall()


def _numeros(itens: List[Dict[str, Any]]) -> List[str]:
    return [str(i["solicitacao_aghu"]) for i in itens]


# --------------------------------------------------------------------------- #
# Congelação sempre urgente                                                   #
# --------------------------------------------------------------------------- #
def test_congelacao_abre_urgente_mesmo_sem_urgencia_no_aghu(api):
    client, db, ids = api
    co = client.get(f"/api/solicitacoes/{ids['800005']}", headers=REC).json()
    assert co["urgente"] is True
    assert co["urgencia_origem"] == "TIPO_EXAME"
    assert co["acoes"]["pode_retirar_urgencia"] is False
    hp = client.get(f"/api/solicitacoes/{ids['800001']}", headers=REC).json()
    assert (hp["urgente"], hp["urgencia_origem"]) == (False, None)
    # Um campo "urgente" vindo do AGHU não deixa a solicitação urgente: o AGHU não informa urgência.
    with sqlite3.connect(db) as con:
        abertura = con.execute("SELECT dados_novos FROM audit_logs WHERE acao = 'ABRIR_SOLICITACAO' AND recurso = ?",
                               (f"solicitacao:{ids['800004']}",)).fetchone()
    assert (json.loads(abertura[0])["urgente"], json.loads(abertura[0])["urgencia_origem"]) == (False, None)


def test_congelacao_nao_perde_a_urgencia_nem_pela_api_nem_pelo_banco(api):
    client, db, ids = api
    for headers in (REC, PAT):
        resposta = _urgencia(client, ids["800005"], False, headers=headers)
        assert resposta.status_code == 409
        assert "Congelação é sempre urgente" in resposta.json()["detail"]
    with sqlite3.connect(db) as con:
        with pytest.raises(sqlite3.DatabaseError, match="Congelacao e sempre urgente"):
            con.execute("UPDATE solicitacoes_exame SET urgente = 0 WHERE id = ?", (ids["800005"],))
        with pytest.raises(sqlite3.DatabaseError, match="Congelacao e sempre urgente"):
            con.execute("UPDATE solicitacoes_exame SET tipo_exame = 'CO' WHERE id = ?", (ids["800001"],))
    assert _auditoria(db, "RETIRAR_URGENCIA") == []


def test_migracao_converte_urgencia_de_origem_aghu_em_marcacao_do_sap(tmp_path, monkeypatch):
    """Solicitações com a antiga origem AGHU continuam urgentes e passam a poder ser retiradas no SAP."""
    db = tmp_path / "app.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db}")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "20261202_urgencia")
    with sqlite3.connect(db) as con:
        colunas = [c[1] for c in con.execute("PRAGMA table_info(solicitacoes_exame)")]
        obrigatorias = {
            "identificador_interno": "HP-0001/26", "solicitacao_aghu": "1", "paciente_codigo_aghu": "1",
            "paciente_nome": "FICTICIO", "tipo_exame": "HP", "etapa_atual": "RECEPCAO", "status": "EM_ANDAMENTO",
            "urgente": 1, "urgencia_origem": "AGHU", "criado_por": "teste", "criado_em": "2026-01-01T00:00:00",
            "atualizado_em": "2026-01-01T00:00:00", "ativo": 1,
        }
        valores = {k: v for k, v in obrigatorias.items() if k in colunas}
        con.execute(f"INSERT INTO solicitacoes_exame ({', '.join(valores)}) VALUES ({', '.join('?' * len(valores))})",
                    list(valores.values()))
    command.upgrade(cfg, "head")
    with sqlite3.connect(db) as con:
        urgente, origem, motivo = con.execute(
            "SELECT urgente, urgencia_origem, urgencia_motivo FROM solicitacoes_exame").fetchone()
    assert (urgente, origem, motivo) == (1, "MANUAL", None)  # nenhum texto inventado no motivo


def test_migracao_tira_o_texto_padrao_posto_no_motivo_da_urgencia(tmp_path, monkeypatch):
    """Bancos que já passaram pela conversão perdem o texto "Urgência registrada antes de o SAP exigir
    justificativa."; motivos escritos por alguém ficam."""
    db = tmp_path / "app.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db}")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "20261209_ocorrencias")
    with sqlite3.connect(db) as con:
        colunas = [c[1] for c in con.execute("PRAGMA table_info(solicitacoes_exame)")]
        for n, motivo in ((1, "Urgência registrada antes de o SAP exigir justificativa."), (2, "Cirurgia agendada (fictício)")):
            linha = {
                "identificador_interno": f"HP-000{n}/26", "solicitacao_aghu": str(n), "paciente_codigo_aghu": "1",
                "paciente_nome": "FICTICIO", "tipo_exame": "HP", "etapa_atual": "RECEPCAO", "status": "EM_ANDAMENTO",
                "urgente": 1, "urgencia_origem": "MANUAL", "urgencia_motivo": motivo, "criado_por": "teste",
                "criado_em": "2026-01-01T00:00:00", "atualizado_em": "2026-01-01T00:00:00", "ativo": 1,
            }
            valores = {k: v for k, v in linha.items() if k in colunas}
            con.execute(f"INSERT INTO solicitacoes_exame ({', '.join(valores)}) VALUES ({', '.join('?' * len(valores))})",
                        list(valores.values()))
    command.upgrade(cfg, "head")
    with sqlite3.connect(db) as con:
        motivos = [m for (m,) in con.execute("SELECT urgencia_motivo FROM solicitacoes_exame ORDER BY id")]
    assert motivos == [None, "Cirurgia agendada (fictício)"]


# --------------------------------------------------------------------------- #
# Marcação manual auditada                                                    #
# --------------------------------------------------------------------------- #
def test_so_recepcao_e_preceptoria_marcam_urgencia(api):
    client, db, ids = api
    for headers in (LAB, RES, CHE):
        assert _urgencia(client, ids["800001"], True, headers=headers).status_code == 403
    assert _auditoria(db, "MARCAR_URGENCIA") == []
    assert capacidades_do_perfil("RECEPCAO")["pode_marcar_urgencia"] is True
    assert capacidades_do_perfil("PRECEPTORIA")["pode_marcar_urgencia"] is True
    assert capacidades_do_perfil("CHEFIA")["pode_marcar_urgencia"] is False
    matriz = client.get("/api/permissoes", headers=CHE).json()["matriz"]
    assert matriz["marcar_urgencia"] == ["RECEPCAO", "PRECEPTORIA"]


@pytest.mark.parametrize("corpo", [{"urgente": True}, {"urgente": True, "motivo": ""}, {"urgente": True, "motivo": "   "}])
def test_marcar_urgencia_nao_exige_justificativa(api, corpo):
    """A tela pede só a confirmação: a observação é opcional e a marcação fica auditada mesmo sem ela."""
    client, db, ids = api
    resposta = client.put(f"/api/solicitacoes/{ids['800001']}/urgencia", json=corpo, headers=REC)
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["urgente"] is True
    [log] = _auditoria(db, "MARCAR_URGENCIA")
    assert json.loads(log["dados_novos"])["motivo"] is None


def test_observacao_da_urgencia_tem_limite(api):
    client, _, ids = api
    resposta = client.put(f"/api/solicitacoes/{ids['800001']}/urgencia", json={"urgente": True, "motivo": "x" * 501}, headers=REC)
    assert resposta.status_code in (400, 422)


def test_marcar_e_retirar_urgencia_manual_fica_auditado(api):
    client, db, ids = api
    sid = ids["800001"]
    antes = client.get(f"/api/solicitacoes/{sid}", headers=REC).json()
    assert antes["acoes"]["pode_marcar_urgencia"] is True

    marcada = _urgencia(client, sid, True, "  Cirurgia agendada para amanhã (fictício)  ")
    assert marcada.status_code == 200, marcada.text
    corpo = marcada.json()
    assert corpo["urgente"] is True
    assert corpo["urgencia_origem"] == "MANUAL"
    assert corpo["urgencia_motivo"] == "Cirurgia agendada para amanhã (fictício)"
    assert corpo["urgencia_por"] == "ana.recepcao"
    assert corpo["acoes"] == {**corpo["acoes"], "pode_marcar_urgencia": False, "pode_retirar_urgencia": True}
    assert _urgencia(client, sid, True).status_code == 409  # já está urgente

    [log] = _auditoria(db, "MARCAR_URGENCIA")
    assert log["categoria"] == "NEGOCIO_CLINICO"
    assert log["usuario"] == "ana.recepcao"
    assert log["recurso"] == f"solicitacao:{sid}"
    assert log["ip_origem"]
    assert json.loads(log["dados_anteriores"])["urgente"] is False
    novos = json.loads(log["dados_novos"])
    assert (novos["urgente"], novos["urgencia_origem"]) == (True, "MANUAL")
    assert novos["motivo"] == "Cirurgia agendada para amanhã (fictício)"

    retirada = _urgencia(client, sid, False, "Cirurgia remarcada (fictício)", headers=PAT)
    assert retirada.status_code == 200, retirada.text
    assert (retirada.json()["urgente"], retirada.json()["urgencia_origem"]) == (False, None)
    assert retirada.json()["urgencia_motivo"] == "Cirurgia remarcada (fictício)"
    [log] = _auditoria(db, "RETIRAR_URGENCIA")
    assert log["usuario"] == "dora.pat"
    assert json.loads(log["dados_anteriores"])["urgencia_origem"] == "MANUAL"
    assert json.loads(log["dados_novos"])["urgente"] is False
    assert _urgencia(client, sid, False, headers=PAT).status_code == 409  # já não está urgente

    # A trilha aparece no histórico da solicitação, aberto a todos os perfis.
    historico = client.get("/api/auditoria/historico", params={"recurso": f"solicitacao:{sid}"}, headers=LAB).json()
    assert {"MARCAR_URGENCIA", "RETIRAR_URGENCIA"} <= {e["acao"] for e in historico["itens"]}


def test_solicitacao_inexistente_ou_encerrada_nao_muda_urgencia(api):
    client, db, ids = api
    assert _urgencia(client, 999999, True).status_code == 404
    with sqlite3.connect(db) as con:
        con.execute("UPDATE solicitacoes_exame SET status = 'ARQUIVADO', etapa_atual = 'ARQUIVO' WHERE id = ?", (ids["800006"],))
    resposta = _urgencia(client, ids["800006"], True)
    assert resposta.status_code == 409
    assert _auditoria(db, "MARCAR_URGENCIA") == []


# --------------------------------------------------------------------------- #
# Ordenação e alerta                                                          #
# --------------------------------------------------------------------------- #
def test_nao_retirados_urgentes_no_topo_e_data_da_solicitacao_dentro_da_prioridade(api):
    client, _, _ = api
    corpo = client.get("/api/solicitacoes", params={"situacao": "NAO_RETIRADO"}, headers=REC).json()
    # Urgentes: CO (pedido 14/03) antes da HP urgente do AGHU (15/03).
    # Demais: 10/03, 11/03, 12/03 e, por último, a sem data do pedido (vale a abertura no SAP, hoje).
    assert _numeros(corpo["items"]) == ["800005", "800004", "800002", "800006", "800001", "800003"]
    assert corpo["alerta_urgencia"] == {"urgentes": 2, "mais_antiga_solicitada_em": "2026-03-14"}


def test_marcacao_manual_sobe_para_o_bloco_urgente_na_ordem_da_data(api):
    client, _, ids = api
    assert _urgencia(client, ids["800001"], True).status_code == 200  # pedido 12/03
    corpo = client.get("/api/solicitacoes", params={"situacao": "NAO_RETIRADO"}, headers=REC).json()
    assert _numeros(corpo["items"]) == ["800001", "800005", "800004", "800002", "800006", "800003"]
    assert corpo["alerta_urgencia"] == {"urgentes": 3, "mais_antiga_solicitada_em": "2026-03-12"}


def test_alerta_vale_para_a_fila_toda_mesmo_com_filtro(api):
    client, _, _ = api
    corpo = client.get("/api/solicitacoes", params={"situacao": "NAO_RETIRADO", "tipo_exame": "HP"}, headers=REC).json()
    assert "800005" not in _numeros(corpo["items"])  # o filtro esconde a CO...
    assert corpo["alerta_urgencia"]["urgentes"] == 2  # ...mas o alerta continua contando
    retirados = client.get("/api/solicitacoes", params={"situacao": "RETIRADO"}, headers=REC).json()
    assert retirados.get("alerta_urgencia") is None


def test_fila_da_fase_ordena_pela_data_da_solicitacao_e_nao_pela_entrada_na_fase(api):
    client, _, ids = api
    # Retira na ordem inversa da data do pedido: a entrada na Macroscopia fica ao contrário da solicitação.
    for numero in ("800001", "800006", "800003", "800002", "800004"):
        assert client.post(f"/api/solicitacoes/{ids[numero]}/retirar", json=CREDENCIAL, headers=REC).status_code == 200
    assert _urgencia(client, ids["800003"], True, headers=PAT).status_code == 200  # sem data do pedido

    corpo = client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()
    pendentes = [i for i in corpo["items"] if i["pendente"]]
    # Urgentes: HP do AGHU (15/03) antes da manual sem pedido (abertura no SAP, hoje). Depois: 10/03, 11/03, 12/03.
    assert _numeros(pendentes) == ["800004", "800003", "800002", "800006", "800001"]
    assert pendentes[2]["data_solicitacao"] == pendentes[2]["pedido_aghu_em"] == "2026-03-10"
    assert pendentes[1]["pedido_aghu_em"] is None
    assert pendentes[1]["data_solicitacao"] > "2026-03-15"  # sem pedido: vale a abertura no SAP (agora)
    assert pendentes[1]["urgencia_origem"] == "MANUAL"
    assert corpo["alerta_urgencia"] == {"urgentes": 2, "mais_antiga_solicitada_em": "2026-03-15"}

    vazia = client.get("/api/fases/PROCESSAMENTO/fila", headers=LAB).json()
    assert vazia["alerta_urgencia"] == {"urgentes": 0, "mais_antiga_solicitada_em": None}


def test_fila_de_revisao_ordena_pela_data_da_solicitacao_e_nao_pelo_ultimo_salvamento(api):
    client, db, ids = api
    # Rascunhos salvos na ordem inversa da data do pedido; o 800001 fica na Macroscopia (fase sem pré-laudo).
    rascunhos = [("800001", "MACROSCOPIA", "{}"), ("800006", "MICROSCOPIA", '{"pre_laudo": "Texto fictício"}'),
                 ("800002", "MICROSCOPIA", "{}"), ("800004", "REVISAO", "{}")]
    with sqlite3.connect(db) as con:
        for minuto, (numero, etapa, dados) in enumerate(rascunhos):
            con.execute("UPDATE solicitacoes_exame SET etapa_atual = ? WHERE id = ?", (etapa, ids[numero]))
            con.execute("INSERT INTO solicitacao_fases (solicitacao_id, etapa, dados, situacao, salvo_por, salvo_em) "
                        "VALUES (?, ?, ?, 'RASCUNHO', 'caio.res', ?)", (ids[numero], etapa, dados, f"2026-03-20T10:0{minuto}:00"))

    itens = client.get("/api/laudos/revisoes", headers=PAT).json()
    # Urgente (AGHU, 15/03) no topo; depois 10/03 e 11/03, mesmo o 11/03 tendo sido salvo antes.
    assert _numeros(itens) == ["800004", "800002", "800006"]
    assert [i["situacao_revisao"] for i in itens] == ["RASCUNHO", "RASCUNHO", "EM_REVISAO"]
    assert itens[1]["pedido_aghu_em"] == "2026-03-10"


def test_formulario_da_fase_traz_urgencia_e_acoes_do_perfil(api):
    client, _, ids = api
    assert client.post(f"/api/solicitacoes/{ids['800001']}/retirar", json=CREDENCIAL, headers=REC).status_code == 200
    form_pat = client.get(f"/api/fases/MACROSCOPIA/solicitacoes/{ids['800001']}", headers=PAT).json()["solicitacao"]
    assert (form_pat["urgente"], form_pat["pode_marcar_urgencia"], form_pat["pedido_aghu_em"]) == (False, True, "2026-03-12")
    form_res = client.get(f"/api/fases/MACROSCOPIA/solicitacoes/{ids['800001']}", headers=RES).json()["solicitacao"]
    assert form_res["pode_marcar_urgencia"] is False


def test_migracao_corrige_congelacao_sem_urgencia_e_registra_a_origem(tmp_path, monkeypatch):
    db = tmp_path / "migracao.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db}")
    config = Config("alembic.ini")
    command.upgrade(config, "20261130_entrada_codigo")
    agora = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db) as con:
        for i, (tipo, urgente) in enumerate((("CO", 0), ("HP", 1), ("HP", 0)), start=1):
            con.execute(
                "INSERT INTO solicitacoes_exame (identificador_interno, solicitacao_aghu, paciente_codigo_aghu, paciente_nome,"
                " tipo_exame, etapa_atual, status, urgente, criado_por, criado_em, atualizado_em, ativo)"
                " VALUES (?, ?, '1', 'x', ?, 'RECEPCAO', 'EM_ANDAMENTO', ?, 'teste', ?, ?, 1)",
                (f"{tipo}-000{i}/26", str(i), tipo, urgente, agora, agora),
            )
    command.upgrade(config, "head")
    with sqlite3.connect(db) as con:
        linhas = con.execute("SELECT tipo_exame, urgente, urgencia_origem FROM solicitacoes_exame ORDER BY id").fetchall()
    # A urgente antiga recebe a origem AGHU em 20261202 e vira marcação do SAP em 20261209 (o AGHU não informa urgência).
    assert linhas == [("CO", 1, "TIPO_EXAME"), ("HP", 1, "MANUAL"), ("HP", 0, None)]
