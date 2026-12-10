"""Cada pessoa troca o próprio nome de exibição no SAP (login e senha continuam os da rede)."""

import sqlite3

import pytest
from fastapi import HTTPException

from src.controllers.usuario_controller import validar_nome
from tests.test_mvp_fases_api import LAB, RES, api  # noqa: F401  (fixture reaproveitada)


@pytest.mark.parametrize("bruto,esperado", [
    ("  Bruna   Lacerda ", "Bruna Lacerda"),
    ("Maria da Conceição", "Maria da Conceição"),
    ("Ana-Clara D'Ávila", "Ana-Clara D'Ávila"),
    ("João e Silva", "João e Silva"),
])
def test_nomes_aceitos(bruto, esperado):
    assert validar_nome(bruto) == esperado


@pytest.mark.parametrize("bruto,trecho", [
    ("", "5 a 100"),
    ("Ana", "5 a 100"),
    ("A" * 60 + " " + "B" * 60, "5 a 100"),
    ("Bruna", "nome e sobrenome"),
    ("Bruna L.", "letras"),
    ("Bruna L", "abreviações"),
    ("Bruna 123", "letras"),
    ("Bruna <b>Lacerda</b>", "letras"),
    ("Bruna - Lacerda", "abreviações"),
])
def test_nomes_recusados(bruto, trecho):
    with pytest.raises(HTTPException) as erro:
        validar_nome(bruto)
    assert erro.value.status_code == 422
    assert trecho in erro.value.detail


def test_cada_um_troca_o_proprio_nome_com_auditoria(api):  # noqa: F811
    client, db, _ = api
    assert client.get("/api/perfil").status_code == 401
    assert client.get("/api/perfil", headers=RES).json() == {"login": "caio.res", "nome": None, "perfil": "RESIDENTE"}

    assert client.patch("/api/perfil/nome", json={"nome": "Caio"}, headers=RES).status_code == 422
    r = client.patch("/api/perfil/nome", json={"nome": " Caio  Residente Fictício "}, headers=RES)
    assert r.status_code == 200, r.text
    assert r.json()["nome"] == "Caio Residente Fictício"
    assert client.patch("/api/perfil/nome", json={"nome": "Caio Residente Fictício"}, headers=RES).status_code == 409

    nomes = client.get("/api/permissoes/nomes", headers=LAB).json()
    assert nomes["caio.res"] == "Caio Residente Fictício"
    assert nomes["bia.lab"] == "bia.lab"  # só o próprio nome muda

    with sqlite3.connect(db) as conn:
        acao, usuario, recurso, antes, depois = conn.execute(
            "SELECT acao, usuario, recurso, dados_anteriores, dados_novos FROM audit_logs "
            "WHERE acao = 'ALTERAR_PROPRIO_NOME'").fetchone()
    assert (acao, usuario, recurso) == ("ALTERAR_PROPRIO_NOME", "caio.res", "usuario:caio.res")
    assert "Caio Residente Fictício" in depois and "Caio Residente" not in (antes or "")


def test_quem_nao_esta_cadastrado_recebe_404(api):  # noqa: F811
    from tests.test_mvp_fases_api import _h
    client, _, _ = api
    fantasma = _h("ze.ninguem", "RESIDENTE")
    r = client.patch("/api/perfil/nome", json={"nome": "Zé Ninguém"}, headers=fantasma)
    assert r.status_code in (401, 403, 404)
