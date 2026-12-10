"""Provider do módulo de Solicitações no banco local da aplicação (SQLite).

Executa apenas SQL nativo de ``src/providers/sql/solicitacao/`` e devolve dicionários.
Não contém regra de negócio e NÃO faz commit nas escritas: a transação é controlada
pelo Controller (``commit``/``rollback``), para que solicitação, movimentação e auditoria
sejam gravados de forma atômica.

Nome e prontuário do paciente são gravados cifrados (AES-256) e decifrados na leitura;
a busca por prontuário usa o índice HMAC (`prontuario_indice`), nunca o valor em claro.
"""
import json
import os
from functools import lru_cache
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ...helpers.formularios_fase import CAMPO_PRE_LAUDO
from ...helpers.crypto_helper import cifrar, decifrar, indice_busca, normalizar_prontuario
from ...helpers.sql_helper import read_sql_file
from ..interfaces.solicitacao_provider_interface import (
    SolicitacaoProviderInterface, ConflitoDeMovimentacao,
)

_SQL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sql")

#: Colunas de `solicitacoes_exame` que identificam o paciente e ficam cifradas no banco.
_COLUNAS_CIFRADAS = ("paciente_nome", "prontuario_aghu")


@lru_cache(maxsize=None)
def get_sql_query(file_path: str) -> str:
    """Carrega (e mantém em cache) um template SQL de `src/providers/sql/`."""
    sql_file_path = os.path.join(_SQL_DIR, file_path)
    try:
        return read_sql_file(sql_file_path)
    except FileNotFoundError:
        raise RuntimeError(f"Arquivo SQL não encontrado em: {sql_file_path}")


class SolicitacaoSqliteProvider(SolicitacaoProviderInterface):
    """Acesso a solicitações, amostras, movimentações, pendências, fluxo configurável e numeração."""

    def __init__(self, session: AsyncSession, escrita: bool = False) -> None:
        """Recebe a sessão assíncrona do banco local da aplicação."""
        self.session = session
        self.escrita = escrita

    async def reservar_escrita(self) -> None:
        """Serializa decisões locais antes de reler o estado que autoriza a mutação."""
        if self.escrita:
            await self.session.execute(text("BEGIN IMMEDIATE"))
            self.escrita = False

    @staticmethod
    def _decifrar(linha: Dict[str, Any]) -> Dict[str, Any]:
        """Decifra as colunas do paciente presentes na linha."""
        for coluna in _COLUNAS_CIFRADAS:
            if coluna in linha:
                linha[coluna] = decifrar(linha[coluna])
        return linha

    @staticmethod
    def _indice_prontuario(prontuario: Any) -> Optional[str]:
        """Índice de busca do prontuário (só dígitos), ou None."""
        return indice_busca(normalizar_prontuario(str(prontuario))) if prontuario not in (None, "") else None

    async def _all(self, sql_file: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Executa um template e devolve todas as linhas como dicionários (dados do paciente decifrados)."""
        result = await self.session.execute(text(get_sql_query(sql_file)), params)
        return [self._decifrar(dict(row)) for row in result.mappings().all()]

    async def _one(self, sql_file: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Executa um template e devolve a primeira linha, ou None."""
        rows = await self._all(sql_file, params)
        return rows[0] if rows else None

    async def _exec(self, sql_file: str, params: Dict[str, Any]) -> None:
        """Executa um template de escrita (sem commit)."""
        await self.session.execute(text(get_sql_query(sql_file)), params)

    async def atribuir_responsavel(self, solicitacao_id: int, login: str, anterior: Optional[str], etapa: str,
                                   perfis: List[str]) -> bool:
        """Confirma etapa, atribuição anterior e elegibilidade (perfil que edita a fase) na mesma escrita."""
        result = await self.session.execute(text(get_sql_query("solicitacao/atribuir_responsavel.sql")), {
            "solicitacao_id": solicitacao_id, "login": login, "anterior": anterior, "etapa": etapa,
            "perfis": json.dumps(perfis),
        })
        return result.rowcount == 1

    async def pendentes_para_distribuir(self, etapa: str) -> List[Dict[str, Any]]:
        """Executa `solicitacao/pendentes_para_distribuir.sql`."""
        result = await self.session.execute(text(get_sql_query("solicitacao/pendentes_para_distribuir.sql")),
                                            {"etapa": etapa})
        return [dict(r) for r in result.mappings().all()]

    async def tem_fase_registrada(self, solicitacao_id: int) -> bool:
        """Executa `solicitacao/tem_fase_registrada.sql`."""
        result = await self.session.execute(text(get_sql_query("solicitacao/tem_fase_registrada.sql")),
                                            {"solicitacao_id": solicitacao_id})
        return bool(result.scalar())

    async def profissionais_ativos(self, perfis: List[str]) -> List[Dict[str, Any]]:
        """Executa `solicitacao/profissionais_ativos.sql`."""
        result = await self.session.execute(text(get_sql_query("solicitacao/profissionais_ativos.sql")),
                                            {"perfis": json.dumps(perfis)})
        return [dict(r) for r in result.mappings().all()]

    async def alterar_urgencia(self, solicitacao_id: int, dados: Dict[str, Any]) -> bool:
        """Executa `solicitacao/alterar_urgencia.sql`; False se outra estação mudou a urgência antes."""
        result = await self.session.execute(
            text(get_sql_query("solicitacao/alterar_urgencia.sql")), {**dados, "solicitacao_id": solicitacao_id},
        )
        return result.rowcount == 1

    async def resumo_urgentes(self, etapa: str) -> Dict[str, Any]:
        """Executa `solicitacao/resumo_urgentes.sql`."""
        row = await self._one("solicitacao/resumo_urgentes.sql", {"etapa": etapa})
        return {"urgentes": int((row or {}).get("urgentes") or 0), "mais_antiga": (row or {}).get("mais_antiga")}

    # --- Transação ---------------------------------------------------------
    async def commit(self) -> None:
        """Confirma a transação da sessão."""
        await self.session.commit()

    async def rollback(self) -> None:
        """Desfaz a transação da sessão."""
        await self.session.rollback()

    # --- Solicitações -------------------------------------------------------------
    async def buscar_por_solicitacao(self, solicitacao_aghu: str) -> Optional[Dict[str, Any]]:
        """Executa `solicitacao/buscar_por_solicitacao.sql`."""
        return await self._one("solicitacao/buscar_por_solicitacao.sql", {"solicitacao_aghu": solicitacao_aghu})

    async def buscar_por_id(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        """Executa `solicitacao/buscar_por_id.sql`."""
        await self.reservar_escrita()
        return await self._one("solicitacao/buscar_por_id.sql", {"solicitacao_id": solicitacao_id})

    async def proximo_numero(self, sigla: str, ano: int) -> int:
        """Executa `solicitacao/proximo_numero.sql`: reserva o próximo número da sigla no ano (sem commit)."""
        row = await self._one("solicitacao/proximo_numero.sql", {"sigla": sigla, "ano": ano})
        return int(row["ultimo"])

    async def inserir_solicitacao(self, dados: Dict[str, Any]) -> int:
        """Executa `solicitacao/inserir_solicitacao.sql` (nome e prontuário cifrados) e devolve o id da solicitação."""
        params = {
            **dados,
            "paciente_nome": cifrar(dados["paciente_nome"]),
            "prontuario_aghu": cifrar(dados.get("prontuario_aghu")),
            "prontuario_indice": self._indice_prontuario(dados.get("prontuario_aghu")),
        }
        row = await self._one("solicitacao/inserir_solicitacao.sql", params)
        return int(row["id"])

    async def atualizar_dados_aghu(self, solicitacao_id: int, nome: str, prontuario: Optional[str], agora: str) -> None:
        """Atualiza o snapshot cifrado de nome/prontuário, nunca o AGHU."""
        await self._exec("solicitacao/atualizar_dados_aghu.sql", {
            "solicitacao_id": solicitacao_id,
            "paciente_nome": cifrar(nome),
            "prontuario_aghu": cifrar(prontuario),
            "prontuario_indice": self._indice_prontuario(prontuario),
            "agora": agora,
        })

    async def inserir_amostra(self, solicitacao_id: int, amostra_aghu: str, descricao: Optional[str]) -> None:
        """Executa `solicitacao/inserir_amostra.sql`."""
        await self._exec(
            "solicitacao/inserir_amostra.sql",
            {"solicitacao_id": solicitacao_id, "amostra_aghu": amostra_aghu, "descricao": descricao},
        )

    async def listar_amostras(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Executa `solicitacao/listar_amostras.sql`."""
        return await self._all("solicitacao/listar_amostras.sql", {"solicitacao_id": solicitacao_id})

    async def buscar_solicitacoes(self, filtros: Dict[str, Any], limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Executa `solicitacao/buscar_solicitacoes.sql`."""
        return await self._all(
            "solicitacao/buscar_solicitacoes.sql",
            {**self._filtros(filtros), "limite": limite, "deslocamento": deslocamento},
        )

    async def contar_busca_solicitacoes(self, filtros: Dict[str, Any]) -> int:
        """Executa `solicitacao/contar_busca_solicitacoes.sql`."""
        row = await self._one("solicitacao/contar_busca_solicitacoes.sql", self._filtros(filtros))
        return int(row["total"]) if row else 0

    @staticmethod
    def _filtros(filtros: Dict[str, Any]) -> Dict[str, Any]:
        """Parâmetros nomeados dos filtros de busca (None = filtro desativado)."""
        return {
            "solicitacao": filtros.get("solicitacao"),
            "prontuario": SolicitacaoSqliteProvider._indice_prontuario(filtros.get("prontuario")),
            "identificador": filtros.get("identificador"),
            "tipo_exame": filtros.get("tipo_exame"),
            "etapa": filtros.get("etapa"),
            "status": filtros.get("status"),
        }

    async def atualizar_etapa(self, solicitacao_id: int, etapa_atual: str, status: str, agora: str) -> None:
        """Executa `solicitacao/atualizar_etapa.sql`."""
        await self._exec(
            "solicitacao/atualizar_etapa.sql",
            {"solicitacao_id": solicitacao_id, "etapa_atual": etapa_atual, "status": status, "agora": agora},
        )

    # --- Movimentações (append-only, RNF006) -------------------------------
    async def inserir_movimentacao(self, dados: Dict[str, Any]) -> None:
        """Executa `solicitacao/inserir_movimentacao.sql`."""
        await self._exec("solicitacao/inserir_movimentacao.sql", dados)

    async def listar_movimentacoes(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Executa `solicitacao/listar_movimentacoes.sql`."""
        return await self._all("solicitacao/listar_movimentacoes.sql", {"solicitacao_id": solicitacao_id})

    async def ultima_movimentacao_desvio(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        """Executa `solicitacao/ultima_movimentacao_desvio.sql`."""
        return await self._one("solicitacao/ultima_movimentacao_desvio.sql", {"solicitacao_id": solicitacao_id})

    # --- Pendências e fluxo configurável (RNF011) --------------------------
    async def contar_pendencias_abertas(self, solicitacao_id: int) -> int:
        """Executa `solicitacao/contar_pendencias_abertas.sql`."""
        row = await self._one("solicitacao/contar_pendencias_abertas.sql", {"solicitacao_id": solicitacao_id})
        return int(row["total"]) if row else 0

    async def destinos(self, tipo_exame: str, etapa_origem: str, tipo: str) -> List[str]:
        """Executa `solicitacao/buscar_transicao.sql`."""
        rows = await self._all(
            "solicitacao/buscar_transicao.sql",
            {"tipo_exame": tipo_exame, "etapa_origem": etapa_origem, "tipo": tipo},
        )
        return [r["etapa_destino"] for r in rows]

    async def etapa_inicial(self, tipo_exame: str) -> Optional[str]:
        """Executa `solicitacao/etapa_inicial.sql`."""
        row = await self._one("solicitacao/etapa_inicial.sql", {"tipo_exame": tipo_exame})
        return row["etapa_destino"] if row else None

    # --- MVP: Solicitações de Exames, retirada e formulários por fase ---------
    @staticmethod
    def _filtros_busca(filtros: Dict[str, Any]) -> Dict[str, Any]:
        """Parâmetros da busca única por código AGHU, código interno ou prontuário (índice HMAC)."""
        busca = filtros.get("busca")
        return {
            "tipo_exame": filtros.get("tipo_exame"),
            "responsavel": filtros.get("responsavel"),
            "busca": busca,
            "busca_identificador": busca.upper() if busca else None,
            "busca_prontuario": SolicitacaoSqliteProvider._indice_prontuario(busca) if busca else None,
        }

    def _filtros_solicitacoes(self, filtros: Dict[str, Any]) -> Dict[str, Any]:
        """Parâmetros de `solicitacao/listar_solicitacoes.sql` e `solicitacao/contar_solicitacoes.sql`."""
        return {
            **self._filtros_busca(filtros),
            "etapa": filtros.get("etapa"), "status": filtros.get("status"),
            "situacao": filtros["situacao"], "de": filtros.get("de"), "ate": filtros.get("ate"),
        }

    async def listar_solicitacoes(self, filtros: Dict[str, Any], limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Executa `solicitacao/listar_solicitacoes.sql`."""
        return await self._all(
            "solicitacao/listar_solicitacoes.sql",
            {**self._filtros_solicitacoes(filtros), "limite": limite, "deslocamento": deslocamento},
        )

    async def contar_solicitacoes(self, filtros: Dict[str, Any]) -> int:
        """Executa `solicitacao/contar_solicitacoes.sql`."""
        row = await self._one("solicitacao/contar_solicitacoes.sql", self._filtros_solicitacoes(filtros))
        return int(row["total"]) if row else 0

    async def listar_fila(
        self, etapa: str, filtros: Dict[str, Any], concluidas_desde: str, limite: int, deslocamento: int
    ) -> List[Dict[str, Any]]:
        """Executa `solicitacao/listar_fila_fase.sql`."""
        return await self._all("solicitacao/listar_fila_fase.sql", {
            **self._filtros_busca(filtros), "etapa": etapa, "concluidas_desde": concluidas_desde,
            "campos_pre_laudo": json.dumps(CAMPO_PRE_LAUDO), "limite": limite, "deslocamento": deslocamento,
        })

    async def contar_fila(self, etapa: str, filtros: Dict[str, Any], concluidas_desde: str) -> int:
        """Executa `solicitacao/contar_fila_fase.sql`."""
        row = await self._one("solicitacao/contar_fila_fase.sql", {
            **self._filtros_busca(filtros), "etapa": etapa, "concluidas_desde": concluidas_desde,
        })
        return int(row["total"]) if row else 0

    async def marcar_retirada(self, solicitacao_id: int, etapa_atual: str, status: str, usuario: str, agora: str) -> None:
        """Executa `solicitacao/marcar_retirada.sql`."""
        resultado = await self.session.execute(text(get_sql_query("solicitacao/marcar_retirada.sql")), {
            "solicitacao_id": solicitacao_id, "etapa_atual": etapa_atual, "status": status,
            "usuario": usuario, "agora": agora,
        })
        if resultado.rowcount != 1:
            raise ConflitoDeMovimentacao("retirada não confirmada")

    async def desfazer_retirada(self, solicitacao_id: int, status: str, agora: str, usuario: str) -> None:
        """Executa `solicitacao/desfazer_retirada.sql`."""
        resultado = await self.session.execute(text(get_sql_query("solicitacao/desfazer_retirada.sql")), {
            "solicitacao_id": solicitacao_id, "status": status, "agora": agora, "usuario": usuario,
        })
        if resultado.rowcount != 1:
            raise ConflitoDeMovimentacao("retirada não reversível")

    async def buscar_fase(self, solicitacao_id: int, etapa: str) -> Optional[Dict[str, Any]]:
        """Executa `solicitacao/buscar_fase.sql` e decodifica o JSON do formulário."""
        row = await self._one("solicitacao/buscar_fase.sql", {"solicitacao_id": solicitacao_id, "etapa": etapa})
        if row:
            row["dados"] = json.loads(row["dados"] or "{}")
        return row

    async def salvar_fase(self, dados: Dict[str, Any]) -> None:
        """Executa `solicitacao/salvar_fase.sql` (formulário gravado como JSON)."""
        await self._exec("solicitacao/salvar_fase.sql", {
            "solicitacao_id": dados["solicitacao_id"], "etapa": dados["etapa"],
            "dados": json.dumps(dados["dados"], ensure_ascii=False),
            "situacao": dados["situacao"], "usuario": dados["usuario"], "agora": dados["agora"],
            "concluido_por": dados.get("concluido_por"), "concluido_em": dados.get("concluido_em"),
        })

    # --- Revisão, liberação fictícia e arquivamento (T08) -------------------
    async def listar_revisoes(self, limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Executa consulta da fila de revisão; dados clínicos não vão para a lista."""
        return await self._all("solicitacao/listar_revisoes.sql", {
            "limite": limite, "deslocamento": deslocamento,
            "campos_pre_laudo": json.dumps(CAMPO_PRE_LAUDO),
        })

    async def listar_pendentes_liberacao(self, limite: int, deslocamento: int) -> List[Dict[str, Any]]:
        """Solicitações validadas que aguardam liberação ou arquivamento."""
        return await self._all("solicitacao/listar_pendentes_liberacao.sql", {"limite": limite, "deslocamento": deslocamento})

    async def listar_laudos_fases(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Consulta textos das fases concluídas, sem preencher campos fictícios."""
        itens = await self._all("solicitacao/listar_laudos_fases.sql", {"solicitacao_id": solicitacao_id})
        for item in itens:
            item["dados"] = json.loads(item["dados"] or "{}")
        return itens

    async def buscar_liberacao(self, solicitacao_id: int) -> Optional[Dict[str, Any]]:
        """Evento registrado na tabela local de liberação."""
        return await self._one("solicitacao/buscar_liberacao.sql", {"solicitacao_id": solicitacao_id})

    async def registrar_liberacao(self, solicitacao_id: int, fonte: str, referencia: str, agora: str, usuario: str) -> None:
        """Cria evento fictício de liberação; evita sobrescrever informação histórica."""
        await self._exec("solicitacao/registrar_liberacao.sql", {
            "solicitacao_id": solicitacao_id, "fonte": fonte, "referencia": referencia,
            "agora": agora, "usuario": usuario,
        })

    async def arquivar_liberacao(self, solicitacao_id: int, agora: str, usuario: str) -> None:
        """Marca o momento de arquivo vinculado à liberação já registrada."""
        await self._exec("solicitacao/arquivar_liberacao.sql", {
            "solicitacao_id": solicitacao_id, "agora": agora, "usuario": usuario,
        })

    async def ocorrencias(self, numero: str) -> List[Dict[str, Any]]:
        """Lista ocorrências, inclusive anteriores à abertura."""
        return await self._all("solicitacao/ocorrencias.sql", {"numero": numero})

    async def criar_ocorrencia(self, dados: Dict[str, Any]) -> int:
        """Cria uma ocorrência de recebimento ou de etapa."""
        row = await self._one("solicitacao/criar_ocorrencia.sql", dados)
        return row["id"]

    async def decidir_ocorrencia(self, dados: Dict[str, Any]) -> None:
        """Atualiza a situação da ocorrência."""
        await self._exec("solicitacao/decidir_ocorrencia.sql", dados)

    async def ocorrencias_da_solicitacao(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Executa `solicitacao/ocorrencias_da_solicitacao.sql`."""
        return await self._all("solicitacao/ocorrencias_da_solicitacao.sql", {"solicitacao_id": solicitacao_id})

    async def resolver_ocorrencia(self, dados: Dict[str, Any]) -> bool:
        """Executa `solicitacao/resolver_ocorrencia.sql`; False se a devolução já estava encerrada."""
        result = await self.session.execute(text(get_sql_query("solicitacao/resolver_ocorrencia.sql")), dados)
        return result.rowcount == 1

    async def urgencias_da_solicitacao(self, solicitacao_id: int) -> List[Dict[str, Any]]:
        """Executa `solicitacao/urgencias_da_solicitacao.sql` (marcações de urgência na auditoria)."""
        return await self._all("solicitacao/urgencias_da_solicitacao.sql", {"recurso": f"solicitacao:{solicitacao_id}"})

    async def vincular_ocorrencias(self, numero: str, solicitacao_id: int) -> None:
        """Vincula ao exame o histórico da triagem anterior."""
        await self._exec("solicitacao/vincular_ocorrencias.sql", {"numero": numero, "id": solicitacao_id})
