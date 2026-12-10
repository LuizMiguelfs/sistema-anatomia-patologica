"""Formulários das fases do setor e matriz de perfis do MVP.

PROVISÓRIO: os campos abaixo são um ponto de partida para a demonstração. O conteúdo real
de cada formulário (e quais campos são obrigatórios) será definido com o setor; trocar só
este arquivo basta, porque backend e frontend leem as definições daqui (RNF011).

Matriz de perfis (decidida com a equipe):
* Recepção marca o material como retirado (fora deste arquivo).
* Macroscopia: Residentes e técnicos (Laboratório): o material é dividido entre as nove pessoas
  da macro (reunião de 18/11).
* Congelação, Microscopia e Revisão de Lâmina: Residentes preenchem; o patologista
  (Preceptoria) revisa, valida e conclui.
* Processamento Técnico: Laboratório / Técnicos.
* IHQ: Residentes e patologistas (Preceptoria) preenchem e concluem, até o setor definir a equipe.
  Pedida na Microscopia, a IHQ corre em paralelo: a solicitação continua na Microscopia.
* Chefia e os demais perfis apenas visualizam.
"""
from typing import Any, Dict, List

from .coloracoes import COLORACOES
from .mascaras_macro import MASCARAS

PERFIL_RECEPCAO = "RECEPCAO"
PERFIL_LABORATORIO = "LABORATORIO"
PERFIL_RESIDENTE = "RESIDENTE"
PERFIL_PRECEPTORIA = "PRECEPTORIA"

#: Dias em que uma fase concluída continua na fila para edição.
DIAS_EDICAO_APOS_CONCLUSAO = 6

_OBSERVACOES: Dict[str, Any] = {
    "nome": "observacoes", "rotulo": "Observações", "tipo": "texto_longo", "obrigatorio": False,
}

#: Fases com fila própria, na ordem do menu. `salvar`/`concluir` = perfis com permissão.
FASES: List[Dict[str, Any]] = [
    {
        "etapa": "MACROSCOPIA", "rotulo": "Macroscopia", "grupo": "PRE_ANALITICA",
        "salvar": [PERFIL_RESIDENTE, PERFIL_LABORATORIO], "concluir": [PERFIL_RESIDENTE, PERFIL_LABORATORIO],
        "campos": [
            # O laudo macro é a descrição + os cassetes (sem campo de laudo à parte; reunião de 18/11).
            {"nome": "cassetes", "rotulo": "Cassetes", "tipo": "cassetes", "obrigatorio": True},
            # Um card por amostra, com a máscara do material: só o que muda é digitado (HC5 RF015).
            {"nome": "descricao_macroscopica", "rotulo": "Descrição macroscópica", "tipo": "descricao_amostras",
             "obrigatorio": True, "mascaras": MASCARAS},
            _OBSERVACOES,
        ],
    },
    {
        "etapa": "CONGELACAO", "rotulo": "Congelação", "grupo": "PRE_ANALITICA",
        "salvar": [PERFIL_RESIDENTE, PERFIL_PRECEPTORIA], "concluir": [PERFIL_PRECEPTORIA],
        "campos": [
            {"nome": "analise_preliminar", "rotulo": "Análise macroscópica preliminar", "tipo": "texto_longo", "obrigatorio": True},
            {"nome": "resultado", "rotulo": "Resultado da Congelação", "tipo": "texto_longo", "obrigatorio": True},
            {"nome": "bloco_avisado", "rotulo": "Bloco Cirúrgico avisado", "tipo": "sim_nao", "obrigatorio": True},
            _OBSERVACOES,
        ],
    },
    {
        "etapa": "PROCESSAMENTO", "rotulo": "Processamento Técnico", "grupo": "PRE_ANALITICA",
        "salvar": [PERFIL_LABORATORIO], "concluir": [PERFIL_LABORATORIO],
        "campos": [
            {"nome": "material_liquido", "rotulo": "Material líquido?", "tipo": "sim_nao", "obrigatorio": True,
             "tipos_exame": ["CG", "CCV"]},
            {"nome": "cell_block", "rotulo": "Tem fragmento (cell-block)?", "tipo": "sim_nao", "obrigatorio": False,
             "tipos_exame": ["CG", "CCV"]},
            # HP: os cassetes vêm da macro; uma lâmina HE por cassete e as especiais acrescentadas aqui.
            {"nome": "laminas", "rotulo": "Lâminas", "tipo": "laminas", "obrigatorio": True, "tipos_exame": ["HP"],
             "coloracoes": COLORACOES},
            {"nome": "qtd_laminas", "rotulo": "Nº de lâminas", "tipo": "numero", "obrigatorio": True, "tipos_exame": ["CG", "CCV"]},
            {"nome": "coloracao", "rotulo": "Coloração", "tipo": "texto", "obrigatorio": False, "tipos_exame": ["CG", "CCV"]},
            _OBSERVACOES,
        ],
    },
    {
        "etapa": "IHQ", "rotulo": "IHQ", "grupo": "PRE_ANALITICA",
        "salvar": [PERFIL_RESIDENTE, PERFIL_PRECEPTORIA], "concluir": [PERFIL_RESIDENTE, PERFIL_PRECEPTORIA],
        "campos": [
            {"nome": "marcadores", "rotulo": "Marcadores (anticorpos)", "tipo": "texto", "obrigatorio": True},
            {"nome": "qtd_laminas", "rotulo": "Nº de lâminas", "tipo": "numero", "obrigatorio": True},
            {"nome": "resultado", "rotulo": "Resultado / laudo da IHQ", "tipo": "texto_longo", "obrigatorio": True},
            _OBSERVACOES,
        ],
    },
    {
        "etapa": "MICROSCOPIA", "rotulo": "Microscopia", "grupo": "ANALITICA",
        "salvar": [PERFIL_RESIDENTE, PERFIL_PRECEPTORIA], "concluir": [PERFIL_PRECEPTORIA],
        "campos": [
            {"nome": "pre_laudo", "rotulo": "Pré-laudo (Residente)", "tipo": "texto_longo", "obrigatorio": True},
            {"nome": "diagnostico", "rotulo": "Diagnóstico validado (Patologista)", "tipo": "texto_longo", "obrigatorio": True,
             "perfis": [PERFIL_PRECEPTORIA]},
            _OBSERVACOES,
        ],
    },
    {
        "etapa": "REVISAO", "rotulo": "Revisão de Lâmina", "grupo": "ANALITICA",
        "salvar": [PERFIL_RESIDENTE, PERFIL_PRECEPTORIA], "concluir": [PERFIL_PRECEPTORIA],
        "campos": [
            {"nome": "qtd_laminas", "rotulo": "Nº de lâminas revistas", "tipo": "numero", "obrigatorio": True},
            {"nome": "pre_laudo", "rotulo": "Pré-laudo (Residente)", "tipo": "texto_longo", "obrigatorio": True},
            {"nome": "diagnostico", "rotulo": "Diagnóstico validado (Patologista)", "tipo": "texto_longo", "obrigatorio": True,
             "perfis": [PERFIL_PRECEPTORIA]},
            _OBSERVACOES,
        ],
    },
]

FASES_POR_ETAPA: Dict[str, Dict[str, Any]] = {f["etapa"]: f for f in FASES}

#: Fase que corre em paralelo quando pedida a partir de outra (a Microscopia pede IHQ e segue com
#: o exame): a solicitação fica nas duas filas até a IHQ ser concluída.
ETAPA_IHQ = "IHQ"

#: Fases em que o residente escreve um pré-laudo e o patologista valida e conclui. O valor é o
#: campo do residente: preenchido num rascunho = a solicitação aguarda o patologista (painel).
CAMPO_PRE_LAUDO: Dict[str, str] = {
    "CONGELACAO": "analise_preliminar",
    "MICROSCOPIA": "pre_laudo",
    "REVISAO": "pre_laudo",
}


def campos_da_fase(etapa: str, tipo_exame: str) -> List[Dict[str, Any]]:
    """Campos do formulário da fase que se aplicam ao tipo de exame da solicitação."""
    fase = FASES_POR_ETAPA[etapa]
    return [c for c in fase["campos"] if tipo_exame in c.get("tipos_exame", [tipo_exame])]