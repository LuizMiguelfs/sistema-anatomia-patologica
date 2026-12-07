# Registro de alterações — pacote de refino

## Não lançado — Urgência e ordenação das filas

- **Congelação sempre urgente:** na abertura, na API (409 ao tentar retirar) e no banco (triggers `solicitacoes_exame_congelacao_urgente_*`). A migração `20261202_urgencia` corrige Congelações antigas sem urgência.
- **Origem da urgência:** `urgencia_origem` (`TIPO_EXAME`, `AGHU` ou `MANUAL`), exibida nas filas e no formulário da fase.
- **Marcação manual auditada:** `PUT /api/solicitacoes/{id}/urgencia` para Recepção e Preceptoria (`marcar_urgencia` na matriz de permissões), com justificativa obrigatória. Grava `MARCAR_URGENCIA`/`RETIRAR_URGENCIA` em `audit_logs` (NEGOCIO_CLINICO, antes e depois, IP) e aparece na linha do tempo. Só a urgência manual pode ser retirada; a do AGHU e a da Congelação, não.
- **Ordenação:** urgentes no topo e, dentro de cada prioridade, a data da solicitação mais antiga primeiro (pedido no AGHU ou, sem ele, a abertura no SAP) em Não retirados, nas filas das fases, em Revisão e em Aguardando liberação. Antes, as fases ordenavam pela entrada na fase. A fila da fase ganha a coluna "Solicitado em".
- **Alerta de urgência:** Não retirados e cada fila de fase mostram quantas urgentes aguardam (na fila toda, sem filtros) e a data da solicitação mais antiga; em demonstração, o alerta leva o selo "Demonstração · dados fictícios".
- **Carga de demonstração:** além das Congelações e dos pedidos urgentes do AGHU simulado, duas marcações manuais fictícias (Não retirados e Microscopia), pelas regras do sistema e com auditoria.
- Pendente: aceite da Chefia do UACAP sobre quem marca urgência e sobre usar o pedido no AGHU como data da solicitação na ordem das filas (o marco dos prazos continua sendo a abertura no SAP).

## Não lançado — Entrada da solicitação e código interno

- **Conferência antes do aceite:** no modal "Abrir solicitação do AGHU", a Recepção marca três itens (paciente/prontuário, amostras, exame/origem) antes de liberar **Aceitar e abrir no SAP**.
- **Marco de abertura aprovado:** a abertura no SAP (aceite após a conferência) é o marco das filas, do filtro de período e do indicador de atrasadas. "Recebido em" passa a "Aberto no SAP em".
- **Código interno gerado uma única vez:** a nova tentativa de abrir a mesma solicitação devolve 409 com o código já gerado e não consome número; conflito de numeração não abre nem repete código; o trigger `solicitacoes_exame_codigo_imutavel` impede alterar o código. Depois do aceite, o modal mostra o código gerado e não permite reenviar.
- **Três datas separadas:** pedido no AGHU (`pedido_aghu_em`), recebimento no AGHU (`recebido_aghu_em`, coluna opcional `data_recebimento` do CSV) e abertura no SAP (`criado_em`). Migração `20261130_entrada_codigo`.
- Pendente: nome da coluna de recebimento no export do AGHU e as datas no SQL do provider PostgreSQL (DBA/SETISD).
- **Carga de demonstração corrigida:** `scripts/seed_mvp.py` conclui a Macroscopia com um cassete por amostra (formato do #26) e volta a completar no Render; `tests/test_seed_mvp.py` roda a carga inteira para não quebrar de novo sem aviso.
- **Detalhe da solicitação:** `GET /api/solicitacoes/{id}` (e a resposta da abertura) passa a trazer `responsavel`, como a lista.

## Não lançado — Importação do CSV do AGHU

- **AGHU por CSV:** `AGHU_PROVIDER_TYPE=CSV` lê o export da `vw_solicitacao` (`AGHU_CSV_PATH`, fora do Git e proibido em produção). As linhas são agrupadas por solicitação, com tipo de exame pela sigla do AGHU, origem, unidade, status, data e as amostras destinadas à Anatomia (código do exame e descrição do material).
- **Tipos conflitantes:** solicitação com amostras de tipos diferentes, sigla não mapeada, amostra repetida, paciente divergente ou só amostras canceladas fica sem tipo e não abre no SAP (409 com o motivo).
- **Tela de abertura:** em Solicitações de Exames → Não retirados, a Recepção abre uma solicitação do AGHU pelo número, com prévia do tipo, origem, status, data e amostras (ID, código e descrição) e o motivo do bloqueio quando houver.
- **ID por amostra:** `<solicitação AGHU>-<amostra>` na origem e `<identificador interno>-A<amostra>` no SAP, exibido no formulário da fase.
- **Testes:** amostra anonimizada no mesmo leiaute (`tests/fixtures/aghu_vw_solicitacao_anonimizada.csv`), com várias amostras, numeração não contínua, tipos conflitantes, cancelamentos e paciente externo.
- Pendente: aceite da Chefia/DBA para os laboratórios da Anatomia e o mapeamento sigla → tipo; regra para as solicitações com tipos conflitantes (solicitação + item).

## Não lançado — Demonstração no Render

- **Contêiner:** o `Dockerfile` passa a usar Python 3.13 e as dependências travadas do `uv.lock` (as mesmas do CI), aplica as migrações ao iniciar (`scripts/iniciar.sh`) e escuta na porta de `PORT` (padrão 8000).
- **Render:** `render.yaml` sobe uma demonstração no plano gratuito, só com dados fictícios (AGHU simulado, login simulado e carga de demonstração). Os segredos ficam no painel do Render, fora do Git.

## 2026-11-18 — v1.2.0 — Solicitação de exame em todo o sistema, histórico, painel das filas e CI

- **Termo único:** "caso" passa a "solicitação de exame" no código, nas rotas e no banco. A migração `20261118_renomear_solicitacao` só renomeia tabelas, colunas e índices (sem perda de dados) e descarta as tabelas novas vazias que o sistema cria ao subir antes de migrar. `/api/casos` passa a `/api/solicitacoes` (busca em `/api/solicitacoes/busca`). Na trilha de auditoria, os registros novos usam `solicitacao:<id>` e os antigos (`caso:<id>`) continuam aparecendo no histórico.
- **Avanço só com formulário (RN-03):** sai a rota `concluir-etapa`, que avançava a etapa sem os campos obrigatórios. Uma etapa só avança pela retirada (Recepção) ou pelo Concluído do formulário da fase.
- **Histórico da solicitação:** o formulário de cada fase mostra o que foi feito, por quem e quando, para todos os perfis.
- **Trilha de auditoria em português:** toda ação aparece com rótulo legível em Configurações; o filtro de ação vira lista.
- **Perfil no cabeçalho:** todas as telas mostram o nome e o perfil de quem entrou.
- **Início:** retrato das filas (não retiradas, pendentes e urgentes por fase, aguardando o patologista), com cada número levando à aba certa. "Aguardando complementação" passa a contar as encaminhadas que ainda não voltaram; "Inconformidades abertas" volta a "Não medido", pois o SAP ainda não registra inconformidades.
- **Telas antigas removidas:** Pacientes e Casos saem do frontend; `/pacientes` e `/casos` levam ao Início.
- **Qualidade:** teste da matriz de perfis pela API, testes de componente do formulário da fase (`@vue/test-utils` e `jsdom`, só desenvolvimento) e CI no GitHub Actions (testes, build e auditor em cada PR).
- **Documentação:** especificação (`01`, `04`, `05`, `07`, `SPEC.md`) e README atualizados com o MVP.
- Pendentes: formulários reais de cada fase (após a reunião com o setor), aba Arquivados, deploy de demonstração (aguardando aprovação).

## 2026-11-11 — v1.1.0 — MVP: Solicitações de Exames e fases do setor

- Menu reorganizado: Solicitações de Exames (Não retirados, Retirados, Arquivados em breve), Fase Pré-Analítica (Macroscopia, Congelação, Processamento Técnico, IHQ) e Fase Analítica (Microscopia, Revisão de Lâmina). Pacientes e Casos saem do menu.
- Solicitações: urgentes no topo (Congelação é sempre urgente), filtros por tipo, período e busca por prontuário, código AGHU ou código interno; só a Recepção marca ou desfaz a retirada, com confirmação e auditoria.
- Fases: fila só com o que está na fase, urgentes no topo e mais antigos primeiro; formulário com Salvar (sem obrigatórios) e Concluído (obrigatórios + confirmação); concluídas ficam 6 dias na lista para edição.
- Matriz de perfis: Macroscopia (Residentes), Congelação/Microscopia/Revisão (Residentes preenchem, patologista conclui), Processamento e IHQ (Laboratório), Chefia só visualiza.
- Formulários provisórios em `src/helpers/formularios_fase.py`, a ajustar após a reunião com o setor.
- AGHU simulado (`AGHU_PROVIDER_TYPE=SIMULADO`, dados fictícios em `data/aghu_simulado.json`) e carga de demonstração `python -m scripts.seed_mvp --confirm`.
- Login simulado aceita usuários de demonstração listados em `MOCK_AUTH_USERS` (somente desenvolvimento).
- Migração `20261111_mvp_fases` (retirada, urgência, `caso_fases`, fluxos IHQ e RL).

## 2026-11-10 — Preparação para homologação (sem tag de produção)

- Dashboard conectado aos dados locais, com definição de cada KPI e SLAs parametrizados.
- Cadastro de pacientes read-only, com backend sem operações de escrita no AGHU.
- Criação de casos com exame definido exclusivamente pelo AGHU, sem entrada manual.
- Conciliação cadastral sob demanda com transação única, trilha de auditoria e tratamento de conflitos.
- Migração `20261110_refino_aghu`, novos testes de API e documentação de homologação.
- Testes locais: 110 aprovados, 6 ignorados; `npm run build` e 11/11 pilares do auditor aprovados.
- **Pendente antes de produção:** mapeamento real do exame e das regras de SLA; integração e segurança institucional.
