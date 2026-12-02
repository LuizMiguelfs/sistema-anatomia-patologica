-- Etapa posterior à validação clínica; liberação AGHU e arquivamento são eventos distintos.
SELECT id, identificador_interno, solicitacao_aghu, paciente_nome, prontuario_aghu,
       tipo_exame, etapa_atual, status, urgente, pedido_aghu_em, criado_em, atualizado_em
FROM solicitacoes_exame
WHERE ativo = 1 AND etapa_atual = 'AGUARDANDO_LIBERACAO'
  AND status IN ('AGUARDANDO_LIBERACAO', 'LAUDO_LIBERADO')
-- Urgentes no topo; dentro de cada prioridade, a data da solicitação mais antiga primeiro.
ORDER BY urgente DESC, COALESCE(pedido_aghu_em, criado_em) ASC, criado_em ASC, id ASC
LIMIT :limite OFFSET :deslocamento;
