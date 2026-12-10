-- Retrato das filas para o Início: quantas solicitações estão em cada etapa agora.
-- Só contagens: nenhum dado de paciente nem texto de formulário sai desta consulta.
-- "Pendente" segue a mesma regra das filas (listar_fila_fase.sql e contar_solicitacoes.sql):
-- a IHQ pedida em paralelo conta na IHQ e também na etapa em que a solicitação está.
-- campos_pre_laudo -> JSON {etapa: campo do pré-laudo}; rascunho com esse campo preenchido
--                     conta como aguardando a validação do patologista.
WITH posicoes AS (
    SELECT c.id, c.etapa_atual AS etapa
      FROM solicitacoes_exame c
     WHERE c.ativo = 1
       AND c.status NOT IN ('ARQUIVADO','CANCELADA','DEVOLVIDA')
    UNION ALL
    SELECT c.id, 'IHQ' AS etapa
      FROM solicitacoes_exame c
      JOIN solicitacao_fases fi ON fi.solicitacao_id = c.id AND fi.etapa = 'IHQ' AND fi.situacao <> 'CONCLUIDA'
     WHERE c.ativo = 1
       AND c.etapa_atual <> 'IHQ'
       AND c.status NOT IN ('ARQUIVADO','CANCELADA','DEVOLVIDA')
)
SELECT p.etapa AS etapa,
       COUNT(*) AS pendentes,
       SUM(CASE WHEN c.urgente = 1 THEN 1 ELSE 0 END) AS urgentes,
       SUM(CASE WHEN p.etapa = 'RECEPCAO' AND c.retirado_em IS NULL THEN 1 ELSE 0 END) AS nao_retiradas,
       SUM(CASE WHEN p.etapa = 'RECEPCAO' AND c.retirado_em IS NULL AND c.urgente = 1 THEN 1 ELSE 0 END)
           AS nao_retiradas_urgentes,
       SUM(CASE WHEN f.situacao = 'RASCUNHO'
                 AND length(trim(COALESCE(
                       json_extract(f.dados, '$.' || json_extract(:campos_pre_laudo, '$.' || p.etapa)),
                       ''))) > 0
                THEN 1 ELSE 0 END) AS aguardando_patologista
  FROM posicoes p
  JOIN solicitacoes_exame c ON c.id = p.id
  LEFT JOIN solicitacao_fases f ON f.solicitacao_id = c.id AND f.etapa = p.etapa
 GROUP BY p.etapa;
