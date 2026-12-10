/**
 * Lâminas do Processamento Técnico do HP (espelho de src/helpers/processamento_laminas.py).
 *
 * Reunião de 18/11: os cassetes vêm da macro e cada um gera uma lâmina em HE. A coloração especial
 * é decidida aqui: "Gerar nova lâmina" acrescenta outra com a coloração escolhida (Giemsa, PAS...).
 * Cada lâmina tem ID próprio: letra do cassete + número da lâmina no cassete (A-1, A-2...).
 */
import type { Cassete } from './cassetes';

export interface Lamina {
  identificacao: string;
  cassete: string;
  coloracao: string;
}

export const COLORACAO_PADRAO = 'HE';

/** Agrupa por cassete (A, B... AA) e numera dentro de cada um. */
export function numerar(laminas: { cassete: string; coloracao: string }[]): Lamina[] {
  const contagem = new Map<string, number>();
  return laminas
    .map((l, i) => ({ l: { cassete: String(l.cassete).toUpperCase(), coloracao: String(l.coloracao).toUpperCase() }, i }))
    .sort((x, y) => x.l.cassete.length - y.l.cassete.length || (x.l.cassete < y.l.cassete ? -1 : x.l.cassete > y.l.cassete ? 1 : x.i - y.i))
    .map(({ l }) => {
      const n = (contagem.get(l.cassete) ?? 0) + 1;
      contagem.set(l.cassete, n);
      return { identificacao: `${l.cassete}-${n}`, ...l };
    });
}

/** Uma HE por cassete; as especiais são acrescentadas com "Gerar nova lâmina". */
export function laminasPadrao(cassetes: Cassete[]): Lamina[] {
  return numerar(cassetes.map((c) => ({ cassete: c.identificacao, coloracao: COLORACAO_PADRAO })));
}

export function normalizarLaminas(lista: unknown): Lamina[] {
  return Array.isArray(lista) ? numerar(lista as Lamina[]) : [];
}

/** Ao concluir: toda lâmina é de um cassete da macro e todo cassete tem ao menos uma lâmina. */
export function validarLaminas(cassetes: Cassete[], laminas: Lamina[]): string[] {
  const letras = cassetes.map((c) => c.identificacao);
  if (!letras.length) return ['A macroscopia não registrou cassetes; não há de onde gerar lâminas.'];
  const erros: string[] = [];
  const sobrando = [...new Set(laminas.map((l) => l.cassete))].filter((c) => !letras.includes(c)).sort();
  if (sobrando.length) erros.push(`Lâmina de cassete que não existe na macro: ${sobrando.join(', ')}.`);
  const sem = letras.filter((l) => !laminas.some((x) => x.cassete === l));
  if (sem.length) erros.push(`Cassete sem lâmina: ${sem.join(', ')}.`);
  return erros;
}
