-- Solicitações de Exames: "Não retirados" (urgentes no topo; dentro de cada prioridade, a data da solicitação
-- mais antiga primeiro: pedido no AGHU ou, sem ele, a abertura no SAP)
-- e "Retirados" (retirada mais recente primeiro). Nome e prontuário saem cifrados.
-- `criado_em` é a abertura no SAP (marco aprovado); pedido e recebimento no AGHU vão só para exibição.
SELECT c.id, c.identificador_interno, c.solicitacao_aghu, c.paciente_nome, c.prontuario_aghu,
       c.responsavel, c.tipo_exame, c.etapa_atual, c.status, c.urgente, c.urgencia_origem, c.urgencia_motivo, c.criado_em, c.atualizado_em, c.retirado_em, c.retirado_por,
       c.pedido_aghu_em, c.recebido_aghu_em,
       EXISTS (SELECT 1 FROM solicitacao_inconformidades o
                WHERE o.solicitacao_id = c.id AND o.situacao IN ('ABERTA', 'DEVOLVIDA') AND o.resolvido_em IS NULL) AS devolvida,
       (SELECT json_group_array(json_object('amostra_aghu', a.amostra_aghu, 'descricao', a.descricao))
          FROM solicitacao_amostras a WHERE a.solicitacao_id = c.id) AS amostras_json,
       (SELECT COUNT(*) FROM solicitacao_amostras a WHERE a.solicitacao_id = c.id) AS qtd_amostras,
       (SELECT GROUP_CONCAT(COALESCE(a.descricao, 'Amostra ' || a.amostra_aghu), '; ')
          FROM solicitacao_amostras a WHERE a.solicitacao_id = c.id) AS descricao_amostras
  FROM solicitacoes_exame c
 WHERE c.ativo = 1
   AND (:situacao = 'TODAS' OR (:situacao = 'NAO_RETIRADO' AND c.retirado_em IS NULL AND c.etapa_atual = 'RECEPCAO' AND c.status NOT IN ('ARQUIVADO','CANCELADA','DEVOLVIDA'))
        OR (:situacao = 'RETIRADO' AND c.retirado_em IS NOT NULL AND c.status NOT IN ('ARQUIVADO','CANCELADA','DEVOLVIDA'))
        OR (:situacao = 'ARQUIVADO' AND c.status = 'ARQUIVADO'))
   AND (:etapa IS NULL OR c.etapa_atual = :etapa)
   AND (:status IS NULL OR c.status = :status)
   AND (:tipo_exame IS NULL OR c.tipo_exame = :tipo_exame)
   AND (:de  IS NULL OR substr(CASE WHEN :situacao = 'RETIRADO' THEN c.retirado_em WHEN :situacao = 'ARQUIVADO' THEN c.atualizado_em ELSE c.criado_em END, 1, 10) >= :de)
   AND (:ate IS NULL OR substr(CASE WHEN :situacao = 'RETIRADO' THEN c.retirado_em WHEN :situacao = 'ARQUIVADO' THEN c.atualizado_em ELSE c.criado_em END, 1, 10) <= :ate)
   AND (:busca IS NULL
        OR c.solicitacao_aghu = :busca
        OR c.identificador_interno = :busca_identificador
        OR c.prontuario_indice = :busca_prontuario
        OR (:situacao = 'TODAS' AND EXISTS (
            SELECT 1 FROM solicitacao_amostras a
            WHERE a.solicitacao_id = c.id
              AND (:busca_identificador = c.identificador_interno || '-A' || a.amostra_aghu
                   OR :busca = c.solicitacao_aghu || '-' || a.amostra_aghu)
        )))
 ORDER BY CASE WHEN :situacao = 'NAO_RETIRADO' THEN c.urgente END DESC,
          CASE WHEN :situacao = 'NAO_RETIRADO' THEN COALESCE(c.pedido_aghu_em, c.criado_em) END ASC,
          CASE WHEN :situacao = 'NAO_RETIRADO' THEN c.criado_em END ASC,
          CASE WHEN :situacao = 'RETIRADO' THEN c.retirado_em END DESC,
          CASE WHEN :situacao = 'ARQUIVADO' THEN c.atualizado_em END DESC,
          c.id
 LIMIT :limite OFFSET :deslocamento;
