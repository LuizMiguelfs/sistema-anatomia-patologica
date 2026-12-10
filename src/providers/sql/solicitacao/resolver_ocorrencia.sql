-- Encerra uma devolução em aberto (material reapresentado ou solicitação cancelada).
-- Só atualiza se ela ainda estiver aberta: o controller confere a linha afetada.
UPDATE solicitacao_inconformidades
   SET situacao = :situacao, resolucao = :resolucao, resolvido_em = :agora, resolvido_por = :usuario
 WHERE id = :id
   AND solicitacao_id = :solicitacao_id
   AND resolvido_em IS NULL;
