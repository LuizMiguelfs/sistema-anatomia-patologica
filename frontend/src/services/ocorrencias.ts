/**
 * Ocorrências da solicitação (GET/POST /api/solicitacoes/{id}/ocorrencias...).
 *
 * - Registrar ocorrência: "Não conformidade?" Sim -> motivos do papel (e "Outros" com texto);
 *   Não -> texto livre. Na Recepção, antes da retirada, a não conformidade pode devolver o material.
 * - Devolução para correção: só na Recepção, depois de aberta no SAP e antes da retirada, com os
 *   motivos do papel "Notificação de não conformidades". A solicitação fica na Recepção até o
 *   material voltar corrigido (reapresentação).
 * - Cancelamento: pelo perfil da fase atual, com motivo; encerra a solicitação.
 * - Urgência: marcações e retiradas aparecem aqui, e não no histórico de movimentações.
 */
import api from './api';

export type TipoOcorrencia = 'DEVOLUCAO' | 'NAO_CONFORMIDADE' | 'OCORRENCIA' | 'CANCELAMENTO' | 'URGENCIA' | string;

export interface MotivoDevolucao {
  codigo: string;
  rotulo: string;
  /** Orientação impressa no papel (ex.: unir os materiais em uma única solicitação). */
  orientacao?: string | null;
}

export interface Ocorrencia {
  id: number | string;
  tipo: TipoOcorrencia;
  situacao: string;
  motivos: { codigo: string; rotulo: string }[];
  motivo: string | null;
  observacao: string | null;
  resolucao: string | null;
  criado_por: string;
  criado_em: string;
  resolvido_por: string | null;
  resolvido_em: string | null;
  /** Devolução ainda sem o material reapresentado. */
  em_aberto: boolean;
}

export interface AcoesOcorrencia {
  pode_devolver: boolean;
  pode_reapresentar: boolean;
  devolucao_aberta_id: number | null;
  pode_cancelar: boolean;
  pode_registrar: boolean;
  /** Só enquanto nenhuma fase registrou informação; depois, a ocorrência é só em texto. */
  pode_nao_conformidade?: boolean;
  pode_marcar_urgencia: boolean;
  pode_retirar_urgencia: boolean;
}

export interface PainelOcorrencias {
  itens: Ocorrencia[];
  acoes: AcoesOcorrencia;
  motivos_devolucao: MotivoDevolucao[];
}

/** Código do motivo "Outros", que exige descrição. */
export const MOTIVO_OUTROS = 'OUTROS';
export const MAX_TEXTO_OCORRENCIA = 500;

export async function listarOcorrencias(solicitacaoId: number): Promise<PainelOcorrencias> {
  return (await api.get<PainelOcorrencias>(`/api/solicitacoes/${solicitacaoId}/ocorrencias`)).data;
}

export async function devolverParaCorrecao(
  solicitacaoId: number, motivos: string[], outros: string, observacao: string,
): Promise<PainelOcorrencias> {
  return (await api.post<PainelOcorrencias>(`/api/solicitacoes/${solicitacaoId}/ocorrencias/devolucao`, {
    motivos, outros: outros.trim() || null, observacao: observacao.trim() || null,
  })).data;
}

export interface RegistroOcorrencia {
  naoConformidade: boolean;
  motivos: string[];
  outros: string;
  descricao: string;
  /** Só na Recepção, antes da retirada: devolve o material ao setor de origem. */
  devolverMaterial: boolean;
}

export async function registrarOcorrencia(solicitacaoId: number, r: RegistroOcorrencia): Promise<PainelOcorrencias> {
  const corpo = r.naoConformidade
    ? {
      nao_conformidade: true,
      motivos: r.motivos,
      outros: r.motivos.includes(MOTIVO_OUTROS) ? r.outros.trim() || null : null,
      devolver_material: r.devolverMaterial,
    }
    : { nao_conformidade: false, descricao: r.descricao.trim() };
  return (await api.post<PainelOcorrencias>(`/api/solicitacoes/${solicitacaoId}/ocorrencias`, corpo)).data;
}

/** O que falta antes de registrar a ocorrência (mensagem vazia quando está tudo certo). */
export function problemaDoRegistro(r: Pick<RegistroOcorrencia, 'naoConformidade' | 'motivos' | 'outros' | 'descricao'>): string {
  if (r.naoConformidade) return problemaDaDevolucao(r.motivos, r.outros);
  if (!r.descricao.trim()) return 'Descreva a ocorrência.';
  if (r.descricao.trim().length > MAX_TEXTO_OCORRENCIA) return `O texto passa de ${MAX_TEXTO_OCORRENCIA} caracteres.`;
  return '';
}

export async function registrarReapresentacao(
  solicitacaoId: number, ocorrenciaId: number, observacao: string,
): Promise<PainelOcorrencias> {
  return (await api.post<PainelOcorrencias>(
    `/api/solicitacoes/${solicitacaoId}/ocorrencias/${ocorrenciaId}/reapresentacao`,
    { observacao: observacao.trim() || null },
  )).data;
}

export async function cancelarSolicitacao(solicitacaoId: number, motivo: string): Promise<PainelOcorrencias> {
  return (await api.post<PainelOcorrencias>(`/api/solicitacoes/${solicitacaoId}/ocorrencias/cancelamento`, {
    motivo: motivo.trim(),
  })).data;
}

/** O que a devolução precisa antes de enviar: pelo menos um motivo; "Outros" com descrição. */
export function problemaDaDevolucao(motivos: string[], outros: string): string {
  if (!motivos.length) return 'Marque pelo menos um motivo.';
  if (motivos.includes(MOTIVO_OUTROS) && !outros.trim()) return 'Descreva o motivo em "Outros".';
  if (outros.trim().length > MAX_TEXTO_OCORRENCIA) return `"Outros" passa de ${MAX_TEXTO_OCORRENCIA} caracteres.`;
  return '';
}

/** Título da ocorrência para a lista. */
export function tituloOcorrencia(o: Ocorrencia): string {
  if (o.tipo === 'DEVOLUCAO') return 'Devolvida para correção';
  if (o.tipo === 'CANCELAMENTO') return 'Solicitação cancelada';
  if (o.tipo === 'NAO_CONFORMIDADE') return 'Não conformidade';
  if (o.tipo === 'OCORRENCIA') return 'Ocorrência';
  if (o.tipo === 'URGENCIA') {
    if (o.situacao === 'CONGELACAO') return 'Urgente desde a abertura';
    return o.situacao === 'RETIRADA' ? 'Urgência retirada' : 'Marcada como urgente';
  }
  const antigos: Record<string, string> = {
    RECUSADA: 'Recusada antes do aceite', REAPRESENTADA: 'Material reapresentado', RESOLVIDA: 'Não conformidade resolvida',
    ABERTA: 'Não conformidade', DEVOLVIDA: 'Devolvida', CANCELADA: 'Solicitação cancelada',
  };
  return antigos[o.situacao] ?? o.situacao;
}
