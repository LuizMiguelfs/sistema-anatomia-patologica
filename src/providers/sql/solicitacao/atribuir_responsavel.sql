UPDATE solicitacoes_exame SET responsavel = :login
 WHERE id = :solicitacao_id AND ativo = 1 AND etapa_atual = :etapa
   AND responsavel IS :anterior
   AND EXISTS (SELECT 1 FROM authorized_users
                WHERE username = :login AND role = :perfil AND active = 1);
