UPDATE solicitacao_inconformidades
SET situacao = :situacao, resolucao = :motivo, resolvido_em = :agora WHERE id = :id;
