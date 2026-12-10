# 04 — Modelo de dados e persistência

## Fontes de dados

O framework utiliza **dois contextos de persistência independentes**:

| Contexto | Banco | Configuração | Responsabilidade |
|---|---|---|---|
| Aplicação (SAP) | SQLite assíncrono | `APP_DB_URL` (ou `SQLITE_DSN`) | `authorized_users`, `refresh_tokens`, `audit_logs` e as tabelas das solicitações de exame (abaixo) |
| AGHU | PostgreSQL assíncrono | `POSTGRES_DSN` | Consulta de pacientes e solicitações da origem, somente leitura (RN-01) |
| AGHU por CSV (homologação) | CSV da `vw_solicitacao` | `AGHU_PROVIDER_TYPE=CSV`, `AGHU_CSV_PATH` | Export autorizado do AGHU (ou amostra anonimizada no mesmo leiaute), somente leitura e fora do Git; proibido em produção |
| AGHU simulado (desenvolvimento) | JSON | `AGHU_PROVIDER_TYPE=SIMULADO`, `AGHU_SIMULADO_PATH` | Solicitações fictícias para demonstração, sem AGHU; proibido em produção |
| Desenvolvimento offline | CSV | `PACIENTE_CSV_PATH` | Simulação do catálogo de pacientes sem AGHU |

O provedor de pacientes é selecionado por `PACIENTE_PROVIDER_TYPE` em `src/config.py`. Não confundir as informações externas do AGHU com as entidades locais do SAP. A API pode expor dados de pacientes sem criar uma tabela local de pacientes.

## Entidades persistidas pela aplicação

- `authorized_users`: login de rede, nome (vindo do AD na inclusão), perfil, situação ativa e timestamps. Controle de autorização local complementar à autenticação de rede. Gerenciada pela Chefia (RF028); não há exclusão: o acesso é inativado (`active = 0`).
- `refresh_tokens`: hash SHA-256 do token de renovação, identificação do usuário, expiração, metadados (`groups`), data de criação e `deleted_at` (exclusão lógica ao renovar ou sair). Tratar como dados sensíveis; jamais registrar tokens nos logs.
- `audit_logs`: usuário, categoria, ação, recurso, valores anteriores/novos, origem e timestamp. Registros históricos devem permanecer imutáveis. Em registros `NEGOCIO_CLINICO`, os campos de `dados_anteriores`/`dados_novos` que identificam o paciente (nome, nome da mãe e do pai, CPF, CNS, data de nascimento e prontuário) são gravados cifrados com AES-256 (`aes256gcm:v1:...`) e decifrados na leitura pela API; os demais campos ficam legíveis.

O esquema canônico das tabelas locais é definido em `src/models/authorized_user.py`, `src/models/refresh_token.py` e `src/models/audit_log.py` e nas revisões Alembic. Referências a `PRONTUARIO` e `EVOLUCAO` em propostas anteriores eram **modelos conceituais**, não tabelas comprovadamente implementadas neste repositório.

## Migrações

Cadeia linear existente: `df72b10ec0f3` → `8a2efbe37bb6` → `4b1f20261103` → `c7a1d2e3f405` (triggers de imutabilidade de `audit_logs`) → `d3b8f1a2c6e7` (`refresh_tokens.deleted_at`) → `e5a9c4d7b210` (`authorized_users.nome`) → `20261105_casos_fluxo` (tabelas das solicitações e fluxo por tipo) → `20261110_refino_aghu` → `20261111_mvp_fases` (retirada, urgência, formulários por fase, fluxos de IHQ e Revisão de Lâmina) → `20261118_renomear_solicitacao` (nomes de "caso" para "solicitação", sem perda de dados). O Alembic deve reportar **um head**. A revisão intermediária foi ajustada para não apagar `refresh_tokens` durante instalações novas. Migrações que já tenham rodado no ambiente de equipe exigem revisão e backup antes de reaplicar ou alterar a versão registrada.

Com banco de teste e backup disponível:

```bash
uv run alembic heads
uv run alembic current
uv run alembic upgrade head
```

O banco AGHU não é migrado pelo Alembic local. Em produção, o usuário de conexão do AGHU deve ter somente permissão `SELECT`.

## Solicitação de exame

- **A solicitação de exame vem do AGHU.** Cada solicitação recebida no AGHU é aberta uma vez no SAP; não existe solicitação no SAP sem a do AGHU (RN-02).
- **Congelação (CO) e Histopatológico (HP)** chegam como duas solicitações no AGHU e são acompanhadas separadamente.
- **Identificador interno:** `SIGLA-NNNN/AA` (ex.: `HP-0001/26`). `SIGLA` ∈ {HP, CO, IHQ, CG, CCV, RL}; `NNNN` é sequencial **por sigla**, com quatro dígitos, e recomeça em 0001 a cada ano; `AA` são os dois últimos dígitos do ano. O identificador é único e **gerado uma única vez**, no aceite: a reserva do número fica na mesma transação da abertura (desfeita se ela falhar), uma nova tentativa de abrir a mesma solicitação devolve 409 com o código já gerado sem consumir outro número, e o trigger `solicitacoes_exame_codigo_imutavel` impede alterar o código depois.
- Tabelas: `solicitacoes_exame`, `solicitacao_amostras`, `solicitacao_movimentacoes` (append-only), `solicitacao_fases` (formulário de cada fase), `solicitacao_inconformidades`, `fluxo_transicoes` (fluxo por tipo de exame, semeado pela migração) e `solicitacao_sequencias` (numeração por sigla e ano). As tabelas filhas se ligam pela coluna `solicitacao_id`. Modelos em `src/models/solicitacao.py`; criadas em `20261105_casos_fluxo` e renomeadas de "caso" para "solicitação" em `20261118_renomear_solicitacao` (sem perda de dados).
- `solicitacoes_exame.paciente_nome` e `solicitacoes_exame.prontuario_aghu` ficam cifrados com AES-256. A busca por prontuário usa `solicitacoes_exame.prontuario_indice` (HMAC-SHA256 do prontuário só com dígitos). `solicitacoes_exame.paciente_codigo_aghu` é a chave técnica de vínculo com o AGHU e fica em claro.
- A solicitação é localizada pelo número do AGHU (código do exame), pelo identificador interno ou pelo prontuário.
- `solicitacoes_exame` guarda também a etapa atual (`etapa_atual`), o status derivado dela (`EM_ANDAMENTO` ou `ARQUIVADO`), `urgente` (Congelação é sempre urgente: triggers `solicitacoes_exame_congelacao_urgente_*` recusam CO sem urgência), a origem da urgência (`urgencia_origem`: `TIPO_EXAME` ou `MANUAL`; o AGHU não informa urgência, e a migração `20261209_urgencia_sem_aghu` converteu a antiga origem `AGHU` em `MANUAL`, mantendo a urgência) com a justificativa, o autor e a data da última marcação ou retirada manual (`urgencia_motivo`, `urgencia_por`, `urgencia_em`; a trilha completa fica em `audit_logs`; migração `20261202_urgencia`, que também corrige Congelações antigas sem urgência) e a retirada da Recepção (`retirado_em`, `retirado_por`). A solicitação só entra no SAP depois de recebida no AGHU.
- **Três datas, sempre separadas:** `pedido_aghu_em` (data do pedido no AGHU, `data_solicitacao`), `recebido_aghu_em` (recebimento/aceite no AGHU, quando o export trouxer) e `criado_em` (**abertura no SAP**). As duas do AGHU são copiadas na abertura e ficam nulas quando o AGHU não informa; o SAP não as estima. Migração `20261130_entrada_codigo` (solicitações antigas ficam com as duas nulas).
- **Marco de abertura (aprovado):** a abertura no SAP, isto é, o aceite da Recepção depois da conferência (`criado_em`, igual à movimentação `ABERTURA` e ao `aberto_em` da auditoria `ABRIR_SOLICITACAO`). É a referência das filas ("Não retirados", da abertura mais antiga para a mais recente), do filtro de período e do indicador de atrasadas; pedido e recebimento no AGHU só são exibidos.
- `solicitacao_fases`: um registro por solicitação e fase (`UNIQUE(solicitacao_id, etapa)`), com os campos do formulário em JSON (`dados`), `situacao` (`RASCUNHO` ao salvar, `CONCLUIDA` ao concluir), quem salvou e quando, quem concluiu e quando. Concluída, a fase pode ser editada por 6 dias.
- `solicitacao_movimentacoes` (append-only) registra cada passagem: `ABERTURA`, `RETIRADA`, `DESFAZER_RETIRADA`, `CONCLUSAO`, `ENCAMINHAMENTO`, `RETORNO` e `SINCRONIZACAO_AGHU`, com etapa de origem, destino, motivo, usuário e data.
- **Ocorrências (migração `20261209_ocorrencias`):** `solicitacao_inconformidades` guarda a devolução para correção (`tipo` = `DEVOLUCAO`, `situacao` `DEVOLVIDA` → `REAPRESENTADA`, `motivos` em JSON com os códigos do papel de não conformidade, `observacao`, `resolvido_em`/`resolvido_por`) e o cancelamento (`tipo` = `CANCELAMENTO`). Devolução em aberto bloqueia a retirada. `solicitacoes_exame` guarda o solicitante copiado do AGHU na abertura: `origem_aghu`, `unidade_solicitante` e `especialidade_solicitante` (o export não traz o médico). As transições `ENCAMINHAMENTO → RECEPCAO` ficam inativas.
- Registros anteriores: a triagem identifica a ocorrência em `solicitacao_inconformidades` por `numero_aghu`. Antes da abertura, `solicitacao_id` é nulo. A recusa bloqueia o aceite até a reapresentação justificada. O cancelamento exige outro número no AGHU. Na abertura, o SAP vincula as ocorrências anteriores ao exame na mesma transação.
- Depois da abertura, uma ocorrência aberta impede avanço até a resolução. A Recepção pode devolver ou cancelar um exame com não conformidade. O exame encerrado continua consultável. O SAP registra o autor, o motivo e a data de cada decisão na auditoria e mantém o AGHU somente para leitura.
- Em Macroscopia, a atribuição registra o login do residente ativo em `solicitacoes_exame.responsavel`. O histórico preserva as transferências quando o material muda de etapa.
- **Trilha de auditoria:** eventos novos usam o recurso `solicitacao:<id>` e os códigos `ABRIR_SOLICITACAO`, `ENCAMINHAR_SOLICITACAO` e `RETORNAR_SOLICITACAO`. Registros anteriores à renomeação continuam como `caso:<id>` e `ABRIR_CASO` etc. (a trilha é imutável); o histórico de uma solicitação mostra os dois.

## CSV do AGHU (`vw_solicitacao`)

O export da view `vw_solicitacao` traz **uma linha por amostra** (item da solicitação). O provider
`AghuSolicitacaoCsvProvider` lê o arquivo, e as regras ficam em `src/helpers/aghu_csv_helper.py`:

- **Leiaute:** `codigo_solicitacao`, `numero_amostra`, `cod_status_item`, `status_item_exame`, `data_solicitacao` (`dd/mm/aaaa`, data do **pedido**), `nome_paciente`, `data_nascimento`, `prontuario`, `especialidade`, `convenio`, `origem`, `unidade`, `codigo_lab`, `informacoes_clinica`, `sigla_exame`, `nome_exame` e `descricao_material`. Coluna opcional: `data_recebimento` (`dd/mm/aaaa` ou `dd/mm/aaaa hh:mm[:ss]`), recebimento do item no AGHU; a solicitação usa o primeiro item vigente recebido e, sem a coluna, o recebimento fica vazio (nome da coluna a confirmar com o DBA). Se faltar coluna obrigatória, o arquivo é recusado. Campos com quebra de linha, BOM e caracteres invisíveis são aceitos.
- **Agrupamento:** as linhas são agrupadas por `codigo_solicitacao`. Paciente, data, origem, unidade e especialidade vêm da solicitação; o exame, o material e o status vêm de cada amostra.
- **Destinadas à Anatomia:** só as linhas dos laboratórios da Anatomia (`codigo_lab` 139, 203, 205, 207 e 209). As demais são ignoradas.
- **Tipo do exame:** vem da sigla do AGHU (APECR, HPDER, MBIOP, MPCIR, COLUT e COUT2 → HP; CONGE → CO; IMUHI → IHQ; CCVM → CCV; CITOP, CPMAM e CITO → CG). Amostras canceladas (`CA`) não contam. Congelação é urgente.
- **Tipos conflitantes e outras pendências:** se as amostras vigentes levam a tipos diferentes (ex.: peça cirúrgica + congelação), há sigla não mapeada, amostra repetida, paciente divergente ou só amostras canceladas, a solicitação fica sem tipo e com `pendencias`. A abertura no SAP é recusada com 409 e o motivo; o SAP não escolhe um tipo no lugar do AGHU.
- **Status:** o código do AGHU (`LI`, `AC`, `EX`, `AE`, `CA`, `CO`, `EC`, `PE`) por amostra; na solicitação, o status comum ou `MISTO`.
- **ID da amostra:** `<solicitação AGHU>-<número da amostra>` (ex.: `800002-2`), com a numeração do AGHU mantida mesmo quando não é contínua. No SAP, a amostra também tem o rótulo `<identificador interno>-A<número>` (ex.: `HP-0001/26-A2`). Os dois são derivados de `solicitacao_amostras.amostra_aghu`, que é único por solicitação; não há coluna nova.
- **Dados não usados:** `data_nascimento` e `informacoes_clinica` não saem do provider (minimização, LGPD). A view não traz o código do paciente, então `paciente_codigo_aghu` fica vazio até o DBA incluí-lo.
- **Pendente de validação:** a lista de laboratórios e o mapeamento sigla → tipo precisam do aceite da Chefia do UACAP e do DBA/SETISD (ponto de decisão 1). No CSV de 2025-2026 (21.176 solicitações, 32.134 amostras), 298 solicitações têm tipos conflitantes e 222 só têm amostras canceladas.

## Regras de Integridade
* Trilha de auditoria obrigatória em `audit_logs` para mutações e proibição de exclusão física de registros de auditoria.
* Nenhuma tabela do SAP sofre exclusão física: usar exclusão lógica (`deleted_at`) ou situação (`active`/`ativo`).
* Dados que identificam um único paciente (nome, nome da mãe e do pai, CPF, CNS, data de nascimento e prontuário) são cifrados com AES-256 (`SPEC.md`). Busca exata por um desses valores usa índice HMAC-SHA256, nunca o valor em claro.

## Esquemas JSON

### [SCHEMA] Esquema JSON - AuditLog
Formato do registro como entra no helper `registrar_auditoria` e como sai da API (no banco, os campos que identificam o paciente ficam cifrados).
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "AuditLog",
  "type": "object",
  "properties": {
    "usuario": { "type": "string" },
    "categoria": { "type": "string", "enum": ["SEGURANCA", "NEGOCIO_CLINICO", "CONFIGURACAO"] },
    "acao": { "type": "string" },
    "recurso": { "type": "string" },
    "dados_anteriores": { "type": ["object", "null"] },
    "dados_novos": { "type": ["object", "null"] },
    "ip_origem": { "type": ["string", "null"] }
  },
  "required": ["usuario", "categoria", "acao", "recurso"]
}
```

### [SCHEMA] Esquema JSON - Paciente
> **Pendente:** o módulo de pacientes (PR #1) aceita CPF opcional e com máscara, o que diverge deste esquema (CPF obrigatório, 11 dígitos). A view do AGHU (`vw_solicitacao`) não traz CPF nem CNS, e sim o prontuário. Segundo o setor, a solicitação é localizada pelo número da solicitação do AGHU (o "código do exame", coluna "AGHU" da planilha) ou pelo prontuário do paciente. A obrigatoriedade do CPF segue em aberto.
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Paciente",
  "type": "object",
  "properties": {
    "nome": { "type": "string", "minLength": 3 },
    "cpf": { "type": "string", "pattern": "^[0-9]{11}$" },
    "cns": { "type": "string", "pattern": "^[0-9]{15}$" },
    "data_nascimento": { "type": "string", "format": "date" }
  },
  "required": ["nome", "cpf", "data_nascimento"]
}
```

### [SCHEMA] Esquema JSON - Usuário autorizado (saída de `/api/admin/usuarios`)
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "UsuarioSap",
  "type": "object",
  "properties": {
    "username": { "type": "string" },
    "nome": { "type": ["string", "null"] },
    "perfil": { "type": "string", "enum": ["RECEPCAO", "LABORATORIO", "RESIDENTE", "PRECEPTORIA", "CHEFIA"] },
    "ativo": { "type": "boolean" },
    "criado_em": { "type": "string", "format": "date-time" },
    "atualizado_em": { "type": ["string", "null"], "format": "date-time" }
  },
  "required": ["username", "perfil", "ativo", "criado_em"]
}
```
