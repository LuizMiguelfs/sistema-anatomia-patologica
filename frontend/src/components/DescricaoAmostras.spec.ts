// @vitest-environment jsdom
/** Cards da descrição macroscópica: prévia pronta, plural pela quantidade, "idem" e troca de máscara. */
import { mount } from '@vue/test-utils';
import { describe, expect, it } from 'vitest';
import DescricaoAmostras from './DescricaoAmostras.vue';
import { quantidadeDaAmostra, textoDoCard, type CardMacro, type Mascara } from '../services/mascaras';
import type { Cassete } from '../services/cassetes';

const CASSETE_A: Cassete = { identificacao: 'A', amostra_aghu: '1', descricao: 'x', fragmentos: 2, fragmentos_varios: false };

const MASCARAS: Mascara[] = [
  {
    codigo: 'BIOPSIA', nome: 'Biópsia (fragmentos)', materiais: ['biópsia'],
    texto: '{quantidade} (fragmento|fragmentos) {forma}, {cor}, medindo {medida} cm. {complemento}',
    campos: [
      { nome: 'medida', rotulo: 'Medida (cm)', tipo: 'texto', obrigatorio: true },
      { nome: 'forma', rotulo: 'Forma', tipo: 'opcao', obrigatorio: true, concorda: true, opcoes: ['irregular', 'filiforme'] },
      { nome: 'cor', rotulo: 'Cor', tipo: 'opcao', obrigatorio: true, concorda: true, opcoes: ['pardacento'] },
      { nome: 'complemento', rotulo: 'Complemento', tipo: 'texto', obrigatorio: false },
    ],
  },
  {
    codigo: 'PECA', nome: 'Peça cirúrgica', materiais: [], texto: '{material} medindo {dimensoes} cm.',
    campos: [
      { nome: 'material', rotulo: 'Material', tipo: 'texto', obrigatorio: true, do_aghu: true },
      { nome: 'dimensoes', rotulo: 'Dimensões (cm)', tipo: 'texto', obrigatorio: true },
    ],
  },
  { codigo: 'LIVRE', nome: 'Texto livre', materiais: [], texto: '{texto}', campos: [{ nome: 'texto', rotulo: 'Descrição', tipo: 'texto_longo', obrigatorio: true }] },
];
const AMOSTRAS = [{ amostra_aghu: 1, descricao: 'Biópsia gástrica', id_aghu: '900001-1' }, { amostra_aghu: 2, descricao: 'Linfonodo', id_aghu: '900001-2' }];
const CARDS: CardMacro[] = [
  { amostra_aghu: '1', mascara: 'BIOPSIA', valores: { forma: 'irregular', cor: 'pardacento' } },
  { amostra_aghu: '2', mascara: 'PECA', valores: { material: 'Linfonodo' } },
];

describe('mascaras', () => {
  it('concorda com a quantidade (dos cassetes) e limpa o complemento vazio', () => {
    const m = MASCARAS[0];
    expect(textoDoCard(m, { medida: '0,2 a 0,4', forma: 'irregular', cor: 'pardacento' }, 3))
      .toBe('3 fragmentos irregulares, pardacentos, medindo 0,2 a 0,4 cm.');
    expect(textoDoCard(m, { medida: '0,3', forma: 'filiforme', cor: 'pardacento' }, 1))
      .toBe('1 fragmento filiforme, pardacento, medindo 0,3 cm.');
    expect(textoDoCard(m, { medida: '0,3', forma: 'filiforme', cor: 'pardacento' }, 'vários'))
      .toBe('Vários fragmentos filiformes, pardacentos, medindo 0,3 cm.');
    expect(quantidadeDaAmostra([CASSETE_A, { ...CASSETE_A, fragmentos: 3 }], '1')).toBe(5);
  });
});

describe('DescricaoAmostras', () => {
  it('um card por amostra, com o material do AGHU; os fragmentos vêm dos cassetes', async () => {
    const tela = mount(DescricaoAmostras, { props: { modelValue: CARDS, amostras: AMOSTRAS, mascaras: MASCARAS } });
    expect(tela.findAll('article')).toHaveLength(2);
    expect(tela.text()).toContain('900001-2');
    expect(tela.text()).toContain('Falta: fragmentos nos cassetes, medida (cm).');
    expect(tela.find('input[aria-label="Fragmentos — Amostra 1"]').exists()).toBe(false);
    await tela.setProps({ cassetes: [CASSETE_A] });
    expect(tela.get('article').text()).toContain('Fragmentos: 2');
    await tela.get('input[aria-label="Medida (cm) — Amostra 1"]').setValue('0,2');
    const [cards] = tela.emitted('update:modelValue')!.at(-1) as [CardMacro[]];
    expect(cards[0].valores.medida).toBe('0,2');
  });

  it('com uma amostra pronta, as demais saem como idem; trocar a máscara recomeça o card', async () => {
    const prontos: CardMacro[] = [{ ...CARDS[0], valores: { ...CARDS[0].valores, medida: '0,2' } }, CARDS[1]];
    const tela = mount(DescricaoAmostras, { props: { modelValue: prontos, amostras: AMOSTRAS, mascaras: MASCARAS, cassetes: [CASSETE_A] } });
    expect(tela.text()).toContain('2 fragmentos irregulares, pardacentos, medindo 0,2 cm.');
    expect(tela.text()).toContain('Sai como "idem" no laudo.');
    await tela.get('select[aria-label="Máscara de Amostra 2"]').setValue('BIOPSIA');
    const [cards] = tela.emitted('update:modelValue')!.at(-1) as [CardMacro[]];
    expect(cards[1]).toEqual({ amostra_aghu: '2', mascara: 'BIOPSIA', valores: { forma: 'irregular', cor: 'pardacento' } });
  });
});
