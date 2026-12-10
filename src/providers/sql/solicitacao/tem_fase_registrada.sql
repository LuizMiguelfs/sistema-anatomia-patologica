-- Alguma fase já gravou informação (rascunho ou conclusão) para a solicitação?
SELECT EXISTS (SELECT 1 FROM solicitacao_fases WHERE solicitacao_id = :solicitacao_id) AS tem;
