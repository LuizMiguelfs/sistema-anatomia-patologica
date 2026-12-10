-- Não conformidades por motivo (devoluções e as registradas sem devolver): cada motivo marcado conta uma vez (uma devolução pode ter
-- vários). `motivo` é o código padronizado (o provider troca pelo texto do papel); as recusas antigas
-- (antes do aceite) entram com o texto livre que ficou na auditoria.
WITH motivos AS (
    SELECT j.value AS motivo
      FROM solicitacao_inconformidades o,
           json_each(CASE WHEN json_valid(o.motivos) THEN o.motivos ELSE '[]' END) j
     WHERE o.tipo IN ('DEVOLUCAO', 'NAO_CONFORMIDADE')
    UNION ALL
    SELECT COALESCE(CASE WHEN json_valid(dados_novos)
                         THEN NULLIF(TRIM(json_extract(dados_novos, '$.motivo')), '') END, 'Motivo não informado')
      FROM audit_logs
     WHERE categoria = 'NEGOCIO_CLINICO' AND acao = 'OCORRENCIA_RECUSADA'
)
SELECT motivo, COUNT(*) AS quantidade
  FROM motivos
 GROUP BY motivo
 ORDER BY quantidade DESC, motivo;
