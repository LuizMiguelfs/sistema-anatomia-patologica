SELECT (SELECT COUNT(*) FROM solicitacao_inconformidades o
         LEFT JOIN solicitacoes_exame s ON s.id = o.solicitacao_id
         WHERE o.situacao = 'ABERTA'
           AND COALESCE(s.status, '') NOT IN ('DEVOLVIDA', 'CANCELADA')
           AND NOT EXISTS (SELECT 1 FROM solicitacao_inconformidades final
                            WHERE final.numero_aghu = o.numero_aghu AND final.situacao = 'CANCELADA')
       ) AS total_inconsistencias,
       (SELECT COUNT(*) FROM audit_logs
         WHERE categoria = 'NEGOCIO_CLINICO' AND acao = 'OCORRENCIA_RECUSADA') AS total_rejeicoes;
