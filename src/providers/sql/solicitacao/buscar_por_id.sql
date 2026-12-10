SELECT id, identificador_interno, solicitacao_aghu, paciente_codigo_aghu, paciente_nome,
       prontuario_aghu, tipo_exame, pedido_aghu_em, recebido_aghu_em, ultima_sincronizacao_aghu, etapa_atual, status, urgente, urgencia_origem, urgencia_motivo, urgencia_por, urgencia_em, retirado_em, retirado_por, responsavel, criado_por, criado_em, atualizado_em,
       origem_aghu, unidade_solicitante, especialidade_solicitante
  FROM solicitacoes_exame
 WHERE id = :solicitacao_id
   AND ativo = 1;