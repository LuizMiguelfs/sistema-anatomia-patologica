/**
 * Regras da macroscopia por amostra e cassete (espelho de src/helpers/macroscopia_cassetes.py).
 *
 * O backend é quem decide; aqui só se avisa antes de enviar (mesmo padrão de `camposFaltando`).
 * Qualquer mudança de regra deve ser feita nos DOIS arquivos. PONTOS A CONFIRMAR com o setor:
 * formato da identificação (B1), uso de "vários", letra por amostra e texto do laudo.
 */

export interface Cassete {
  identificacao: string;
  descricao: string;
  /** Quantidade de fragmentos; nulo quando `fragmentos_varios` está marcado. */
  fragmentos: number | null;
  fragmentos_varios: boolean;
}

export interface AmostraAghu {
  amostra_aghu: string | number;
  descricao?: string | null;
}

export interface AmostraCodigo extends AmostraAghu {
  /** Letra da amostra no formulário: A, B, C... */
  codigo: string;
}

export interface ErroCassete {
  identificacao: string | null;
  campo: 'identificacao' | 'descricao' | 'fragmentos' | 'sequencia' | 'amostra';
  mensagem: string;
}

const PADRAO_IDENTIFICACAO = /^([A-Z]{1,2})(\d{1,3})$/;
export const TEXTO_VARIOS = 'vários';

export function normalizarIdentificacao(valor: unknown): string {
  return String(valor ?? '').trim().toUpperCase();
}

function quebrar(identificacao: string): [string, number] | null {
  const m = PADRAO_IDENTIFICACAO.exec(identificacao);
  return m ? [m[1], Number(m[2])] : null;
}

function letra(indice: number): string {
  let texto = '';
  let n = indice;
  for (;;) {
    texto = String.fromCharCode(65 + (n % 26)) + texto;
    n = Math.floor(n / 26) - 1;
    if (n < 0) return texto;
  }
}

/** A, B, C... na ordem numérica de `amostra_aghu` (mesma regra do backend). */
export function amostrasComCodigo(amostras: AmostraAghu[]): AmostraCodigo[] {
  const chave = (a: AmostraAghu): [number, number, string] => {
    const v = String(a.amostra_aghu ?? '');
    return /^\d+$/.test(v) ? [0, Number(v), v] : [1, 0, v];
  };
  return [...amostras]
    .sort((x, y) => {
      const a = chave(x);
      const b = chave(y);
      return a[0] - b[0] || a[1] - b[1] || (a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0);
    })
    .map((a, i) => ({ ...a, codigo: letra(i) }));
}

export function validarCassetes(
  amostras: { codigo: string }[],
  cassetes: Cassete[],
  exigirCassetePorAmostra = true,
): ErroCassete[] {
  const erros: ErroCassete[] = [];
  const letras = new Set(amostras.map((a) => normalizarIdentificacao(a.codigo)));
  const vistos = new Set<string>();
  const numerosPorLetra = new Map<string, number[]>();
  const add = (identificacao: string | null, campo: ErroCassete['campo'], mensagem: string) =>
    erros.push({ identificacao, campo, mensagem });

  cassetes.forEach((c) => {
    const ident = normalizarIdentificacao(c.identificacao);
    const idOuNulo = ident || null;
    const partes = quebrar(ident);
    if (!partes) {
      add(idOuNulo, 'identificacao', 'Identificação inválida. Use letra da amostra + número (ex.: B1).');
    } else {
      const [l, numero] = partes;
      if (letras.size && !letras.has(l)) add(ident, 'identificacao', `A amostra ${l} não existe nesta solicitação.`);
      if (numero < 1) add(ident, 'identificacao', 'A numeração começa em 1.');
      if (vistos.has(ident)) add(ident, 'identificacao', `Cassete ${ident} repetido.`);
      else numerosPorLetra.set(l, [...(numerosPorLetra.get(l) ?? []), numero]);
      vistos.add(ident);
    }

    if (!String(c.descricao ?? '').trim()) add(idOuNulo, 'descricao', 'A descrição do cassete é obrigatória.');

    const qtd = c.fragmentos;
    const semQtd = qtd === null || qtd === undefined;
    if (c.fragmentos_varios && !semQtd) {
      add(idOuNulo, 'fragmentos', "Informe a quantidade OU marque 'vários', não os dois.");
    } else if (!c.fragmentos_varios) {
      if (semQtd) add(idOuNulo, 'fragmentos', "Informe a quantidade de fragmentos ou marque 'vários'.");
      else if (!Number.isInteger(qtd) || (qtd as number) < 1) {
        add(idOuNulo, 'fragmentos', 'A quantidade de fragmentos deve ser um inteiro maior que zero.');
      }
    }
  });

  [...numerosPorLetra.keys()].sort().forEach((l) => {
    const numeros = numerosPorLetra.get(l) as number[];
    const faltando: string[] = [];
    for (let n = 1; n <= Math.max(...numeros); n += 1) if (!numeros.includes(n)) faltando.push(`${l}${n}`);
    if (faltando.length) add(faltando[0], 'sequencia', `Sequência incompleta na amostra ${l}: falta(m) ${faltando.join(', ')}.`);
  });

  if (exigirCassetePorAmostra) {
    [...letras].filter(Boolean).sort().forEach((l) => {
      if (!numerosPorLetra.has(l)) add(null, 'amostra', `A amostra ${l} não tem cassete registrado.`);
    });
  }
  return erros;
}

export function mensagemDoErro(e: ErroCassete): string {
  return e.identificacao ? `${e.identificacao}: ${e.mensagem}` : e.mensagem;
}

/** Próxima identificação livre da amostra: se há B1 e B2, devolve B3. */
export function proximaIdentificacao(cassetes: Cassete[], codigoAmostra: string): string {
  const cod = normalizarIdentificacao(codigoAmostra);
  const usados = cassetes
    .map((c) => quebrar(normalizarIdentificacao(c.identificacao)))
    .filter((p): p is [string, number] => !!p && p[0] === cod)
    .map((p) => p[1]);
  return `${cod}${(usados.length ? Math.max(...usados) : 0) + 1}`;
}

function ordenar(cassetes: Cassete[]): Cassete[] {
  const chave = (c: Cassete): [string, number] => quebrar(normalizarIdentificacao(c.identificacao)) ?? ['~', 0];
  return [...cassetes].sort((x, y) => {
    const a = chave(x);
    const b = chave(y);
    return a[0] === b[0] ? a[1] - b[1] : a[0] < b[0] ? -1 : 1;
  });
}

function fraseFragmentos(c: Cassete): string {
  if (c.fragmentos_varios) return `${TEXTO_VARIOS} fragmentos`;
  return `${c.fragmentos} fragmento${c.fragmentos === 1 ? '' : 's'}`;
}

/** Laudo macroscópico consolidado: uma seção por amostra (formato PROVISÓRIO, igual ao do backend). */
export function montarLaudo(amostras: { codigo: string; descricao?: string | null }[], cassetes: Cassete[]): string {
  const ordenados = ordenar(cassetes);
  const linhas: string[] = [];
  let total = 0;
  amostras.forEach((a) => {
    const cod = normalizarIdentificacao(a.codigo);
    const proprios = ordenados.filter((c) => (quebrar(normalizarIdentificacao(c.identificacao)) ?? [''])[0] === cod);
    total += proprios.length;
    const desc = String(a.descricao ?? '').trim();
    linhas.push(`Amostra ${cod}${desc ? ` - ${desc}` : ''}:`);
    proprios.forEach((c) => linhas.push(`  ${normalizarIdentificacao(c.identificacao)}: ${String(c.descricao).trim()} (${fraseFragmentos(c)}).`));
    if (!proprios.length) linhas.push('  Sem cassetes registrados.');
  });
  linhas.push(`Total: ${total} cassete${total === 1 ? '' : 's'}.`);
  return linhas.join('\n');
}

/** Lista pronta para envio: texto aparado e fragmentos como número (ou nulo quando "vários"). */
export function normalizarCassetes(lista: unknown): Cassete[] {
  if (!Array.isArray(lista)) return [];
  return lista.map((c: Partial<Cassete>) => {
    const varios = !!c.fragmentos_varios;
    const bruto: unknown = c.fragmentos;
    const qtd = varios || bruto === null || bruto === undefined || bruto === '' ? null : Number(bruto);
    return {
      identificacao: normalizarIdentificacao(c.identificacao),
      descricao: String(c.descricao ?? '').trim(),
      fragmentos: qtd,
      fragmentos_varios: varios,
    };
  });
}