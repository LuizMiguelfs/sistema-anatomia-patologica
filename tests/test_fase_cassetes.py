"""Macroscopia por cassete no formulário das fases (normalização, salvar e concluir)."""
from fastapi import HTTPException

from src.controllers import fase_controller as fc
from src.helpers.formularios_fase import campos_da_fase

AMOSTRAS = [{"amostra_aghu": 1, "descricao": "Útero"}, {"amostra_aghu": 2, "descricao": "Linfonodos"}]


def campos():
    return campos_da_fase("MACROSCOPIA", "HP")


def cas(ident, frag=1, varios=False, desc="Fragmento"):
    return {"identificacao": ident, "descricao": desc, "fragmentos": None if varios else frag, "fragmentos_varios": varios}


def codigo(funcao, *args):
    try:
        funcao(*args)
    except HTTPException as exc:
        return exc.status_code, str(exc.detail)
    return 200, ""


def test_macroscopia_define_o_campo_cassetes_obrigatorio():
    c = [c for c in campos() if c["tipo"] == "cassetes"]
    assert len(c) == 1 and c[0]["nome"] == "cassetes" and c[0]["obrigatorio"] is True


def test_salvar_aceita_rascunho_incompleto_e_limpa_os_dados():
    rascunho = [cas("a1"), {"identificacao": "", "descricao": "", "fragmentos": None, "fragmentos_varios": False, "x": 1}]
    dados = fc._mesclar(campos(), {}, {"cassetes": rascunho}, "RESIDENTE")
    assert dados["cassetes"][0] == cas("A1")
    assert "x" not in dados["cassetes"][1]


def test_lista_vazia_conta_como_campo_obrigatorio_vazio():
    dados = fc._mesclar(campos(), {}, {"cassetes": []}, "RESIDENTE")
    assert dados["cassetes"] is None
    assert "Cassetes por amostra" in fc.campos_faltando(campos(), dados)


def test_formato_invalido_e_422():
    for invalido in ("A1", [1], [{"fragmentos": "abc"}]):
        status, _ = codigo(fc._mesclar, campos(), {}, {"cassetes": invalido}, "RESIDENTE")
        assert status == 422, invalido


def test_concluir_exige_sequencia_fragmentos_e_amostras():
    ok = {"cassetes": [cas("A1"), cas("B1", frag=3), cas("B2", varios=True)]}
    assert codigo(fc._exigir_cassetes, campos(), ok, AMOSTRAS)[0] == 200
    status, detalhe = codigo(fc._exigir_cassetes, campos(), {"cassetes": [cas("A1"), cas("B1"), cas("B3")]}, AMOSTRAS)
    assert status == 422 and "B2" in detalhe
    status, detalhe = codigo(fc._exigir_cassetes, campos(), {"cassetes": [cas("A1")]}, AMOSTRAS)
    assert status == 422 and "amostra B" in detalhe


def test_fases_sem_cassetes_nao_sao_afetadas():
    outros = campos_da_fase("MICROSCOPIA", "HP")
    assert codigo(fc._exigir_cassetes, outros, {"pre_laudo": "x"}, AMOSTRAS)[0] == 200