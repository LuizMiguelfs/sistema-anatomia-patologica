// @vitest-environment jsdom
/** "Distribuir igualmente": prévia do servidor ao abrir e ao desmarcar alguém; grava só ao confirmar. */
import { flushPromises, mount } from '@vue/test-utils';
import { afterEach, describe, expect, it, vi } from 'vitest';
import DistribuicaoMacroscopia from './DistribuicaoMacroscopia.vue';
import api from '../services/api';

vi.mock('../services/api', () => ({ default: { get: vi.fn(), post: vi.fn(), put: vi.fn() } }));

const PROFISSIONAIS = [
  { login: 'ana.res', nome: 'ANA FICTICIA', perfil: 'RESIDENTE' },
  { login: 'bia.res', nome: 'BIA FICTICIA', perfil: 'RESIDENTE' },
];

afterEach(() => { vi.clearAllMocks(); document.body.innerHTML = ''; });

describe('DistribuicaoMacroscopia', () => {
  it('mostra a prévia, refaz ao desmarcar e grava ao confirmar', async () => {
    vi.mocked(api.post).mockImplementation(async (_url: string, corpo: any) => ({
      data: corpo.logins.length === 2
        ? { distribuidos: 3, por_responsavel: [
          { login: 'ana.res', nome: 'ANA FICTICIA', recebidos: 1, pendentes: 3 },
          { login: 'bia.res', nome: 'BIA FICTICIA', recebidos: 2, pendentes: 2 }] }
        : { distribuidos: 3, por_responsavel: [{ login: 'ana.res', nome: 'ANA FICTICIA', recebidos: 3, pendentes: 5 }] },
    }));
    const tela = mount(DistribuicaoMacroscopia, {
      props: { etapa: 'MACROSCOPIA', profissionais: PROFISSIONAIS },
      attachTo: document.body, global: { stubs: { teleport: true } },
    });
    await tela.get('button').trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenLastCalledWith('/api/fases/MACROSCOPIA/distribuicao', { logins: ['ana.res', 'bia.res'], simular: true });
    expect(tela.text()).toContain('+2');
    expect(tela.text()).toContain('Distribuir 3 exames');

    await tela.findAll('input[type="checkbox"]')[1].setValue(false);
    await flushPromises();
    expect(api.post).toHaveBeenLastCalledWith('/api/fases/MACROSCOPIA/distribuicao', { logins: ['ana.res'], simular: true });
    expect(tela.text()).toContain('fora da divisão');

    await tela.findAll('button').find((b) => b.text() === 'Distribuir 3 exames')!.trigger('click');
    await flushPromises();
    expect(api.post).toHaveBeenLastCalledWith('/api/fases/MACROSCOPIA/distribuicao', { logins: ['ana.res'], simular: false });
    expect(tela.emitted('distribuido')).toHaveLength(1);
    tela.unmount();
  });
});
