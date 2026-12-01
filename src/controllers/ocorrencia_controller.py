"""Registro de ocorrências físicas por número AGHU, antes e depois da abertura."""
from typing import Any

from fastapi import HTTPException

from ..helpers.audit_helper import registrar_auditoria
from ..providers.interfaces.aghu_solicitacao_provider_interface import AghuSolicitacaoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .solicitacao_controller import (
    PERFIS_POR_ETAPA, _agora, _login, _motivo_obrigatorio, _perfil, _validar_solicitacao,
)

TERMINAIS = {"CANCELADA", "DEVOLVIDA", "ARQUIVADO", "LAUDO_LIBERADO"}


async def consultar(numero: str, usuario: dict, provider: SolicitacaoProviderInterface) -> dict:
    """Obtém histórico operacional e ações permitidas para a situação atual."""
    numero = _validar_solicitacao(numero)
    registro = await provider.buscar_por_solicitacao(numero)
    exame = await provider.buscar_por_id(registro["id"]) if registro else None
    itens = await provider.ocorrencias(numero)
    etapa = exame["etapa_atual"] if exame else "RECEPCAO"
    encerrada = bool(exame and exame["status"] in TERMINAIS) or any(i["situacao"] == "CANCELADA" for i in itens)
    pode = not encerrada and _perfil(usuario) in PERFIS_POR_ETAPA.get(etapa, set())
    novas = ["ABERTA"] if pode else []
    if pode and not exame:
        novas.append("RECUSADA")
    for item in itens:
        acoes = []
        estado = item["situacao"]
        if pode and estado == "ABERTA":
            acoes.append("RESOLVIDA")
            if etapa == "RECEPCAO":
                acoes.extend(["DEVOLVIDA", "CANCELADA"])
        if pode and not exame and estado in {"RECUSADA", "DEVOLVIDA"}:
            acoes.extend(["REAPRESENTADA", "CANCELADA"])
        item["acoes"] = acoes
    bloqueada = encerrada or any(i["situacao"] in {"ABERTA", "DEVOLVIDA", "RECUSADA"} for i in itens)
    return {"itens": itens, "novas": novas, "bloqueia_abertura": bloqueada,
            "exame_id": registro["id"] if registro else None, "etapa": etapa}


async def registrar(numero: str, situacao: str, motivo: str, explicacao: str, ocorrencia_id: int | None,
                    usuario: dict, ip: str | None, provider: SolicitacaoProviderInterface,
                    aghu: AghuSolicitacaoProviderInterface) -> dict:
    """Valida a decisão e grava estado, autoria, histórico e encerramento juntos."""
    numero = _validar_solicitacao(numero)
    motivo = _motivo_obrigatorio(motivo)
    if not await provider.buscar_por_solicitacao(numero) and not await provider.ocorrencias(numero):
        if _perfil(usuario) != "RECEPCAO":
            raise HTTPException(403, "A triagem exige o perfil da recepção.")
        try:
            origem = await aghu.buscar_solicitacao(numero)
        except Exception:
            raise HTTPException(503, "AGHU indisponível para confirmar a solicitação.") from None
        if not origem:
            raise HTTPException(404, "Solicitação não encontrada no AGHU.")
    await provider.reservar_escrita()
    painel = await consultar(numero, usuario, provider)
    etapa, exame_id = painel["etapa"], painel["exame_id"]
    if _perfil(usuario) not in PERFIS_POR_ETAPA.get(etapa, set()):
        raise HTTPException(403, "O registro exige o perfil responsável pela etapa.")
    anterior = next((i for i in painel["itens"] if i["id"] == ocorrencia_id), None)
    permitidas = anterior["acoes"] if anterior else painel["novas"] if ocorrencia_id is None else []
    if situacao not in permitidas:
        raise HTTPException(409, "Esta decisão não está disponível na situação atual.")
    dados: dict[str, Any] = {"numero": numero, "exame": exame_id, "situacao": situacao, "motivo": motivo,
                             "usuario": _login(usuario), "agora": _agora(), "id": ocorrencia_id}
    try:
        if anterior:
            await provider.decidir_ocorrencia(dados)
        else:
            if any(i["situacao"] == situacao and i["motivo"] == motivo for i in painel["itens"]):
                raise HTTPException(409, "Esta ocorrência já está registrada.")
            dados["id"] = await provider.criar_ocorrencia(dados)
        if exame_id:
            if situacao in {"DEVOLVIDA", "CANCELADA"}:
                await provider.atualizar_etapa(exame_id, situacao, situacao, dados["agora"])
            await provider.inserir_movimentacao({
                **dados, "solicitacao_id": exame_id, "tipo": situacao, "etapa_origem": etapa,
                "etapa_destino": situacao if situacao in TERMINAIS else None,
            })
        await registrar_auditoria(
            provider.session, dados["usuario"], "NEGOCIO_CLINICO", f"OCORRENCIA_{situacao}",
            f"solicitacao:{exame_id}" if exame_id else f"triagem:{numero}",
            {"id": ocorrencia_id, "situacao": anterior["situacao"], "etapa": etapa} if anterior else None,
            {"id": dados["id"], "situacao": situacao, "motivo": motivo, "explicacao": explicacao.strip()}, ip, commit=False,
        )
        await provider.commit()
    except Exception:
        await provider.rollback()
        raise
    return await consultar(numero, usuario, provider)
