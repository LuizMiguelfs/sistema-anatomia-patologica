"""Controller das fases do setor (MVP): fila de trabalho e formulário de cada fase.

Regras (decididas com a equipe):
* A fila mostra só as solicitações que estão naquela fase agora; urgentes no topo e, dentro de
  cada prioridade, da data da solicitação mais antiga para a mais recente (pedido no AGHU ou,
  sem ele, a abertura no SAP). Um alerta conta as urgentes que aguardam na fila.
* Concluídas continuam na mesma lista por DIAS_EDICAO_APOS_CONCLUSAO dias, para edição.
* "Salvar" grava o formulário sem exigir obrigatórios. "Concluído" exige os obrigatórios e
  envia a solicitação para a próxima fase (ou de volta à fase de origem, se ela veio por
  encaminhamento, como a IHQ pedida na Microscopia).
* Só o perfil responsável edita; os demais visualizam. Tudo fica auditado (RN-04).
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException

from ..helpers.aghu_csv_helper import identificar_amostras
from ..helpers.formularios_fase import (
    DIAS_EDICAO_APOS_CONCLUSAO, FASES, FASES_POR_ETAPA, campos_da_fase,
)
from ..helpers.macroscopia_cassetes import normalizar_cassetes, validar_dados_macroscopia
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .solicitacao_controller import (
    STATUS_ARQUIVADO, _agora, _solicitacao_ou_404, _esta_em_desvio, _exigir_sem_pendencias, _gravar,
    _login, _perfil, _status_derivado, acoes_urgencia, alerta_urgencia,
)
from .retirada_controller import normalizar_filtros_busca

logger = logging.getLogger("fases")

SITUACAO_RASCUNHO = "RASCUNHO"
SITUACAO_CONCLUIDA = "CONCLUIDA"
_MAX_TEXTO = 4000
_MAX_NUMERO = 10000


def _fase_ou_404(etapa: str) -> Dict[str, Any]:
    """Definição da fase pela etapa, ou 404."""
    fase = FASES_POR_ETAPA.get((etapa or "").strip().upper())
    if not fase:
        raise HTTPException(status_code=404, detail="Fase não encontrada.")
    return fase


def _limite_edicao() -> datetime:
    """Concluídas a partir deste instante (UTC) ainda podem ser editadas na fila."""
    return datetime.now(timezone.utc) - timedelta(days=DIAS_EDICAO_APOS_CONCLUSAO)


def _editavel_ate(concluido_em: Optional[str]) -> Optional[str]:
    """Data/hora (UTC) até quando a fase concluída aceita edição."""
    if not concluido_em:
        return None
    return (datetime.fromisoformat(concluido_em) + timedelta(days=DIAS_EDICAO_APOS_CONCLUSAO)).isoformat()


def _dentro_do_prazo(concluido_em: Optional[str]) -> bool:
    """True se a conclusão foi há menos de DIAS_EDICAO_APOS_CONCLUSAO dias."""
    return bool(concluido_em) and datetime.fromisoformat(concluido_em) >= _limite_edicao()


def _pode_editar_campo(campo: Dict[str, Any], perfil: str) -> bool:
    """Campos com `perfis` só são editados por esses perfis (ex.: diagnóstico pelo patologista)."""
    return perfil in campo.get("perfis", [perfil])


def formularios() -> List[Dict[str, Any]]:
    """Definições das fases e dos campos (provisórias até a reunião com o setor)."""
    return [
        {**f, "dias_edicao_apos_conclusao": DIAS_EDICAO_APOS_CONCLUSAO} for f in FASES
    ]


# --------------------------------------------------------------------------- #
# Fila da fase                                                                 #
# --------------------------------------------------------------------------- #
async def listar_fila(
    etapa: str, filtros: Dict[str, Any], pagina: int, limite: int, provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Pendentes da fase e concluídas recentes (ainda editáveis), paginadas, com o alerta de urgência."""
    fase = _fase_ou_404(etapa)
    pagina = max(pagina, 1)
    limite = min(max(limite, 1), 100)
    limpos = normalizar_filtros_busca(filtros)
    limpos["responsavel"] = (filtros.get("responsavel") or "").strip() or None
    desde = _limite_edicao().isoformat()
    itens = await provider.listar_fila(fase["etapa"], limpos, desde, limite, (pagina - 1) * limite)
    total = await provider.contar_fila(fase["etapa"], limpos, desde)
    return {
        "items": [
            {**i, "urgente": bool(i.get("urgente")), "pendente": bool(i.get("pendente")),
             "editavel_ate": None if i.get("pendente") else _editavel_ate(i.get("concluido_em"))}
            for i in itens
        ],
        "total": total, "pagina": pagina, "limite": limite,
        "alerta_urgencia": await alerta_urgencia(fase["etapa"], provider),
    }


# --------------------------------------------------------------------------- #
# Formulário da fase                                                           #
# --------------------------------------------------------------------------- #
def _normalizar_valor(campo: Dict[str, Any], valor: Any) -> Any:
    """Valida e normaliza o valor conforme o tipo do campo; vazio vira None."""
    rotulo = campo["rotulo"]
    if valor is None or (isinstance(valor, str) and not valor.strip()) or valor == []:
        return None
    tipo = campo["tipo"]
    if tipo in ("texto", "texto_longo"):
        if not isinstance(valor, (str, int, float)):
            raise HTTPException(status_code=422, detail=f"Valor inválido em '{rotulo}'.")
        texto = str(valor).strip()
        if len(texto) > _MAX_TEXTO:
            raise HTTPException(status_code=422, detail=f"'{rotulo}' passa de {_MAX_TEXTO} caracteres.")
        return texto
    if tipo == "numero":
        try:
            numero = int(str(valor).strip())
        except ValueError:
            raise HTTPException(status_code=422, detail=f"'{rotulo}' deve ser um número inteiro.")
        if not 0 <= numero <= _MAX_NUMERO:
            raise HTTPException(status_code=422, detail=f"'{rotulo}' deve estar entre 0 e {_MAX_NUMERO}.")
        return numero
    if tipo == "sim_nao":
        if not isinstance(valor, bool):
            raise HTTPException(status_code=422, detail=f"'{rotulo}' deve ser sim ou não.")
        return valor
    if tipo == "opcao":
        if valor not in campo.get("opcoes", []):
            raise HTTPException(status_code=422, detail=f"Opção inválida em '{rotulo}'.")
        return valor
    if tipo == "cassetes":
        try:
            return normalizar_cassetes(valor)
        except ValueError as erro:
            raise HTTPException(status_code=422, detail=f"{rotulo}: {erro}")
    raise HTTPException(status_code=422, detail=f"Tipo de campo desconhecido em '{rotulo}'.")


def _mesclar(
    campos: List[Dict[str, Any]], anteriores: Dict[str, Any], enviados: Dict[str, Any], perfil: str,
) -> Dict[str, Any]:
    """Aplica só os campos que o perfil pode editar; os demais mantêm o valor gravado."""
    por_nome = {c["nome"]: c for c in campos}
    desconhecidos = sorted(set(enviados) - set(por_nome))
    if desconhecidos:
        raise HTTPException(status_code=422, detail=f"Campo(s) não previsto(s) neste formulário: {', '.join(desconhecidos)}.")
    resultado: Dict[str, Any] = {}
    for campo in campos:
        nome = campo["nome"]
        if nome in enviados and _pode_editar_campo(campo, perfil):
            resultado[nome] = _normalizar_valor(campo, enviados[nome])
        else:
            resultado[nome] = anteriores.get(nome)
    return resultado


def campos_faltando(campos: List[Dict[str, Any]], dados: Dict[str, Any]) -> List[str]:
    """Rótulos dos campos obrigatórios ainda vazios."""
    return [c["rotulo"] for c in campos if c.get("obrigatorio") and dados.get(c["nome"]) in (None, "")]


def _exigir_obrigatorios(campos: List[Dict[str, Any]], dados: Dict[str, Any]) -> None:
    """422 listando os campos obrigatórios que faltam."""
    faltando = campos_faltando(campos, dados)
    if faltando:
        raise HTTPException(status_code=422, detail=f"Preencha os campos obrigatórios: {', '.join(faltando)}.")


def _exigir_cassetes(campos: List[Dict[str, Any]], dados: Dict[str, Any], amostras: List[Dict[str, Any]]) -> None:
    """422 se o campo de cassetes viola as regras de sequência, fragmentos ou amostras."""
    if any(c["tipo"] == "cassetes" for c in campos):
        erros = validar_dados_macroscopia(amostras, dados, concluindo=True)
        if erros:
            raise HTTPException(status_code=422, detail="Cassetes: " + "; ".join(erros))


async def obter_fase(
    etapa: str, solicitacao_id: int, usuario: Dict[str, Any], provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Formulário da fase para a solicitação, com o que o perfil pode fazer nele."""
    fase = _fase_ou_404(etapa)
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registro = await provider.buscar_fase(solicitacao_id, fase["etapa"])
    perfil = _perfil(usuario)
    pendente = solicitacao["etapa_atual"] == fase["etapa"] and solicitacao["status"] != STATUS_ARQUIVADO
    concluida_editavel = bool(
        registro and registro["situacao"] == SITUACAO_CONCLUIDA and not pendente
        and _dentro_do_prazo(registro.get("concluido_em"))
        and solicitacao["status"] not in {"CANCELADA", "DEVOLVIDA", "LAUDO_LIBERADO", STATUS_ARQUIVADO}
    )
    campos = campos_da_fase(fase["etapa"], solicitacao["tipo_exame"])
    pode_salvar = perfil in fase["salvar"] and (pendente or concluida_editavel)
    amostras = await provider.listar_amostras(solicitacao_id)
    return {
        "etapa": fase["etapa"], "rotulo": fase["rotulo"],
        "solicitacao": {
            "id": solicitacao["id"], "identificador_interno": solicitacao["identificador_interno"],
            "solicitacao_aghu": solicitacao["solicitacao_aghu"], "paciente_nome": solicitacao["paciente_nome"],
            "prontuario_aghu": solicitacao.get("prontuario_aghu"), "tipo_exame": solicitacao["tipo_exame"],
            "etapa_atual": solicitacao["etapa_atual"], "urgente": bool(solicitacao.get("urgente")),
            "urgencia_origem": solicitacao.get("urgencia_origem"), "urgencia_motivo": solicitacao.get("urgencia_motivo"),
            "urgencia_por": solicitacao.get("urgencia_por"), "urgencia_em": solicitacao.get("urgencia_em"),
            "pedido_aghu_em": solicitacao.get("pedido_aghu_em"), "criado_em": solicitacao.get("criado_em"),
            "amostras": identificar_amostras(solicitacao, amostras),
            **acoes_urgencia(solicitacao, usuario),
        },
        "situacao": registro["situacao"] if registro else None,
        "dados": registro["dados"] if registro else {},
        "salvo_por": registro["salvo_por"] if registro else None,
        "salvo_em": registro["salvo_em"] if registro else None,
        "concluido_por": registro["concluido_por"] if registro else None,
        "concluido_em": registro["concluido_em"] if registro else None,
        "editavel_ate": _editavel_ate(registro.get("concluido_em")) if concluida_editavel else None,
        "pendente": pendente,
        "pode_salvar": pode_salvar,
        "pode_concluir": perfil in fase["concluir"] and pendente,
        "campos": [{**c, "editavel": pode_salvar and _pode_editar_campo(c, perfil)} for c in campos],
    }


async def salvar_fase(
    etapa: str, solicitacao_id: int, enviados: Dict[str, Any], usuario: Dict[str, Any], ip: Optional[str],
    provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Salvar: grava o formulário (rascunho na fase atual, ou edição de fase concluída dentro do prazo)."""
    fase = _fase_ou_404(etapa)
    perfil = _perfil(usuario)
    if perfil not in fase["salvar"]:
        raise HTTPException(status_code=403, detail=f"Seu perfil não tem permissão para editar a fase {fase['rotulo']}.")
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registro = await provider.buscar_fase(solicitacao_id, fase["etapa"])
    pendente = solicitacao["etapa_atual"] == fase["etapa"] and solicitacao["status"] != STATUS_ARQUIVADO
    editando_concluida = bool(
        registro and registro["situacao"] == SITUACAO_CONCLUIDA and not pendente
        and _dentro_do_prazo(registro.get("concluido_em"))
        and solicitacao["status"] not in {"CANCELADA", "DEVOLVIDA", "LAUDO_LIBERADO", STATUS_ARQUIVADO}
    )
    if not (pendente or editando_concluida):
        raise HTTPException(status_code=409, detail=f"A solicitação não está na fase {fase['rotulo']} e não pode mais ser editada nela.")

    campos = campos_da_fase(fase["etapa"], solicitacao["tipo_exame"])
    anteriores = registro["dados"] if registro else {}
    dados = _mesclar(campos, anteriores, enviados, perfil)
    if editando_concluida:
        _exigir_obrigatorios(campos, dados)  # uma fase concluída não pode ficar incompleta
        _exigir_cassetes(campos, dados, await provider.listar_amostras(solicitacao_id))
    agora = _agora()
    try:
        await provider.salvar_fase({
            "solicitacao_id": solicitacao_id, "etapa": fase["etapa"], "dados": dados,
            "situacao": SITUACAO_CONCLUIDA if editando_concluida else SITUACAO_RASCUNHO,
            "usuario": _login(usuario), "agora": agora,
            "concluido_por": registro["concluido_por"] if editando_concluida else None,
            "concluido_em": registro["concluido_em"] if editando_concluida else None,
        })
        await _gravar(
            provider, usuario=usuario, ip=ip,
            acao=f"{'EDITAR_CONCLUIDA' if editando_concluida else 'SALVAR'}_{fase['etapa']}",
            solicitacao_id=solicitacao_id, anteriores=anteriores or None, novos=dados,
        )
        await provider.commit()
    except Exception as erro:
        await provider.rollback()
        logger.error("Falha em %s: %s", "SALVAR_FASE", erro.__class__.__name__)
        raise
    return await obter_fase(fase["etapa"], solicitacao_id, usuario, provider)


async def concluir_fase(
    etapa: str, solicitacao_id: int, enviados: Dict[str, Any], usuario: Dict[str, Any], ip: Optional[str],
    provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Concluído: exige os obrigatórios e envia a solicitação para a próxima fase."""
    fase = _fase_ou_404(etapa)
    perfil = _perfil(usuario)
    if perfil not in fase["concluir"]:
        raise HTTPException(status_code=403, detail=f"Seu perfil não tem permissão para concluir a fase {fase['rotulo']}.")
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    if solicitacao["etapa_atual"] != fase["etapa"] or solicitacao["status"] == STATUS_ARQUIVADO:
        raise HTTPException(status_code=409, detail=f"A solicitação não está pendente na fase {fase['rotulo']}.")
    await _exigir_sem_pendencias(provider, solicitacao_id)

    campos = campos_da_fase(fase["etapa"], solicitacao["tipo_exame"])
    registro = await provider.buscar_fase(solicitacao_id, fase["etapa"])
    anteriores = registro["dados"] if registro else {}
    dados = _mesclar(campos, anteriores, enviados, perfil)
    _exigir_obrigatorios(campos, dados)
    _exigir_cassetes(campos, dados, await provider.listar_amostras(solicitacao_id))

    # Veio por encaminhamento (ex.: IHQ pedida na Microscopia)? Volta à fase de origem.
    desvio = await _esta_em_desvio(provider, solicitacao)
    if desvio:
        destino, tipo_mov = desvio["etapa_origem"], "RETORNO"
    else:
        proximas = await provider.destinos(solicitacao["tipo_exame"], fase["etapa"], "AVANCO")
        if not proximas:
            raise HTTPException(status_code=409, detail=f"Não há próxima fase configurada após {fase['rotulo']} para {solicitacao['tipo_exame']}.")
        destino, tipo_mov = proximas[0], "CONCLUSAO"
    # A validação clínica termina antes da liberação oficial: nunca arquivar automaticamente.
    if destino == "ARQUIVO":
        destino = "AGUARDANDO_LIBERACAO"
    status = _status_derivado(destino)
    agora = _agora()
    login = _login(usuario)
    try:
        await provider.salvar_fase({
            "solicitacao_id": solicitacao_id, "etapa": fase["etapa"], "dados": dados, "situacao": SITUACAO_CONCLUIDA,
            "usuario": login, "agora": agora, "concluido_por": login, "concluido_em": agora,
        })
        await provider.inserir_movimentacao({
            "solicitacao_id": solicitacao_id, "tipo": tipo_mov, "etapa_origem": fase["etapa"],
            "etapa_destino": destino, "motivo": f"Fase {fase['rotulo']} concluída", "usuario": login, "agora": agora,
        })
        await provider.atualizar_etapa(solicitacao_id, destino, status, agora)
        await _gravar(
            provider, usuario=usuario, ip=ip, acao=f"CONCLUIR_{fase['etapa']}", solicitacao_id=solicitacao_id,
            anteriores={"etapa_atual": fase["etapa"], "formulario": anteriores or None},
            novos={"etapa_atual": destino, "status": status, "formulario": dados},
        )
        await provider.commit()
    except Exception as erro:
        await provider.rollback()
        logger.error("Falha em %s: %s", "CONCLUIR_FASE", erro.__class__.__name__)
        raise
    return await obter_fase(fase["etapa"], solicitacao_id, usuario, provider)

async def atribuir_responsavel(etapa: str, solicitacao_id: int, login: str, usuario: Dict[str, Any], ip: Optional[str],
                        provider: SolicitacaoProviderInterface) -> None:
    """Na macro, permite transferir a outro residente. Nas demais fases, o profissional confirma a própria posse."""
    fase = _fase_ou_404(etapa)
    etapa = fase["etapa"]
    perfil = _perfil(usuario)
    login = login.strip().lower()
    if perfil not in fase["salvar"] or (etapa != "MACROSCOPIA" and login != _login(usuario)):
        raise HTTPException(403, "Seu perfil não pode confirmar esta atribuição na fase.")
    exame = await _solicitacao_ou_404(provider, solicitacao_id)
    try:
        if not await provider.atribuir_responsavel(solicitacao_id, login, exame.get("responsavel"), etapa, perfil):
            raise HTTPException(409, "Confira o login do profissional ativo e atualize a fila da fase.")
        await _gravar(provider, usuario=usuario, ip=ip, acao="ATRIBUIR_MACRO" if etapa == "MACROSCOPIA" else "ASSUMIR_EXAME", solicitacao_id=solicitacao_id,
                      anteriores={"responsavel": exame.get("responsavel")}, novos={"responsavel": login})
        await provider.inserir_movimentacao({
            "solicitacao_id": solicitacao_id, "tipo": "ATRIBUICAO", "etapa_origem": etapa,
            "etapa_destino": None, "motivo": f"Responsável: {login}", "usuario": _login(usuario), "agora": _agora(),
        })
        await provider.commit()
    except Exception:
        await provider.rollback()
        raise
