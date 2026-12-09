import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('./api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));

import api from './api';
import type { PreviaAghu } from './solicitacoes';
import {
  ITENS_CONFERENCIA, TIPOS_EXAME, abrirSolicitacao, consultarSolicitacaoAghu, datasDaEntrada, desfazerRetirada,
  formatarData, formatarDataAghu, formatarDataHora, listarSolicitacoes, marcarRetirado, mensagemErro, padraoCodigoInterno,
  movimentarExame, paramsDaBusca, podeAbrir, podeAceitar, rotuloEtapa, textoPendencia,
} from './solicitacoes';

const mockApi = api as unknown as { get: ReturnType<typeof vi.fn>; post: ReturnType<typeof vi.fn> };

describe('services/solicitacoes', () => {
  beforeEach(() => vi.clearAllMocks());

  it('não envia filtros vazios e apara espaços', () => {
    expect(paramsDaBusca('NAO_RETIRADO', { tipo_exame: '', busca: ' 123 ', de: '2026-11-01' }, 2, 20)).toEqual({
      situacao: 'NAO_RETIRADO', pagina: 2, limite: 20, busca: '123', de: '2026-11-01',
    });
  });

  it('envia encaminhamento e retorno às rotas correspondentes', async () => {
    mockApi.post.mockResolvedValue({ data: { id: 7 } });
    await movimentarExame(7, 'RECEPCAO', 'Conferir etiqueta');
    expect(mockApi.post).toHaveBeenCalledWith('/api/solicitacoes/7/encaminhar', {
      destino: 'RECEPCAO', motivo: 'Conferir etiqueta',
    });
    await movimentarExame(7, '', 'Etiqueta conferida');
    expect(mockApi.post).toHaveBeenCalledWith('/api/solicitacoes/7/retornar', { motivo: 'Etiqueta conferida' });
  });

  it('lista com a situação pedida', async () => {
    mockApi.get.mockResolvedValue({ data: { items: [], total: 0, pagina: 1, limite: 20 } });
    await listarSolicitacoes('RETIRADO', { tipo_exame: 'HP' });
    expect(mockApi.get).toHaveBeenCalledWith('/api/solicitacoes', {
      params: { situacao: 'RETIRADO', pagina: 1, limite: 20, tipo_exame: 'HP' },
    });
  });

  it('marca e desfaz a retirada', async () => {
    mockApi.post.mockResolvedValue({ data: {} });
    await marcarRetirado(7, { username: 'ana.recepcao', password: 'senha' });
    await desfazerRetirada(7, { username: 'ana.recepcao', password: 'senha' });
    expect(mockApi.post).toHaveBeenNthCalledWith(1, '/api/solicitacoes/7/retirar', { username: 'ana.recepcao', password: 'senha' });
    expect(mockApi.post).toHaveBeenNthCalledWith(2, '/api/solicitacoes/7/desfazer-retirada', { username: 'ana.recepcao', password: 'senha' });
  });

  it('tem os seis tipos de exame e rótulos de etapa', () => {
    expect(TIPOS_EXAME.map((t) => t.valor)).toEqual(['HP', 'CO', 'CG', 'CCV', 'IHQ', 'RL']);
    expect(rotuloEtapa('PROCESSAMENTO')).toBe('Processamento Técnico');
    expect(rotuloEtapa('X')).toBe('X');
  });

  it('extrai a mensagem de erro da API', () => {
    expect(mensagemErro({ response: { data: { detail: 'Sem permissão' } } })).toBe('Sem permissão');
    expect(mensagemErro({}, 'padrão')).toBe('padrão');
  });
});

describe('abertura de solicitação a partir do AGHU', () => {
  beforeEach(() => vi.clearAllMocks());

  const previa = (extra: Partial<PreviaAghu> = {}): PreviaAghu => ({
    solicitacao_aghu: 800002, paciente_nome: 'A.F.', prontuario_aghu: '90000001', tipo_exame: 'HP', tipos_exame: ['HP'],
    pendencias: [], urgente: false, data_solicitacao: '2026-03-11', origem: 'Ambulatório', unidade: null,
    especialidade: null, convenio: 'SUS', status_aghu: 'LI', status_descricao: 'LIBERADO', qtd_amostras: 1,
    amostras_canceladas: 0, amostras: [{ amostra_aghu: 1, id_amostra: '800002-1' }], solicitacao_existente: null,
    ...extra,
  });

  it('consulta a prévia e abre enviando só o número', async () => {
    mockApi.get.mockResolvedValue({ data: previa() });
    mockApi.post.mockResolvedValue({ data: { id: 1 } });
    await consultarSolicitacaoAghu(' 800002 ');
    await abrirSolicitacao(' 800002 ');
    expect(mockApi.get).toHaveBeenCalledWith('/api/solicitacoes/aghu/solicitacao/800002');
    expect(mockApi.post).toHaveBeenCalledWith('/api/solicitacoes', { solicitacao_aghu: '800002' });
  });

  it('só permite abrir sem pendência, com tipo, com amostra e ainda não aberta', () => {
    expect(podeAbrir(previa())).toBe(true);
    expect(podeAbrir(null)).toBe(false);
    expect(podeAbrir(previa({ tipo_exame: null, tipos_exame: ['CO', 'HP'], pendencias: ['TIPOS_CONFLITANTES'] }))).toBe(false);
    expect(podeAbrir(previa({ amostras: [] }))).toBe(false);
    expect(podeAbrir(previa({ solicitacao_existente: 'HP-0001/26' }))).toBe(false);
  });

  it('traduz pendências e formata a data do AGHU', () => {
    expect(textoPendencia('TIPOS_CONFLITANTES')).toContain('tipos de exame diferentes');
    expect(textoPendencia('OUTRA')).toBe('OUTRA');
    expect(formatarData('2026-03-11')).toBe('11/03/2026');
    expect(formatarData(null)).toBe('—');
  });

  it('só libera o aceite depois de todos os itens da conferência', () => {
    const tudo = Object.fromEntries(ITENS_CONFERENCIA.map((i) => [i.chave, true]));
    expect(ITENS_CONFERENCIA.length).toBeGreaterThanOrEqual(3);
    expect(podeAceitar(previa(), {})).toBe(false);
    expect(podeAceitar(previa(), { ...tudo, amostras: false })).toBe(false);
    expect(podeAceitar(previa(), tudo)).toBe(true);
    // Conferência marcada não libera o que não pode ser aberto (pendência ou já aberta).
    expect(podeAceitar(previa({ solicitacao_existente: 'HP-0001/26' }), tudo)).toBe(false);
    expect(podeAceitar(previa({ tipo_exame: null, pendencias: ['TIPOS_CONFLITANTES'] }), tudo)).toBe(false);
    expect(podeAceitar(null, tudo)).toBe(false);
  });

  it('mostra o padrão do código antes do aceite, sem número reservado', () => {
    expect(padraoCodigoInterno('HP')).toBe('HP-NNNN/AA');
    expect(padraoCodigoInterno(null)).toBe('—');
  });

  it('separa pedido no AGHU, recebimento no AGHU e abertura no SAP', () => {
    expect(formatarDataAghu('2026-03-10')).toBe('10/03/2026');
    expect(formatarDataAghu('2026-03-11T08:30:00')).toBe('11/03/2026 08:30');  // hora local do AGHU, sem fuso
    expect(formatarDataAghu(null)).toBe('Não informado no AGHU');
    expect(formatarDataAghu(undefined, '—')).toBe('—');

    const antes = datasDaEntrada({ pedido_aghu_em: '2026-03-10', recebido_aghu_em: null });
    expect(antes).toEqual([
      { rotulo: 'Pedido no AGHU', valor: '10/03/2026' },
      { rotulo: 'Recebimento no AGHU', valor: 'Não informado no AGHU' },
      { rotulo: 'Abertura no SAP', valor: 'No aceite' },
    ]);
    const aberta = datasDaEntrada({
      pedido_aghu_em: '2026-03-10', recebido_aghu_em: '2026-03-11T08:30:00', criado_em: '2026-03-12T13:00:00+00:00',
    });
    expect(aberta.map((d) => d.valor)).toEqual(['10/03/2026', '11/03/2026 08:30', formatarDataHora('2026-03-12T13:00:00+00:00')]);
    expect(aberta[2].valor).toContain('12/03/2026');
  });
});
