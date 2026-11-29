"""Testes das regras de cassetes e do laudo macroscópico consolidado."""
from src.helpers.macroscopia_cassetes import (
    amostras_com_codigo, montar_laudo_macroscopico, normalizar_cassetes, validar_cassetes,
    validar_dados_macroscopia,
)

AMOSTRAS = [{"codigo": "A", "descricao": "Útero"}, {"codigo": "B", "descricao": "Linfonodos"}]


def cas(ident, desc="Fragmento", frag=1, varios=False):
    return {"identificacao": ident, "descricao": desc, "fragmentos": None if varios else frag, "fragmentos_varios": varios}


def campos(erros):
    return {(e["identificacao"], e["campo"]) for e in erros}


def test_sequencia_valida_com_varias_amostras():
    cassetes = [cas("A1"), cas("B1", frag=3), cas("B2", varios=True)]
    assert validar_cassetes(AMOSTRAS, cassetes) == []


def test_aceita_minusculas_e_ordem_embaralhada():
    assert validar_cassetes(AMOSTRAS, [cas("b2"), cas(" a1 "), cas("B1")]) == []


def test_sequencia_com_lacuna_e_repeticao():
    erros = validar_cassetes(AMOSTRAS, [cas("A1"), cas("B1"), cas("B3")])
    assert ("B2", "sequencia") in campos(erros)
    erros = validar_cassetes(AMOSTRAS, [cas("A1"), cas("A1"), cas("B1")])
    assert ("A1", "identificacao") in campos(erros)


def test_sequencia_precisa_comecar_em_1():
    assert ("B1", "sequencia") in campos(validar_cassetes(AMOSTRAS, [cas("A1"), cas("B2")]))
    assert ("B0", "identificacao") in campos(validar_cassetes(AMOSTRAS, [cas("A1"), cas("B0")]))


def test_identificacao_invalida_e_amostra_inexistente():
    erros = validar_cassetes(AMOSTRAS, [cas("A1"), cas("B1"), cas("X1"), cas("1B"), cas("")])
    assert ("X1", "identificacao") in campos(erros)
    assert ("1B", "identificacao") in campos(erros)
    assert (None, "identificacao") in campos(erros)


def test_fragmentos_numero_ou_varios_nunca_ambos_nem_nenhum():
    ok = [cas("A1"), cas("B1")]
    assert validar_cassetes(AMOSTRAS, [cas("A1", varios=True), cas("B1", frag=2)]) == []
    ambos = {"identificacao": "A1", "descricao": "x", "fragmentos": 2, "fragmentos_varios": True}
    assert ("A1", "fragmentos") in campos(validar_cassetes(AMOSTRAS, [ambos, ok[1]]))
    nenhum = {"identificacao": "A1", "descricao": "x", "fragmentos": None, "fragmentos_varios": False}
    assert ("A1", "fragmentos") in campos(validar_cassetes(AMOSTRAS, [nenhum, ok[1]]))
    for invalido in (0, -1, 2.5, True, "3"):
        c = {"identificacao": "A1", "descricao": "x", "fragmentos": invalido, "fragmentos_varios": False}
        assert ("A1", "fragmentos") in campos(validar_cassetes(AMOSTRAS, [c, ok[1]])), invalido


def test_descricao_obrigatoria():
    assert ("A1", "descricao") in campos(validar_cassetes(AMOSTRAS, [cas("A1", desc="  "), cas("B1")]))


def test_toda_amostra_precisa_de_cassete_mas_e_configuravel():
    assert (None, "amostra") in campos(validar_cassetes(AMOSTRAS, [cas("A1")]))
    assert validar_cassetes(AMOSTRAS, [cas("A1")], exigir_cassete_por_amostra=False) == []


def test_laudo_consolidado_multiplas_amostras():
    cassetes = [cas("B2", "Linfonodo menor", varios=True), cas("A1", "Colo uterino", 1), cas("B1", "Linfonodo", 3)]
    assert montar_laudo_macroscopico(AMOSTRAS, cassetes) == (
        "Amostra A - Útero:\n"
        "  A1: Colo uterino (1 fragmento).\n"
        "Amostra B - Linfonodos:\n"
        "  B1: Linfonodo (3 fragmentos).\n"
        "  B2: Linfonodo menor (vários fragmentos).\n"
        "Total: 3 cassetes."
    )


def test_laudo_amostra_sem_cassete_e_total_singular():
    texto = montar_laudo_macroscopico(AMOSTRAS, [cas("A1")])
    assert "Amostra B - Linfonodos:\n  Sem cassetes registrados." in texto
    assert texto.endswith("Total: 1 cassete.")


AGHU = [{"amostra_aghu": 11, "descricao": "Linfonodos"}, {"amostra_aghu": 2, "descricao": "Útero"}]


def test_letras_seguem_a_ordem_numerica_do_aghu():
    codigos = amostras_com_codigo(AGHU)
    assert [(a["codigo"], a["amostra_aghu"]) for a in codigos] == [("A", 2), ("B", 11)]  # 2 antes de 11 (não é ordem de texto)


def test_letras_depois_de_z():
    muitas = [{"amostra_aghu": i} for i in range(1, 29)]
    codigos = [a["codigo"] for a in amostras_com_codigo(muitas)]
    assert codigos[25:28] == ["Z", "AA", "AB"]


def test_salvar_nao_exige_completude_mas_concluir_exige():
    rascunho = {"cassetes": [cas("A1"), {"identificacao": "", "descricao": "", "fragmentos": None, "fragmentos_varios": False}]}
    assert validar_dados_macroscopia(AGHU, rascunho, concluindo=False) == []
    erros = validar_dados_macroscopia(AGHU, rascunho, concluindo=True)
    assert erros and any("B" in e for e in erros)  # amostra B sem cassete
    assert validar_dados_macroscopia(AGHU, {}, concluindo=False) == []
    assert validar_dados_macroscopia(AGHU, {}, concluindo=True) == ["Registre ao menos um cassete."]


def test_dados_completos_e_formato_invalido():
    ok = {"cassetes": [cas("A1"), cas("B1", frag=2), cas("B2", varios=True)]}
    assert validar_dados_macroscopia(AGHU, ok, concluindo=True) == []
    assert validar_dados_macroscopia(AGHU, {"cassetes": "A1"}, concluindo=False) == ["A lista de cassetes está em formato inválido."]
    erros = validar_dados_macroscopia(AGHU, {"cassetes": [cas("A1"), cas("B1"), cas("B3")]}, concluindo=True)
    assert any(e.startswith("B2:") for e in erros)  # mensagem com a identificação


def test_normalizar_cassetes_vazio_e_limpeza():
    assert normalizar_cassetes(None) is None and normalizar_cassetes([]) is None
    bruto = [{"identificacao": " b1 ", "descricao": " x ", "fragmentos": "3", "fragmentos_varios": False, "extra": "descartado"}]
    assert normalizar_cassetes(bruto) == [{"identificacao": "B1", "descricao": "x", "fragmentos": 3, "fragmentos_varios": False}]
    varios = [{"identificacao": "B2", "descricao": "y", "fragmentos": None, "fragmentos_varios": True}]
    assert normalizar_cassetes(varios)[0]["fragmentos"] is None


def test_normalizar_cassetes_rejeita_formato_invalido():
    for invalido in ("A1", {"identificacao": "A1"}, [1, 2], [{"fragmentos_varios": "sim"}],
                     [{"fragmentos": 2.5}], [{"fragmentos": True}], [{"fragmentos": "abc"}],
                     [{"fragmentos": 10001}], [{"identificacao": "ABCDEF"}], [{"descricao": "x" * 501}],
                     [{}] * 201):
        try:
            normalizar_cassetes(invalido)
        except ValueError:
            continue
        raise AssertionError(f"deveria rejeitar: {str(invalido)[:40]}")


def test_rascunho_incompleto_passa_na_normalizacao_mas_nao_no_concluir():
    rascunho = [{"identificacao": "", "descricao": "", "fragmentos": None, "fragmentos_varios": False}]
    normal = normalizar_cassetes(rascunho)
    assert normal is not None
    assert validar_dados_macroscopia(AGHU, {"cassetes": normal}, concluindo=True)