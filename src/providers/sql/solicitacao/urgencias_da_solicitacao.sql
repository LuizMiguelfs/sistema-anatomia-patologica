-- Marcações e retiradas de urgência da solicitação, lidas da trilha de auditoria (imutável).
SELECT id, created_at, usuario, acao, dados_novos
  FROM audit_logs
 WHERE recurso = :recurso
   AND acao IN ('MARCAR_URGENCIA', 'RETIRAR_URGENCIA')
 ORDER BY id;
