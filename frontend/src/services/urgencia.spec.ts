import { describe, expect, it, vi } from 'vitest';
vi.mock('./api', () => ({ default: { put: vi.fn() } }));
import api from './api';
import { rotuloAcao } from './auditoria';
import { detalheDoEvento } from './historico';
import { alterarUrgencia, origemDaUrgencia, textoAlerta, validarMotivo } from './urgencia';

describe('services/urgencia', () => {
  it('explica por que a solicitação é urgente', () => {
    expect(origemDaUrgencia('TIPO_EXAME')).toBe('Congelação: sempre urgente.');
    // O AGHU não informa urgência: uma origem desconhecida não inventa explicação.
    expect(origemDaUrgencia('AGHU')).toBe('Urgente.');
    expect(origemDaUrgencia('MANUAL', 'Cirurgia agendada')).toBe('Cirurgia agendada');
    expect(origemDaUrgencia('MANUAL')).toBe('Marcada como urgente no SAP.');
  });

  it('monta o alerta da fila só quando há urgente aguardando', () => {
    expect(textoAlerta(null, 'na Macroscopia')).toBe('');
    expect(textoAlerta({ urgentes: 0, mais_antiga_solicitada_em: null }, 'na Macroscopia')).toBe('');
    expect(textoAlerta({ urgentes: 1, mais_antiga_solicitada_em: '2026-11-22' }, 'na Macroscopia'))
      .toBe('1 solicitação urgente aguarda na Macroscopia.');
    expect(textoAlerta({ urgentes: 3, mais_antiga_solicitada_em: null }, 'retirada na recepção'))
      .toBe('3 solicitações urgentes aguardam retirada na recepção.');
  });

  it('exige justificativa, como o backend', () => {
    expect(validarMotivo('   ')).toBe('');  // a observação é opcional
    expect(validarMotivo('x'.repeat(501))).toContain('500');
    expect(validarMotivo(' Paciente oncológico ')).toBe('');
  });

  it('envia a marcação com a justificativa sem espaços nas pontas', async () => {
    const put = api.put as ReturnType<typeof vi.fn>;
    put.mockResolvedValue({ data: { urgente: true, urgencia_origem: 'MANUAL' } });
    await alterarUrgencia(7, true, '  Cirurgia agendada  ');
    expect(put).toHaveBeenCalledWith('/api/solicitacoes/7/urgencia', { urgente: true, motivo: 'Cirurgia agendada' });
  });

  it('mostra a marcação no histórico com rótulo e justificativa', () => {
    expect(rotuloAcao('MARCAR_URGENCIA')).toBe('Marcada como urgente');
    expect(rotuloAcao('RETIRAR_URGENCIA')).toBe('Urgência retirada');
    const evento = { id: 1, created_at: '2026-12-02T10:00:00Z', usuario: 'ana', categoria: 'NEGOCIO_CLINICO',
      acao: 'MARCAR_URGENCIA', recurso: 'solicitacao:1', dados_anteriores: { urgente: false },
      dados_novos: { urgente: true, motivo: 'Cirurgia agendada' } };
    expect(detalheDoEvento(evento)).toBe('Cirurgia agendada');
  });
});
