-- Ocorrência da solicitação. `tipo`: DEVOLUCAO ou CANCELAMENTO (nulo nos registros anteriores à
-- migração 20261209_ocorrencias). `motivos`: JSON com os códigos dos motivos padronizados.
INSERT INTO solicitacao_inconformidades
(numero_aghu, solicitacao_id, tipo, situacao, motivo, motivos, observacao, criado_em, criado_por)
VALUES (:numero, :exame, :tipo, :situacao, :motivo, :motivos, :observacao, :agora, :usuario) RETURNING id;
