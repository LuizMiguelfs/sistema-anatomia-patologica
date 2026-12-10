// @vitest-environment jsdom
/**
 * Ocorrências e histórico: "Não conformidade?" (motivos do papel ou texto), devolução, material
 * corrigido e cancelamento.
 * As chamadas à API são simuladas; a montagem do pedido e as regras da tela são as reais.
 */
import { flushPromises, mount } from '@vue/test-utils';
import { afterEach, describe, expect, it, vi } from 'vitest';
import OcorrenciasExame from './OcorrenciasExame.vue';
import api from '../services/api';
import type { PainelOcorrencias } from '../services/ocorrencias';
import { problemaDaDevolucao, tituloOcorrencia } from '../services/ocorrencias';

vi.mock('../services/api', () => ({ default: { get: vi.fn(), post: vi.fn(), put: vi.fn() } }));

const MOTIVOS = [
  { codigo: 'LATERALIDADE', rotulo: 'Lateralidade divergente ou não informada' },
  { codigo: 'OUTROS', rotulo: 'Outros' },
];

function painel(extra: Partial<PainelOcorrencias['acoes']> = {}, itens: PainelOcorrencias['itens'] = []): PainelOcorrencias {
  return {
    itens,
    acoes: {
      pode_devolver: false, pode_reapresentar: false, devolucao_aberta_id: null, pode_cancelar: false, pode_registrar: false,
      pode_marcar_urgencia: false, pode_retirar_urgencia: false, ...extra,
    },
    motivos_devolucao: MOTIVOS,
  };
}

/** A lista de ocorrências e o histórico (auditoria) usam GET; o histórico volta vazio. */
function responder(dados: PainelOcorrencias) {
  vi.mocked(api.get).mockImplementation(async (url: string) => (
    url.includes('/ocorrencias') ? { data: dados } : { data: { total: 0, limite: 200, offset: 0, itens: [] } }
  ));
}

async function montar() {
  const tela = mount(OcorrenciasExame, {
    props: { solicitacaoId: 7, identificador: 'HP-0007/26', numeroAghu: 900007, pacienteNome: 'PACIENTE FICTICIO' },
    attachTo: document.body,
    global: { stubs: { teleport: true } },
  });
  await flushPromises();
  return tela;
}

const botao = (tela: Awaited<ReturnType<typeof montar>>, texto: string) =>
  tela.findAll('button').find((b) => b.text().trim() === texto);

afterEach(() => { vi.clearAllMocks(); document.body.innerHTML = ''; });

describe('OcorrenciasExame', () => {
  it('sem ação permitida, só lista; a urgência marcada aparece como ocorrência', async () => {
    responder(painel({}, [{
      id: 'urgencia-1', tipo: 'URGENCIA', situacao: 'MARCADA', motivos: [], motivo: null, observacao: null,
      resolucao: null, criado_por: 'ana.recepcao', criado_em: '2026-12-09T12:00:00Z', resolvido_por: null,
      resolvido_em: null, em_aberto: false,
    }]));
    const tela = await montar();
    expect(tela.text()).toContain('Marcada como urgente');
    expect(tela.text()).toContain('ana.recepcao');
    expect(botao(tela, 'Registrar ocorrência')).toBeUndefined();
    tela.unmount();
  });

  it('não conformidade: pergunta Sim/Não; Sim pede os motivos e "Outros" explicado', async () => {
    responder(painel({ pode_registrar: true, pode_nao_conformidade: true }));
    vi.mocked(api.post).mockResolvedValue({ data: painel({ pode_registrar: true, pode_nao_conformidade: true }) });
    const tela = await montar();
    await botao(tela, 'Registrar ocorrência')!.trigger('click');
    await flushPromises();
    expect(tela.text()).toContain('Não conformidade?');
    expect(tela.findAll('input[type="checkbox"]')).toHaveLength(0); // motivos só depois do "Sim"

    await tela.findAll('input[name="nao-conformidade"]')[0].setValue(true);
    const caixas = tela.findAll('input[type="checkbox"]');
    expect(caixas).toHaveLength(2);
    expect(tela.text()).not.toContain('Devolver o material'); // fora da Recepção antes da retirada
    const registrar = () => tela.findAll('button').filter((b) => b.text().trim() === 'Registrar ocorrência').pop()!;
    await registrar().trigger('click');
    expect(tela.text()).toContain('Marque pelo menos um motivo.');

    await caixas[0].setValue(true);
    expect(tela.text()).not.toContain('Explique o motivo');
    await caixas[1].setValue(true);
    expect(tela.text()).toContain('Explique o motivo');
    await registrar().trigger('click');
    expect(tela.text()).toContain('Descreva o motivo em "Outros".');
    expect(api.post).not.toHaveBeenCalled();

    await tela.get('textarea').setValue('Frasco sem tampa');
    await registrar().trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenCalledWith('/api/solicitacoes/7/ocorrencias', {
      nao_conformidade: true, motivos: ['LATERALIDADE', 'OUTROS'], outros: 'Frasco sem tampa', devolver_material: false,
    });
    expect(tela.emitted('alterado')).toHaveLength(1);
    tela.unmount();
  });

  it('não é não conformidade: só o motivo em texto', async () => {
    responder(painel({ pode_registrar: true, pode_nao_conformidade: true }));
    vi.mocked(api.post).mockResolvedValue({ data: painel({ pode_registrar: true, pode_nao_conformidade: true }) });
    const tela = await montar();
    await botao(tela, 'Registrar ocorrência')!.trigger('click');
    await tela.findAll('input[name="nao-conformidade"]')[1].setValue(true);
    expect(tela.findAll('input[type="checkbox"]')).toHaveLength(0);
    const registrar = () => tela.findAll('button').filter((b) => b.text().trim() === 'Registrar ocorrência').pop()!;
    await registrar().trigger('click');
    expect(tela.text()).toContain('Descreva a ocorrência.');
    await tela.get('textarea').setValue('Peça chegou fora do horário');
    await registrar().trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenCalledWith('/api/solicitacoes/7/ocorrencias', {
      nao_conformidade: false, descricao: 'Peça chegou fora do horário',
    });
    tela.unmount();
  });

  it('depois que uma fase registrou informação, não pergunta não conformidade: só o motivo', async () => {
    responder(painel({ pode_registrar: true, pode_nao_conformidade: false }));
    vi.mocked(api.post).mockResolvedValue({ data: painel({ pode_registrar: true }) });
    const tela = await montar();
    await botao(tela, 'Registrar ocorrência')!.trigger('click');
    expect(tela.text()).not.toContain('Não conformidade?');
    expect(tela.findAll('input[type="checkbox"]')).toHaveLength(0);
    await tela.get('textarea').setValue('Frasco trincado (fictício)');
    await tela.findAll('button').filter((b) => b.text().trim() === 'Registrar ocorrência').pop()!.trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenCalledWith('/api/solicitacoes/7/ocorrencias', { nao_conformidade: false, descricao: 'Frasco trincado (fictício)' });
    tela.unmount();
  });

  it('na Recepção, antes da retirada, a não conformidade devolve o material', async () => {
    responder(painel({ pode_registrar: true, pode_nao_conformidade: true, pode_devolver: true }));
    vi.mocked(api.post).mockResolvedValue({ data: painel({ pode_reapresentar: true, devolucao_aberta_id: 3 }) });
    const tela = await montar();
    await botao(tela, 'Registrar ocorrência')!.trigger('click');
    await tela.findAll('input[name="nao-conformidade"]')[0].setValue(true);
    expect(tela.text()).toContain('Devolver o material ao setor de origem para correção');
    await tela.findAll('input[type="checkbox"]')[0].setValue(true);
    await botao(tela, 'Registrar e devolver')!.trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenCalledWith('/api/solicitacoes/7/ocorrencias', {
      nao_conformidade: true, motivos: ['LATERALIDADE'], outros: null, devolver_material: true,
    });
    tela.unmount();
  });

  it('material corrigido encerra a devolução em aberto', async () => {
    responder(painel({ pode_reapresentar: true, devolucao_aberta_id: 3 }, [{
      id: 3, tipo: 'DEVOLUCAO', situacao: 'DEVOLVIDA', motivos: [MOTIVOS[0]], motivo: MOTIVOS[0].rotulo,
      observacao: null, resolucao: null, criado_por: 'ana.recepcao', criado_em: '2026-12-09T12:00:00Z',
      resolvido_por: null, resolvido_em: null, em_aberto: true,
    }]));
    vi.mocked(api.post).mockResolvedValue({ data: painel() });
    const tela = await montar();
    expect(tela.text()).toContain('Aguardando o material corrigido.');
    expect(tela.text()).toContain('Lateralidade divergente ou não informada');
    await botao(tela, 'Registrar material corrigido')!.trigger('click');
    await flushPromises();
    const confirmar = tela.findAll('button').filter((b) => b.text().trim() === 'Registrar material corrigido').pop()!;
    await confirmar.trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenCalledWith('/api/solicitacoes/7/ocorrencias/3/reapresentacao', { observacao: null });
    tela.unmount();
  });

  it('cancelamento exige motivo', async () => {
    responder(painel({ pode_cancelar: true }));
    vi.mocked(api.post).mockResolvedValue({ data: painel() });
    const tela = await montar();
    await botao(tela, 'Cancelar a solicitação')!.trigger('click');
    await flushPromises();
    const cancelar = () => tela.findAll('button').filter((b) => b.text().trim() === 'Cancelar a solicitação').pop()!;
    expect(cancelar().attributes('disabled')).toBeDefined();
    await tela.get('textarea').setValue('Peça de outro paciente');
    await cancelar().trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenCalledWith('/api/solicitacoes/7/ocorrencias/cancelamento', { motivo: 'Peça de outro paciente' });
    tela.unmount();
  });
});

describe('services/ocorrencias', () => {
  it('confere a devolução antes de enviar', () => {
    expect(problemaDaDevolucao([], '')).toBe('Marque pelo menos um motivo.');
    expect(problemaDaDevolucao(['OUTROS'], '  ')).toBe('Descreva o motivo em "Outros".');
    expect(problemaDaDevolucao(['LATERALIDADE'], '')).toBe('');
  });

  it('dá nome a cada ocorrência', () => {
    const base = { id: 1, motivos: [], motivo: null, observacao: null, resolucao: null, criado_por: 'x', criado_em: '',
      resolvido_por: null, resolvido_em: null, em_aberto: false };
    expect(tituloOcorrencia({ ...base, tipo: 'DEVOLUCAO', situacao: 'DEVOLVIDA' })).toBe('Devolvida para correção');
    expect(tituloOcorrencia({ ...base, tipo: 'CANCELAMENTO', situacao: 'CANCELADA' })).toBe('Solicitação cancelada');
    expect(tituloOcorrencia({ ...base, tipo: 'NAO_CONFORMIDADE', situacao: 'REGISTRADA' })).toBe('Não conformidade');
    expect(tituloOcorrencia({ ...base, tipo: 'OCORRENCIA', situacao: 'REGISTRADA' })).toBe('Ocorrência');
    expect(tituloOcorrencia({ ...base, tipo: 'URGENCIA', situacao: 'RETIRADA' })).toBe('Urgência retirada');
    expect(tituloOcorrencia({ ...base, tipo: 'URGENCIA', situacao: 'CONGELACAO' })).toBe('Urgente desde a abertura');
  });
});
