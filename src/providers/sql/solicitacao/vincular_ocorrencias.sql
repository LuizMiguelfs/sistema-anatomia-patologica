UPDATE solicitacao_inconformidades SET solicitacao_id = :id
WHERE numero_aghu = :numero AND solicitacao_id IS NULL;
