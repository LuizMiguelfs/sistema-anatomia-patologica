-- O motivo da recusa permanece na auditoria mesmo após reapresentação ou cancelamento.
WITH recusas AS (
    SELECT CASE WHEN json_valid(dados_novos)
                THEN NULLIF(TRIM(json_extract(dados_novos, '$.motivo')), '') END AS motivo
    FROM audit_logs
    WHERE categoria = 'NEGOCIO_CLINICO' AND acao = 'OCORRENCIA_RECUSADA'
)
SELECT COALESCE(motivo, 'Motivo não informado') AS motivo, COUNT(*) AS quantidade
FROM recusas
GROUP BY COALESCE(motivo, 'Motivo não informado')
ORDER BY quantidade DESC, motivo;
