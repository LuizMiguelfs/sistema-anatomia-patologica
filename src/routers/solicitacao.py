"""Endpoints HTTP do módulo de Solicitações (/api/solicitacoes).

Router sem lógica de negócio: valida entrada e saída (Pydantic), injeta dependências
e delega ao Controller. Protegido por padrão (Default-Private Router Pattern).
"""
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, Field, ConfigDict

from ..auth.auth import auth_handler
from ..controllers import fase_controller, ocorrencia_controller, solicitacao_controller
from ..dependencies import get_aghu_solicitacao_provider, get_solicitacao_provider
from ..providers.interfaces.aghu_solicitacao_provider_interface import AghuSolicitacaoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

router = APIRouter(
    prefix="/api/solicitacoes",
    tags=["Solicitações de Exames"],
    dependencies=[Depends(auth_handler.decode_token)],
)

#: Números do AGHU chegam como inteiro do AGHU ou texto do banco local.
NumeroAghu = Union[int, str]


# --- Entrada ------------------------------------------------------------------
class AbrirSolicitacaoIn(BaseModel):
    """Somente vínculo AGHU; cliente não pode declarar nem sobrescrever tipo de exame."""
    model_config = ConfigDict(extra="forbid")
    solicitacao_aghu: str = Field(..., min_length=1, max_length=20)


class EncaminharIn(BaseModel):
    """Corpo de POST /api/solicitacoes/{id}/encaminhar."""
    destino: str = Field(..., min_length=1, max_length=30)
    motivo: str = Field(..., min_length=1, max_length=500)


class RetornarIn(BaseModel):
    """Corpo de POST /api/solicitacoes/{id}/retornar."""
    motivo: str = Field(..., min_length=1, max_length=500)


class UrgenciaIn(BaseModel):
    """Corpo de PUT /api/solicitacoes/{id}/urgencia: marcar (true) ou retirar (false); a observação é opcional."""
    model_config = ConfigDict(extra="forbid")
    urgente: bool
    motivo: Optional[str] = Field(default=None, max_length=500)


# --- Saída --------------------------------------------------------------------
class SolicitacaoResumo(BaseModel):
    """Solicitação na lista da busca."""
    id: int
    identificador_interno: str
    solicitacao_aghu: NumeroAghu
    paciente_nome: str
    tipo_exame: str
    etapa_atual: str
    status: str
    criado_em: str  # abertura no SAP: marco de abertura aprovado
    atualizado_em: str
    urgente: Optional[bool] = None
    urgencia_origem: Optional[str] = None  # TIPO_EXAME (Congelação) ou MANUAL (marcada no SAP)
    urgencia_motivo: Optional[str] = None  # justificativa da última marcação/retirada manual
    urgencia_por: Optional[str] = None
    urgencia_em: Optional[str] = None
    retirado_em: Optional[str] = None
    retirado_por: Optional[str] = None
    pedido_aghu_em: Optional[str] = None  # data do pedido no AGHU
    recebido_aghu_em: Optional[str] = None  # recebimento no AGHU (nulo se o AGHU não informar)


class PaginaBuscaSolicitacoes(BaseModel):
    """Página da busca de solicitações."""
    items: List[SolicitacaoResumo]
    total: int
    pagina: int
    limite: int


class AmostraSolicitacao(BaseModel):
    """Amostra do AGHU vinculada à solicitação, com ID da origem e rótulo no SAP."""
    id: int
    solicitacao_id: int
    amostra_aghu: NumeroAghu
    descricao: Optional[str] = None
    id_aghu: Optional[str] = None  # <solicitação AGHU>-<amostra>, ex.: 800002-2
    identificador: Optional[str] = None  # rótulo no SAP, ex.: HP-0001/26-A2


class AcoesSolicitacao(BaseModel):
    """Ações que o perfil do usuário pode executar na etapa atual."""
    pode_concluir: bool
    pode_retornar: bool
    destinos_encaminhamento: List[str]
    pode_marcar_urgencia: bool = False
    pode_retirar_urgencia: bool = False  # só a urgência marcada no SAP (nunca Congelação ou AGHU)


class SolicitacaoDetalhe(SolicitacaoResumo):
    """Solicitação aberta, com amostras e ações permitidas."""
    paciente_codigo_aghu: NumeroAghu
    prontuario_aghu: Optional[NumeroAghu] = None
    ultima_sincronizacao_aghu: Optional[str] = None
    criado_por: str
    responsavel: Optional[str] = None  # quem está com o material agora (posse confirmada ou atribuição)
    amostras: List[AmostraSolicitacao]
    cassetes: List[Dict[str, Any]] = Field(default_factory=list)
    acoes: AcoesSolicitacao
    ihq_em_andamento: bool = False  # IHQ pedida em paralelo e ainda não concluída
    encaminhamento: Optional[Dict[str, Any]] = None  # encaminhada por outra fase: origem, motivo, quem e quando
    devolvida: bool = False  # devolvida para correção, aguardando o material reapresentado
    origem_aghu: Optional[str] = None  # Ambulatório, Internação, Paciente Externo ou Cirurgia
    unidade_solicitante: Optional[str] = None
    especialidade_solicitante: Optional[str] = None


class AmostraAghu(BaseModel):
    """Amostra da solicitação, como vem do AGHU (os campos extras vêm do CSV da vw_solicitacao)."""
    amostra_aghu: NumeroAghu
    descricao: Optional[str] = None
    id_amostra: Optional[str] = None  # <solicitação AGHU>-<amostra>
    codigo_exame: Optional[str] = None  # sigla do exame no AGHU (ex.: APECR)
    nome_exame: Optional[str] = None
    tipo_exame: Optional[str] = None
    status: Optional[str] = None
    status_descricao: Optional[str] = None
    data_recebimento: Optional[str] = None  # recebimento do item no AGHU, quando o export trouxer


class SolicitacaoAghu(BaseModel):
    """Pré-visualização da solicitação do AGHU antes de abri-la no SAP."""
    solicitacao_aghu: NumeroAghu
    paciente_codigo_aghu: Optional[NumeroAghu] = None  # a vw_solicitacao (CSV) não traz
    paciente_nome: str
    prontuario_aghu: Optional[NumeroAghu] = None
    tipo_exame: Optional[str] = None
    tipos_exame: List[str] = []
    pendencias: List[str] = []  # por que o tipo não foi definido (ex.: TIPOS_CONFLITANTES)
    urgente: Optional[bool] = None
    data_solicitacao: Optional[str] = None  # data do pedido no AGHU
    data_recebimento: Optional[str] = None  # recebimento no AGHU (o mais antigo das amostras vigentes)
    origem: Optional[str] = None
    unidade: Optional[str] = None
    especialidade: Optional[str] = None
    convenio: Optional[str] = None
    status_aghu: Optional[str] = None
    status_descricao: Optional[str] = None
    qtd_amostras: Optional[int] = None
    amostras_canceladas: Optional[int] = None
    amostras: List[AmostraAghu]
    solicitacao_existente: Optional[str] = None


class Movimentacao(BaseModel):
    """Movimentação da solicitação (histórico)."""
    id: int
    solicitacao_id: int
    tipo: str
    etapa_origem: Optional[str] = None
    etapa_destino: Optional[str] = None
    motivo: Optional[str] = None
    usuario: str
    criado_em: str


def _ip(request: Request) -> Optional[str]:
    """IP de origem para a auditoria (sem confiar em X-Forwarded-For)."""
    return request.client.host if request.client else None


@router.get("/busca", response_model=PaginaBuscaSolicitacoes)
async def buscar_solicitacoes(
    solicitacao: Optional[str] = Query(None, description="Número da solicitação no AGHU (código do exame)"),
    prontuario: Optional[str] = Query(None, max_length=20, description="Prontuário do paciente (busca exata)"),
    identificador: Optional[str] = None,
    tipo_exame: Optional[str] = None,
    etapa: Optional[str] = None,
    status: Optional[str] = None,
    pagina: int = Query(1, ge=1),
    limite: int = Query(20, ge=1, le=100),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """UC019 / RF027: busca paginada com filtros."""
    filtros = {
        "solicitacao": solicitacao, "prontuario": prontuario, "identificador": identificador,
        "tipo_exame": tipo_exame, "etapa": etapa, "status": status,
    }
    return await solicitacao_controller.buscar_solicitacoes(filtros, pagina, limite, provider)


@router.post("", response_model=SolicitacaoDetalhe, status_code=status.HTTP_201_CREATED)
async def abrir_solicitacao(
    dados: AbrirSolicitacaoIn,
    request: Request,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
    aghu: AghuSolicitacaoProviderInterface = Depends(get_aghu_solicitacao_provider),
) -> Dict[str, Any]:
    """UC002 / RF004: abre no SAP a solicitação recebida no AGHU."""
    return await solicitacao_controller.abrir_solicitacao(
        dados.solicitacao_aghu, usuario, _ip(request), provider, aghu
    )


# Rotas fixas ANTES de /{solicitacao_id} para não serem capturadas como parâmetro.
@router.get("/aghu/solicitacao/{numero_aghu}", response_model=SolicitacaoAghu)
async def consultar_solicitacao(
    numero_aghu: str,
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
    aghu: AghuSolicitacaoProviderInterface = Depends(get_aghu_solicitacao_provider),
) -> Dict[str, Any]:
    """RF003: pré-visualiza paciente/amostras do AGHU (somente leitura)."""
    return await solicitacao_controller.consultar_solicitacao_aghu(numero_aghu, provider, aghu)


class ConferenciaAghu(BaseModel):
    """Diferenças entre os dados cifrados na solicitação e o cadastro oficial."""
    solicitacao_id: int
    atualizacao_pendente: bool
    divergencias: Dict[str, Dict[str, Optional[str]]]
    ultima_sincronizacao_aghu: Optional[str] = None
    pode_sincronizar: bool


@router.get("/{solicitacao_id}/conferencia-aghu", response_model=ConferenciaAghu)
async def conferencia_aghu(
    solicitacao_id: int,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
    aghu: AghuSolicitacaoProviderInterface = Depends(get_aghu_solicitacao_provider),
) -> Dict[str, Any]:
    """Compara a cópia cadastral local com o AGHU (somente leitura)."""
    return await solicitacao_controller.conferir_dados_aghu(solicitacao_id, usuario, provider, aghu)


@router.post("/{solicitacao_id}/sincronizar-aghu", response_model=SolicitacaoDetalhe)
async def sincronizar_aghu(
    solicitacao_id: int,
    request: Request,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
    aghu: AghuSolicitacaoProviderInterface = Depends(get_aghu_solicitacao_provider),
) -> Dict[str, Any]:
    """Sincroniza somente nome/prontuário no banco SAP, com histórico e auditoria."""
    return await solicitacao_controller.sincronizar_dados_aghu(solicitacao_id, usuario, _ip(request), provider, aghu)


@router.get("/{solicitacao_id}", response_model=SolicitacaoDetalhe)
async def obter_solicitacao(
    solicitacao_id: int,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """Detalhe da solicitação, com amostras e as ações permitidas ao perfil."""
    return await solicitacao_controller.obter_solicitacao(solicitacao_id, usuario, provider)


@router.get("/{solicitacao_id}/historico", response_model=List[Movimentacao])
async def historico(
    solicitacao_id: int,
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> List[Dict[str, Any]]:
    """UC018 / RF021: linha do tempo da solicitação."""
    return await solicitacao_controller.historico_solicitacao(solicitacao_id, provider)


class EtapaLinhaDoTempo(BaseModel):
    """Uma fase na linha do tempo do exame."""
    etapa: str
    rotulo: str
    estado: str  # CONCLUIDA, ATUAL, EM_ANDAMENTO (IHQ paralela), INICIADA ou FUTURA
    paralela: bool = False
    concluido_por: Optional[str] = None
    concluido_em: Optional[str] = None


class LinhaDoTempoExame(BaseModel):
    """Tela do exame: dados do paciente e da solicitação e as fases que ele percorre."""
    solicitacao: Dict[str, Any]
    etapas: List[EtapaLinhaDoTempo]


@router.get("/{solicitacao_id}/linha-do-tempo", response_model=LinhaDoTempoExame)
async def linha_do_tempo(
    solicitacao_id: int,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """Fases do exame conforme o tipo, com o estado de cada uma (todos os perfis consultam)."""
    return await fase_controller.linha_do_tempo(solicitacao_id, usuario, provider)


@router.post("/{solicitacao_id}/encaminhar", response_model=SolicitacaoDetalhe)
async def encaminhar(
    solicitacao_id: int,
    dados: EncaminharIn,
    request: Request,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """UC012 / RF015: encaminha a solicitação (motivo obrigatório)."""
    return await solicitacao_controller.encaminhar_solicitacao(solicitacao_id, dados.destino, dados.motivo, usuario, _ip(request), provider)


@router.post("/{solicitacao_id}/retornar", response_model=SolicitacaoDetalhe)
async def retornar(
    solicitacao_id: int,
    dados: RetornarIn,
    request: Request,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """UC012 / RF015: devolve a solicitação à etapa de origem (motivo obrigatório)."""
    return await solicitacao_controller.retornar_solicitacao(solicitacao_id, dados.motivo, usuario, _ip(request), provider)


@router.put("/{solicitacao_id}/urgencia", response_model=SolicitacaoDetalhe)
async def alterar_urgencia(
    solicitacao_id: int,
    dados: UrgenciaIn,
    request: Request,
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
    provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider),
) -> Dict[str, Any]:
    """Marca ou retira manualmente a urgência (com confirmação na tela e auditada). Congelação é sempre urgente."""
    return await solicitacao_controller.alterar_urgencia(
        solicitacao_id, dados.urgente, dados.motivo, usuario, _ip(request), provider
    )


class MotivoDevolucao(BaseModel):
    """Motivo padronizado da devolução (papel de não conformidade)."""
    codigo: str
    rotulo: str
    orientacao: Optional[str] = None


class MotivoRegistrado(BaseModel):
    """Motivo gravado numa ocorrência."""
    codigo: str
    rotulo: str


class Ocorrencia(BaseModel):
    """Ocorrência da solicitação: DEVOLUCAO, NAO_CONFORMIDADE, OCORRENCIA, CANCELAMENTO ou URGENCIA."""
    id: Union[int, str]
    tipo: str
    situacao: str
    motivos: List[MotivoRegistrado] = Field(default_factory=list)
    motivo: Optional[str] = None
    observacao: Optional[str] = None
    resolucao: Optional[str] = None
    criado_por: str
    criado_em: str
    resolvido_por: Optional[str] = None
    resolvido_em: Optional[str] = None
    em_aberto: bool = False


class AcoesOcorrencia(BaseModel):
    """O que o perfil pode registrar agora."""
    pode_devolver: bool
    pode_reapresentar: bool
    devolucao_aberta_id: Optional[int] = None
    pode_cancelar: bool
    pode_registrar: bool = False
    pode_nao_conformidade: bool = False
    pode_marcar_urgencia: bool = False
    pode_retirar_urgencia: bool = False


class PainelOcorrencias(BaseModel):
    """Ocorrências da solicitação, ações permitidas e os motivos padronizados da devolução."""
    itens: List[Ocorrencia]
    acoes: AcoesOcorrencia
    motivos_devolucao: List[MotivoDevolucao]


class DevolucaoIn(BaseModel):
    """Devolução para correção: um ou mais motivos do papel; "Outros" exige descrição."""
    model_config = ConfigDict(extra="forbid")
    motivos: List[str] = Field(min_length=1, max_length=20)
    outros: Optional[str] = Field(default=None, max_length=500)
    observacao: Optional[str] = Field(default=None, max_length=500)


class RegistroOcorrenciaIn(BaseModel):
    """"Registrar ocorrência": não conformidade (motivos do papel) ou texto livre.

    `devolver_material` (só Recepção, antes da retirada) transforma a não conformidade em devolução.
    """
    model_config = ConfigDict(extra="forbid")
    nao_conformidade: bool
    motivos: List[str] = Field(default_factory=list, max_length=20)
    outros: Optional[str] = Field(default=None, max_length=500)
    descricao: Optional[str] = Field(default=None, max_length=500)
    devolver_material: bool = False


class ReapresentacaoIn(BaseModel):
    """Material reapresentado corrigido, com observação opcional."""
    model_config = ConfigDict(extra="forbid")
    observacao: Optional[str] = Field(default=None, max_length=500)


class CancelamentoIn(BaseModel):
    """Cancelamento da solicitação, com motivo obrigatório."""
    model_config = ConfigDict(extra="forbid")
    motivo: str = Field(min_length=1, max_length=500)


@router.get("/{solicitacao_id}/ocorrencias", response_model=PainelOcorrencias)
async def ocorrencias(solicitacao_id: int, usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                      provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> Dict[str, Any]:
    """Ocorrências da solicitação (devoluções, cancelamento, urgência) e o que o perfil pode registrar."""
    return await ocorrencia_controller.listar(solicitacao_id, usuario, provider)


@router.post("/{solicitacao_id}/ocorrencias", response_model=PainelOcorrencias)
async def registrar_ocorrencia(solicitacao_id: int, dados: RegistroOcorrenciaIn, request: Request,
                               usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                               provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> Dict[str, Any]:
    """Registra uma não conformidade (com os motivos do papel) ou uma ocorrência com texto livre."""
    return await ocorrencia_controller.registrar(
        solicitacao_id, dados.nao_conformidade, dados.motivos, dados.outros, dados.descricao,
        dados.devolver_material, usuario, _ip(request), provider)


@router.post("/{solicitacao_id}/ocorrencias/devolucao", response_model=PainelOcorrencias)
async def devolver(solicitacao_id: int, dados: DevolucaoIn, request: Request,
                   usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                   provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> Dict[str, Any]:
    """Recepção devolve o material para correção (antes da retirada), com os motivos do papel."""
    return await ocorrencia_controller.devolver(
        solicitacao_id, dados.motivos, dados.outros, dados.observacao, usuario, _ip(request), provider)


@router.post("/{solicitacao_id}/ocorrencias/{ocorrencia_id}/reapresentacao", response_model=PainelOcorrencias)
async def reapresentar(solicitacao_id: int, ocorrencia_id: int, dados: ReapresentacaoIn, request: Request,
                       usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                       provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> Dict[str, Any]:
    """Recepção registra que o material voltou corrigido; a solicitação pode ser retirada."""
    return await ocorrencia_controller.reapresentar(
        solicitacao_id, ocorrencia_id, dados.observacao, usuario, _ip(request), provider)


@router.post("/{solicitacao_id}/ocorrencias/cancelamento", response_model=PainelOcorrencias)
async def cancelar(solicitacao_id: int, dados: CancelamentoIn, request: Request,
                   usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
                   provider: SolicitacaoProviderInterface = Depends(get_solicitacao_provider)) -> Dict[str, Any]:
    """Cancela a solicitação (perfil da fase atual, com motivo); para corrigir, o setor abre outra no AGHU."""
    return await ocorrencia_controller.cancelar(solicitacao_id, dados.motivo, usuario, _ip(request), provider)
