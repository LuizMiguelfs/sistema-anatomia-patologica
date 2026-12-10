-- Abertura da solicitação no SAP: `criado_em` (hora da abertura) é o marco de abertura aprovado.
-- `pedido_aghu_em` e `recebido_aghu_em` são cópia do AGHU feita na abertura (nulas se o AGHU não trouxer).
-- `urgencia_origem`: TIPO_EXAME (Congelação); nula se não for urgente (as demais só ficam urgentes por marcação no SAP).
-- Origem, unidade e especialidade do pedido também são cópia do AGHU.
INSERT INTO solicitacoes_exame (
    identificador_interno, solicitacao_aghu, paciente_codigo_aghu, paciente_nome,
    prontuario_aghu, prontuario_indice, tipo_exame, pedido_aghu_em, recebido_aghu_em,
    ultima_sincronizacao_aghu, etapa_atual, status, urgente, urgencia_origem, urgencia_em, responsavel, criado_por, criado_em, atualizado_em, ativo,
    origem_aghu, unidade_solicitante, especialidade_solicitante
) VALUES (
    :identificador_interno, :solicitacao_aghu, :paciente_codigo_aghu, :paciente_nome,
    :prontuario_aghu, :prontuario_indice, :tipo_exame, :pedido_aghu_em, :recebido_aghu_em,
    :agora, :etapa_atual, :status, :urgente, :urgencia_origem, CASE WHEN :urgente THEN :agora END, :usuario, :usuario, :agora, :agora, 1,
    :origem_aghu, :unidade_solicitante, :especialidade_solicitante
)
RETURNING id;