"""Controller das fases do setor (MVP): fila de trabalho e formulário de cada fase.

Regras (decididas com a equipe):
* A fila mostra só as solicitações que estão naquela fase agora; urgentes no topo e, dentro de
  cada prioridade, da data da solicitação mais antiga para a mais recente (pedido no AGHU ou,
  sem ele, a abertura no SAP). Um alerta conta as urgentes que aguardam na fila.
* Concluídas continuam na mesma lista por DIAS_EDICAO_APOS_CONCLUSAO dias, para edição.
* "Salvar" grava o formulário sem exigir obrigatórios. "Concluído" exige os obrigatórios e
  envia a solicitação para a próxima fase (ou de volta à fase de origem, se ela veio por
  encaminhamento).
* A IHQ pedida na Microscopia corre em paralelo: a solicitação fica na Microscopia e também na
  fila da IHQ; concluir a IHQ só fecha o formulário dela. A Microscopia pode concluir com a IHQ
  em andamento (a tela pede confirmação).
* Só o perfil responsável edita; os demais visualizam. Tudo fica auditado (RN-04).
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException

from ..helpers.aghu_csv_helper import amostras_da_lista, identificar_amostras
from ..helpers.formularios_fase import (
    DIAS_EDICAO_APOS_CONCLUSAO, ETAPA_IHQ, FASES, FASES_POR_ETAPA, campos_da_fase,
)
from ..helpers.macroscopia_cassetes import letrar, normalizar_cassetes, validar_dados_macroscopia
from ..helpers.mascaras_macro import completar, normalizar_descricao, validar_descricao
from ..helpers.processamento_laminas import laminas_padrao, normalizar_laminas, validar_laminas
from ..helpers.matriz_permissoes import fases_no_menu
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface
from .solicitacao_controller import (
    STATUS_ARQUIVADO, STATUS_ENCERRADOS, _agora, _solicitacao_ou_404, _esta_em_desvio, _exigir_sem_pendencias, _gravar,
    _login, _perfil, _status_derivado, acoes_urgencia, alerta_urgencia, ihq_em_andamento,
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


def _ihq_paralela(etapa: str, solicitacao: Dict[str, Any]) -> bool:
    """IHQ pedida a partir de outra fase: o formulário corre sem mudar a etapa da solicitação."""
    return etapa == ETAPA_IHQ and solicitacao["etapa_atual"] != ETAPA_IHQ


def _pendente(etapa: str, solicitacao: Dict[str, Any], registro: Optional[Dict[str, Any]]) -> bool:
    """A fase está em aberto para a solicitação: é a etapa atual ou uma IHQ paralela não concluída."""
    if solicitacao["status"] == STATUS_ARQUIVADO:
        return False
    if solicitacao["etapa_atual"] == etapa:
        return True
    return bool(
        _ihq_paralela(etapa, solicitacao) and solicitacao["status"] not in STATUS_ENCERRADOS
        and registro and registro["situacao"] != SITUACAO_CONCLUIDA
    )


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
    usuario: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Pendentes da fase e concluídas recentes (ainda editáveis), paginadas, com o alerta de urgência.

    Cada perfil só abre as filas da sua parte do setor (as do menu); o exame em si continua
    consultável pela tela do exame.
    """
    fase = _fase_ou_404(etapa)
    if usuario is not None and fase["etapa"] not in fases_no_menu(_perfil(usuario)):
        raise HTTPException(403, "Esta fila não faz parte do seu perfil.")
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
             "aguardando_validacao": bool(i.get("aguardando_validacao")),
             "aguardando_liberacao": bool(i.get("aguardando_liberacao")),
             "amostras": amostras_da_lista(i),
             "editavel_ate": None if i.get("pendente") or i.get("aguardando_liberacao") else _editavel_ate(i.get("concluido_em"))}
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
    if tipo == "descricao_amostras":
        try:
            return normalizar_descricao(valor)
        except ValueError as erro:
            raise HTTPException(status_code=422, detail=f"{rotulo}: {erro}")
    if tipo in ("cassetes", "laminas"):
        try:
            return normalizar_cassetes(valor) if tipo == "cassetes" else normalizar_laminas(valor)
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


def _tem_campo(campos: List[Dict[str, Any]], tipo: str) -> bool:
    return any(c["tipo"] == tipo for c in campos)


async def _cassetes_da_macro(solicitacao_id: int, provider: SolicitacaoProviderInterface) -> List[Dict[str, Any]]:
    """Cassetes registrados na Macroscopia, já com as letras A, B, C... (vazio se não houver)."""
    macro = await provider.buscar_fase(solicitacao_id, "MACROSCOPIA")
    cassetes = (macro["dados"].get("cassetes") if macro else None) or []
    return letrar(cassetes, await provider.listar_amostras(solicitacao_id)) or []


async def _preparar(campos: List[Dict[str, Any]], dados: Dict[str, Any], solicitacao_id: int,
                    provider: SolicitacaoProviderInterface) -> Dict[str, Any]:
    """Dá as letras dos cassetes (A, B, C... na solicitação inteira, na ordem das amostras)."""
    if _tem_campo(campos, "cassetes") and dados.get("cassetes"):
        dados = {**dados, "cassetes": letrar(dados["cassetes"], await provider.listar_amostras(solicitacao_id))}
    return dados


def _exigir_descricao(campos: List[Dict[str, Any]], dados: Dict[str, Any]) -> None:
    """422 se nenhuma amostra foi descrita por completo na máscara."""
    for campo in campos:
        if campo["tipo"] == "descricao_amostras":
            erros = validar_descricao(normalizar_descricao(dados.get(campo["nome"])), dados.get("cassetes") or [])
            if erros:
                raise HTTPException(status_code=422, detail=f"{campo['rotulo']}: " + " ".join(erros))


async def _exigir_laminas(campos: List[Dict[str, Any]], dados: Dict[str, Any], solicitacao_id: int,
                          provider: SolicitacaoProviderInterface) -> None:
    """422 se alguma lâmina não é de um cassete da macro ou se algum cassete ficou sem lâmina."""
    if _tem_campo(campos, "laminas"):
        erros = validar_laminas(await _cassetes_da_macro(solicitacao_id, provider), dados.get("laminas"))
        if erros:
            raise HTTPException(status_code=422, detail="Lâminas: " + " ".join(erros))


async def _cabecalho(
    solicitacao: Dict[str, Any], usuario: Dict[str, Any], provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Dados do paciente e da solicitação mostrados no topo do exame e dos formulários."""
    amostras = await provider.listar_amostras(solicitacao["id"])
    return {
        "id": solicitacao["id"], "identificador_interno": solicitacao["identificador_interno"],
        "solicitacao_aghu": solicitacao["solicitacao_aghu"], "paciente_nome": solicitacao["paciente_nome"],
        "prontuario_aghu": solicitacao.get("prontuario_aghu"), "tipo_exame": solicitacao["tipo_exame"],
        "etapa_atual": solicitacao["etapa_atual"], "status": solicitacao.get("status"),
        "urgente": bool(solicitacao.get("urgente")),
        "urgencia_origem": solicitacao.get("urgencia_origem"), "urgencia_motivo": solicitacao.get("urgencia_motivo"),
        "urgencia_por": solicitacao.get("urgencia_por"), "urgencia_em": solicitacao.get("urgencia_em"),
        "pedido_aghu_em": solicitacao.get("pedido_aghu_em"), "recebido_aghu_em": solicitacao.get("recebido_aghu_em"),
        "criado_em": solicitacao.get("criado_em"), "retirado_em": solicitacao.get("retirado_em"),
        "retirado_por": solicitacao.get("retirado_por"), "responsavel": solicitacao.get("responsavel"),
        "origem_aghu": solicitacao.get("origem_aghu"), "unidade_solicitante": solicitacao.get("unidade_solicitante"),
        "especialidade_solicitante": solicitacao.get("especialidade_solicitante"),
        "amostras": identificar_amostras(solicitacao, amostras),
        **acoes_urgencia(solicitacao, usuario),
    }


async def obter_fase(
    etapa: str, solicitacao_id: int, usuario: Dict[str, Any], provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Formulário da fase para a solicitação, com o que o perfil pode fazer nele."""
    fase = _fase_ou_404(etapa)
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registro = await provider.buscar_fase(solicitacao_id, fase["etapa"])
    perfil = _perfil(usuario)
    pendente = _pendente(fase["etapa"], solicitacao, registro)
    concluida_editavel = bool(
        registro and registro["situacao"] == SITUACAO_CONCLUIDA and not pendente
        and _dentro_do_prazo(registro.get("concluido_em"))
        and solicitacao["status"] not in {"CANCELADA", "DEVOLVIDA", "LAUDO_LIBERADO", STATUS_ARQUIVADO}
    )
    campos = campos_da_fase(fase["etapa"], solicitacao["tipo_exame"])
    pode_salvar = perfil in fase["salvar"] and (pendente or concluida_editavel)
    dados = await _preparar(campos, dict(registro["dados"]) if registro else {}, solicitacao_id, provider)
    for campo in campos:
        if campo["tipo"] == "descricao_amostras":  # um card por amostra, já com a máscara do material
            dados[campo["nome"]] = completar(normalizar_descricao(dados.get(campo["nome"])),
                                             await provider.listar_amostras(solicitacao_id))
    cassetes_macro = None
    if _tem_campo(campos, "laminas"):
        cassetes_macro = await _cassetes_da_macro(solicitacao_id, provider)
        if not dados.get("laminas"):
            dados["laminas"] = laminas_padrao(cassetes_macro) or None  # sugestão: HE + especiais da macro
    return {
        "etapa": fase["etapa"], "rotulo": fase["rotulo"],
        "solicitacao": await _cabecalho(solicitacao, usuario, provider),
        "situacao": registro["situacao"] if registro else None,
        "dados": dados,
        "cassetes_macro": cassetes_macro,
        "salvo_por": registro["salvo_por"] if registro else None,
        "salvo_em": registro["salvo_em"] if registro else None,
        "concluido_por": registro["concluido_por"] if registro else None,
        "concluido_em": registro["concluido_em"] if registro else None,
        "editavel_ate": _editavel_ate(registro.get("concluido_em")) if concluida_editavel else None,
        "pendente": pendente,
        "pode_salvar": pode_salvar,
        "pode_concluir": perfil in fase["concluir"] and pendente,
        # A Microscopia pode concluir com IHQ em andamento, mas a tela pede confirmação antes.
        "ihq_em_andamento": fase["etapa"] != ETAPA_IHQ and await ihq_em_andamento(provider, solicitacao),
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
    pendente = _pendente(fase["etapa"], solicitacao, registro)
    editando_concluida = bool(
        registro and registro["situacao"] == SITUACAO_CONCLUIDA and not pendente
        and _dentro_do_prazo(registro.get("concluido_em"))
        and solicitacao["status"] not in {"CANCELADA", "DEVOLVIDA", "LAUDO_LIBERADO", STATUS_ARQUIVADO}
    )
    if not (pendente or editando_concluida):
        raise HTTPException(status_code=409, detail=f"A solicitação não está na fase {fase['rotulo']} e não pode mais ser editada nela.")

    campos = campos_da_fase(fase["etapa"], solicitacao["tipo_exame"])
    anteriores = registro["dados"] if registro else {}
    dados = await _preparar(campos, _mesclar(campos, anteriores, enviados, perfil), solicitacao_id, provider)
    if editando_concluida:
        _exigir_obrigatorios(campos, dados)  # uma fase concluída não pode ficar incompleta
        _exigir_cassetes(campos, dados, await provider.listar_amostras(solicitacao_id))
        _exigir_descricao(campos, dados)
        await _exigir_laminas(campos, dados, solicitacao_id, provider)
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
    registro = await provider.buscar_fase(solicitacao_id, fase["etapa"])
    if not _pendente(fase["etapa"], solicitacao, registro):
        raise HTTPException(status_code=409, detail=f"A solicitação não está pendente na fase {fase['rotulo']}.")
    await _exigir_sem_pendencias(provider, solicitacao_id)

    campos = campos_da_fase(fase["etapa"], solicitacao["tipo_exame"])
    anteriores = registro["dados"] if registro else {}
    dados = await _preparar(campos, _mesclar(campos, anteriores, enviados, perfil), solicitacao_id, provider)
    _exigir_obrigatorios(campos, dados)
    _exigir_cassetes(campos, dados, await provider.listar_amostras(solicitacao_id))
    _exigir_descricao(campos, dados)
    await _exigir_laminas(campos, dados, solicitacao_id, provider)

    if _ihq_paralela(fase["etapa"], solicitacao):
        return await _concluir_ihq_paralela(fase, solicitacao, anteriores, dados, usuario, ip, provider)

    # Veio por encaminhamento? Volta à fase de origem.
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

async def _concluir_ihq_paralela(
    fase: Dict[str, Any], solicitacao: Dict[str, Any], anteriores: Dict[str, Any], dados: Dict[str, Any],
    usuario: Dict[str, Any], ip: Optional[str], provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Conclui a IHQ paralela: fecha o formulário dela; a etapa da solicitação não muda."""
    solicitacao_id = solicitacao["id"]
    agora = _agora()
    login = _login(usuario)
    try:
        await provider.salvar_fase({
            "solicitacao_id": solicitacao_id, "etapa": fase["etapa"], "dados": dados, "situacao": SITUACAO_CONCLUIDA,
            "usuario": login, "agora": agora, "concluido_por": login, "concluido_em": agora,
        })
        await provider.inserir_movimentacao({
            "solicitacao_id": solicitacao_id, "tipo": "CONCLUSAO_IHQ", "etapa_origem": fase["etapa"],
            "etapa_destino": None, "motivo": f"Fase {fase['rotulo']} concluída", "usuario": login, "agora": agora,
        })
        await _gravar(
            provider, usuario=usuario, ip=ip, acao=f"CONCLUIR_{fase['etapa']}", solicitacao_id=solicitacao_id,
            anteriores={"ihq": "EM_ANDAMENTO", "formulario": anteriores or None},
            novos={"ihq": SITUACAO_CONCLUIDA, "formulario": dados},
        )
        await provider.commit()
    except Exception as erro:
        await provider.rollback()
        logger.error("Falha em %s: %s", "CONCLUIR_FASE", erro.__class__.__name__)
        raise
    return await obter_fase(fase["etapa"], solicitacao_id, usuario, provider)


# --------------------------------------------------------------------------- #
# Linha do tempo do exame                                                      #
# --------------------------------------------------------------------------- #
_LIMITE_PASSOS = 15


async def _caminho_do_tipo(tipo_exame: str, provider: SolicitacaoProviderInterface) -> List[str]:
    """Fases do caminho padrão do tipo (avanços a partir da Recepção), na ordem."""
    caminho: List[str] = []
    etapa = "RECEPCAO"
    for _ in range(_LIMITE_PASSOS):
        proximas = await provider.destinos(tipo_exame, etapa, "AVANCO")
        if not proximas or proximas[0] in caminho:
            break
        etapa = proximas[0]
        if etapa not in FASES_POR_ETAPA:
            break
        caminho.append(etapa)
    return caminho


async def linha_do_tempo(
    solicitacao_id: int, usuario: Dict[str, Any], provider: SolicitacaoProviderInterface,
) -> Dict[str, Any]:
    """Cabeçalho do exame e as fases que ele percorre (caminho do tipo + fases abertas fora dele).

    Estados: CONCLUIDA, ATUAL (a etapa da solicitação), EM_ANDAMENTO (IHQ paralela),
    INICIADA (formulário salvo fora da etapa atual) e FUTURA.
    """
    solicitacao = await _solicitacao_ou_404(provider, solicitacao_id)
    registros = {
        f["etapa"]: r for f in FASES
        if (r := await provider.buscar_fase(solicitacao_id, f["etapa"]))
    }
    etapas = await _caminho_do_tipo(solicitacao["tipo_exame"], provider)
    # Fases fora do caminho padrão (IHQ pedida, Revisão por encaminhamento...) entram no fim, na ordem do menu.
    for fase in FASES:
        if fase["etapa"] not in etapas and (fase["etapa"] in registros or fase["etapa"] == solicitacao["etapa_atual"]):
            etapas.append(fase["etapa"])
    arquivada = solicitacao["status"] == STATUS_ARQUIVADO
    itens = []
    for etapa in etapas:
        registro = registros.get(etapa)
        if solicitacao["etapa_atual"] == etapa and not arquivada:
            estado = "ATUAL"
        elif _ihq_paralela(etapa, solicitacao) and _pendente(etapa, solicitacao, registro):
            estado = "EM_ANDAMENTO"
        elif registro and registro["situacao"] == SITUACAO_CONCLUIDA:
            estado = "CONCLUIDA"
        elif registro:
            estado = "INICIADA"
        else:
            estado = "FUTURA"
        itens.append({
            "etapa": etapa, "rotulo": FASES_POR_ETAPA[etapa]["rotulo"], "estado": estado,
            "paralela": _ihq_paralela(etapa, solicitacao),
            "concluido_por": registro["concluido_por"] if registro else None,
            "concluido_em": registro["concluido_em"] if registro else None,
        })
    return {"solicitacao": await _cabecalho(solicitacao, usuario, provider), "etapas": itens}


async def profissionais_da_fase(etapa: str, usuario: Dict[str, Any],
                                provider: SolicitacaoProviderInterface) -> List[Dict[str, Any]]:
    """Quem pode ficar responsável pelos exames da fase: usuários ativos dos perfis que a editam."""
    fase = _fase_ou_404(etapa)
    if fase["etapa"] not in fases_no_menu(_perfil(usuario)):
        raise HTTPException(403, "Esta fila não faz parte do seu perfil.")
    return await provider.profissionais_ativos(list(fase["salvar"]))


async def _registrar_atribuicao(provider: SolicitacaoProviderInterface, usuario: Dict[str, Any], ip: Optional[str],
                                etapa: str, solicitacao_id: int, anterior: Optional[str], login: str,
                                distribuicao: bool = False) -> None:
    """Auditoria e movimentação de uma atribuição (na transação em curso)."""
    novos: Dict[str, Any] = {"responsavel": login}
    if distribuicao:
        novos["distribuicao"] = True
    await _gravar(provider, usuario=usuario, ip=ip, acao="ATRIBUIR_MACRO" if etapa == "MACROSCOPIA" else "ASSUMIR_EXAME",
                  solicitacao_id=solicitacao_id, anteriores={"responsavel": anterior}, novos=novos)
    await provider.inserir_movimentacao({
        "solicitacao_id": solicitacao_id, "tipo": "ATRIBUICAO", "etapa_origem": etapa,
        "etapa_destino": None, "motivo": f"Responsável: {login}" + (" (distribuição)" if distribuicao else ""),
        "usuario": _login(usuario), "agora": _agora(),
    })


async def atribuir_responsavel(etapa: str, solicitacao_id: int, login: str, usuario: Dict[str, Any], ip: Optional[str],
                        provider: SolicitacaoProviderInterface) -> None:
    """Na macro, quem trabalha na fase distribui os exames entre os colegas (qualquer usuário ativo de um
    perfil que edita a fase). Nas demais fases, o profissional confirma a própria posse."""
    fase = _fase_ou_404(etapa)
    etapa = fase["etapa"]
    perfil = _perfil(usuario)
    login = login.strip().lower()
    if perfil not in fase["salvar"] or (etapa != "MACROSCOPIA" and login != _login(usuario)):
        raise HTTPException(403, "Seu perfil não pode confirmar esta atribuição na fase.")
    exame = await _solicitacao_ou_404(provider, solicitacao_id)
    try:
        if not await provider.atribuir_responsavel(solicitacao_id, login, exame.get("responsavel"), etapa, list(fase["salvar"])):
            raise HTTPException(409, "Confira o login do profissional ativo e atualize a fila da fase.")
        await _registrar_atribuicao(provider, usuario, ip, etapa, solicitacao_id, exame.get("responsavel"), login)
        await provider.commit()
    except Exception:
        await provider.rollback()
        raise


async def distribuir_igualmente(etapa: str, logins: Optional[List[str]], usuario: Dict[str, Any], ip: Optional[str],
                                provider: SolicitacaoProviderInterface, simular: bool = False) -> Dict[str, Any]:
    """Divide entre os profissionais escolhidos os pendentes da Macroscopia que ainda não têm um deles
    como responsável.

    "Igualmente" conta a carga que cada um já tem na fase: cada exame (na ordem da fila, urgentes
    primeiro) vai para quem estiver com menos pendentes; no empate, a ordem da lista. Exames que já
    estão com um profissional da fase não mudam de mão. `simular` só calcula (prévia), sem gravar.
    """
    fase = _fase_ou_404(etapa)
    etapa = fase["etapa"]
    if etapa != "MACROSCOPIA":
        raise HTTPException(404, "A distribuição é feita só na Macroscopia.")
    if _perfil(usuario) not in fase["salvar"]:
        raise HTTPException(403, "Seu perfil não distribui os exames desta fase.")
    perfis = list(fase["salvar"])
    profissionais = await provider.profissionais_ativos(perfis)
    da_fase = {p["login"] for p in profissionais}
    if logins is None:
        escolhidos = [p["login"] for p in profissionais]
    else:
        escolhidos = list(dict.fromkeys(str(l).strip().lower() for l in logins if str(l).strip()))
        fora = [l for l in escolhidos if l not in da_fase]
        if fora:
            raise HTTPException(422, f"Não é um profissional ativo da fase: {', '.join(fora)}.")
    if not escolhidos:
        raise HTTPException(422, "Escolha pelo menos um profissional.")

    if not simular:
        await provider.reservar_escrita()
    pendentes = await provider.pendentes_para_distribuir(etapa)
    carga = {login: 0 for login in escolhidos}
    for item in pendentes:
        if item["responsavel"] in carga:
            carga[item["responsavel"]] += 1
    novos = {login: 0 for login in escolhidos}
    distribuidos = 0
    try:
        for item in pendentes:
            if item["responsavel"] in da_fase:
                continue
            destino = min(escolhidos, key=lambda l: (carga[l], escolhidos.index(l)))
            if not simular:
                if not await provider.atribuir_responsavel(item["id"], destino, item["responsavel"], etapa, perfis):
                    continue  # mudou em outra estação: fica como está
                await _registrar_atribuicao(provider, usuario, ip, etapa, item["id"], item["responsavel"], destino, True)
            carga[destino] += 1
            novos[destino] += 1
            distribuidos += 1
        if not simular:
            await provider.commit()
    except Exception:
        await provider.rollback()
        raise
    nomes = {p["login"]: p["nome"] for p in profissionais}
    return {
        "distribuidos": distribuidos,
        "por_responsavel": [
            {"login": l, "nome": nomes.get(l, l), "recebidos": novos[l], "pendentes": carga[l]} for l in escolhidos
        ],
    }
