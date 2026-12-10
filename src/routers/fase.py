"""Endpoints das fases do setor (/api/fases): fila e formulário de cada fase.

Router sem lógica de negócio: valida entrada e saída (Pydantic), injeta dependências e
delega ao Controller. Protegido por padrão (Default-Private Router Pattern).
"""
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from ..auth.auth import auth_handler
from ..controllers import fase_controller
from ..dependencies import get_solicitacao_provider
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

router = APIRouter(
    prefix="/api/fases",
    tags=["Fases do setor"],
    dependencies=[Depends(auth_handler.decode_token)],
)

NumeroAghu = Union[int, str]
ValorCampo = Union[bool, int, str, List[Dict[str, Any]], None]

class FormularioIn(BaseModel):
    """Valores do formulário da fase (nome do campo -> valor)."""
    dados: Dict[str, ValorCampo] = Field(default_factory=dict)


class AmostraLista(BaseModel):
    """Amostra numa linha de fila: número no AGHU (<solicitação>-<n>), rótulo no SAP e descrição."""
    amostra_aghu: NumeroAghu
    descricao: Optional[str] = None
    id_aghu: str
    identificador: str


class ItemFila(BaseModel):
    """Solicitação na fila da fase (pendente ou concluída recente)."""
    id: int
    identificador_interno: str
    solicitacao_aghu: NumeroAghu
    paciente_nome: str
    prontuario_aghu: Optional[NumeroAghu] = None
    tipo_exame: str
    etapa_atual: str
    urgente: bool
    urgencia_origem: Optional[str] = None  # TIPO_EXAME (Congelação) ou MANUAL (marcada no SAP)
    urgencia_motivo: Optional[str] = None
    pendente: bool
    situacao_fase: Optional[str] = None
    entrou_em: Optional[str] = None
    pedido_aghu_em: Optional[str] = None  # data do pedido no AGHU
    data_solicitacao: Optional[str] = None  # critério da fila: pedido no AGHU ou, sem ele, abertura no SAP
    salvo_em: Optional[str] = None
    salvo_por: Optional[str] = None
    concluido_em: Optional[str] = None
    concluido_por: Optional[str] = None
    editavel_ate: Optional[str] = None
    responsavel: Optional[str] = None
    qtd_amostras: int
    descricao_amostras: Optional[str] = None
    amostras: List[AmostraLista] = Field(default_factory=list)
    status: Optional[str] = None
    aguardando_validacao: bool = False  # pré-laudo salvo, esperando o patologista validar e concluir
    aguardando_liberacao: bool = False  # concluída nesta fase, esperando a liberação do laudo ou o arquivamento


class AlertaUrgencia(BaseModel):
    """Urgentes aguardando na fila toda (independe dos filtros e da página)."""
    urgentes: int
    mais_antiga_solicitada_em: Optional[str] = None


class PaginaFila(BaseModel):
    """Página da fila da fase."""
    items: List[ItemFila]
    total: int
    pagina: int
    limite: int
    alerta_urgencia: AlertaUrgencia


def _ip(request: Request) -> Optional[str]:
    """IP de origem para a auditoria (sem confiar em X-Forwarded-For)."""
    return request.client.host if request.client else None


@router.get("")
async def formularios() -> List[Dict[str, Any]]:
    """Definições das fases, perfis e campos dos formulários (provisórias)."""
    return fase_controller.formularios()


@router.get("/{etapa}/fila", response_model=PaginaFila)
async def fila(
    etapa: str,
    tipo_exame: Optional[str] = None,
    responsavel: Optional[str] = Query(None, max_length=128),
    busca: Optional[str] = Query(None, max_length=40, description="Prontuário, código AGHU ou código interno"),
    pagina: int = Query(1, ge=1),
    limite: int = Query(50, ge=1, le=100),
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """Pendentes da fase e concluídas recentes ainda editáveis (só nas filas do perfil)."""
    return await fase_controller.listar_fila(etapa, {"tipo_exame": tipo_exame, "busca": busca, "responsavel": responsavel},
                                             pagina, limite, provider, usuario)


@router.get("/{etapa}/solicitacoes/{solicitacao_id}")
async def obter(
    etapa: str,
    solicitacao_id: int,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """Formulário da fase para a solicitação, com permissões do perfil."""
    return await fase_controller.obter_fase(etapa, solicitacao_id, usuario, provider)


@router.put("/{etapa}/solicitacoes/{solicitacao_id}")
async def salvar(
    etapa: str,
    solicitacao_id: int,
    corpo: FormularioIn,
    request: Request,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """Salvar: grava o formulário sem exigir os campos obrigatórios."""
    return await fase_controller.salvar_fase(etapa, solicitacao_id, corpo.dados, usuario, _ip(request), provider)


@router.post("/{etapa}/solicitacoes/{solicitacao_id}/concluir")
async def concluir(
    etapa: str,
    solicitacao_id: int,
    corpo: FormularioIn,
    request: Request,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """Concluído: exige os obrigatórios e envia a solicitação para a próxima fase."""
    return await fase_controller.concluir_fase(etapa, solicitacao_id, corpo.dados, usuario, _ip(request), provider)


class AtribuicaoIn(BaseModel):
    """Login local do responsável pela macroscopia."""
    login: str = Field(min_length=1, max_length=128)


class Profissional(BaseModel):
    """Quem pode ficar responsável pelos exames da fase."""
    login: str
    nome: str
    perfil: str


@router.get("/{etapa}/responsaveis", response_model=List[Profissional])
async def responsaveis(etapa: str, usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                       provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> List[Dict[str, Any]]:
    """Usuários ativos dos perfis que editam a fase, para escolher o responsável na fila."""
    return await fase_controller.profissionais_da_fase(etapa, usuario, provider)


class DistribuicaoIn(BaseModel):
    """Profissionais que entram na divisão (todos os ativos da fase, se omitido)."""
    model_config = ConfigDict(extra="forbid")
    logins: Optional[List[str]] = Field(default=None, max_length=100)
    simular: bool = False  # só a prévia: quanto cada um receberia, sem gravar


class ResultadoPorResponsavel(BaseModel):
    login: str
    nome: str
    recebidos: int
    pendentes: int


class ResultadoDistribuicao(BaseModel):
    distribuidos: int
    por_responsavel: List[ResultadoPorResponsavel]


@router.post("/{etapa}/distribuicao", response_model=ResultadoDistribuicao)
async def distribuir(etapa: str, corpo: DistribuicaoIn, request: Request,
                     usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                     provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> Dict[str, Any]:
    """Divide igualmente os pendentes sem responsável da Macroscopia entre os profissionais escolhidos."""
    return await fase_controller.distribuir_igualmente(etapa, corpo.logins, usuario, _ip(request), provider,
                                                       corpo.simular)


@router.put("/{etapa}/solicitacoes/{solicitacao_id}/responsavel", status_code=204)
async def atribuir_responsavel(etapa: str, solicitacao_id: int, corpo: AtribuicaoIn, request: Request,
                        usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                        provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> None:
    """Registra quem está com o exame na fase atual."""
    await fase_controller.atribuir_responsavel(etapa, solicitacao_id, corpo.login, usuario, _ip(request), provider)
