// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import UrgenciaSolicitacao from './UrgenciaSolicitacao.vue';
import AlertaUrgencia from './AlertaUrgencia.vue';
import api from '../services/api';

vi.mock('../services/api', () => ({ default: { put: vi.fn() } }));

const base = { solicitacaoId: 9, identificador: 'HP-0009/26', urgente: false, origem: null, motivo: null };

it('marca a urgência só com justificativa e avisa a tela', async () => {
  vi.mocked(api.put).mockResolvedValue({ data: { urgente: true, urgencia_origem: 'MANUAL' } });
  const tela = mount(UrgenciaSolicitacao, { props: { ...base, podeMarcar: true }, attachTo: document.body });
  await tela.get('button').trigger('click');
  await flushPromises();
  const form = document.body.querySelector('form') as HTMLFormElement;
  form.dispatchEvent(new Event('submit'));
  await flushPromises();
  expect(document.body.textContent).toContain('Informe a justificativa.');
  expect(api.put).not.toHaveBeenCalled();

  const campo = document.body.querySelector('textarea') as HTMLTextAreaElement;
  campo.value = 'Cirurgia oncológica agendada (fictício)';
  campo.dispatchEvent(new Event('input'));
  form.dispatchEvent(new Event('submit'));
  await flushPromises();
  expect(api.put).toHaveBeenCalledWith('/api/solicitacoes/9/urgencia', {
    urgente: true, motivo: 'Cirurgia oncológica agendada (fictício)',
  });
  expect(tela.emitted('alterado')).toHaveLength(1);
  tela.unmount();
});

it('Congelação mostra a origem e não oferece retirar a urgência', () => {
  const tela = mount(UrgenciaSolicitacao, { props: { ...base, urgente: true, origem: 'TIPO_EXAME', podeMarcar: false, podeRetirar: false } });
  expect(tela.text()).toContain('Congelação: sempre urgente.');
  expect(tela.find('button').exists()).toBe(false);
});

it('alerta da fila aparece com o selo de dados fictícios na demonstração', () => {
  const tela = mount(AlertaUrgencia, {
    props: { alerta: { urgentes: 2, mais_antiga_solicitada_em: '2026-11-22' }, onde: 'na Microscopia', demonstracao: true },
  });
  expect(tela.get('[role="alert"]').text()).toContain('2 solicitações urgentes aguardam na Microscopia.');
  expect(tela.text()).toContain('Demonstração · dados fictícios');
  const vazio = mount(AlertaUrgencia, { props: { alerta: { urgentes: 0, mais_antiga_solicitada_em: null }, onde: 'na Microscopia' } });
  expect(vazio.find('[role="alert"]').exists()).toBe(false);
});
