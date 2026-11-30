import { describe, expect, it } from 'vitest';
import {
  amostrasComCodigo, montarLaudo, normalizarCassetes, proximaIdentificacao, validarCassetes,
  type Cassete,
} from './cassetes';

const AMOSTRAS = [{ codigo: 'A', descricao: 'Útero' }, { codigo: 'B', descricao: 'Linfonodos' }];
const cas = (identificacao: string, descricao = 'Fragmento', fragmentos: number | null = 1, varios = false): Cassete => ({
  identificacao, descricao, fragmentos: varios ? null : fragmentos, fragmentos_varios: varios,
});
const chaves = (erros: ReturnType<typeof validarCassetes>) => erros.map((e) => `${e.identificacao}|${e.campo}`);

describe('validarCassetes', () => {
  it('aceita sequência válida com várias amostras e "vários"', () => {
    expect(validarCassetes(AMOSTRAS, [cas('A1'), cas('B1', 'x', 3), cas('B2', 'x', null, true)])).toEqual([]);
  });
  it('aceita minúsculas e ordem embaralhada', () => {
    expect(validarCassetes(AMOSTRAS, [cas('b2'), cas(' a1 '), cas('B1')])).toEqual([]);
  });
  it('acusa lacuna, repetição e início fora de 1', () => {
    expect(chaves(validarCassetes(AMOSTRAS, [cas('A1'), cas('B1'), cas('B3')]))).toContain('B2|sequencia');
    expect(chaves(validarCassetes(AMOSTRAS, [cas('A1'), cas('A1'), cas('B1')]))).toContain('A1|identificacao');
    expect(chaves(validarCassetes(AMOSTRAS, [cas('A1'), cas('B2')]))).toContain('B1|sequencia');
    expect(chaves(validarCassetes(AMOSTRAS, [cas('A1'), cas('B0')]))).toContain('B0|identificacao');
  });
  it('acusa identificação inválida e amostra inexistente', () => {
    const c = chaves(validarCassetes(AMOSTRAS, [cas('A1'), cas('B1'), cas('X1'), cas('1B'), cas('')]));
    expect(c).toContain('X1|identificacao');
    expect(c).toContain('1B|identificacao');
    expect(c).toContain('null|identificacao');
  });
  it('fragmentos: número OU vários, nunca ambos nem nenhum', () => {
    const b1 = cas('B1');
    const ambos: Cassete = { identificacao: 'A1', descricao: 'x', fragmentos: 2, fragmentos_varios: true };
    const nenhum: Cassete = { identificacao: 'A1', descricao: 'x', fragmentos: null, fragmentos_varios: false };
    expect(validarCassetes(AMOSTRAS, [cas('A1', 'x', null, true), cas('B1', 'x', 2)])).toEqual([]);
    expect(chaves(validarCassetes(AMOSTRAS, [ambos, b1]))).toContain('A1|fragmentos');
    expect(chaves(validarCassetes(AMOSTRAS, [nenhum, b1]))).toContain('A1|fragmentos');
    [0, -1, 2.5].forEach((n) => {
      expect(chaves(validarCassetes(AMOSTRAS, [{ ...nenhum, fragmentos: n }, b1]))).toContain('A1|fragmentos');
    });
  });
  it('descrição obrigatória e uma amostra sem cassete (configurável)', () => {
    expect(chaves(validarCassetes(AMOSTRAS, [cas('A1', '  '), cas('B1')]))).toContain('A1|descricao');
    expect(chaves(validarCassetes(AMOSTRAS, [cas('A1')]))).toContain('null|amostra');
    expect(validarCassetes(AMOSTRAS, [cas('A1')], false)).toEqual([]);
  });
});

describe('amostrasComCodigo e proximaIdentificacao', () => {
  it('atribui letras pela ordem numérica do AGHU', () => {
    const r = amostrasComCodigo([{ amostra_aghu: 11 }, { amostra_aghu: 2 }]);
    expect(r.map((a) => `${a.codigo}:${a.amostra_aghu}`)).toEqual(['A:2', 'B:11']);
  });
  it('continua depois de Z', () => {
    const r = amostrasComCodigo(Array.from({ length: 28 }, (_, i) => ({ amostra_aghu: i + 1 })));
    expect(r.slice(25).map((a) => a.codigo)).toEqual(['Z', 'AA', 'AB']);
  });
  it('sugere o próximo número livre da amostra', () => {
    expect(proximaIdentificacao([cas('B1'), cas('B2'), cas('A1')], 'b')).toBe('B3');
    expect(proximaIdentificacao([], 'A')).toBe('A1');
  });
});

describe('montarLaudo', () => {
  it('consolida várias amostras na ordem das amostras', () => {
    const lista = [cas('B2', 'Linfonodo menor', null, true), cas('A1', 'Colo uterino', 1), cas('B1', 'Linfonodo', 3)];
    expect(montarLaudo(AMOSTRAS, lista)).toBe(
      'Amostra A - Útero:\n'
      + '  A1: Colo uterino (1 fragmento).\n'
      + 'Amostra B - Linfonodos:\n'
      + '  B1: Linfonodo (3 fragmentos).\n'
      + '  B2: Linfonodo menor (vários fragmentos).\n'
      + 'Total: 3 cassetes.',
    );
  });
  it('indica amostra sem cassete e total no singular', () => {
    const t = montarLaudo(AMOSTRAS, [cas('A1')]);
    expect(t).toContain('Amostra B - Linfonodos:\n  Sem cassetes registrados.');
    expect(t.endsWith('Total: 1 cassete.')).toBe(true);
  });
});

describe('normalizarCassetes', () => {
  it('apara textos e converte fragmentos para número ou nulo', () => {
    const r = normalizarCassetes([
      { identificacao: ' b1 ', descricao: ' x ', fragmentos: '3' as unknown as number, fragmentos_varios: false },
      { identificacao: 'B2', descricao: 'y', fragmentos: 5, fragmentos_varios: true },
      { identificacao: 'B3', descricao: 'z', fragmentos: '' as unknown as number, fragmentos_varios: false },
    ]);
    expect(r).toEqual([
      { identificacao: 'B1', descricao: 'x', fragmentos: 3, fragmentos_varios: false },
      { identificacao: 'B2', descricao: 'y', fragmentos: null, fragmentos_varios: true },
      { identificacao: 'B3', descricao: 'z', fragmentos: null, fragmentos_varios: false },
    ]);
    expect(normalizarCassetes(null)).toEqual([]);
  });
});