/**
 * Regras da macroscopia por amostra e cassete (espelho de src/helpers/macroscopia_cassetes.py).
 *
 * O backend é quem decide; aqui só se avisa antes de enviar. Regras combinadas na reunião de 18/11:
 * - cada amostra do AGHU (-1, -2...) é um frasco e gera um ou mais cassetes;
 * - as letras seguem na solicitação inteira, na ordem das amostras (se a amostra 1 usou A e B, a
 *   amostra 2 começa em C) e são dadas pelo sistema, sem subnumeração;
 * - fragmentos de 1 a 10, ou "vários" acima de 10;
 * - o laudo macro é a descrição + esta divisão em cassetes (coloração é do processamento).
 * Qualquer mudança de regra deve ser feita nos DOIS arquivos.
 */

export interface Coloracao {
  codigo: string;
  nome: string;
}

export interface Cassete {
  identificacao: string;
  /** Número da amostra no AGHU (1, 2...). */
  amostra_aghu: string | null;
  descricao: string;
  /** 1 a 10; nulo quando `fragmentos_varios` está marcado. */
  fragmentos: number | null;
  fragmentos_varios: boolean;
}

export interface AmostraAghu {
  amostra_aghu: string | number;
  descricao?: string | null;
  id_aghu?: string;
  identificador?: string;
}

export const TEXTO_VARIOS = 'vários';
export const MAX_FRAGMENTOS = 10;
const PADRAO_ANTIGO = /^([A-Z]{1,2})(\d{1,3})$/;

/** 0 -> A, 25 -> Z, 26 -> AA. */
export function letra(indice: number): string {
  let texto = '';
  let n = indice;
  for (;;) {
    texto = String.fromCharCode(65 + (n % 26)) + texto;
    n = Math.floor(n / 26) - 1;
    if (n < 0) return texto;
  }
}

/** Amostras na ordem do AGHU (1, 2, 3...). */
export function amostrasOrdenadas<T extends AmostraAghu>(amostras: T[]): T[] {
  const chave = (a: AmostraAghu): [number, number, string] => {
    const v = String(a.amostra_aghu ?? '');
    return /^\d+$/.test(v) ? [0, Number(v), v] : [1, 0, v];
  };
  return [...amostras].sort((x, y) => {
    const a = chave(x);
    const b = chave(y);
    return a[0] - b[0] || a[1] - b[1] || (a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0);
  });
}

/** Rascunhos antigos ("A1", "B2"): a letra apontava a amostra. */
function amostraDoFormatoAntigo(c: Partial<Cassete>, amostras: AmostraAghu[]): string | null {
  const m = PADRAO_ANTIGO.exec(String(c.identificacao ?? '').trim().toUpperCase());
  if (!m) return null;
  const i = amostras.findIndex((_, n) => letra(n) === m[1]);
  return i >= 0 ? String(amostras[i].amostra_aghu) : null;
}

/** Agrupa pela amostra (mantendo a ordem dentro de cada uma) e dá as letras A, B, C... */
export function letrar(cassetes: Partial<Cassete>[] | null | undefined, amostrasAghu: AmostraAghu[]): Cassete[] {
  const amostras = amostrasOrdenadas(amostrasAghu);
  const posicao = new Map(amostras.map((a, i) => [String(a.amostra_aghu), i]));
  return (cassetes ?? [])
    .map((c, i) => {
      const bruta = c.amostra_aghu;
      const amostra = bruta !== null && bruta !== undefined && String(bruta) !== '' ? String(bruta) : amostraDoFormatoAntigo(c, amostras);
      return { i, c: { ...normalizarCassete(c), amostra_aghu: amostra } };
    })
    .sort((x, y) => (posicao.get(x.c.amostra_aghu ?? '') ?? posicao.size) - (posicao.get(y.c.amostra_aghu ?? '') ?? posicao.size) || x.i - y.i)
    .map(({ c }, n) => ({ ...c, identificacao: letra(n) }));
}

function normalizarCassete(c: Partial<Cassete>): Cassete {
  const varios = !!c.fragmentos_varios;
  const bruto: unknown = c.fragmentos;
  const qtd = varios || bruto === null || bruto === undefined || bruto === '' ? null : Number(bruto);
  return {
    identificacao: String(c.identificacao ?? '').trim().toUpperCase(),
    amostra_aghu: c.amostra_aghu === null || c.amostra_aghu === undefined ? null : String(c.amostra_aghu),
    descricao: String(c.descricao ?? '').trim(),
    fragmentos: qtd,
    fragmentos_varios: varios,
  };
}

/** Lista pronta para envio: texto aparado, fragmentos como número (ou nulo quando "vários"). */
export function normalizarCassetes(lista: unknown): Cassete[] {
  return Array.isArray(lista) ? lista.map((c) => normalizarCassete(c as Partial<Cassete>)) : [];
}

/** Problemas que impedem concluir (vazia = tudo certo). Espera a lista já letrada. */
export function validarCassetes(amostrasAghu: AmostraAghu[], cassetes: Cassete[]): string[] {
  const amostras = amostrasOrdenadas(amostrasAghu);
  const numeros = new Set(amostras.map((a) => String(a.amostra_aghu)));
  const usadas = new Set<string>();
  const erros: string[] = [];
  cassetes.forEach((c) => {
    const id = c.identificacao || '?';
    if (!c.amostra_aghu || !numeros.has(c.amostra_aghu)) erros.push(`${id}: escolha a amostra de origem.`);
    else usadas.add(c.amostra_aghu);
    if (!c.descricao.trim()) erros.push(`${id}: descreva o cassete.`);
    if (!c.fragmentos_varios && (c.fragmentos === null || c.fragmentos === undefined)) {
      erros.push(`${id}: informe os fragmentos (1 a 10 ou vários).`);
    }
  });
  amostras.forEach((a) => {
    if (!usadas.has(String(a.amostra_aghu))) erros.push(`A amostra ${a.amostra_aghu} não tem cassete registrado.`);
  });
  return erros;
}

export function fraseFragmentos(c: Cassete): string {
  if (c.fragmentos_varios) return `${TEXTO_VARIOS} fragmentos`;
  return `${c.fragmentos} fragmento${c.fragmentos === 1 ? '' : 's'}`;
}

/** Divisão das amostras em cassetes, como entra no laudo macro (igual ao backend). */
export function montarLaudo(amostrasAghu: AmostraAghu[], cassetes: Cassete[]): string {
  const amostras = amostrasOrdenadas(amostrasAghu);
  const lista = letrar(cassetes, amostras);
  const linhas: string[] = [];
  amostras.forEach((a) => {
    const numero = String(a.amostra_aghu);
    const desc = String(a.descricao ?? '').trim();
    linhas.push(`Amostra ${numero}${desc ? ` - ${desc}` : ''}:`);
    const proprios = lista.filter((c) => c.amostra_aghu === numero);
    proprios.forEach((c) => linhas.push(`  Cassete ${c.identificacao}: ${c.descricao} (${fraseFragmentos(c)}).`));
    if (!proprios.length) linhas.push('  Sem cassetes registrados.');
  });
  linhas.push(`Total: ${lista.length} cassete${lista.length === 1 ? '' : 's'}.`);
  return linhas.join('\n');
}
