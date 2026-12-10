from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession


class ConflitoDeMovimentacao(Exception):
    """A solicitação foi alterada durante uma confirmação concorrente."""


class SolicitacaoProviderInterface(ABC):
    """
    Interface (contrato) do acesso aos dados de solicitações no banco local da aplicação:
    solicitações, amostras, movimentações, pendências, fluxo configurável e numeração interna.

    Provedores NÃO aplicam regras de negócio e NÃO fazem commit nos métodos de escrita:
    o controller controla a transação (`commit`/`rollback`) para gravar solicitação, movimentação
    e auditoria juntos. `session` é a sessão usada pela auditoria na mesma transação.
    Datas são texto ISO 8601 (UTC). Filtros da busca: solicitacao, prontuario (exato),
    identificador, tipo_exame, etapa e status. Nome e prontuário do paciente entram e saem
    em claro; a implementação é responsável por gravá-los cifrados (AES-256).
    """

    session: AsyncSession

    async def reservar_escrita(self) -> None:
        """Inicia a seção de decisão transacional para o fluxo clínico."""
        raise NotImplementedError

    async def atribuir_responsavel(self, solicitacao_id: int, login: str, anterior: Optional[str], etapa: str,
                                   perfis: List[str]) -> bool:
        """Atribui a um profissional ativo (de um dos perfis) se a fase e a atribuição ainda conferem."""
        raise NotImplementedError

    @abstractmethod
    async def pendentes_para_distribuir(self, etapa: str) -> List[Dict[str, Any]]:
        """Pendentes da fase (id, identificador_interno, responsavel), na ordem da fila."""
        raise NotImplementedError

    @abstractmethod
    async def tem_fase_registrada(self, solicitacao_id: int) -> bool:
        """Se alguma fase já gravou informação (rascunho ou conclusão) para a solicitação."""
        raise NotImplementedError

    @abstractmethod
    async def profissionais_ativos(self, perfis: List[str]) -> List[Dict[str, Any]]:
        """Usuários ativos dos perfis informados: login, nome e perfil."""
        raise NotImplementedError

    async def alterar_urgencia(self, solicitacao_id: int, dados: Dict[str, Any]) -> bool:
        """Grava a marcação/retirada manual da urgência se ela ainda está como foi lida (sem commit)."""
        raise NotImplementedError

    async def resumo_urgentes(self, etapa: str) -> Dict[str, Any]:
        """Alerta de urgência da fila: quantas urgentes aguardam na etapa e a solicitação mais antiga."""
        raise NotImplementedError

    @abstractmethod
    async def commit(self) -> None:
        """Confirma a transação."""

    @abstractmethod
    async def rollback(self) -> None:
        """Desfaz a transação."""

    @abstractmethod
    async def buscar_por_solicitacao(self, solicitacao_aghu: str) -> Optional[Dict[str, Any]]:
        """Solicitação ativa pelo número do AGHU (id e identificador interno), ou None."""

    @abstractmethod
    async def buscar_por_id(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        """Solicitação ativa pelo id, ou None."""

    @abstractmethod
    async def proximo_numero(self, sigla: str, ano: int) -> int:
        """Reserva o próximo número do identificador interno da sigla no ano."""

    @abstractmethod
    async def inserir_solicitacao(self, dados: Dict[str, Any]) -> int:
        """Insere a solicitação e devolve o id."""

    @abstractmethod
    async def atualizar_dados_aghu(self, solicitacao_id: int, nome: str, prontuario: Optional[str], agora: str) -> None:
        """Atualiza apenas o snapshot cadastral local (nome, prontuário e data de sincronização)."""

    @abstractmethod
    async def inserir_amostra(self, solicitacao_id: int, amostra_aghu: str, descricao: Optional[str]) -> None:
        """Vincula uma amostra do AGHU à solicitação."""

    @abstractmethod
    async def listar_amostras(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Amostras da solicitação."""

    @abstractmethod
    async def buscar_solicitacoes(self, filtros: Dict[str, Any], limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Página de solicitações ativas conforme os filtros (None = filtro desativado)."""

    @abstractmethod
    async def contar_busca_solicitacoes(self, filtros: Dict[str, Any]) -> int:
        """Total de solicitações ativas conforme os filtros."""

    @abstractmethod
    async def atualizar_etapa(self, solicitacao_id: int, etapa_atual: str, status: str, agora: str) -> None:
        """Atualiza etapa e status da solicitação."""

    @abstractmethod
    async def inserir_movimentacao(self, dados: Dict[str, Any]) -> None:
        """Registra uma movimentação (append-only)."""

    @abstractmethod
    async def listar_movimentacoes(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Linha do tempo das movimentações da solicitação."""

    @abstractmethod
    async def ultima_movimentacao_desvio(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        """Último encaminhamento ou retorno da solicitação, ou None."""

    @abstractmethod
    async def contar_pendencias_abertas(self, solicitacao_id: int) -> int:
        """Quantidade de inconformidades abertas da solicitação."""

    @abstractmethod
    async def destinos(self, tipo_exame: str, etapa_origem: str, tipo: str) -> List[str]:
        """Etapas de destino permitidas pelo fluxo configurado (AVANCO ou ENCAMINHAMENTO)."""

    @abstractmethod
    async def etapa_inicial(self, tipo_exame: str) -> Optional[str]:
        """Primeira etapa do fluxo do tipo de exame, ou None se não configurado."""

    # --- MVP: Solicitações de Exames, retirada e formulários por fase ---------
    @abstractmethod
    async def listar_solicitacoes(self, filtros: Dict[str, Any], limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Página de "Não retirados" ou "Retirados" (filtros: situacao, tipo_exame, de, ate, busca)."""

    @abstractmethod
    async def contar_solicitacoes(self, filtros: Dict[str, Any]) -> int:
        """Total de "Não retirados" ou "Retirados" conforme os filtros."""

    @abstractmethod
    async def listar_fila(
        self, etapa: str, filtros: Dict[str, Any], concluidas_desde: str, limite: int, deslocamento: int
    ) -> List[Dict[str, Any]]:
        """Fila da fase: pendentes da etapa e concluídas desde `concluidas_desde` (filtros: tipo_exame, busca)."""

    @abstractmethod
    async def contar_fila(self, etapa: str, filtros: Dict[str, Any], concluidas_desde: str) -> int:
        """Total da fila da fase."""

    @abstractmethod
    async def marcar_retirada(self, solicitacao_id: int, etapa_atual: str, status: str, usuario: str, agora: str) -> None:
        """Registra a retirada da recepção e a nova etapa da solicitação."""

    @abstractmethod
    async def desfazer_retirada(self, solicitacao_id: int, status: str, agora: str, usuario: str) -> None:
        """Desfaz a retirada: a solicitação volta à etapa RECEPCAO."""

    @abstractmethod
    async def buscar_fase(self, solicitacao_id: int, etapa: str) -> Optional[Dict[str, Any]]:
        """Formulário da fase da solicitação (dados já decodificados do JSON), ou None."""

    @abstractmethod
    async def salvar_fase(self, dados: Dict[str, Any]) -> None:
        """Cria ou substitui o formulário da fase (solicitacao_id, etapa, dados, situacao, usuario, agora, concluido_*)."""

    # T08: métodos aditivos (não abstratos para preservar Fakes dos testes legados).
    async def listar_revisoes(self, limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Pré-laudos na fila de revisão."""
        raise NotImplementedError

    async def listar_pendentes_liberacao(self, limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Laudos validados esperando liberação/arquivo."""
        raise NotImplementedError

    async def listar_laudos_fases(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Formulários concluídos com informações do laudo."""
        raise NotImplementedError

    async def buscar_liberacao(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        """Evento de liberação local da solicitação."""
        raise NotImplementedError

    async def registrar_liberacao(self, solicitacao_id: int, fonte: str, referencia: str, agora: str, usuario: str) -> None:
        """Grava evento de liberação sem commit."""
        raise NotImplementedError

    async def arquivar_liberacao(self, solicitacao_id: int, agora: str, usuario: str) -> None:
        """Registra arquivamento após a liberação, sem commit."""
        raise NotImplementedError

    async def ocorrencias(self, numero: str) -> List[Dict[str, Any]]:
        """Lista ocorrências, inclusive anteriores à abertura."""
        raise NotImplementedError

    async def criar_ocorrencia(self, dados: Dict[str, Any]) -> int:
        """Cria uma ocorrência de recebimento ou de etapa."""
        raise NotImplementedError

    async def decidir_ocorrencia(self, dados: Dict[str, Any]) -> None:
        """Atualiza a situação da ocorrência."""
        raise NotImplementedError

    async def ocorrencias_da_solicitacao(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Ocorrências registradas para a solicitação (devoluções, reapresentações e cancelamentos)."""
        raise NotImplementedError

    async def resolver_ocorrencia(self, dados: Dict[str, Any]) -> bool:
        """Encerra uma devolução em aberto, sem commit; False se ela já estava encerrada."""
        raise NotImplementedError

    async def urgencias_da_solicitacao(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Marcações e retiradas de urgência da solicitação (trilha de auditoria)."""
        raise NotImplementedError

    async def vincular_ocorrencias(self, numero: str, solicitacao_id: int) -> None:
        """Vincula ao exame o histórico da triagem anterior."""
        raise NotImplementedError
