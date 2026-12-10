-- Atribui o responsável da fase, se a solicitação ainda está nela com o mesmo responsável anterior
-- e o novo responsável é um usuário ativo de um dos perfis que editam a fase (lista JSON de perfis).
UPDATE solicitacoes_exame SET responsavel = :login
 WHERE id = :solicitacao_id AND ativo = 1 AND etapa_atual = :etapa
   AND responsavel IS :anterior
   AND EXISTS (SELECT 1 FROM authorized_users
                WHERE username = :login AND active = 1
                  AND role IN (SELECT value FROM json_each(:perfis)));
