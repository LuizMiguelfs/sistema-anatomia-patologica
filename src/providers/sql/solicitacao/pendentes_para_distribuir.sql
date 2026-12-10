-- Pendentes de uma fase com o responsável atual, na ordem da fila (urgentes primeiro; dentro de
-- cada prioridade, a solicitação mais antiga primeiro), para a distribuição entre os profissionais.
SELECT c.id, c.identificador_interno, c.responsavel
  FROM solicitacoes_exame c
 WHERE c.ativo = 1 AND c.status NOT IN ('CANCELADA', 'DEVOLVIDA', 'ARQUIVADO')
   AND c.etapa_atual = :etapa
 ORDER BY c.urgente DESC, COALESCE(c.pedido_aghu_em, c.criado_em) ASC, c.criado_em ASC, c.id;
