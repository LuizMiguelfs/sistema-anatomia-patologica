"""Regras puras da macroscopia por amostra e cassete (reunião de 18/11)."""
import pytest

from src.helpers.macroscopia_cassetes import (
    laudo_macroscopico, letra, letrar, montar_laudo_macroscopico, normalizar_cassetes, validar_cassetes,
)

AMOSTRAS = [{"amostra_aghu": 2, "descricao": "Linfonodos"}, {"amostra_aghu": 1, "descricao": "Útero"}]


def cas(amostra, desc="Fragmento", frag=1, varios=False):
    return {"amostra_aghu": amostra, "descricao": desc, "fragmentos": None if varios else frag, "fragmentos_varios": varios}


def test_letras_seguem_na_solicitacao_inteira_na_ordem_das_amostras():
    # Amostra 1 com dois cassetes (A, B): a amostra 2 começa em C, mesmo cadastrada antes.
    lista = letrar([cas("2", "linfonodo"), cas("1", "colo"), cas("1", "corpo")], AMOSTRAS)
    assert [(c["identificacao"], c["amostra_aghu"], c["descricao"]) for c in lista] == [
        ("A", "1", "colo"), ("B", "1", "corpo"), ("C", "2", "linfonodo")]


def test_letras_depois_do_z():
    assert [letra(i) for i in (0, 25, 26, 27)] == ["A", "Z", "AA", "AB"]


def test_rascunho_antigo_a1_b2_vira_o_padrao_novo():
    antigos = [{"identificacao": "B1", "descricao": "x", "fragmentos": 1, "fragmentos_varios": False},
               {"identificacao": "A2", "descricao": "y", "fragmentos": 1, "fragmentos_varios": False},
               {"identificacao": "A1", "descricao": "z", "fragmentos": 1, "fragmentos_varios": False}]
    lista = letrar(antigos, AMOSTRAS)
    assert [(c["identificacao"], c["amostra_aghu"], c["descricao"]) for c in lista] == [
        ("A", "1", "y"), ("B", "1", "z"), ("C", "2", "x")]


def test_normalizar_fragmentos_de_1_a_10_ou_varios():
    assert normalizar_cassetes([cas("1", frag="3")])[0]["fragmentos"] == 3
    assert normalizar_cassetes([{**cas("1", varios=True), "fragmentos": 5}])[0]["fragmentos"] is None
    for invalido in (0, 11, "abc", -1):
        with pytest.raises(ValueError):
            normalizar_cassetes([cas("1", frag=invalido)])


def test_macro_nao_guarda_coloracao():
    """A coloração especial é das lâminas, no Processamento Técnico."""
    assert "coloracoes" not in normalizar_cassetes([{**cas("1"), "coloracoes": ["GI"]}])[0]
    assert "coloracoes" not in letrar([{**cas("1"), "coloracoes": ["GI"]}], AMOSTRAS)[0]


def test_normalizar_formato_invalido():
    for invalido in ("A1", [1]):
        with pytest.raises(ValueError):
            normalizar_cassetes(invalido)
    assert normalizar_cassetes([]) is None


def test_validar_exige_amostra_descricao_fragmentos_e_cassete_em_toda_amostra():
    assert validar_cassetes(AMOSTRAS, letrar([cas("1"), cas("2", varios=True)], AMOSTRAS)) == []
    erros = validar_cassetes(AMOSTRAS, letrar([cas("1", desc=" "), cas("9"), {**cas("1"), "fragmentos": None}], AMOSTRAS))
    assert "A: descreva o cassete." in erros
    assert any("escolha a amostra" in e for e in erros)
    assert any("fragmentos" in e for e in erros)
    assert "A amostra 2 não tem cassete registrado." in erros


def test_laudo_consolidado_por_amostra():
    texto = montar_laudo_macroscopico(AMOSTRAS, [cas("2", "linfonodo", 3), cas("1", "colo", varios=True)])
    assert texto == (
        "Amostra 1 - Útero:\n"
        "  Cassete A: colo (vários fragmentos).\n"
        "Amostra 2 - Linfonodos:\n"
        "  Cassete B: linfonodo (3 fragmentos).\n"
        "Total: 2 cassetes."
    )


def test_laudo_macro_e_a_descricao_com_a_divisao_em_cassetes():
    dados = {"descricao_macroscopica": "Fragmentos irregulares, pardacentos.", "cassetes": [cas("1", "colo", 2), cas("2")]}
    texto = laudo_macroscopico(dados, AMOSTRAS)
    assert texto.startswith("Fragmentos irregulares, pardacentos.\n\nAmostra 1 - Útero:\n  Cassete A: colo (2 fragmentos).")
    assert texto.endswith("Total: 2 cassetes.")
    # Macros antigas, com o laudo digitado à parte, não perdem o texto.
    assert laudo_macroscopico({**dados, "laudo_macroscopico": "Texto antigo"}, AMOSTRAS).endswith("Texto antigo")
