-- Usuários ativos dos perfis informados (lista JSON), para escolher o responsável na fila.
SELECT username AS login, COALESCE(NULLIF(TRIM(nome), ''), username) AS nome, role AS perfil
  FROM authorized_users
 WHERE active = 1 AND role IN (SELECT value FROM json_each(:perfis))
 ORDER BY nome COLLATE NOCASE, username;
