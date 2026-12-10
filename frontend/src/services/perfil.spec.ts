import { describe, expect, it, vi } from 'vitest';

vi.mock('./api', () => ({ default: { get: vi.fn(), patch: vi.fn(async (_u: string, corpo: unknown) => ({ data: corpo })) } }));
vi.mock('./nomes', () => ({ carregarNomes: vi.fn(async () => undefined) }));

import api from './api';
import { carregarNomes } from './nomes';
import { alterarMeuNome, limparNome, problemaDoNome } from './perfil';

describe('nome de exibição no SAP', () => {
  it('aceita nome e sobrenome por extenso, com partículas, acentos, hífen e apóstrofo', () => {
    for (const nome of ['Bruna Lacerda', 'Maria da Conceição', "Ana-Clara D'Ávila", '  João   e  Silva ']) {
      expect(problemaDoNome(nome)).toBeNull();
    }
  });

  it('recusa nomes que não cumprem os critérios (mesmas regras do backend)', () => {
    expect(problemaDoNome('Ana')).toMatch('5 a 100');
    expect(problemaDoNome('Bruna')).toMatch('nome e sobrenome');
    expect(problemaDoNome('Bruna L.')).toMatch('letras');
    expect(problemaDoNome('Bruna L')).toMatch('abreviações');
    expect(problemaDoNome('Bruna 2')).toMatch('letras');
    expect(problemaDoNome('a'.repeat(101))).toMatch('5 a 100');
  });

  it('envia o nome limpo e recarrega os nomes das telas', async () => {
    expect(limparNome('  Bruna   Lacerda ')).toBe('Bruna Lacerda');
    await alterarMeuNome('  Bruna   Lacerda ');
    expect(api.patch).toHaveBeenCalledWith('/api/perfil/nome', { nome: 'Bruna Lacerda' });
    expect(carregarNomes).toHaveBeenCalledWith(true);
  });
});
