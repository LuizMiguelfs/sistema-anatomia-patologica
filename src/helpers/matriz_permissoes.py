"""Matriz inicial de permissões do SAP para revisão com o HC-UFPE (T05).

As permissões do formulário vêm da mesma definição usada pela API (FASES), evitando
uma segunda matriz inconsistente no frontend. Qualquer mutação exige verificação no servidor.
"""
from typing import Any, Dict, List

from .formularios_fase import FASES

PERFIS = ("RECEPCAO", "LABORATORIO", "RESIDENTE", "PRECEPTORIA", "CHEFIA")
TODOS = set(PERFIS)
#: Marcação manual de urgência (com justificativa e auditoria): a Recepção, na entrada do material,
#: e a Preceptoria, pela decisão clínica. Proposta para validação com a Chefia do UACAP.
MARCAR_URGENCIA = ("RECEPCAO", "PRECEPTORIA")


#: A Chefia acompanha o setor inteiro: vê todas as filas no menu.
VE_TODAS_AS_FILAS = ("CHEFIA",)


#: Filas que o perfil acompanha sem editar o formulário da fase.
FILAS_ACOMPANHADAS = {"PRECEPTORIA": ("MACROSCOPIA",)}


def fases_no_menu(perfil: str) -> List[str]:
    """Filas que o perfil vê no menu: as fases em que ele trabalha (edita o formulário) e as que
    acompanha (o patologista vê a Macroscopia).

    Início, Solicitações de exames e Configurações aparecem para todos. A tela do exame continua
    mostrando todas as fases (em leitura), para quem chegar ao exame por Solicitações.
    """
    p = str(perfil or "").upper()
    extras = FILAS_ACOMPANHADAS.get(p, ())
    return [f["etapa"] for f in FASES if p in VE_TODAS_AS_FILAS or p in f["salvar"] or f["etapa"] in extras]


def matriz_inicial() -> Dict[str, Any]:
    """Descreve o contrato inicial; não substitui a homologação da Chefia/Preceptoria."""
    return {
        "versao": "inicial-2026-12-02",
        "homologada_pelo_hc": False,
        "consulta": list(PERFIS),
        "retirada_credencial": ["RECEPCAO"],
        "desfazer_retirada_credencial": ["RECEPCAO"],
        "liberar_laudo": ["PRECEPTORIA"],
        "arquivar": ["PRECEPTORIA"],
        "marcar_urgencia": list(MARCAR_URGENCIA),
        "configuracoes": ["CHEFIA"],
        "filas_no_menu": {p: fases_no_menu(p) for p in PERFIS},
        "fases": {
            f["etapa"]: {
                "consultar": list(PERFIS),
                "editar": list(f["salvar"]),
                "concluir": list(f["concluir"]),
                "campos_restritos": {c["nome"]: list(c["perfis"]) for c in f["campos"] if "perfis" in c},
            }
            for f in FASES
        },
        "observacao": "Estação autenticada e ator que confirma a retirada podem ser pessoas diferentes; a ação usa o perfil da credencial confirmada. "
                      "Congelação é sempre urgente; a urgência vinda do AGHU não é retirada no SAP.",
    }


def capacidades_do_perfil(perfil: str) -> Dict[str, Any]:
    """Retorna ações atribuídas ao perfil local ativo na sessão."""
    p = str(perfil or "").upper()
    m = matriz_inicial()
    return {
        "perfil": p,
        "pode_consultar": p in m["consulta"],
        "pode_confirmar_retirada": p in m["retirada_credencial"],
        "pode_liberar_laudo": p in m["liberar_laudo"],
        "pode_arquivar": p in m["arquivar"],
        "pode_marcar_urgencia": p in m["marcar_urgencia"],
        "fases_no_menu": fases_no_menu(p),
        "fases": {
            etapa: {
                "pode_consultar": p in regras["consultar"],
                "pode_editar": p in regras["editar"],
                "pode_concluir": p in regras["concluir"],
            }
            for etapa, regras in m["fases"].items()
        },
    }
