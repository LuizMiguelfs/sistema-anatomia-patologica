-- Devoluções para correção ainda sem o material reapresentado (e não conformidades antigas ainda
-- abertas), fora das solicitações encerradas; e o total de devoluções registradas, inclusive as
-- já reapresentadas, somado às recusas antigas (antes do aceite) que ficaram na auditoria.
SELECT (SELECT COUNT(*) FROM solicitacao_inconformidades o
         LEFT JOIN solicitacoes_exame s ON s.id = o.solicitacao_id
         WHERE o.situacao IN ('ABERTA', 'DEVOLVIDA')
           AND o.resolvido_em IS NULL
           AND COALESCE(s.status, '') NOT IN ('DEVOLVIDA', 'CANCELADA', 'ARQUIVADO')
           AND NOT EXISTS (SELECT 1 FROM solicitacao_inconformidades final
                            WHERE final.numero_aghu = o.numero_aghu AND final.situacao = 'CANCELADA')
       ) AS total_inconsistencias,
       (SELECT COUNT(*) FROM solicitacao_inconformidades WHERE tipo = 'DEVOLUCAO')
       + (SELECT COUNT(*) FROM audit_logs WHERE categoria = 'NEGOCIO_CLINICO' AND acao = 'OCORRENCIA_RECUSADA')
         AS total_rejeicoes;
