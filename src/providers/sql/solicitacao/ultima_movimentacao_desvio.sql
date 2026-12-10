-- Último encaminhamento ou retorno da solicitação (com o motivo, para a tela mostrar por que veio).
SELECT id, tipo, etapa_origem, etapa_destino, motivo, usuario, criado_em
  FROM solicitacao_movimentacoes
 WHERE solicitacao_id = :solicitacao_id
   AND tipo IN ('ENCAMINHAMENTO', 'RETORNO')
 ORDER BY id DESC
 LIMIT 1;
