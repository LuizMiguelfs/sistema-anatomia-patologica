-- Abertura da solicitação no SAP: `criado_em` (hora da abertura) é o marco de abertura aprovado.
-- `pedido_aghu_em` e `recebido_aghu_em` são cópia do AGHU feita na abertura (nulas se o AGHU não trouxer).
INSERT INTO solicitacoes_exame (
    identificador_interno, solicitacao_aghu, paciente_codigo_aghu, paciente_nome,
    prontuario_aghu, prontuario_indice, tipo_exame, pedido_aghu_em, recebido_aghu_em,
    ultima_sincronizacao_aghu, etapa_atual, status, urgente, responsavel, criado_por, criado_em, atualizado_em, ativo
) VALUES (
    :identificador_interno, :solicitacao_aghu, :paciente_codigo_aghu, :paciente_nome,
    :prontuario_aghu, :prontuario_indice, :tipo_exame, :pedido_aghu_em, :recebido_aghu_em,
    :agora, :etapa_atual, :status, :urgente, :usuario, :usuario, :agora, :agora, 1
)
RETURNING id;