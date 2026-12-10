// @vitest-environment jsdom
/** Cassetes por amostra (letras do sistema) e lâminas por cassete (HE + "Gerar nova lâmina"). */
import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';
import ListaCassetes from './ListaCassetes.vue';
import ListaLaminas from './ListaLaminas.vue';
import type { Cassete } from '../services/cassetes';

const AMOSTRAS = [{ amostra_aghu: 1, descricao: 'Útero', id_aghu: '900001-1' }, { amostra_aghu: 2, descricao: 'Linfonodos', id_aghu: '900001-2' }];
const COLORACOES = [{ codigo: 'GI', nome: 'Giemsa' }, { codigo: 'PAS', nome: 'PAS' }];
const cas = (amostra: string, parte: Partial<Cassete> = {}): Cassete => ({
  identificacao: '', amostra_aghu: amostra, descricao: 'x', fragmentos: 1, fragmentos_varios: false, ...parte,
});

describe('ListaCassetes', () => {
  it('adicionar na amostra 1 depois da 2 refaz as letras na ordem das amostras', async () => {
    const tela = mount(ListaCassetes, { props: { modelValue: [cas('2')], amostras: AMOSTRAS } });
    expect(tela.text()).toContain('Nenhum cassete nesta amostra.');
    await tela.findAll('button').find((b) => b.text() === 'Adicionar cassete')!.trigger('click');
    const [emitido] = tela.emitted('update:modelValue')!.at(-1) as [Cassete[]];
    expect(emitido.map((c) => [c.identificacao, c.amostra_aghu])).toEqual([['A', '1'], ['B', '2']]);
  });

  it('fragmentos de 1 a 10 ou vários; sem coloração na macro', async () => {
    const tela = mount(ListaCassetes, { props: { modelValue: [cas('1'), cas('2')], amostras: AMOSTRAS } });
    await tela.get('select[aria-label="Fragmentos do cassete A"]').setValue('varios');
    const [lista] = tela.emitted('update:modelValue')!.at(-1) as [Cassete[]];
    expect(lista[0]).toMatchObject({ fragmentos: null, fragmentos_varios: true });
    expect(tela.findAll('select[aria-label="Fragmentos do cassete A"] option').map((o) => o.text())).toContain('10 fragmentos');
    expect(tela.text()).not.toMatch(/colora/i);
  });
});

describe('ListaLaminas', () => {
  it('mostra as lâminas por cassete e gera uma nova com a coloração escolhida', async () => {
    const cassetes = [cas('1', { identificacao: 'A' }), cas('2', { identificacao: 'B' })];
    const laminas = [{ identificacao: 'A-1', cassete: 'A', coloracao: 'HE' }, { identificacao: 'A-2', cassete: 'A', coloracao: 'GI' },
      { identificacao: 'B-1', cassete: 'B', coloracao: 'HE' }];
    const tela = mount(ListaLaminas, {
      props: { modelValue: laminas, cassetes, coloracoes: [{ codigo: 'HE', nome: 'Hematoxilina-eosina (HE)' }, ...COLORACOES] },
    });
    expect(tela.findAll('[aria-label^="Remover a lâmina"]')).toHaveLength(3);
    expect(tela.get('[aria-label="Lâminas do cassete A"]').text()).toContain('Giemsa');
    await tela.get('select[aria-label="Coloração da nova lâmina do cassete B"]').setValue('PAS');
    await tela.findAll('button').filter((b) => b.text() === 'Gerar nova lâmina')[1].trigger('click');
    const [nova] = tela.emitted('update:modelValue')!.at(-1) as [{ identificacao: string; coloracao: string }[]];
    expect(nova.map((l) => `${l.identificacao} ${l.coloracao}`)).toEqual(['A-1 HE', 'A-2 GI', 'B-1 HE', 'B-2 PAS']);
  });
});
