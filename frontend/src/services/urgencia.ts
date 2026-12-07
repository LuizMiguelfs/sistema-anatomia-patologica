/**
 * Urgência das solicitações: por que é urgente, marcação manual (com justificativa) e o alerta das filas.
 *
 * - Congelação é sempre urgente; a urgência que veio do pedido no AGHU também não sai no SAP.
 * - Marcar ou retirar à mão: só os perfis da matriz (Recepção e Preceptoria), com justificativa;
 *   o backend confere o perfil e grava a auditoria (estado anterior e novo).
 * - Filas: urgentes no topo e, dentro de cada prioridade, a data da solicitação mais antiga primeiro
 *   (pedido no AGHU ou, sem ele, a abertura no SAP).
 */
import api from './api';
import { formatarDataAghu } from './solicitacoes';

export type OrigemUrgencia = 'TIPO_EXAME' | 'AGHU' | 'MANUAL';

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
  if (origem === 'AGHU') return 'Pedido marcado como urgente no AGHU.';
  if (origem === 'MANUAL') return motivo ? `Marcada no SAP: ${motivo}` : 'Marcada como urgente no SAP.';
  return 'Urgente.';
}

/** Texto do alerta da fila; vazio quando não há urgente aguardando. */
export function textoAlerta(alerta: AlertaUrgencia | null | undefined, onde: string): string {
  if (!alerta || alerta.urgentes <= 0) return '';
  const quantas = alerta.urgentes === 1 ? '1 solicitação urgente aguarda' : `${alerta.urgentes} solicitações urgentes aguardam`;
  const antiga = alerta.mais_antiga_solicitada_em
    ? ` A mais antiga foi solicitada em ${formatarDataAghu(alerta.mais_antiga_solicitada_em)}.` : '';
  return `${quantas} ${onde}.${antiga}`;
}

/** Justificativa sem espaços nas pontas, ou mensagem de erro (mesma regra do backend). */
export function validarMotivo(motivo: string): string {
  const texto = motivo.trim();
  if (!texto) return 'Informe a justificativa.';
  if (texto.length > MAX_MOTIVO_URGENCIA) return `A justificativa passa de ${MAX_MOTIVO_URGENCIA} caracteres.`;
  return '';
}

/** Marca (true) ou retira (false) a urgência, com justificativa. Devolve o detalhe atualizado. */
export async function alterarUrgencia(id: number, urgente: boolean, motivo: string): Promise<{ urgente: boolean; urgencia_origem: string | null }> {
  const { data } = await api.put(`/api/solicitacoes/${id}/urgencia`, { urgente, motivo: motivo.trim() });
  return data;
}
