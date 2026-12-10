SELECT COUNT(*) AS total FROM (
SELECT c.id, c.identificador_interno, c.solicitacao_aghu, c.paciente_nome, c.prontuario_aghu,
       c.tipo_exame, c.etapa_atual, c.status, c.urgente, c.criado_em,
       f.situacao AS situacao_fase, f.salvo_em, f.salvo_por, f.concluido_em, f.concluido_por,
       CASE WHEN (c.etapa_atual = :etapa AND c.status <> 'ARQUIVADO')
                 OR (:etapa = 'IHQ' AND c.etapa_atual <> 'IHQ' AND f.situacao IS NOT NULL AND f.situacao <> 'CONCLUIDA' AND c.status <> 'ARQUIVADO') THEN 1 ELSE 0 END AS pendente,
       (SELECT MAX(m.criado_em) FROM solicitacao_movimentacoes m
         WHERE m.solicitacao_id = c.id AND m.etapa_destino = :etapa) AS entrou_em,
       (SELECT COUNT(*) FROM solicitacao_amostras a WHERE a.solicitacao_id = c.id) AS qtd_amostras,
       (SELECT GROUP_CONCAT(COALESCE(a.descricao, 'Amostra ' || a.amostra_aghu), '; ')
          FROM solicitacao_amostras a WHERE a.solicitacao_id = c.id) AS descricao_amostras
  FROM solicitacoes_exame c
  LEFT JOIN solicitacao_fases f ON f.solicitacao_id = c.id AND f.etapa = :etapa
 WHERE c.ativo = 1 AND c.status NOT IN ('CANCELADA','DEVOLVIDA')
   AND (   (c.etapa_atual = :etapa AND c.status <> 'ARQUIVADO')
        -- IHQ pedida na Microscopia: a solicitação fica também na fila da IHQ até ela ser concluída.
        OR (:etapa = 'IHQ' AND c.etapa_atual <> 'IHQ' AND f.situacao IS NOT NULL AND f.situacao <> 'CONCLUIDA' AND c.status <> 'ARQUIVADO')
        -- Concluída nesta fase e aguardando a liberação do laudo: fica na fila até ser arquivada.
        OR (c.status IN ('AGUARDANDO_LIBERACAO', 'LAUDO_LIBERADO') AND f.situacao = 'CONCLUIDA'
            AND EXISTS (SELECT 1 FROM solicitacao_movimentacoes m
                         WHERE m.solicitacao_id = c.id AND m.etapa_origem = :etapa
                           AND m.etapa_destino = 'AGUARDANDO_LIBERACAO'))
        OR (f.situacao = 'CONCLUIDA' AND f.concluido_em >= :concluidas_desde AND c.etapa_atual <> :etapa))
   AND (:responsavel IS NULL OR c.responsavel = :responsavel COLLATE NOCASE)
   AND (:tipo_exame IS NULL OR c.tipo_exame = :tipo_exame)
   AND (:busca IS NULL
        OR c.solicitacao_aghu = :busca
        OR c.identificador_interno = :busca_identificador
        OR c.prontuario_indice = :busca_prontuario)
);
