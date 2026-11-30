SELECT id, identificador_interno
  FROM solicitacoes_exame
 WHERE ltrim(solicitacao_aghu, '0') = ltrim(:solicitacao_aghu, '0')
   AND ativo = 1;