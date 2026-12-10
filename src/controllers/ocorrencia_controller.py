"""Ocorrências da solicitação: devolução para correção, reapresentação, cancelamento e urgência.

Regras (decididas com o setor):
* Devolução para correção (o papel de "Notificação de não conformidades"): só depois que a
  solicitação foi aberta no SAP e antes da retirada, pela Recepção, com um ou mais motivos
  padronizados. A solicitação não se perde: fica na Recepção, sem poder ser retirada, até o
  material voltar corrigido ("reapresentação").
* Depois da retirada, nada volta à Recepção. Para corrigir, a solicitação é cancelada (pelo perfil
  da fase em que ela está, com motivo) e o setor de origem abre outra no AGHU.
* As marcações de urgência aparecem aqui, como ocorrências, e não no histórico de movimentações.
* Tudo fica auditado (NEGOCIO_CLINICO) na mesma transação.
"""
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException

from ..helpers.audit_helper import registrar_auditoria
from ..helpers.ocorrencias import MOTIVO_OUTROS, MOTIVOS_DEVOLUCAO, ROTULO_MOTIVO
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .solicitacao_controller import (
    PERFIL_RECEPCAO, PERFIS_POR_ETAPA, STATUS_ENCERRADOS, URGENCIA_TIPO_EXAME, _agora, _login,
    _motivo_obrigatorio, _perfil, _solicitacao_ou_404, acoes_urgencia,
)

logger = logging.getLogger("ocorrencias")

TIPO_DEVOLUCAO = "DEVOLUCAO"
TIPO_CANCELAMENTO = "CANCELAMENTO"
TIPO_NAO_CONFORMIDADE = "NAO_CONFORMIDADE"  # não conformidade registrada sem devolver o material
TIPO_OCORRENCIA = "OCORRENCIA"  # ocorrência livre (texto)
REGISTRADA = "REGISTRADA"
DEVOLVIDA = "DEVOLVIDA"  # devolução em aberto: aguardando o material corrigido
REAPRESENTADA = "REAPRESENTADA"
CANCELADA = "CANCELADA"
#: Situações em que a solicitação não pode mais ser cancelada.
SEM_CANCELAMENTO = STATUS_ENCERRADOS | {"LAUDO_LIBERADO", "AGUARDANDO_LIBERACAO"}
_MAX_TEXTO = 500


def _texto_opcional(valor: Optional[str]) -> Optional[str]:
    """Texto livre sem espaços nas pontas; None se vazio. 422 se passar do limite."""
    texto = (valor or "").strip()
    if len(texto) > _MAX_TEXTO:
        raise HTTPException(status_code=422, detail=f"O texto passa de {_MAX_TEXTO} caracteres.")
    return texto or None


def _devolucao_aberta(registros: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Devolução (ou não conformidade antiga) ainda sem reapresentação."""
    return next((r for r in registros if r["situacao"] in {"ABERTA", DEVOLVIDA} and not r.get("resolvido_em")), None)


def _motivos(registro: Dict[str, Any]) -> List[Dict[str, str]]:
    """Motivos padronizados gravados na ocorrência, com o rótulo do papel."""
    try:
        codigos = json.loads(registro.get("motivos") or "[]")
    except ValueError:
        codigos = []
    return [{"codigo": c, "rotulo": ROTULO_MOTIVO.get(c, c)} for c in codigos]


def _item_registro(registro: Dict[str, Any]) -> Dict[str, Any]:
    """Ocorrência gravada, no formato da tela."""
    tipo = registro.get("tipo") or ("DEVOLUCAO" if registro["situacao"] in {"ABERTA", DEVOLVIDA} else registro["situacao"])
    return {
        "id": registro["id"], "tipo": tipo, "situacao": registro["situacao"],
        "motivos": _motivos(registro), "motivo": registro.get("motivo"),
        "observacao": registro.get("observacao"), "resolucao": registro.get("resolucao"),
        "criado_por": registro["criado_por"], "criado_em": registro["criado_em"],
        "resolvido_por": registro.get("resolvido_por"), "resolvido_em": registro.get("resolvido_em"),
        "em_aberto": registro["situacao"] in {"ABERTA", DEVOLVIDA} and not registro.get("resolvido_em"),
    }


def _utc_iso(valor: Any) -> str:
    """Data da auditoria (gravada em UTC, às vezes sem o fuso) em ISO 8601 com o fuso explícito."""
    if isinstance(valor, datetime):
        quando = valor
    else:
        quando = datetime.fromisoformat(str(valor).strip().replace(" ", "T").replace("Z", "+00:00"))
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    return quando.isoformat()


def _item_urgencia(evento: Dict[str, Any]) -> Dict[str, Any]:
    """Marcação ou retirada de urgência (da auditoria), no formato da tela."""
    try:
        novos = json.loads(evento.get("dados_novos") or "{}")
    except ValueError:
        novos = {}
    criado = _utc_iso(evento["created_at"])
    return {
        "id": f"urgencia-{evento['id']}", "tipo": "URGENCIA",
        "situacao": "MARCADA" if evento["acao"] == "MARCAR_URGENCIA" else "RETIRADA",
        "motivos": [], "motivo": novos.get("motivo") or None, "observacao": None, "resolucao": None,
        "criado_por": evento["usuario"], "criado_em": criado, "resolvido_por": None, "resolvido_em": None,
        "em_aberto": False,
    }


def _acoes(solicitacao: Dict[str, Any], registros: List[Dict[str, Any]], usuario: Dict[str, Any],
           tem_fase: bool = False) -> Dict[str, Any]:
    """O que o perfil pode registrar agora (a API confere de novo ao gravar).

    Não conformidade só enquanto nenhuma fase registrou informação: depois que o material foi
    trabalhado, o que acontecer é registrado como ocorrência em texto.
    """
    pode_registrar = solicitacao["status"] != CANCELADA and solicitacao["etapa_atual"] != CANCELADA
    perfil = _perfil(usuario)
    aberta = _devolucao_aberta(registros)
    na_recepcao = (solicitacao["etapa_atual"] == "RECEPCAO" and not solicitacao.get("retirado_em")
                   and solicitacao["status"] not in STATUS_ENCERRADOS)
    return {
        "pode_devolver": perfil == PERFIL_RECEPCAO and na_recepcao and not aberta,
        "pode_reapresentar": perfil == PERFIL_RECEPCAO and na_recepcao and bool(aberta),
        "devolucao_aberta_id": aberta["id"] if aberta else None,
        "pode_cancelar": (solicitacao["status"] not in SEM_CANCELAMENTO
                          and perfil in PERFIS_POR_ETAPA.get(solicitacao["etapa_atual"], set())),
        "pode_registrar": pode_registrar,
        "pode_nao_conformidade": pode_registrar and not tem_fase,
        **acoes_urgencia(solicitacao, usuario),
    }


async def listar(solicitacao_id: int, usuario: Dict[str, Any], provider: SolicitacaoProviderInterface) -> Dict[str, Any]:
    """Ocorrências da solicitação (mais recente primeiro), ações permitidas e os motivos padronizados."""
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registros = await provider.ocorrencias_da_solicitacao(solicitacao_id)
    itens = [_item_registro(r) for r in registros]
    itens += [_item_urgencia(e) for e in await provider.urgencias_da_solicitacao(solicitacao_id)]
    if solicitacao.get("urgencia_origem") == URGENCIA_TIPO_EXAME:
        itens.append({
            "id": "urgencia-congelacao", "tipo": "URGENCIA", "situacao": "CONGELACAO", "motivos": [],
            "motivo": "Congelação é sempre urgente.", "observacao": None, "resolucao": None,
            "criado_por": solicitacao["criado_por"], "criado_em": solicitacao["criado_em"],
            "resolvido_por": None, "resolvido_em": None, "em_aberto": False,
        })
    itens.sort(key=lambda i: str(i["criado_em"]), reverse=True)
    return {
        "itens": itens,
        "acoes": _acoes(solicitacao, registros, usuario, await provider.tem_fase_registrada(solicitacao_id)),
        "motivos_devolucao": MOTIVOS_DEVOLUCAO,
    }


def _motivos_validados(motivos: List[str], outros: Optional[str]) -> tuple:
    """Códigos dos motivos do papel (pelo menos um, todos previstos), o texto de "Outros" e o resumo."""
    codigos = list(dict.fromkeys(str(m).strip().upper() for m in (motivos or []) if str(m).strip()))
    if not codigos:
        raise HTTPException(status_code=422, detail="Marque pelo menos um motivo da não conformidade.")
    desconhecidos = [c for c in codigos if c not in ROTULO_MOTIVO]
    if desconhecidos:
        raise HTTPException(status_code=422, detail=f"Motivo não previsto: {', '.join(desconhecidos)}.")
    outros = _texto_opcional(outros)
    if MOTIVO_OUTROS in codigos and not outros:
        raise HTTPException(status_code=422, detail="Descreva o motivo em \"Outros\".")
    rotulos = [ROTULO_MOTIVO[c] if c != MOTIVO_OUTROS else f"Outros: {outros}" for c in codigos]
    return codigos, outros, "; ".join(rotulos)[:_MAX_TEXTO]


async def _gravar(provider: SolicitacaoProviderInterface, usuario: Dict[str, Any], ip: Optional[str], acao: str,
                  solicitacao_id: int, anteriores: Optional[Dict[str, Any]], novos: Dict[str, Any]) -> None:
    """Auditoria NEGOCIO_CLINICO na transação em curso."""
    await registrar_auditoria(
        db=provider.session, usuario=_login(usuario), categoria="NEGOCIO_CLINICO", acao=acao,
        recurso=f"solicitacao:{solicitacao_id}", dados_anteriores=anteriores, dados_novos=novos,
        ip_origem=ip, commit=False,
    )


async def devolver(
    solicitacao_id: int, motivos: List[str], outros: Optional[str], observacao: Optional[str],
    usuario: Dict[str, Any], ip: Optional[str], provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Recepção devolve o material ao setor de origem para correção, com os motivos do papel."""
    if _perfil(usuario) != PERFIL_RECEPCAO:
        raise HTTPException(status_code=403, detail="Só a Recepção registra a devolução para correção.")
    codigos, outros, resumo = _motivos_validados(motivos, outros)
    observacao = _texto_opcional(observacao)

    await provider.reservar_escrita()
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registros = await provider.ocorrencias_da_solicitacao(solicitacao_id)
    acoes = _acoes(solicitacao, registros, usuario)
    if not acoes["pode_devolver"]:
        if _devolucao_aberta(registros):
            raise HTTPException(status_code=409, detail="A solicitação já está devolvida, aguardando o material corrigido.")
        raise HTTPException(status_code=409, detail="Só é possível devolver na Recepção, antes da retirada. "
                                                    "Depois dela, a solicitação é cancelada e o setor abre outra no AGHU.")
    agora = _agora()
    login = _login(usuario)
    try:
        ocorrencia_id = await provider.criar_ocorrencia({
            "numero": str(solicitacao["solicitacao_aghu"]), "exame": solicitacao_id, "tipo": TIPO_DEVOLUCAO,
            "situacao": DEVOLVIDA, "motivo": resumo, "motivos": json.dumps(codigos), "observacao": observacao,
            "agora": agora, "usuario": login,
        })
        await provider.inserir_movimentacao({
            "solicitacao_id": solicitacao_id, "tipo": "DEVOLUCAO", "etapa_origem": solicitacao["etapa_atual"],
            "etapa_destino": None, "motivo": resumo, "usuario": login, "agora": agora,
        })
        await _gravar(provider, usuario, ip, "OCORRENCIA_DEVOLVIDA", solicitacao_id, None, {
            "id": ocorrencia_id, "situacao": DEVOLVIDA, "motivos": codigos, "outros": outros,
            "observacao": observacao, "motivo": resumo,
        })
        await provider.commit()
    except Exception as erro:
        await provider.rollback()
        logger.error("Falha em %s: %s", "DEVOLVER", erro.__class__.__name__)
        raise
    return await listar(solicitacao_id, usuario, provider)


async def reapresentar(
    solicitacao_id: int, ocorrencia_id: int, observacao: Optional[str], usuario: Dict[str, Any],
    ip: Optional[str], provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Recepção registra que o material voltou corrigido: a devolução se encerra e a solicitação segue."""
    if _perfil(usuario) != PERFIL_RECEPCAO:
        raise HTTPException(status_code=403, detail="Só a Recepção registra a reapresentação do material.")
    observacao = _texto_opcional(observacao)
    await provider.reservar_escrita()
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registros = await provider.ocorrencias_da_solicitacao(solicitacao_id)
    aberta = _devolucao_aberta(registros)
    if not aberta or aberta["id"] != ocorrencia_id or not _acoes(solicitacao, registros, usuario)["pode_reapresentar"]:
        raise HTTPException(status_code=409, detail="Não há devolução em aberto para esta solicitação.")
    agora = _agora()
    login = _login(usuario)
    try:
        if not await provider.resolver_ocorrencia({
            "id": ocorrencia_id, "solicitacao_id": solicitacao_id, "situacao": REAPRESENTADA,
            "resolucao": observacao, "agora": agora, "usuario": login,
        }):
            raise HTTPException(status_code=409, detail="A devolução já foi encerrada. Atualize a tela.")
        await provider.inserir_movimentacao({
            "solicitacao_id": solicitacao_id, "tipo": "REAPRESENTACAO", "etapa_origem": solicitacao["etapa_atual"],
            "etapa_destino": None, "motivo": observacao or "Material reapresentado corrigido",
            "usuario": login, "agora": agora,
        })
        await _gravar(provider, usuario, ip, "OCORRENCIA_REAPRESENTADA", solicitacao_id,
                      {"id": ocorrencia_id, "situacao": aberta["situacao"]},
                      {"id": ocorrencia_id, "situacao": REAPRESENTADA, "motivo": observacao})
        await provider.commit()
    except Exception as erro:
        await provider.rollback()
        logger.error("Falha em %s: %s", "REAPRESENTAR", erro.__class__.__name__)
        raise
    return await listar(solicitacao_id, usuario, provider)


async def cancelar(
    solicitacao_id: int, motivo: Optional[str], usuario: Dict[str, Any], ip: Optional[str],
    provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Cancela a solicitação (encerra): pelo perfil da fase em que ela está, com motivo."""
    texto = _motivo_obrigatorio(motivo)
    if len(texto) > _MAX_TEXTO:
        raise HTTPException(status_code=422, detail=f"O motivo passa de {_MAX_TEXTO} caracteres.")
    await provider.reservar_escrita()
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registros = await provider.ocorrencias_da_solicitacao(solicitacao_id)
    if solicitacao["status"] in SEM_CANCELAMENTO:
        raise HTTPException(status_code=409, detail="Solicitação encerrada ou com o laudo em liberação: não pode ser cancelada.")
    if not _acoes(solicitacao, registros, usuario)["pode_cancelar"]:
        raise HTTPException(status_code=403, detail="O cancelamento é feito pelo perfil da fase em que a solicitação está.")
    agora = _agora()
    login = _login(usuario)
    etapa = solicitacao["etapa_atual"]
    try:
        aberta = _devolucao_aberta(registros)
        if aberta:  # a devolução em aberto se encerra junto
            await provider.resolver_ocorrencia({
                "id": aberta["id"], "solicitacao_id": solicitacao_id, "situacao": aberta["situacao"],
                "resolucao": "Solicitação cancelada", "agora": agora, "usuario": login,
            })
        ocorrencia_id = await provider.criar_ocorrencia({
            "numero": str(solicitacao["solicitacao_aghu"]), "exame": solicitacao_id, "tipo": TIPO_CANCELAMENTO,
            "situacao": CANCELADA, "motivo": texto, "motivos": None, "observacao": None,
            "agora": agora, "usuario": login,
        })
        await provider.atualizar_etapa(solicitacao_id, CANCELADA, CANCELADA, agora)
        await provider.inserir_movimentacao({
            "solicitacao_id": solicitacao_id, "tipo": "CANCELAMENTO", "etapa_origem": etapa,
            "etapa_destino": CANCELADA, "motivo": texto, "usuario": login, "agora": agora,
        })
        await _gravar(provider, usuario, ip, "OCORRENCIA_CANCELADA", solicitacao_id,
                      {"etapa_atual": etapa, "status": solicitacao["status"]},
                      {"id": ocorrencia_id, "situacao": CANCELADA, "motivo": texto, "etapa_atual": CANCELADA})
        await provider.commit()
    except Exception as erro:
        await provider.rollback()
        logger.error("Falha em %s: %s", "CANCELAR", erro.__class__.__name__)
        raise
    return await listar(solicitacao_id, usuario, provider)


async def registrar(
    solicitacao_id: int, nao_conformidade: bool, motivos: List[str], outros: Optional[str],
    descricao: Optional[str], devolver_material: bool, usuario: Dict[str, Any], ip: Optional[str],
    provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """"Registrar ocorrência": não conformidade (motivos do papel) ou ocorrência com texto livre.

    Na Recepção, antes da retirada, a não conformidade pode devolver o material ao setor de origem
    (`devolver_material`): vira a devolução para correção, que bloqueia a retirada. Fora disso, a
    ocorrência só fica registrada (não bloqueia nada) e auditada.
    """
    if nao_conformidade and devolver_material:
        return await devolver(solicitacao_id, motivos, outros, None, usuario, ip, provider)
    if nao_conformidade:
        codigos, outros, resumo = _motivos_validados(motivos, outros)
        tipo = TIPO_NAO_CONFORMIDADE
    else:
        resumo = _texto_opcional(descricao)
        if not resumo:
            raise HTTPException(status_code=422, detail="Descreva a ocorrência.")
        codigos, tipo = [], TIPO_OCORRENCIA

    await provider.reservar_escrita()
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registros = await provider.ocorrencias_da_solicitacao(solicitacao_id)
    acoes = _acoes(solicitacao, registros, usuario, await provider.tem_fase_registrada(solicitacao_id))
    if not acoes["pode_registrar"]:
        raise HTTPException(status_code=409, detail="A solicitação está cancelada.")
    if nao_conformidade and not acoes["pode_nao_conformidade"]:
        raise HTTPException(status_code=409, detail="O exame já tem informação registrada nas fases; não cabe mais "
                                                    "não conformidade. Registre a ocorrência descrevendo o que houve.")
    agora = _agora()
    login = _login(usuario)
    try:
        ocorrencia_id = await provider.criar_ocorrencia({
            "numero": str(solicitacao["solicitacao_aghu"]), "exame": solicitacao_id, "tipo": tipo,
            "situacao": REGISTRADA, "motivo": resumo, "motivos": json.dumps(codigos) if codigos else None,
            "observacao": None, "agora": agora, "usuario": login,
        })
        await _gravar(provider, usuario, ip, "OCORRENCIA_REGISTRADA", solicitacao_id, None, {
            "id": ocorrencia_id, "tipo": tipo, "etapa": solicitacao["etapa_atual"], "motivos": codigos,
            "outros": outros if nao_conformidade else None, "motivo": resumo,
        })
        await provider.commit()
    except Exception as erro:
        await provider.rollback()
        logger.error("Falha em %s: %s", "REGISTRAR_OCORRENCIA", erro.__class__.__name__)
        raise
    return await listar(solicitacao_id, usuario, provider)
