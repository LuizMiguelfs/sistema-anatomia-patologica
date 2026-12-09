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
    "101": {"tipo_exame": "HP", "prontuario_aghu": "11110001", "paciente_nome": "PACIENTE FICTICIO UM"},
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

    assert client.put(url, json={"dados": {"observacoes": "rascunho"}}, headers=LAB).status_code == 403
    assert client.put(url, json={"dados": {"campo_que_nao_existe": "x"}}, headers=RES).status_code == 422
    r = client.put(url, json={"dados": {"observacoes": "rascunho"}}, headers=RES)  # Salvar sem obrigatórios
    assert r.status_code == 200 and r.json()["situacao"] == "RASCUNHO" and r.json()["pendente"] is True

    r = client.post(f"{url}/concluir", json={"dados": {}}, headers=RES)
    assert r.status_code == 422 and "Cassetes por amostra" in r.json()["detail"]

    completo = {"descricao_macroscopica": "Fragmento", "cassetes": CASSETES_DUAS_AMOSTRAS, "laudo_macroscopico": "Laudo"}
    r = client.post(f"{url}/concluir", json={"dados": completo}, headers=RES)
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "CONCLUIDA" and r.json()["dados"]["observacoes"] == "rascunho"
    assert r.json()["solicitacao"]["etapa_atual"] == "PROCESSAMENTO"

    # Concluída continua na mesma fila (não pendente) e ainda pode ser editada.
    fila = client.get("/api/fases/MACROSCOPIA/fila", headers=RES).json()["items"]
    assert fila[0]["pendente"] is False and fila[0]["editavel_ate"]
    r = client.put(url, json={"dados": {"observacoes": "corrigido"}}, headers=RES)
    assert r.status_code == 200 and r.json()["situacao"] == "CONCLUIDA"
    assert client.put(url, json={"dados": {"laudo_macroscopico": ""}}, headers=RES).status_code == 422  # não esvazia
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


def test_microscopia_residente_preenche_e_patologista_conclui(api):
    client, _, ids = api
    solicitacao = ids["101"]
    client.post(f"/api/solicitacoes/{solicitacao}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    client.post(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}/concluir", headers=RES, json={"dados": {
        "descricao_macroscopica": "F", "cassetes": CASSETES_DUAS_AMOSTRAS, "laudo_macroscopico": "L"}})
    client.post(f"/api/fases/PROCESSAMENTO/solicitacoes/{solicitacao}/concluir", headers=LAB, json={"dados": {
        "inicio": "Histotécnico", "qtd_blocos": 1, "qtd_laminas": 2}})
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


def test_ihq_pedida_na_microscopia_volta_para_microscopia(api):
    client, _, ids = api
    solicitacao = ids["103"]
    client.post(f"/api/solicitacoes/{solicitacao}/retirar", json={"username": "ana.recepcao", "password": "admin"}, headers=REC)
    client.post(f"/api/fases/MACROSCOPIA/solicitacoes/{solicitacao}/concluir", headers=RES, json={"dados": {
        "descricao_macroscopica": "F", "cassetes": CASSETES_DUAS_AMOSTRAS, "laudo_macroscopico": "L"}})
    client.post(f"/api/fases/PROCESSAMENTO/solicitacoes/{solicitacao}/concluir", headers=LAB, json={"dados": {
        "inicio": "Preparo manual", "qtd_blocos": 1, "qtd_laminas": 1}})
    r = client.post(f"/api/solicitacoes/{solicitacao}/encaminhar", json={"destino": "IHQ", "motivo": "painel"}, headers=PAT)
    assert r.status_code == 200 and r.json()["etapa_atual"] == "IHQ"

    assert [i["solicitacao_aghu"] for i in client.get("/api/fases/IHQ/fila", headers=LAB).json()["items"]] == ["103"]
    r = client.post(f"/api/fases/IHQ/solicitacoes/{solicitacao}/concluir", headers=LAB, json={"dados": {
        "marcadores": "CK7, CK20", "qtd_laminas": 2, "resultado": "Laudo da IHQ"}})
    assert r.status_code == 200 and r.json()["solicitacao"]["etapa_atual"] == "MICROSCOPIA"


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
                            else CASSETES_DUAS_AMOSTRAS if c["tipo"] == "cassetes" else "Texto fictício")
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
    assert client.put(url, json={"login": "caio.res"}, headers=LAB).status_code == 403
    assert client.put(url, json={"login": "bia.lab"}, headers=RES).status_code == 409
    assert client.put(url, json={"login": "caio.res"}, headers=RES).is_success
    for codigo in ("101", "hp-0001/26", "11110001"):
        item, = client.get("/api/solicitacoes", params={"situacao": "TODAS", "busca": codigo}, headers=LAB).json()["items"]
        assert (item["responsavel"], item["retirado_por"]) == ("caio.res", "ana.recepcao")
        assert item["etapa_atual"] == "MACROSCOPIA" and "Biópsia A" in item["descricao_amostras"]
    for login, total in (("caio.res", 1), ("outro", 0)):
        assert client.get("/api/fases/MACROSCOPIA/fila", params={"responsavel": login}, headers=LAB).json()["total"] == total


def test_recusa_reapresentacao_e_cancelamento_antes_do_aceite(api, monkeypatch):
    """Triagem não cria exame nem consome código, e o histórico acompanha a abertura."""
    client, db, _ = api
    for numero in ("104", "105", "106"):
        monkeypatch.setitem(SOLICITACOES, numero, SOLICITACOES["101"])

    def abrir(numero):
        return client.post("/api/solicitacoes", json={"solicitacao_aghu": numero}, headers=REC)

    def decidir(numero, situacao, ocorrencia=None, perfil=REC):
        return client.post(f"/api/solicitacoes/aghu/{numero}/ocorrencias", headers=perfil,
                           json={"situacao": situacao, "motivo": "Identificação do material", "ocorrencia_id": ocorrencia})

    assert decidir("104", "RECUSADA", perfil=LAB).status_code == 403
    for numero in ("104", "105"):
        r = decidir(numero, "RECUSADA")
        assert r.is_success, r.text
        ocorrencia = r.json()["itens"][0]["id"]
        assert abrir(numero).status_code == 409
        with sqlite3.connect(db) as conn:
            assert conn.execute("SELECT COUNT(*) FROM solicitacoes_exame WHERE solicitacao_aghu=?", (numero,)).fetchone() == (0,)
        if numero == "104":
            assert decidir(numero, "REAPRESENTADA", ocorrencia).is_success
            exame = abrir(numero)
            assert exame.status_code == 201, exame.text
            assert exame.json()["identificador_interno"] == "HP-0003/26"
            recurso = "solicitacao:" + str(exame.json()["id"])
            historico = client.get("/api/auditoria/historico", headers=LAB, params={"recurso": recurso}).json()["itens"]
            assert {i["acao"] for i in historico} == {"OCORRENCIA_RECUSADA", "OCORRENCIA_REAPRESENTADA", "ABRIR_SOLICITACAO"}
            assert all(i["usuario"] == "ana.recepcao" and i["created_at"] for i in historico)
        else:
            assert decidir(numero, "CANCELADA", ocorrencia).is_success
            assert decidir(numero, "REAPRESENTADA", ocorrencia).status_code == 409
            assert abrir("000105").status_code == 409
            assert abrir("106").status_code == 201


@pytest.mark.parametrize("decisao", ["DEVOLVIDA", "CANCELADA", "RESOLVIDA"])
def test_ocorrencia_de_exame_aberto(api, decisao):
    """Exige motivo e pendência para devolver, preserva consulta e impede avanço."""
    client, _, ids = api
    url = "/api/solicitacoes/aghu/101/ocorrencias"
    retirar = f"/api/solicitacoes/{ids['101']}/retirar"
    credencial = {"username": "ana.recepcao", "password": "admin"}
    assert client.post(url, headers=REC, json={"situacao": decisao, "motivo": "Divergência"}).status_code == 409
    assert client.post(url, headers=REC, json={"situacao": "ABERTA", "motivo": "  "}).status_code == 422
    aberta = client.post(url, headers=REC, json={"situacao": "ABERTA", "motivo": "Identificação divergente"})
    assert aberta.is_success, aberta.text
    assert client.post(retirar, headers=REC, json=credencial).status_code == 409
    corpo = {"ocorrencia_id": aberta.json()["itens"][0]["id"], "situacao": decisao, "motivo": "Conferência da etiqueta"}
    assert client.post(url, headers=REC, json=corpo).is_success
    assert client.post(url, headers=REC, json=corpo).status_code in {403, 409}
    if decisao == "RESOLVIDA":
        assert client.post(retirar, headers=REC, json=credencial).is_success
    else:
        assert client.post(retirar, headers=REC, json=credencial).status_code == 409
        assert _nao_retirados(client, busca="101")["total"] == 0
        itens = client.get("/api/solicitacoes", params={"situacao": "TODAS", "busca": "101"}, headers=LAB).json()["items"]
        assert itens[0]["status"] == decisao
        assert client.post("/api/solicitacoes", headers=REC, json={"solicitacao_aghu": "101"}).status_code == 409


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


def test_encaminhamento_e_retorno_com_pendencia(api):
    """A Recepção resolve a ocorrência e retorna à fase de origem com a retirada preservada."""
    client, _, ids = api
    url = f"/api/solicitacoes/{ids['101']}"
    ocorrencias = "/api/solicitacoes/aghu/101/ocorrencias"
    credencial = {"username": "ana.recepcao", "password": "admin"}
    assert client.post(f"{url}/retirar", json=credencial, headers=REC).is_success
    aberta = client.post(ocorrencias, json={"situacao": "ABERTA", "motivo": "Conferir a etiqueta"}, headers=RES)
    assert aberta.is_success, aberta.text
    assert client.post(f"{url}/desfazer-retirada", json=credencial, headers=REC).status_code == 409
    encaminhar = client.post(f"{url}/encaminhar", json={"destino": "RECEPCAO", "motivo": "Conferência"}, headers=RES)
    assert encaminhar.is_success, encaminhar.text
    assert client.get(url, headers=REC).json()["acoes"]["pode_retornar"] is False
    assert client.post(f"{url}/retornar", json={"motivo": "Conferido"}, headers=REC).status_code == 409
    tratar = {"situacao": "RESOLVIDA", "motivo": "Conferido", "ocorrencia_id": aberta.json()["itens"][0]["id"]}
    assert client.post(ocorrencias, json=tratar, headers=REC).is_success
    assert client.get(url, headers=REC).json()["acoes"]["pode_retornar"] is True
    retorno = client.post(f"{url}/retornar", json={"motivo": "Conferido"}, headers=REC)
    assert retorno.is_success, retorno.text
    assert retorno.json()["etapa_atual"] == "MACROSCOPIA"
    assert retorno.json()["retirado_por"] == "ana.recepcao"
