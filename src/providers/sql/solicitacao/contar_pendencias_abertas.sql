-- Devolução para correção ainda sem reapresentação (ou não conformidade antiga ainda aberta):
-- enquanto houver, a solicitação não é retirada nem avança.
SELECT COUNT(*) AS total
  FROM solicitacao_inconformidades
 WHERE solicitacao_id = :solicitacao_id
   AND situacao IN ('ABERTA', 'DEVOLVIDA')
   AND resolvido_em IS NULL;
