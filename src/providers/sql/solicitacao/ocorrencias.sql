SELECT o.* FROM solicitacao_inconformidades o
LEFT JOIN solicitacoes_exame s ON s.id = o.solicitacao_id
WHERE o.numero_aghu = :numero OR ltrim(s.solicitacao_aghu, '0') = ltrim(:numero, '0')
ORDER BY o.id;
