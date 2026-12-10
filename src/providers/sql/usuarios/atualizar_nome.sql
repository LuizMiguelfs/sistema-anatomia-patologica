-- O próprio usuário troca o nome de exibição no SAP (login e senha continuam os da rede).
UPDATE authorized_users
SET nome = :nome,
    updated_at = :agora
WHERE username = :username;
