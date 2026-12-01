-- Conta os registros do histórico de um recurso (mesmos filtros de listar_historico.sql).
SELECT COUNT(*) AS total
FROM audit_logs
WHERE (recurso = :recurso OR recurso = :recurso_legado OR recurso = (
    SELECT 'triagem:' || COALESCE(NULLIF(ltrim(solicitacao_aghu, '0'), ''), '0') FROM solicitacoes_exame WHERE 'solicitacao:' || id = :recurso
))
  AND categoria = :categoria;
