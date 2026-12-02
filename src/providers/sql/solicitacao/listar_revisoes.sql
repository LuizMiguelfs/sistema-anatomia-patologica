-- Fila de revisão: rascunhos nas fases com pré-laudo; não inclui solicitações já concluídas.
SELECT s.id, s.identificador_interno, s.solicitacao_aghu, s.paciente_nome, s.prontuario_aghu,
       s.tipo_exame, s.etapa_atual, s.urgente, f.dados, f.salvo_em, f.salvo_por,
       CASE WHEN TRIM(COALESCE(json_extract(f.dados, '$.' || json_extract(:campos_pre_laudo, '$.' || s.etapa_atual)), '')) = ''
            THEN 'RASCUNHO' ELSE 'EM_REVISAO' END AS situacao_revisao
FROM solicitacoes_exame s
JOIN solicitacao_fases f ON f.solicitacao_id = s.id AND f.etapa = s.etapa_atual
WHERE s.ativo = 1 AND s.status NOT IN ('ARQUIVADO', 'DEVOLVIDA', 'CANCELADA') AND f.situacao = 'RASCUNHO'
  AND json_extract(:campos_pre_laudo, '$.' || s.etapa_atual) IS NOT NULL
ORDER BY s.urgente DESC, f.salvo_em ASC, s.id ASC
LIMIT :limite OFFSET :deslocamento;
