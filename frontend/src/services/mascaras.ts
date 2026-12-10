/**
 * Máscaras da descrição macroscópica (espelho de src/helpers/mascaras_macro.py).
 *
 * As definições vêm da API (campo `mascaras` do formulário). Aqui ficam só a montagem do texto
 * e o que falta preencher, para a prévia de cada card. Mudou a regra? Mude nos DOIS arquivos.
 */
export interface CampoMascara {
  nome: string;
  rotulo: string;
  tipo: 'texto' | 'texto_longo' | 'numero' | 'opcao';
  obrigatorio: boolean;
  opcoes?: string[];
  /** Vai para o plural com a quantidade de fragmentos. */
  concorda?: boolean;
  /** Já vem preenchido com o material do AGHU. */
  do_aghu?: boolean;
  exemplo?: string;
}

export interface Mascara {
  codigo: string;
  nome: string;
  materiais: string[];
  texto: string;
  campos: CampoMascara[];
}

export type ValoresMascara = Record<string, string | number>;

export interface CardMacro {
  /** Número da amostra no AGHU; nulo numa descrição antiga, sem amostra. */
  amostra_aghu: string | null;
  mascara: string;
  valores: ValoresMascara;
}

export const MASCARA_LIVRE = 'LIVRE';

export function mascaraDoMaterial(mascaras: Mascara[], descricao: string | null | undefined): string {
  const texto = String(descricao ?? '').toLowerCase();
  let melhor: [number, string] | null = null;
  mascaras.forEach((m) => m.materiais.forEach((chave) => {
    if (texto.includes(chave) && (!melhor || chave.length > melhor[0])) melhor = [chave.length, m.codigo];
  }));
  return melhor ? (melhor as [number, string])[1] : 'PECA';
}

/** Valores iniciais de uma máscara: primeira opção de cada lista e o material do AGHU. */
export function valoresIniciais(mascara: Mascara | undefined, material: string | null | undefined): ValoresMascara {
  const valores: ValoresMascara = {};
  mascara?.campos.forEach((c) => {
    if (c.do_aghu) valores[c.nome] = String(material ?? '').trim();
    else if (c.tipo === 'opcao' && c.opcoes?.length) valores[c.nome] = c.opcoes[0];
  });
  return valores;
}

export const VARIOS = 'vários';
export type Quantidade = number | typeof VARIOS | null;

/** A máscara fala da quantidade de fragmentos, que vem dos cassetes (não é digitada no card). */
export const usaQuantidade = (mascara: Mascara | undefined) => !!mascara?.texto.includes('{quantidade}');

/** Fragmentos da amostra somados dos seus cassetes: número, "vários" ou nulo (sem cassete). */
export function quantidadeDaAmostra(
  cassetes: { amostra_aghu: string | null; fragmentos: number | null; fragmentos_varios: boolean }[],
  amostra: string | number | null,
): Quantidade {
  const proprios = cassetes.filter((c) => String(c.amostra_aghu) === String(amostra));
  if (!proprios.length) return null;
  if (proprios.some((c) => c.fragmentos_varios)) return VARIOS;
  const total = proprios.reduce((s, c) => s + Number(c.fragmentos || 0), 0);
  return total || null;
}

export function faltando(mascara: Mascara | undefined, valores: ValoresMascara, quantidade: Quantidade = null): string[] {
  const falta = (mascara?.campos ?? []).filter((c) => c.obrigatorio && (valores[c.nome] === undefined || String(valores[c.nome]).trim() === ''))
    .map((c) => c.rotulo);
  if (usaQuantidade(mascara) && quantidade === null) falta.unshift('Fragmentos nos cassetes');
  return falta;
}

const plural = (palavra: string) => palavra.split(' ').map((p) => p + (/[rz]$/.test(p) ? 'es' : 's')).join(' ');

/** Texto da máscara com os valores do card e a quantidade de fragmentos dos cassetes. */
export function textoDoCard(mascara: Mascara | undefined, valoresCard: ValoresMascara, quantidade: Quantidade = null): string {
  if (!mascara) return '';
  const valores: ValoresMascara = { ...valoresCard, quantidade: quantidade ?? '' };
  const ehPlural = quantidade === VARIOS || (typeof quantidade === 'number' && quantidade > 1);
  const concorda = new Set(mascara.campos.filter((c) => c.concorda).map((c) => c.nome));
  let texto = mascara.texto.replace(/\(([^()|]*)\|([^()|]*)\)/g, (_, s: string, p: string) => (ehPlural ? p : s));
  texto = texto.replace(/\{(\w+)\}/g, (_, nome: string) => {
    const v = String(valores[nome] ?? '').trim();
    return ehPlural && concorda.has(nome) && v ? plural(v) : v;
  });
  texto = texto.replace(/\s+([.,])/g, '$1').replace(/\s{2,}/g, ' ').trim();
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}
