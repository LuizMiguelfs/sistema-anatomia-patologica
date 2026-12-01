INSERT INTO solicitacao_inconformidades
(numero_aghu, solicitacao_id, situacao, motivo, criado_em, criado_por)
VALUES (:numero, :exame, :situacao, :motivo, :agora, :usuario) RETURNING id;
