"""Máscaras da descrição macroscópica: um card por amostra, só o que muda é digitado."""
import pytest

from src.helpers.mascaras_macro import (
    card_padrao, cards_padrao, completar, descricao_texto, faltando, mascara_do_material, normalizar_descricao,
    quantidade_da_amostra, texto_do_card, validar_descricao,
)

AMOSTRAS = [{"amostra_aghu": 2, "descricao": "Biópsia de próstata - lobo esquerdo"},
            {"amostra_aghu": 1, "descricao": "Biópsia de próstata - lobo direito"},
            {"amostra_aghu": 3, "descricao": "Peça de tireoidectomia total"}]


def test_mascara_sugerida_pelo_material():
    assert mascara_do_material("Biópsia de próstata - ápice") == "PROSTATA"
    assert mascara_do_material("Biópsia gástrica (antro)") == "BIOPSIA"
    assert mascara_do_material("Pólipo de cólon") == "POLIPO"
    assert mascara_do_material("Peça de colecistectomia") == "VESICULA"
    assert mascara_do_material("Linfonodo cervical") == "PECA"


def test_um_card_por_amostra_ja_com_o_que_vem_do_aghu():
    cards = cards_padrao(AMOSTRAS)
    assert [(c["amostra_aghu"], c["mascara"]) for c in cards] == [("1", "PROSTATA"), ("2", "PROSTATA"), ("3", "PECA")]
    assert cards[2]["valores"]["material"] == "Peça de tireoidectomia total"  # do AGHU
    assert cards[0]["valores"]["cor"] == "pardacento"  # primeira opção já escolhida
    # Só o que muda fica para digitar; os fragmentos vêm dos cassetes (não se preenche duas vezes).
    assert faltando(cards[0]) == ["Fragmentos nos cassetes", "Comprimento (cm)"]
    assert faltando(cards[0], 6) == ["Comprimento (cm)"]


def test_quantidade_vem_dos_cassetes_da_amostra():
    cassetes = [{"amostra_aghu": "1", "fragmentos": 2, "fragmentos_varios": False},
                {"amostra_aghu": "1", "fragmentos": 1, "fragmentos_varios": False},
                {"amostra_aghu": "2", "fragmentos": None, "fragmentos_varios": True}]
    assert quantidade_da_amostra(cassetes, 1) == 3
    assert quantidade_da_amostra(cassetes, "2") == "vários"
    assert quantidade_da_amostra(cassetes, 3) is None


def test_texto_concorda_com_a_quantidade():
    card = card_padrao({"amostra_aghu": 1, "descricao": "Biópsia gástrica"})
    card["valores"].update({"medida": "0,2 a 0,4"})
    assert texto_do_card(card, 3) == ("3 fragmentos irregulares, pardacentos, elásticos, medindo 0,2 a 0,4 cm. "
                                      "Incluídos em totalidade.")
    assert texto_do_card(card, "vários").startswith("Vários fragmentos irregulares, pardacentos")
    card["valores"].update({"medida": "0,3", "complemento": "Enviado em formol"})
    assert texto_do_card(card, 1) == "1 fragmento irregular, pardacento, elástico, medindo 0,3 cm. Incluído em totalidade. Enviado em formol"


def test_descricao_corrida_com_idem_nas_amostras_sem_descricao():
    cards = cards_padrao(AMOSTRAS)
    cards[0]["valores"].update({"medida": "0,8 a 1,6"})
    cassetes = [{"amostra_aghu": "1", "fragmentos": 6, "fragmentos_varios": False}]
    texto = descricao_texto(cards, AMOSTRAS, cassetes)
    assert texto.splitlines() == [
        "Amostra 1 (Biópsia de próstata - lobo direito): 6 fragmentos filiformes, pardacentos, elásticos, medindo "
        "0,8 a 1,6 cm de comprimento e 0,1 cm de diâmetro. Incluídos em totalidade.",
        "Amostra 2 (Biópsia de próstata - lobo esquerdo): idem.",
        "Amostra 3 (Peça de tireoidectomia total): idem.",
    ]
    assert validar_descricao(cards, cassetes) == []
    assert validar_descricao(cards) != []  # sem cassetes, falta a quantidade
    assert validar_descricao(cards_padrao(AMOSTRAS), cassetes) != []  # nada preenchido


def test_texto_antigo_vira_card_livre_e_completar_acrescenta_as_amostras():
    cards = normalizar_descricao("Fragmento irregular, pardacento.")
    assert cards == [{"amostra_aghu": None, "mascara": "LIVRE", "valores": {"texto": "Fragmento irregular, pardacento."}}]
    assert descricao_texto(cards, AMOSTRAS).startswith("Fragmento irregular, pardacento.\nAmostra 1")
    assert [c["amostra_aghu"] for c in completar(cards, AMOSTRAS)] == [None, "1", "2", "3"]
    assert normalizar_descricao("  ") is None


def test_formato_invalido():
    for invalido in ([{"mascara": "XYZ"}], [{"mascara": "LIVRE", "valores": {"texto": ["lista"]}}],
                     [{"mascara": "BIOPSIA", "valores": {"cor": "roxo"}}], {"a": 1}):
        with pytest.raises(ValueError):
            normalizar_descricao(invalido)
