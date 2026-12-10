"""Cassetes da Macroscopia e lâminas do Processamento no formulário das fases."""
from fastapi import HTTPException

from src.controllers import fase_controller as fc
from src.helpers.formularios_fase import campos_da_fase
from src.helpers.processamento_laminas import laminas_padrao, normalizar_laminas, validar_laminas

AMOSTRAS = [{"amostra_aghu": 1, "descricao": "Útero"}, {"amostra_aghu": 2, "descricao": "Linfonodos"}]


def campos():
    return campos_da_fase("MACROSCOPIA", "HP")


def cas(amostra, frag=1, varios=False, desc="Fragmento"):
    return {"amostra_aghu": amostra, "descricao": desc, "fragmentos": None if varios else frag, "fragmentos_varios": varios}


def codigo(funcao, *args):
    try:
        funcao(*args)
    except HTTPException as exc:
        return exc.status_code, str(exc.detail)
    return 200, ""


def test_macroscopia_tem_descricao_e_cassetes_sem_laudo_a_parte_nem_coloracao():
    [c] = [c for c in campos() if c["tipo"] == "cassetes"]
    assert c["nome"] == "cassetes" and c["obrigatorio"] is True and "coloracoes" not in c
    assert "laudo_macroscopico" not in {c["nome"] for c in campos()}


def test_laboratorio_tambem_faz_a_macroscopia():
    from src.helpers.formularios_fase import FASES_POR_ETAPA
    assert {"RESIDENTE", "LABORATORIO"} <= set(FASES_POR_ETAPA["MACROSCOPIA"]["salvar"])
    assert {"RESIDENTE", "LABORATORIO"} <= set(FASES_POR_ETAPA["MACROSCOPIA"]["concluir"])


def test_salvar_aceita_rascunho_incompleto_e_limpa_os_dados():
    rascunho = [cas("1"), {"descricao": "", "fragmentos": None, "fragmentos_varios": False, "x": 1}]
    dados = fc._mesclar(campos(), {}, {"cassetes": rascunho}, "LABORATORIO")
    assert dados["cassetes"][0]["amostra_aghu"] == "1"
    assert "x" not in dados["cassetes"][1]


def test_lista_vazia_conta_como_campo_obrigatorio_vazio():
    dados = fc._mesclar(campos(), {}, {"cassetes": []}, "RESIDENTE")
    assert dados["cassetes"] is None
    assert "Cassetes" in fc.campos_faltando(campos(), dados)


def test_concluir_exige_cassete_em_toda_amostra():
    assert codigo(fc._exigir_cassetes, campos(), {"cassetes": [cas("1"), cas("1", varios=True), cas("2")]}, AMOSTRAS)[0] == 200
    status, detalhe = codigo(fc._exigir_cassetes, campos(), {"cassetes": [cas("1")]}, AMOSTRAS)
    assert status == 422 and "amostra 2" in detalhe


def test_processamento_hp_tem_laminas_e_citologia_mantem_os_campos_proprios():
    hp = {c["nome"] for c in campos_da_fase("PROCESSAMENTO", "HP")}
    cito = {c["nome"] for c in campos_da_fase("PROCESSAMENTO", "CG")}
    assert "laminas" in hp and "qtd_laminas" not in hp and "qtd_blocos" not in hp
    assert {"qtd_laminas", "coloracao", "material_liquido"} <= cito and "laminas" not in cito


def test_uma_lamina_he_por_cassete_e_a_especial_gerada_no_processamento():
    """Reunião de 18/11: 10 cassetes, um com Giemsa, geram 11 lâminas."""
    cassetes = [{"identificacao": chr(65 + i)} for i in range(10)]
    laminas = laminas_padrao(cassetes)
    assert len(laminas) == 10 and {l["coloracao"] for l in laminas} == {"HE"}
    laminas = normalizar_laminas([*laminas, {"cassete": "D", "coloracao": "GI"}])  # "Gerar nova lâmina"
    assert len(laminas) == 11
    assert [l for l in laminas if l["cassete"] == "D"] == [
        {"identificacao": "D-1", "cassete": "D", "coloracao": "HE"},
        {"identificacao": "D-2", "cassete": "D", "coloracao": "GI"}]


def test_gerar_nova_lamina_renumera_dentro_do_cassete():
    laminas = normalizar_laminas([{"cassete": "b", "coloracao": "he"}, {"cassete": "A", "coloracao": "HE"},
                                  {"cassete": "A", "coloracao": "PAS"}])
    assert [l["identificacao"] for l in laminas] == ["A-1", "A-2", "B-1"]
    for invalida in ([{"cassete": "A", "coloracao": "XYZ"}], [{"cassete": "", "coloracao": "HE"}], "A-1"):
        try:
            normalizar_laminas(invalida)
            raise AssertionError(invalida)
        except ValueError:
            pass


def test_concluir_exige_lamina_em_todo_cassete_e_so_de_cassetes_da_macro():
    cassetes = [{"identificacao": "A"}, {"identificacao": "B"}]
    assert validar_laminas(cassetes, normalizar_laminas([{"cassete": "A", "coloracao": "HE"}, {"cassete": "B", "coloracao": "HE"}])) == []
    erros = validar_laminas(cassetes, normalizar_laminas([{"cassete": "A", "coloracao": "HE"}, {"cassete": "C", "coloracao": "HE"}]))
    assert "Cassete sem lâmina: B." in erros and any("C" in e for e in erros)
    assert validar_laminas([], []) != []
