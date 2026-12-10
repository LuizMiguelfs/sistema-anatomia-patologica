-- Alerta de urgência de uma fila: quantas urgentes aguardam na etapa e a data da solicitação mais antiga
-- (pedido no AGHU ou, sem ele, a abertura no SAP). Sem filtros de tela: o alerta vale para a fila toda.
SELECT COUNT(*) AS urgentes,
       MIN(COALESCE(pedido_aghu_em, criado_em)) AS mais_antiga
  FROM solicitacoes_exame
 WHERE ativo = 1
   AND urgente = 1
   AND (etapa_atual = :etapa
        OR (:etapa = 'IHQ' AND EXISTS (
            SELECT 1 FROM solicitacao_fases f
             WHERE f.solicitacao_id = solicitacoes_exame.id AND f.etapa = 'IHQ' AND f.situacao <> 'CONCLUIDA')))
   AND status NOT IN ('ARQUIVADO', 'CANCELADA', 'DEVOLVIDA')
   AND (:etapa <> 'RECEPCAO' OR retirado_em IS NULL);
