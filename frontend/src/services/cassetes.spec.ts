/** Regras da macroscopia (espelho do backend): letras na solicitação inteira e fragmentos; lâminas do processamento. */
import { describe, expect, it } from 'vitest';
import { letra, letrar, montarLaudo, normalizarCassetes, validarCassetes, type Cassete } from './cassetes';
import { laminasPadrao, numerar, validarLaminas } from './laminas';

const AMOSTRAS = [{ amostra_aghu: 2, descricao: 'Linfonodos' }, { amostra_aghu: 1, descricao: 'Útero' }];
const cas = (amostra: string, descricao = 'Fragmento', parte: Partial<Cassete> = {}): Cassete => ({
  identificacao: '', amostra_aghu: amostra, descricao, fragmentos: 1, fragmentos_varios: false, ...parte,
});

describe('letras dos cassetes', () => {
  it('seguem na solicitação inteira, na ordem das amostras', () => {
    const r = letrar([cas('2', 'linfonodo'), cas('1', 'colo'), cas('1', 'corpo')], AMOSTRAS);
    expect(r.map((c) => [c.identificacao, c.amostra_aghu, c.descricao])).toEqual([
      ['A', '1', 'colo'], ['B', '1', 'corpo'], ['C', '2', 'linfonodo']]);
  });

  it('depois do Z vêm AA, AB...', () => {
    expect([0, 25, 26, 27].map(letra)).toEqual(['A', 'Z', 'AA', 'AB']);
  });

  it('rascunho antigo (A1, B2) ganha a amostra e as letras novas', () => {
    const antigos = [{ identificacao: 'B1', descricao: 'x' }, { identificacao: 'A1', descricao: 'y' }] as Partial<Cassete>[];
    expect(letrar(antigos, AMOSTRAS).map((c) => [c.identificacao, c.amostra_aghu])).toEqual([['A', '1'], ['B', '2']]);
  });
});

describe('validarCassetes', () => {
  it('aceita a lista completa', () => {
    expect(validarCassetes(AMOSTRAS, letrar([cas('1'), cas('2', 'x', { fragmentos: null, fragmentos_varios: true })], AMOSTRAS))).toEqual([]);
  });

  it('aponta descrição, fragmentos e amostra sem cassete', () => {
    const erros = validarCassetes(AMOSTRAS, letrar([cas('1', ' ', { fragmentos: null })], AMOSTRAS));
    expect(erros).toContain('A: descreva o cassete.');
    expect(erros).toContain('A: informe os fragmentos (1 a 10 ou vários).');
    expect(erros).toContain('A amostra 2 não tem cassete registrado.');
  });
});

describe('normalizarCassetes e laudo', () => {
  it('limpa o texto e "vários" zera a quantidade', () => {
    const [c] = normalizarCassetes([{ ...cas('1', '  base  '), fragmentos: 4, fragmentos_varios: true }]);
    expect(c).toEqual({ identificacao: '', amostra_aghu: '1', descricao: 'base', fragmentos: null, fragmentos_varios: true });
    expect(normalizarCassetes(null)).toEqual([]);
  });

  it('monta o laudo por amostra, como o backend', () => {
    const texto = montarLaudo(AMOSTRAS, [cas('2', 'linfonodo', { fragmentos: 3 }), cas('1', 'colo', { fragmentos: null, fragmentos_varios: true })]);
    expect(texto).toBe([
      'Amostra 1 - Útero:',
      '  Cassete A: colo (vários fragmentos).',
      'Amostra 2 - Linfonodos:',
      '  Cassete B: linfonodo (3 fragmentos).',
      'Total: 2 cassetes.',
    ].join('\n'));
  });
});

describe('lâminas do processamento', () => {
  it('10 cassetes geram 10 HE; com um Giemsa gerado no processamento, 11 lâminas', () => {
    const cassetes = Array.from({ length: 10 }, (_, i) => cas('1', 'x', { identificacao: letra(i) }));
    expect(laminasPadrao(cassetes).map((l) => l.coloracao)).toEqual(Array(10).fill('HE'));
    const laminas = numerar([...laminasPadrao(cassetes), { cassete: 'D', coloracao: 'GI' }]);
    expect(laminas).toHaveLength(11);
    expect(laminas.filter((l) => l.cassete === 'D').map((l) => `${l.identificacao} ${l.coloracao}`)).toEqual(['D-1 HE', 'D-2 GI']);
  });

  it('numera dentro de cada cassete e confere cassete sem lâmina', () => {
    const laminas = numerar([{ cassete: 'B', coloracao: 'HE' }, { cassete: 'A', coloracao: 'HE' }, { cassete: 'A', coloracao: 'PAS' }]);
    expect(laminas.map((l) => l.identificacao)).toEqual(['A-1', 'A-2', 'B-1']);
    const cassetes = [cas('1', 'x', { identificacao: 'A' }), cas('1', 'y', { identificacao: 'B' }), cas('2', 'z', { identificacao: 'C' })];
    expect(validarLaminas(cassetes, laminas)).toEqual(['Cassete sem lâmina: C.']);
  });
});
