/**
 * Urgência das solicitações: por que é urgente, marcação manual (com justificativa) e o alerta das filas.
 *
 * - Congelação é sempre urgente. As demais só ficam urgentes por marcação no SAP; o AGHU não informa urgência.
 * - Marcar ou retirar à mão: só os perfis da matriz (Recepção e Preceptoria), com justificativa;
 *   o backend confere o perfil e grava a auditoria (estado anterior e novo).
 * - Filas: urgentes no topo e, dentro de cada prioridade, a data da solicitação mais antiga primeiro
 *   (pedido no AGHU ou, sem ele, a abertura no SAP).
 */
import api from './api';

export type OrigemUrgencia = 'TIPO_EXAME' | 'MANUAL';

/** Alerta da fila: urgentes aguardando (na fila toda, sem filtros) e a solicitação mais antiga entre elas. */
export interface AlertaUrgencia {
  urgentes: number;
  mais_antiga_solicitada_em: string | null;
}

/** Limite da justificativa (o mesmo da API). */
export const MAX_MOTIVO_URGENCIA = 500;

/** Por que a solicitação é urgente, em texto para a tela. */
export function origemDaUrgencia(origem: string | null | undefined, motivo?: string | null): string {
  if (origem === 'TIPO_EXAME') return 'Congelação: sempre urgente.';
  if (origem === 'MANUAL') return motivo || 'Marcada como urgente no SAP.';
  return 'Urgente.';
}

/** Texto do alerta da fila; vazio quando não há urgente aguardando. */
export function textoAlerta(alerta: AlertaUrgencia | null | undefined, onde: string): string {
  if (!alerta || alerta.urgentes <= 0) return '';
  const quantas = alerta.urgentes === 1 ? '1 solicitação urgente aguarda' : `${alerta.urgentes} solicitações urgentes aguardam`;
  return `${quantas} ${onde}.`;
}

/** Justificativa sem espaços nas pontas, ou mensagem de erro (mesma regra do backend). */
export function validarMotivo(motivo: string): string {
  // A observação é opcional (a tela pede só a confirmação); só o tamanho é conferido.
  if (motivo.trim().length > MAX_MOTIVO_URGENCIA) return `A observação passa de ${MAX_MOTIVO_URGENCIA} caracteres.`;
  return '';
}

/** Marca (true) ou retira (false) a urgência, com justificativa. Devolve o detalhe atualizado. */
export async function alterarUrgencia(id: number, urgente: boolean, motivo: string): Promise<{ urgente: boolean; urgencia_origem: string | null }> {
  const { data } = await api.put(`/api/solicitacoes/${id}/urgencia`, { urgente, motivo: motivo.trim() });
  return data;
}
