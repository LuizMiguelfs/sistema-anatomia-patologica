// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import OcorrenciasExame from './OcorrenciasExame.vue';
import api from '../services/api';

vi.mock('../services/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));

it('envia a reapresentação da ocorrência exibida e libera a abertura confirmada pela API', async () => {
  vi.mocked(api.get).mockResolvedValue({ data: { itens: [{
    id: 5, situacao: 'RECUSADA', motivo: 'Etiqueta ilegível', criado_por: 'recepcao', acoes: ['REAPRESENTADA'],
  }], novas: [], bloqueia_abertura: true } });
  vi.mocked(api.post).mockResolvedValue({ data: { itens: [], novas: [], bloqueia_abertura: false } });
  const tela = mount(OcorrenciasExame, { props: { numero: '104' } });
  await flushPromises();
  await tela.get('button').trigger('click');
  await tela.get('textarea').setValue('Identificação conferida');
  await tela.get('form').trigger('submit');
  await flushPromises();
  expect(api.post).toHaveBeenCalledWith('/api/solicitacoes/aghu/104/ocorrencias', {
    situacao: 'REAPRESENTADA', ocorrencia_id: 5, motivo: 'Identificação conferida', explicacao: '',
  });
  expect(tela.emitted('bloqueio')).toEqual([[true], [false]]);
});
