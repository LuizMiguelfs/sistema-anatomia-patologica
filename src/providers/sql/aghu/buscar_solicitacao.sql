-- SOMENTE LEITURA (RNF005). Nomes de tabela/coluna do AGHU: VALIDAR com o DBA/SETISD.
SELECT soe.seq               AS solicitacao_aghu,
       pac.codigo            AS paciente_codigo_aghu,
       pac.nome              AS paciente_nome,
       pac.prontuario        AS prontuario_aghu,
       NULL::varchar(3)       AS tipo_exame, -- PENDENTE: DBA mapear a classificação do procedimento no AGHU; não inferir/aceitar valor manual
       NULL::date             AS data_solicitacao, -- PENDENTE: DBA indicar a data do pedido; não usar a data de abertura no SAP
       NULL::timestamp        AS data_recebimento, -- PENDENTE: DBA indicar o recebimento/aceite pela área executora
       NULL::varchar(40)      AS origem,         -- PENDENTE: DBA (no export: Ambulatório, Internação, Paciente Externo, Cirurgia)
       NULL::varchar(120)     AS unidade,        -- PENDENTE: DBA (unidade solicitante, como no export)
       NULL::varchar(120)     AS especialidade   -- PENDENTE: DBA (especialidade do pedido, como no export)
  FROM agh.ael_solicitacao_exames soe
  JOIN agh.agh_atendimentos       atd ON atd.seq = soe.atd_seq
  JOIN agh.aip_pacientes          pac ON pac.codigo = atd.pac_codigo
 WHERE soe.seq = :solicitacao_aghu;