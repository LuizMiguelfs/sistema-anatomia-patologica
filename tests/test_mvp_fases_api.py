"""MVP pela API (SQLite migrado + AGHU simulado): Solicitações de Exames e fases do setor."""
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.auth.auth import auth_handler
from src.controllers import solicitacao_controller
from src.dependencies import get_aghu_solicitacao_provider
from src.main import app
from src.providers.interfaces.aghu_solicitacao_provider_interface import AghuSolicitacaoProviderInterface

SOLICITACOES = {
    "101": {"tipo_exame": "HP", "prontuario_aghu": "11110001", "paciente_nome": "PACIENTE FICTICIO UM",
            "origem": "Ambulatório", "unidade": "GINECOLOGIA (AMBULATÓRIO)\u200b", "especialidade": " GINECOLOGIA "},
    "102": {"tipo_exame": "CO", "prontuario_aghu": "11110002", "paciente_nome": "PACIENTE FICTICIO DOIS"},
    "103": {"tipo_exame": "HP", "prontuario_aghu": "11110003", "paciente_nome": "PACIENTE FICTICIO TRES"},
}

CASSETES_DUAS_AMOSTRAS = [
    {"identificacao": "A1", "descricao": "Fragmento A", "fragmentos": 1, "fragmentos_varios": False},
    {"identificacao": "B1", "descricao": "Fragmento B", "fragmentos": 1, "fragmentos_varios": False},
]


class AghuFalso(AghuSolicitacaoProviderInterface):
    """AGHU simulado com três solicitações (HP, CO e HP)."""

    async def buscar_solicitacao(self, solicitacao_aghu: str) -> Optional[Dict[str, Any]]:
        """Cabeçalho da solicitação fictícia."""
        dados = SOLICITACOES.get(solicitacao_aghu)
        return {"solicitacao_aghu": int(solicitacao_aghu), "paciente_codigo_aghu": 1, **dados} if dados else None

    async def listar_amostras(self, solicitacao_aghu: str) -> List[Dict[str, Any]]:
        """Duas amostras."""
        return [{"amostra_aghu": 1, "descricao": "Biópsia A"}, {"amostra_aghu": 2, "descricao": "Biópsia B"}]


def _h(username: str, role: str) -> Dict[str, str]:
    """Cabeçalho com token de acesso."""
    token = auth_handler.create_access_token({"username": username, "role": role, "groups": ["Users"]})
    return {"Authorization": f"Bearer {token}"}


REC = _h("ana.recepcao", "RECEPCAO")
LAB = _h("bia.lab", "LABORATORIO")
RES = _h("caio.res", "RESIDENTE")
PAT = _h("dora.pat", "PRECEPTORIA")
CHE = _h("eva.chefia", "CHEFIA")


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Banco migrado, um usuário por perfil, AGHU simulado e três solicitações recebidas."""
    db = tmp_path / "app.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db}")
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(solicitacao_controller, "_ano_local", lambda: 2026)
    app.dependency_overrides[get_aghu_solicitacao_provider] = lambda: AghuFalso()
    try:
        with TestClient(app) as client:
            with sqlite3.connect(db) as conn:
                for user, role in (("ana.recepcao", "RECEPCAO"), ("bia.lab", "LABORATORIO"), ("caio.res", "RESIDENTE"),
                                   ("dora.pat", "PRECEPTORIA"), ("eva.chefia", "CHEFIA")):
                    conn.execute("INSERT INTO authorized_users (username, role, active, created_at) VALUES (?, ?, 1, ?)",
                                 (user, role, datetime.now(timezone.utc).isoformat()))
            ids = {}
            for numero in ("101", "102", "103"):
                r = client.post("/api/solicitacoes", json={"solicitacao_aghu": numero}, headers=REC)
                assert r.status_code == 201, r.text
                ids[numero] = r.json()["id"]
            yield client, db, ids
    finally:
        app.dependency_overrides.pop(get_aghu_solicitacao_provider, None)


def _nao_retirados(client, **params):
    """Lista "Não retirados"."""
    r = client.get("/api/solicitacoes", params={"situacao": "NAO_RETIRADO", **params}, headers=REC)
    assert r.status_code == 200, r.text
    return r.json()


def test_nao_retirados_urgencia_no_topo_e_colunas(api):
    client, _, _ = api
    corpo = _nao_retirados(client)
    assert [i["solicitacao_aghu"] for i in corpo["items"]] == ["102", "101", "103"]  # CO urgente primeiro
    primeiro = corpo["items"][0]
    assert primeiro["urgente"] is True and primeiro["identificador_interno"] == "CO-0001/26"
    assert primeiro["prontuario_aghu"] == "11110002" and primeiro["qtd_amostras"] == 2
    assert "Biópsia A" in primeiro["descricao_amostras"]


def test_busca_pelos_tres_codigos_e_filtro_por_tipo(api):
    client, _, _ = api
    assert _nao_retirados(client, busca="11110001")["items"][0]["solicitacao_aghu"] == "101"  # prontuário
    assert _nao_retirados(client, busca="103")["items"][0]["solicitacao_aghu"] == "103"  # código AGHU
    assert _nao_retirados(client, busca="hp-0002/26")["items"][0]["solicitacao_aghu"] == "103"  # código interno
    assert _nao_retirados(client, tipo_exame="CO")["total"] == 1
    assert client.get("/api/solicitacoes", params={"de": "11/11/2026"}, headers=REC).status_code == 422


def test_retirar_so_recepcao_e_desfazer(api):
    client, _, ids = api
    assert client.post(f"/api/solicitacoes/{ids['101']}/retirar", json={"username": "bia.lab", "password": "admin"}, headers=LAB).status_code == 403
    r = client.post(f"/api/solicitacoes/{ids['101']}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    assert r.status_code == 200 and r.json()["etapa_atual"] == "MACROSCOPIA"
    assert client.post(f"/api/solicitacoes/{ids['101']}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC).status_code == 409

    retirados = client.get("/api/solicitacoes", params={"situacao": "RETIRADO"}, headers=REC).json()
    assert [i["solicitacao_aghu"] for i in retirados["items"]] == ["101"]
    assert retirados["items"][0]["retirado_por"] == "ana.recepcao"
    assert _nao_retirados(client)["total"] == 2

    r = client.post(f"/api/solicitacoes/{ids['101']}/desfazer-retirada", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    assert r.status_code == 200 and r.json()["etapa_atual"] == "RECEPCAO"
    assert _nao_retirados(client)["total"] == 3

    # Depois que a fase seguinte salva algo, não dá mais para desfazer.
    client.post(f"/api/solicitacoes/{ids['101']}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    client.put(f"/api/fases/MACROSCOPIA/solicitacoes/{ids['101']}", json={"dados": {"observacoes": "rascunho"}}, headers=RES)
    assert client.post(f"/api/solicitacoes/{ids['101']}/desfazer-retirada", json={"username": "ana.recepcao", "password": "admin"}, headers=REC).status_code == 409


def test_fila_mostra_so_a_fase_atual(api):
    client, _, ids = api
    client.post(f"/api/solicitacoes/{ids['101']}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    client.post(f"/api/solicitacoes/{ids['102']}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    macro = client.get("/api/fases/MACROSCOPIA/fila", headers=CHE).json()
    assert [i["solicitacao_aghu"] for i in macro["items"]] == ["101"]
    assert client.get("/api/fases/MICROSCOPIA/fila", headers=CHE).json()["total"] == 0
    assert client.get("/api/fases/CONGELACAO/fila", headers=CHE).json()["items"][0]["urgente"] is True
    assert client.get("/api/fases/INEXISTENTE/fila", headers=CHE).status_code == 404


def test_salvar_concluir_obrigatorios_e_perfis(api):
    client, db, ids = api
    solicitacao = ids["101"]
    client.post(f"/api/solicitacoes/{solicitacao}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    url = f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}"

    assert client.put(url, json={"dados": {"observacoes": "rascunho"}}, headers=REC).status_code == 403
    assert client.put(url, json={"dados": {"campo_que_nao_existe": "x"}}, headers=RES).status_code == 422
    r = client.put(url, json={"dados": {"observacoes": "rascunho"}}, headers=RES)  # Salvar sem obrigatórios
    assert r.status_code == 200 and r.json()["situacao"] == "RASCUNHO" and r.json()["pendente"] is True

    r = client.post(f"{url}/concluir", json={"dados": {}}, headers=RES)
    assert r.status_code == 422 and "Cassetes" in r.json()["detail"]

    completo = {"descricao_macroscopica": "Fragmento", "cassetes": CASSETES_DUAS_AMOSTRAS}
    r = client.post(f"{url}/concluir", json={"dados": completo}, headers=RES)
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "CONCLUIDA" and r.json()["dados"]["observacoes"] == "rascunho"
    assert r.json()["solicitacao"]["etapa_atual"] == "PROCESSAMENTO"

    # Concluída continua na mesma fila (não pendente) e ainda pode ser editada.
    fila = client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()["items"]
    assert fila[0]["pendente"] is False and fila[0]["editavel_ate"]
    r = client.put(url, json={"dados": {"observacoes": "corrigido"}}, headers=RES)
    assert r.status_code == 200 and r.json()["situacao"] == "CONCLUIDA"
    assert client.put(url, json={"dados": {"descricao_macroscopica": ""}}, headers=RES).status_code == 422  # não esvazia
    assert client.get("/api/fases/PROCESSAMENTO/fila", headers=LAB).json()["items"][0]["solicitacao_aghu"] == "101"

    # Passados 6 dias, sai da fila e não aceita mais edição.
    antigo = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE solicitacao_fases SET concluido_em = ? WHERE solicitacao_id = ?", (antigo, solicitacao))
    assert client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()["total"] == 0
    assert client.put(url, json={"dados": {"observacoes": "tarde"}}, headers=RES).status_code == 409

    with sqlite3.connect(db) as conn:
        acoes = [r[0] for r in conn.execute("SELECT acao FROM audit_logs WHERE recurso = ?", (f"solicitacao:{solicitacao}",))]
    assert "SALVAR_MACROSCOPIA" in acoes and "CONCLUIR_MACROSCOPIA" in acoes and "EDITAR_CONCLUIDA_MACROSCOPIA" in acoes


def test_descricao_macroscopica_em_cards_por_amostra_com_mascara(api):
    client, _, ids = api
    sid = ids["101"]
    client.post(f"/api/solicitacoes/{sid}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    url = f"/api/fases/MACROSCOPIA/solicitacoes/{sid}"
    form = client.get(url, headers=RES).json()
    campo = next(c for c in form["campos"] if c["nome"] == "descricao_macroscopica")
    assert campo["tipo"] == "descricao_amostras" and {m["codigo"] for m in campo["mascaras"]} >= {"BIOPSIA", "PECA", "LIVRE"}
    cards = form["dados"]["descricao_macroscopica"]
    assert [c["amostra_aghu"] for c in cards] == ["1", "2"]  # um por amostra, antes de qualquer digitação

    vazio = {"descricao_macroscopica": cards, "cassetes": CASSETES_DUAS_AMOSTRAS}
    r = client.post(f"{url}/concluir", json={"dados": vazio}, headers=RES)
    assert r.status_code == 422 and "descreva pelo menos uma amostra" in r.json()["detail"]
    cards[0]["mascara"] = "LIVRE"
    cards[0]["valores"] = {"texto": "Fragmentos irregulares, pardacentos."}
    r = client.post(f"{url}/concluir", json={"dados": {**vazio, "descricao_macroscopica": cards}}, headers=RES)
    assert r.status_code == 200, r.text


def test_tecnico_faz_a_macro_e_o_processamento_herda_os_cassetes(api):
    """Macro com letras A, B, C na solicitação; o processamento sugere uma lâmina HE por cassete, acrescenta
    as especiais com "Gerar nova lâmina" e só conclui com lâmina em todo cassete."""
    client, _, ids = api
    solicitacao = ids["101"]
    client.post(f"/api/solicitacoes/{solicitacao}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    cassetes = [  # cadastrados fora de ordem: o sistema agrupa pela amostra e dá as letras
        {"amostra_aghu": "2", "descricao": "Linfonodo", "fragmentos": 3, "fragmentos_varios": False},
        {"amostra_aghu": "1", "descricao": "Base direita", "fragmentos": None, "fragmentos_varios": True},
    ]
    r = client.post(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}/concluir", headers=LAB, json={"dados": {
        "descricao_macroscopica": "F", "cassetes": cassetes}})
    assert r.status_code == 200, r.text  # o técnico (Laboratório) também faz a macro
    assert [(c["identificacao"], c["amostra_aghu"]) for c in r.json()["dados"]["cassetes"]] == [("A", "1"), ("B", "2")]

    url = f"/api/fases/PROCESSAMENTO/solicitacoes/{solicitacao}"
    form = client.get(url, headers=LAB).json()
    assert [c["identificacao"] for c in form["cassetes_macro"]] == ["A", "B"]
    assert [(l["identificacao"], l["coloracao"]) for l in form["dados"]["laminas"]] == [("A-1", "HE"), ("B-1", "HE")]
    so_a = {"laminas": [{"cassete": "A", "coloracao": "HE"}]}
    r = client.post(f"{url}/concluir", json={"dados": so_a}, headers=LAB)
    assert r.status_code == 422 and "Cassete sem lâmina: B." in r.json()["detail"]
    nova = [*form["dados"]["laminas"], {"cassete": "A", "coloracao": "GI"}, {"cassete": "B", "coloracao": "PAS"}]  # "Gerar nova lâmina"
    r = client.post(f"{url}/concluir", json={"dados": {"laminas": nova}}, headers=LAB)
    assert r.status_code == 200, r.text
    assert [l["identificacao"] for l in r.json()["dados"]["laminas"]] == ["A-1", "A-2", "B-1", "B-2"]


def test_microscopia_residente_preenche_e_patologista_conclui(api):
    client, _, ids = api
    solicitacao = ids["101"]
    client.post(f"/api/solicitacoes/{solicitacao}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    client.post(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}/concluir", headers=RES, json={"dados": {
        "descricao_macroscopica": "F", "cassetes": CASSETES_DUAS_AMOSTRAS}})
    client.post(f"/api/fases/PROCESSAMENTO/solicitacoes/{solicitacao}/concluir", headers=LAB, json={"dados": {
        "laminas": [{"cassete": "A", "coloracao": "HE"}, {"cassete": "B", "coloracao": "HE"}]}})
    url = f"/api/fases/MICROSCOPIA/solicitacoes/{solicitacao}"

    r = client.put(url, json={"dados": {"pre_laudo": "Pré-laudo", "diagnostico": "tentativa do residente"}}, headers=RES)
    assert r.status_code == 200 and r.json()["dados"]["diagnostico"] is None  # campo só do patologista
    assert r.json()["pode_concluir"] is False
    assert client.post(f"{url}/concluir", json={"dados": {}}, headers=RES).status_code == 403

    visao_pat = client.get(url, headers=PAT).json()
    assert visao_pat["pode_concluir"] is True
    assert next(c for c in visao_pat["campos"] if c["nome"] == "diagnostico")["editavel"] is True

    r = client.post(f"{url}/concluir", json={"dados": {"diagnostico": "Diagnóstico final"}}, headers=PAT)
    assert r.status_code == 200 and r.json()["solicitacao"]["etapa_atual"] == "AGUARDANDO_LIBERACAO"


def _ate_microscopia(client, solicitacao):
    """Retira e conclui Macroscopia e Processamento: a solicitação chega à Microscopia."""
    client.post(f"/api/solicitacoes/{solicitacao}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    client.post(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}/concluir", headers=RES, json={"dados": {
        "descricao_macroscopica": "F", "cassetes": CASSETES_DUAS_AMOSTRAS}})
    client.post(f"/api/fases/PROCESSAMENTO/solicitacoes/{solicitacao}/concluir", headers=LAB, json={"dados": {
        "laminas": [{"cassete": "A", "coloracao": "HE"}, {"cassete": "B", "coloracao": "HE"}]}})


def test_ihq_pedida_na_microscopia_corre_em_paralelo(api):
    client, _, ids = api
    solicitacao = ids["103"]
    _ate_microscopia(client, solicitacao)
    r = client.post(f"/api/solicitacoes/{solicitacao}/encaminhar", json={"destino": "IHQ", "motivo": "painel"}, headers=PAT)
    assert r.status_code == 200, r.text
    assert r.json()["etapa_atual"] == "MICROSCOPIA" and r.json()["ihq_em_andamento"] is True
    assert "IHQ" not in r.json()["acoes"]["destinos_encaminhamento"]  # não pede duas vezes
    assert client.post(f"/api/solicitacoes/{solicitacao}/encaminhar", json={"destino": "IHQ", "motivo": "x"}, headers=PAT).status_code == 409

    # Nas duas filas ao mesmo tempo.
    def pendentes(etapa):
        return [i["solicitacao_aghu"] for i in client.get(f"/api/fases/{etapa}/fila", headers=RES).json()["items"] if i["pendente"]]
    assert pendentes("IHQ") == ["103"] and "103" in pendentes("MICROSCOPIA")
    filas = {f["etapa"]: f for f in client.get("/api/dashboard/resumo", headers=PAT).json()["filas"]["fases"]}
    assert filas["IHQ"]["pendentes"] == 1 and filas["MICROSCOPIA"]["pendentes"] == 1

    # A Microscopia avisa que há IHQ em andamento (a tela confirma antes de concluir).
    assert client.get(f"/api/fases/MICROSCOPIA/solicitacoes/{solicitacao}", headers=PAT).json()["ihq_em_andamento"] is True

    # Laboratório não preenche mais a IHQ; residente e patologista sim.
    dados_ihq = {"marcadores": "CK7, CK20", "qtd_laminas": 2, "resultado": "Laudo da IHQ"}
    assert client.post(f"/api/fases/IHQ/solicitacoes/{solicitacao}/concluir", headers=LAB, json={"dados": dados_ihq}).status_code == 403
    r = client.get(f"/api/fases/IHQ/solicitacoes/{solicitacao}", headers=RES).json()
    assert r["pendente"] and r["pode_salvar"] and r["pode_concluir"]
    r = client.post(f"/api/fases/IHQ/solicitacoes/{solicitacao}/concluir", headers=RES, json={"dados": dados_ihq})
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "CONCLUIDA" and r.json()["solicitacao"]["etapa_atual"] == "MICROSCOPIA"
    assert pendentes("IHQ") == [] and "103" in pendentes("MICROSCOPIA")
    assert client.get(f"/api/fases/MICROSCOPIA/solicitacoes/{solicitacao}", headers=PAT).json()["ihq_em_andamento"] is False
    tipos = [m["tipo"] for m in client.get(f"/api/solicitacoes/{solicitacao}/historico", headers=CHE).json()]
    assert "PEDIDO_IHQ" in tipos and "CONCLUSAO_IHQ" in tipos


def test_microscopia_conclui_com_ihq_em_andamento(api):
    """Sem bloqueio no servidor: a confirmação fica na tela."""
    client, _, ids = api
    solicitacao = ids["103"]
    _ate_microscopia(client, solicitacao)
    client.post(f"/api/solicitacoes/{solicitacao}/encaminhar", json={"destino": "IHQ", "motivo": "painel"}, headers=PAT)
    r = client.post(f"/api/fases/MICROSCOPIA/solicitacoes/{solicitacao}/concluir", headers=PAT,
                    json={"dados": {"pre_laudo": "P", "diagnostico": "D"}})
    assert r.status_code == 200, r.text
    assert r.json()["solicitacao"]["etapa_atual"] == "AGUARDANDO_LIBERACAO"
    # A IHQ continua aberta na fila dela até ser concluída.
    assert client.get(f"/api/fases/IHQ/solicitacoes/{solicitacao}", headers=RES).json()["pendente"] is True


def test_linha_do_tempo_segue_o_tipo_e_inclui_a_ihq(api):
    client, _, ids = api
    hp, co = ids["103"], ids["102"]
    r = client.get(f"/api/solicitacoes/{hp}/linha-do-tempo", headers=CHE)
    assert r.status_code == 200, r.text
    assert [(e["etapa"], e["estado"]) for e in r.json()["etapas"]] == [
        ("MACROSCOPIA", "FUTURA"), ("PROCESSAMENTO", "FUTURA"), ("MICROSCOPIA", "FUTURA")]
    assert r.json()["solicitacao"]["paciente_nome"] == "PACIENTE FICTICIO TRES"

    _ate_microscopia(client, hp)
    client.post(f"/api/solicitacoes/{hp}/encaminhar", json={"destino": "IHQ", "motivo": "painel"}, headers=PAT)
    etapas = client.get(f"/api/solicitacoes/{hp}/linha-do-tempo", headers=REC).json()["etapas"]
    assert [(e["etapa"], e["estado"]) for e in etapas] == [
        ("MACROSCOPIA", "CONCLUIDA"), ("PROCESSAMENTO", "CONCLUIDA"), ("MICROSCOPIA", "ATUAL"), ("IHQ", "EM_ANDAMENTO")]
    assert etapas[0]["concluido_por"] == "caio.res" and etapas[3]["paralela"] is True

    # Congelação: uma etapa só.
    assert [e["etapa"] for e in client.get(f"/api/solicitacoes/{co}/linha-do-tempo", headers=REC).json()["etapas"]] == ["CONGELACAO"]
    assert client.get("/api/solicitacoes/999999/linha-do-tempo", headers=REC).status_code == 404
    assert client.get(f"/api/solicitacoes/{hp}/linha-do-tempo").status_code == 401


def test_definicoes_dos_formularios(api):
    client, _, _ = api
    fases = client.get("/api/fases", headers=CHE).json()
    assert [f["etapa"] for f in fases] == ["MACROSCOPIA", "CONGELACAO", "PROCESSAMENTO", "IHQ", "MICROSCOPIA", "REVISAO"]
    assert fases[0]["dias_edicao_apos_conclusao"] == 6
    assert client.get("/api/fases").status_code == 401  # Default-Private


def test_historico_da_solicitacao_para_todos_os_perfis(api):
    """T2.1: a linha do tempo (trilha NEGOCIO_CLINICO) mostra entrada, retirada, rascunho e
    conclusão, para qualquer perfil, sem IP de origem."""
    client, _, ids = api
    solicitacao = ids["101"]
    assert client.post(f"/api/solicitacoes/{solicitacao}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC).status_code == 200
    rascunho = {"dados": {"descricao_macroscopica": "Fragmento fictício"}}
    assert client.put(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}", json=rascunho, headers=RES).status_code == 200
    form = client.get(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}", headers=RES).json()
    completo = {c["nome"]: (1 if c["tipo"] == "numero" else True if c["tipo"] == "sim_nao"
                            else (c.get("opcoes") or ["x"])[0] if c["tipo"] == "opcao"
                            else CASSETES_DUAS_AMOSTRAS if c["tipo"] == "cassetes"
                            else [{"cassete": "A", "coloracao": "HE"}, {"cassete": "B", "coloracao": "HE"}] if c["tipo"] == "laminas" else "Texto fictício")
                for c in form["campos"]}
    r = client.post(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}/concluir", json={"dados": completo}, headers=RES)
    assert r.status_code == 200, r.text

    for cabecalho in (REC, LAB, RES, PAT, CHE):
        h = client.get("/api/auditoria/historico", params={"recurso": f"solicitacao:{solicitacao}"}, headers=cabecalho)
        assert h.status_code == 200, h.text
        itens = h.json()["itens"]
        # A API devolve do mais recente para o mais antigo.
        assert [i["acao"] for i in reversed(itens)] == [
            "ABRIR_SOLICITACAO", "MARCAR_RETIRADO", "SALVAR_MACROSCOPIA", "CONCLUIR_MACROSCOPIA",
        ]
        assert [i["usuario"] for i in reversed(itens)] == ["ana.recepcao", "ana.recepcao", "caio.res", "caio.res"]
        assert all("ip_origem" not in i for i in itens)
    assert client.get("/api/auditoria/historico", params={"recurso": f"solicitacao:{solicitacao}"}).status_code == 401


def test_historico_le_os_registros_antigos_com_recurso_caso(api):
    """T4.1: a trilha é imutável; registros gravados antes da renomeação ("caso:<id>", ABRIR_CASO)
    continuam aparecendo no histórico da solicitação, junto com os novos ("solicitacao:<id>")."""
    client, db, ids = api
    sid = ids["103"]
    with sqlite3.connect(db) as conn:
        conn.execute(
            "INSERT INTO audit_logs (created_at, usuario, categoria, acao, recurso) VALUES (?, ?, ?, ?, ?)",
            ("2026-01-01 10:00:00", "registro.antigo", "NEGOCIO_CLINICO", "ABRIR_CASO", f"caso:{sid}"),
        )
        conn.execute(  # de outra solicitação: não pode aparecer
            "INSERT INTO audit_logs (created_at, usuario, categoria, acao, recurso) VALUES (?, ?, ?, ?, ?)",
            ("2026-01-01 10:00:00", "registro.antigo", "NEGOCIO_CLINICO", "ABRIR_CASO", f"caso:{sid}0"),
        )
    h = client.get("/api/auditoria/historico", params={"recurso": f"solicitacao:{sid}"}, headers=CHE).json()
    assert h["total"] == 2
    assert [(i["acao"], i["recurso"]) for i in h["itens"]] == [
        ("ABRIR_SOLICITACAO", f"solicitacao:{sid}"), ("ABRIR_CASO", f"caso:{sid}"),
    ]


def test_recurso_legado():
    from src.controllers.auditoria_controller import recurso_legado
    assert recurso_legado("solicitacao:12") == "caso:12"
    assert recurso_legado("paciente:12") is None
    assert recurso_legado("solicitacao:") is None


def test_concluir_sem_obrigatorios_nao_avanca(api):
    """T4.2 / RN-03: sem os obrigatórios, a fase não conclui e a solicitação fica onde está."""
    client, _, ids = api
    sid = ids["101"]
    assert client.post(f"/api/solicitacoes/{sid}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC).status_code == 200
    r = client.post(f"/api/fases/MACROSCOPIA/solicitacoes/{sid}/concluir",
                    json={"dados": {"observacoes": "Só observações"}}, headers=RES)
    assert r.status_code == 422 and "Preencha os campos obrigatórios" in r.json()["detail"]
    detalhe = client.get(f"/api/solicitacoes/{sid}", headers=RES).json()
    assert detalhe["etapa_atual"] == "MACROSCOPIA"
    assert client.post(f"/api/solicitacoes/{sid}/concluir-etapa", headers=RES).status_code in (404, 405)

def test_localizacao_e_atribuicao_macro(api):
    """Os três códigos encontram o material, o retirante e o residente atribuído."""
    client, _, ids = api
    url = f"/api/fases/MACROSCOPIA/solicitacoes/{ids['101']}/responsavel"
    assert client.put(url, json={"login": "caio.res"}, headers=RES).status_code == 409
    credencial = {"username": "ana.recepcao", "password": "admin"}
    assert client.post(f"/api/solicitacoes/{ids['101']}/retirar", json=credencial, headers=REC).is_success
    assert client.put(url, json={"login": "caio.res"}, headers=REC).status_code == 403
    assert client.put(url, json={"login": "ana.recepcao"}, headers=RES).status_code == 409
    assert client.put(url, json={"login": "caio.res"}, headers=RES).is_success
    for codigo in ("101", "hp-0001/26", "11110001"):
        item, = client.get("/api/solicitacoes", params={"situacao": "TODAS", "busca": codigo}, headers=LAB).json()["items"]
        assert (item["responsavel"], item["retirado_por"]) == ("caio.res", "ana.recepcao")
        assert item["etapa_atual"] == "MACROSCOPIA" and "Biópsia A" in item["descricao_amostras"]
    for login, total in (("caio.res", 1), ("outro", 0)):
        assert client.get("/api/fases/MACROSCOPIA/fila", params={"responsavel": login}, headers=RES).json()["total"] == total
    assert client.get("/api/fases/MACROSCOPIA/fila", headers=REC).status_code == 403  # fila de outra parte do setor


def test_responsaveis_da_macroscopia_sao_os_usuarios_ativos_que_editam_a_fase(api):
    """A caixa de responsável da Macroscopia lista quem trabalha na fase (residentes e técnicos ativos)."""
    client, db, _ = api
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO authorized_users (username, nome, role, active, created_at) "
                     "VALUES ('zeca.res', 'Zeca Residente Fictício', 'RESIDENTE', 1, '2026-12-01')")
        conn.execute("INSERT INTO authorized_users (username, role, active, created_at) "
                     "VALUES ('ex.res', 'RESIDENTE', 0, '2026-12-01')")
    lista = client.get("/api/fases/MACROSCOPIA/responsaveis", headers=RES)
    assert lista.status_code == 200, lista.text
    logins = [p["login"] for p in lista.json()]
    assert "zeca.res" in logins and "caio.res" in logins and "ex.res" not in logins
    assert {p["perfil"] for p in lista.json()} == {"RESIDENTE", "LABORATORIO"}
    assert next(p for p in lista.json() if p["login"] == "zeca.res")["nome"] == "Zeca Residente Fictício"
    assert client.get("/api/fases/MACROSCOPIA/responsaveis", headers=REC).status_code == 403


def test_nomes_para_mostrar_responsaveis_pelo_nome(api):
    """Qualquer perfil logado recebe login -> nome (sem nome cadastrado, fica o login)."""
    client, db, _ = api
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO authorized_users (username, nome, role, active, created_at) "
                     "VALUES ('zeca.res', 'Zeca Residente Fictício', 'RESIDENTE', 0, '2026-12-01')")
    nomes = client.get("/api/permissoes/nomes", headers=LAB).json()
    assert nomes["zeca.res"] == "Zeca Residente Fictício"  # inativo também (registros antigos)
    assert nomes["bia.lab"] == "bia.lab"
    assert client.get("/api/permissoes/nomes").status_code == 401


def test_distribuir_igualmente_os_pendentes_sem_responsavel_da_macroscopia(api):
    """Cada exame (urgentes e mais antigos primeiro) vai para quem está com menos pendentes;
    quem já está com um residente não muda de mão."""
    client, db, ids = api
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO authorized_users (username, nome, role, active, created_at) "
                     "VALUES ('zeca.res', 'Zeca', 'RESIDENTE', 1, '2026-12-01')")
    credencial = {"username": "ana.recepcao", "password": "admin"}
    for numero in ("101", "103"):  # HP: vão para a Macroscopia com quem retirou
        assert client.post(f"/api/solicitacoes/{ids[numero]}/retirar", json=credencial, headers=REC).is_success
    url = "/api/fases/MACROSCOPIA/distribuicao"
    assert client.post(url, json={}, headers=REC).status_code == 403
    assert client.post(url, json={"logins": ["ana.recepcao"]}, headers=RES).status_code == 422
    assert client.post(url, json={"logins": []}, headers=RES).status_code == 422
    assert client.post("/api/fases/CONGELACAO/distribuicao", json={}, headers=RES).status_code == 404

    # O 101 já está com o caio: o 103 vai para o zeca, que está sem nenhum.
    assert client.put(f"/api/fases/MACROSCOPIA/solicitacoes/{ids['101']}/responsavel",
                      json={"login": "caio.res"}, headers=RES).is_success
    dupla = {"logins": ["caio.res", "zeca.res"]}  # a bia (técnica) fica fora desta divisão
    previa = client.post(url, json={**dupla, "simular": True}, headers=RES).json()
    r = client.post(url, json=dupla, headers=RES)
    assert r.status_code == 200, r.text
    assert r.json() == previa  # a prévia mostra exatamente o que acontece
    assert r.json()["distribuidos"] == 1
    por = {p["login"]: p for p in r.json()["por_responsavel"]}
    assert (por["zeca.res"]["recebidos"], por["zeca.res"]["pendentes"]) == (1, 1)
    assert (por["caio.res"]["recebidos"], por["caio.res"]["pendentes"]) == (0, 1)
    fila = {i["id"]: i["responsavel"] for i in client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()["items"]}
    assert fila[ids["101"]] == "caio.res" and fila[ids["103"]] == "zeca.res"
    assert client.post(url, json={}, headers=RES).json()["distribuidos"] == 0  # nada sem responsável
    assert "bia.lab" in {p["login"] for p in client.post(url, json={"simular": True}, headers=RES).json()["por_responsavel"]}

    with sqlite3.connect(db) as conn:
        novos = conn.execute("SELECT dados_novos FROM audit_logs WHERE acao = 'ATRIBUIR_MACRO' "
                             "AND recurso = ?", (f"solicitacao:{ids['103']}",)).fetchall()
    assert len(novos) == 1 and '"distribuicao": true' in novos[0][0]


def test_posse_confirmada_na_fase(api):
    """A retirada identifica o portador, que pode passar o exame ao profissional da fase."""
    client, _, ids = api
    exame_id = ids["102"]
    consulta = {"situacao": "TODAS", "busca": "102"}
    assert client.get("/api/solicitacoes", params=consulta, headers=LAB).json()["items"][0]["responsavel"] == "ana.recepcao"
    credencial = {"username": "ana.recepcao", "password": "admin"}
    assert client.post(f"/api/solicitacoes/{exame_id}/retirar", headers=LAB, json=credencial).is_success
    url = f"/api/fases/CONGELACAO/solicitacoes/{exame_id}/responsavel"
    assert client.put(url, headers=RES, json={"login": "dora.pat"}).status_code == 403
    assert client.put(url, headers=RES, json={"login": "caio.res"}).is_success
    exame = client.get("/api/solicitacoes", params=consulta, headers=LAB).json()["items"][0]
    assert exame["responsavel"] == "caio.res" and exame["retirado_por"] == "ana.recepcao"


def test_localizar_por_amostra_etapa_e_status(api):
    """A busca combina material e filtros e mantém o total coerente com a lista."""
    client, _, ids = api
    filtros = {"situacao": "TODAS", "etapa": "recepcao", "status": "em_andamento"}
    for codigo in ("hp-0001/26-a2", "101-2"):
        resposta = client.get("/api/solicitacoes", params={**filtros, "busca": codigo}, headers=LAB).json()
        assert resposta["total"] == 1
        assert resposta["items"][0]["id"] == ids["101"]
    for outros in ({"status": "cancelada"}, {"etapa": "macroscopia"}, {"busca": "101-99"}):
        resposta = client.get("/api/solicitacoes", params={**filtros, "busca": "101-2", **outros}, headers=LAB).json()
        assert resposta["total"] == 0
        assert resposta["items"] == []


def test_filas_trazem_cada_amostra_com_o_numero_do_aghu(api):
    client, _, ids = api
    [item] = [i for i in client.get("/api/solicitacoes", params={"situacao": "NAO_RETIRADO"}, headers=REC).json()["items"]
              if str(i["solicitacao_aghu"]) == "101"]
    assert [(a["id_aghu"], a["descricao"]) for a in item["amostras"]] == [("101-1", "Biópsia A"), ("101-2", "Biópsia B")]
    client.post(f"/api/solicitacoes/{ids['101']}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    [item] = client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()["items"]
    assert [a["id_aghu"] for a in item["amostras"]] == ["101-1", "101-2"]
    assert item["amostras"][1]["identificador"].endswith("-A2")


def test_microscopia_marca_aguardando_validacao_e_mantem_a_espera_da_liberacao(api):
    """Pré-laudo salvo = etiqueta "aguardando validação"; concluída, fica na fila até ser arquivada."""
    client, _, ids = api
    sid = ids["103"]
    _ate_microscopia(client, sid)
    url = f"/api/fases/MICROSCOPIA/solicitacoes/{sid}"

    def linha():
        return next(i for i in client.get("/api/fases/MICROSCOPIA/fila", headers=PAT).json()["items"] if i["id"] == sid)

    assert linha()["aguardando_validacao"] is False
    client.put(url, json={"dados": {"observacoes": "só observação"}}, headers=RES)
    assert linha()["aguardando_validacao"] is False  # rascunho sem pré-laudo ainda não espera o patologista
    client.put(url, json={"dados": {"pre_laudo": "Pré-laudo"}}, headers=RES)
    assert linha()["aguardando_validacao"] is True
    assert client.post(f"{url}/concluir", json={"dados": {"diagnostico": "D"}}, headers=PAT).status_code == 200
    item = linha()
    assert (item["pendente"], item["aguardando_liberacao"], item["status"]) == (False, True, "AGUARDANDO_LIBERACAO")
    assert item["editavel_ate"] is None
    # A Macroscopia (concluída antes) não guarda a espera da liberação.
    macro = [i for i in client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()["items"] if i["id"] == sid]
    assert all(not i["aguardando_liberacao"] for i in macro)


# --------------------------------------------------------------------------- #
# Ocorrências: devolução, reapresentação, cancelamento e urgência              #
# --------------------------------------------------------------------------- #
CREDENCIAL_REC = {"username": "ana.recepcao", "password": "admin"}


def _ocorrencias(client, sid, headers=REC):
    resposta = client.get(f"/api/solicitacoes/{sid}/ocorrencias", headers=headers)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def test_devolucao_na_recepcao_bloqueia_a_retirada_ate_o_material_voltar(api):
    """Papel de não conformidade: motivos padronizados, a solicitação não se perde e fica na métrica."""
    client, db, ids = api
    sid = ids["101"]
    url = f"/api/solicitacoes/{sid}/ocorrencias/devolucao"
    painel = _ocorrencias(client, sid)
    assert painel["acoes"]["pode_devolver"] is True
    assert {"codigo": "LATERALIDADE", "rotulo": "Lateralidade divergente ou não informada"} in [
        {k: m[k] for k in ("codigo", "rotulo")} for m in painel["motivos_devolucao"]]
    assert _ocorrencias(client, sid, LAB)["acoes"]["pode_devolver"] is False

    assert client.post(url, json={"motivos": ["LATERALIDADE"]}, headers=LAB).status_code == 403
    assert client.post(url, json={"motivos": []}, headers=REC).status_code in (400, 422)
    assert client.post(url, json={"motivos": ["NAO_EXISTE"]}, headers=REC).status_code == 422
    assert client.post(url, json={"motivos": ["OUTROS"]}, headers=REC).status_code == 422  # "Outros" exige descrição
    r = client.post(url, json={"motivos": ["LATERALIDADE", "OUTROS"], "outros": "Frasco 2 sem tampa",
                               "observacao": "Avisado por telefone"}, headers=REC)
    assert r.status_code == 200, r.text
    [devolucao] = [i for i in r.json()["itens"] if i["tipo"] == "DEVOLUCAO"]
    assert devolucao["em_aberto"] and devolucao["situacao"] == "DEVOLVIDA" and devolucao["criado_por"] == "ana.recepcao"
    assert [m["codigo"] for m in devolucao["motivos"]] == ["LATERALIDADE", "OUTROS"]
    assert "Outros: Frasco 2 sem tampa" in devolucao["motivo"] and devolucao["observacao"] == "Avisado por telefone"
    assert client.post(url, json={"motivos": ["LATERALIDADE"]}, headers=REC).status_code == 409  # já devolvida

    # Não se perde: continua em "Não retirados", marcada, e não pode ser retirada.
    [item] = [i for i in _nao_retirados(client)["items"] if i["id"] == sid]
    assert item["devolvida"] is True
    retirar = client.post(f"/api/solicitacoes/{sid}/retirar", json=CREDENCIAL_REC, headers=REC)
    assert retirar.status_code == 409 and "devolvida para correção" in retirar.json()["detail"]
    assert client.get(f"/api/solicitacoes/{sid}", headers=REC).json()["devolvida"] is True
    resumo = client.get("/api/dashboard/resumo", headers=PAT).json()["gerencial"]
    assert resumo["total_inconsistencias"] == 1 and resumo["total_rejeicoes"] == 1
    assert {"motivo": "Lateralidade divergente ou não informada", "quantidade": 1} in resumo["rejeicoes_por_motivo"]

    # O material volta corrigido: a devolução se encerra e a retirada segue.
    reapresentar = f"/api/solicitacoes/{sid}/ocorrencias/{devolucao['id']}/reapresentacao"
    assert client.post(f"/api/solicitacoes/{sid}/ocorrencias/9999/reapresentacao", json={}, headers=REC).status_code == 409
    assert client.post(reapresentar, json={}, headers=LAB).status_code == 403
    r = client.post(reapresentar, json={"observacao": "Lateralidade informada"}, headers=REC)
    assert r.status_code == 200, r.text
    [devolucao] = [i for i in r.json()["itens"] if i["tipo"] == "DEVOLUCAO"]
    assert (devolucao["em_aberto"], devolucao["situacao"], devolucao["resolvido_por"]) == (False, "REAPRESENTADA", "ana.recepcao")
    assert client.post(f"/api/solicitacoes/{sid}/retirar", json=CREDENCIAL_REC, headers=REC).status_code == 200
    resumo = client.get("/api/dashboard/resumo", headers=PAT).json()["gerencial"]
    assert resumo["total_inconsistencias"] == 0 and resumo["total_rejeicoes"] == 1  # a métrica fica

    # Depois da retirada não há devolução: só cancelamento.
    assert client.post(url, json={"motivos": ["LATERALIDADE"]}, headers=REC).status_code == 409
    with sqlite3.connect(db) as conn:
        acoes = [a for (a,) in conn.execute("SELECT acao FROM audit_logs WHERE acao LIKE 'OCORRENCIA_%' ORDER BY id")]
    assert acoes == ["OCORRENCIA_DEVOLVIDA", "OCORRENCIA_REAPRESENTADA"]


def test_registrar_ocorrencia_nao_conformidade_ou_texto_livre_em_qualquer_fase(api):
    """"Registrar ocorrência": Não conformidade? Sim -> motivos do papel; Não -> texto livre."""
    client, db, ids = api
    sid = ids["101"]
    url = f"/api/solicitacoes/{sid}/ocorrencias"
    client.post(f"/api/solicitacoes/{sid}/retirar", json=CREDENCIAL_REC, headers=REC)  # já na Macroscopia
    assert _ocorrencias(client, sid, RES)["acoes"]["pode_registrar"] is True

    assert client.post(url, json={"nao_conformidade": True, "motivos": []}, headers=RES).status_code == 422
    assert client.post(url, json={"nao_conformidade": True, "motivos": ["OUTROS"]}, headers=RES).status_code == 422
    assert client.post(url, json={"nao_conformidade": False, "descricao": "  "}, headers=RES).status_code == 422
    # Depois da retirada não há devolução, nem pela não conformidade.
    assert client.post(url, json={"nao_conformidade": True, "motivos": ["LATERALIDADE"],
                                  "devolver_material": True}, headers=REC).status_code in (403, 409)

    r = client.post(url, json={"nao_conformidade": True, "motivos": ["ACONDICIONAMENTO", "OUTROS"],
                               "outros": "Formol insuficiente"}, headers=RES)
    assert r.status_code == 200, r.text
    r = client.post(url, json={"nao_conformidade": False, "descricao": "Peça chegou fora do horário"}, headers=RES)
    assert r.status_code == 200, r.text
    itens = {i["tipo"]: i for i in r.json()["itens"]}
    nc, livre = itens["NAO_CONFORMIDADE"], itens["OCORRENCIA"]
    assert [m["codigo"] for m in nc["motivos"]] == ["ACONDICIONAMENTO", "OUTROS"]
    assert "Outros: Formol insuficiente" in nc["motivo"] and not nc["em_aberto"]
    assert livre["motivo"] == "Peça chegou fora do horário" and livre["motivos"] == [] and livre["criado_por"] == "caio.res"

    # Não bloqueia o fluxo e entra na métrica de qualidade do material (por motivo), não nas devoluções.
    resumo = client.get("/api/dashboard/resumo", headers=PAT).json()["gerencial"]
    assert resumo["total_inconsistencias"] == 0 and resumo["total_rejeicoes"] == 0
    assert any(m["quantidade"] == 1 and "Acondicionamento" in m["motivo"] for m in resumo["rejeicoes_por_motivo"])
    with sqlite3.connect(db) as conn:
        acoes = [a for (a,) in conn.execute("SELECT acao FROM audit_logs WHERE acao LIKE 'OCORRENCIA_%' ORDER BY id")]
    assert acoes == ["OCORRENCIA_REGISTRADA", "OCORRENCIA_REGISTRADA"]


def test_nao_conformidade_some_depois_que_uma_fase_registra_informacao(api):
    """Depois que alguma fase salvou informação, só cabe ocorrência em texto."""
    client, _, ids = api
    sid = ids["101"]
    url = f"/api/solicitacoes/{sid}/ocorrencias"
    client.post(f"/api/solicitacoes/{sid}/retirar", json=CREDENCIAL_REC, headers=REC)
    assert _ocorrencias(client, sid, RES)["acoes"]["pode_nao_conformidade"] is True
    assert client.put(f"/api/fases/MACROSCOPIA/solicitacoes/{sid}", json={"dados": {"descricao_macroscopica": "x"}},
                      headers=RES).status_code == 200
    acoes = _ocorrencias(client, sid, RES)["acoes"]
    assert acoes["pode_registrar"] is True and acoes["pode_nao_conformidade"] is False
    r = client.post(url, json={"nao_conformidade": True, "motivos": ["LATERALIDADE"]}, headers=RES)
    assert r.status_code == 409 and "não cabe mais" in r.json()["detail"]
    assert client.post(url, json={"nao_conformidade": False, "descricao": "Frasco trincado (fictício)"}, headers=RES).status_code == 200


def test_nao_conformidade_na_recepcao_pode_devolver_o_material(api):
    client, _, ids = api
    sid = ids["101"]
    r = client.post(f"/api/solicitacoes/{sid}/ocorrencias", json={
        "nao_conformidade": True, "motivos": ["LATERALIDADE"], "devolver_material": True}, headers=REC)
    assert r.status_code == 200, r.text
    [devolucao] = [i for i in r.json()["itens"] if i["tipo"] == "DEVOLUCAO"]
    assert devolucao["em_aberto"] and r.json()["acoes"]["pode_reapresentar"] is True


def test_cancelamento_pelo_perfil_da_fase_em_que_a_solicitacao_esta(api):
    client, _, ids = api
    sid = ids["101"]
    client.post(f"/api/solicitacoes/{sid}/retirar", json=CREDENCIAL_REC, headers=REC)  # vai para a Macroscopia
    url = f"/api/solicitacoes/{sid}/ocorrencias/cancelamento"
    assert _ocorrencias(client, sid, RES)["acoes"]["pode_cancelar"] is True
    assert _ocorrencias(client, sid, REC)["acoes"]["pode_cancelar"] is False
    for perfil in (REC, LAB, CHE):
        assert client.post(url, json={"motivo": "Material trocado"}, headers=perfil).status_code == 403
    assert client.post(url, json={"motivo": "  "}, headers=RES).status_code in (400, 422)
    r = client.post(url, json={"motivo": "Peça de outro paciente; setor abrirá nova solicitação"}, headers=RES)
    assert r.status_code == 200, r.text
    [cancelamento] = [i for i in r.json()["itens"] if i["tipo"] == "CANCELAMENTO"]
    assert cancelamento["criado_por"] == "caio.res" and r.json()["acoes"]["pode_cancelar"] is False
    detalhe = client.get(f"/api/solicitacoes/{sid}", headers=RES).json()
    assert (detalhe["status"], detalhe["etapa_atual"]) == ("CANCELADA", "CANCELADA")
    assert sid not in [i["id"] for i in client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()["items"]]
    assert client.post(url, json={"motivo": "De novo"}, headers=RES).status_code == 409
    # Na Recepção, quem cancela é a Recepção (a devolução em aberto se encerra junto).
    co = ids["102"]
    client.post(f"/api/solicitacoes/{co}/ocorrencias/devolucao", json={"motivos": ["SOLICITACOES_DUPLICADAS"]}, headers=REC)
    r = client.post(f"/api/solicitacoes/{co}/ocorrencias/cancelamento", json={"motivo": "Unir em uma única solicitação"}, headers=REC)
    assert r.status_code == 200, r.text
    assert not any(i["em_aberto"] for i in r.json()["itens"])


def test_encaminhar_nao_volta_para_a_recepcao_e_o_motivo_aparece(api):
    client, _, ids = api
    sid = ids["103"]
    _ate_microscopia(client, sid)
    detalhe = client.get(f"/api/solicitacoes/{sid}", headers=PAT).json()
    assert "RECEPCAO" not in detalhe["acoes"]["destinos_encaminhamento"]
    assert client.post(f"/api/solicitacoes/{sid}/encaminhar", json={"destino": "RECEPCAO", "motivo": "x"}, headers=PAT).status_code == 409
    r = client.post(f"/api/solicitacoes/{sid}/encaminhar", json={"destino": "PROCESSAMENTO", "motivo": "Recorte adicional do bloco A1"}, headers=PAT)
    assert r.status_code == 200, r.text
    enc = r.json()["encaminhamento"]
    assert (enc["etapa_origem"], enc["motivo"], enc["usuario"]) == ("MICROSCOPIA", "Recorte adicional do bloco A1", "dora.pat")
    assert client.get(f"/api/solicitacoes/{sid}", headers=LAB).json()["encaminhamento"]["motivo"] == "Recorte adicional do bloco A1"


def test_urgencia_aparece_como_ocorrencia(api):
    client, _, ids = api
    hp, co = ids["101"], ids["102"]
    assert client.put(f"/api/solicitacoes/{hp}/urgencia", json={"urgente": True}, headers=REC).status_code == 200
    [marcada] = _ocorrencias(client, hp)["itens"]
    assert (marcada["tipo"], marcada["situacao"], marcada["criado_por"]) == ("URGENCIA", "MARCADA", "ana.recepcao")
    assert marcada["criado_em"].endswith("+00:00")  # UTC explícito: a tela mostra no fuso do hospital
    assert client.put(f"/api/solicitacoes/{hp}/urgencia", json={"urgente": False, "motivo": "Engano"}, headers=PAT).status_code == 200
    retirada = _ocorrencias(client, hp)["itens"][0]
    assert (retirada["situacao"], retirada["motivo"]) == ("RETIRADA", "Engano")
    assert [i["situacao"] for i in _ocorrencias(client, co)["itens"]] == ["CONGELACAO"]


def test_solicitante_vem_do_aghu_na_abertura(api):
    client, _, ids = api
    detalhe = client.get(f"/api/solicitacoes/{ids['101']}", headers=LAB).json()
    assert (detalhe["origem_aghu"], detalhe["unidade_solicitante"], detalhe["especialidade_solicitante"]) == (
        "Ambulatório", "GINECOLOGIA (AMBULATÓRIO)", "GINECOLOGIA")
    linha = client.get(f"/api/solicitacoes/{ids['101']}/linha-do-tempo", headers=LAB).json()["solicitacao"]
    assert linha["unidade_solicitante"] == "GINECOLOGIA (AMBULATÓRIO)"
