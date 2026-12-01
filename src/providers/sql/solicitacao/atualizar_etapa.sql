UPDATE solicitacoes_exame
   SET responsavel = NULL,
       etapa_atual = :etapa_atual,
       status = :status,
       atualizado_em = :agora
 WHERE id = :solicitacao_id
   AND ativo = 1;