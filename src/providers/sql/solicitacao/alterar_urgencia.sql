-- Marcação ou retirada manual da urgência (auditada no controller, na mesma transação).
-- Só altera se a urgência ainda está como o controller leu (evita sobrescrever outra estação).
-- Congelação nunca perde a urgência: o trigger do banco recusa.
UPDATE solicitacoes_exame
   SET urgente = :urgente,
       urgencia_origem = :origem,
       urgencia_motivo = :motivo,
       urgencia_por = :usuario,
       urgencia_em = :agora,
       atualizado_em = :agora
 WHERE id = :solicitacao_id
   AND ativo = 1
   AND urgente = :urgente_anterior;
