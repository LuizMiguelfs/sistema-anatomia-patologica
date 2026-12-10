-- Ocorrências registradas para a solicitação (devoluções, reapresentações, cancelamentos e as anteriores).
SELECT id, numero_aghu, solicitacao_id, tipo, situacao, motivo, motivos, observacao, resolucao,
       criado_por, criado_em, resolvido_por, resolvido_em
  FROM solicitacao_inconformidades
 WHERE solicitacao_id = :solicitacao_id
 ORDER BY id;
