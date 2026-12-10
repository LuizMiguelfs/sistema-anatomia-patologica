# Registro de alterações — pacote de refino

## Não lançado — Fragmentos sem digitar duas vezes e nomes no lugar dos logins

- **Macroscopia:** a quantidade de fragmentos é registrada só nos cassetes (lista de 1 a 10 ou "vários") e o card da descrição a usa no texto (soma dos cassetes da amostra, ou "vários"). Os cassetes passam a vir antes da descrição no formulário.
- **Nomes:** responsável, quem retirou, quem salvou ou concluiu uma fase, autores de ocorrências e do histórico aparecem pelo nome cadastrado, não pelo login de rede (`GET /api/permissoes/nomes`).
- **Início:** saem o quadro "Critério de prazo e cobertura", a explicação de "Aguardando o patologista", o aviso de ambiente demonstrativo e o dicionário de indicadores.
- **Processamento Técnico:** sai o campo "Início do processamento" (Histotécnico ou Preparo manual).
- **Nome no SAP:** cada pessoa troca o próprio nome de exibição em Configurações › Seu perfil (`GET /api/perfil`, `PATCH /api/perfil/nome`), com auditoria SEGURANCA `ALTERAR_PROPRIO_NOME`. Critérios: nome e sobrenome por extenso, de 5 a 100 caracteres, só letras (com acento), espaço, hífen e apóstrofo, sem abreviações (partículas como "de", "da" e "e" valem). O nome aparece no topo da tela e em todas as telas que mostram responsáveis. Login e senha continuam os da rede do hospital (AD), trocados pela TI.

## Não lançado — Máscaras da descrição macroscópica

- **Cards por amostra:** a descrição macroscópica deixa de ser uma caixa de texto. Cada amostra da solicitação vira um card (até três por linha, todos da mesma altura), já com o número do AGHU, o material e a máscara sugerida pelo material.
- **Máscaras (HC5 RF015):** o texto que se repete fica pronto; só o que costuma mudar é digitado (quantidade de fragmentos, medidas, cor...). O texto concorda com a quantidade (1 fragmento irregular / 3 fragmentos irregulares) e a prévia aparece no pé do card. Lista provisória em `src/helpers/mascaras_macro.py` (biópsia, biópsia de próstata, pólipo, vesícula, peça cirúrgica e texto livre), até chegarem os exemplos do setor e o cadastro em Configurações.
- **Idem:** basta uma amostra descrita para concluir; as demais saem como "idem" no laudo, como o setor faz.
- Descrições antigas, digitadas numa caixa só, viram um card "Descrição geral" e continuam no laudo.

## Não lançado — Não conformidade só antes das fases e demonstração mais cheia

- **Não conformidade:** só pode ser registrada enquanto nenhuma fase gravou informação do exame. Depois disso, "Registrar ocorrência" pede só o motivo em texto (a pergunta "Não conformidade?" nem aparece) e a API recusa a não conformidade (409). Nova ação `pode_nao_conformidade` em `GET /api/solicitacoes/{id}/ocorrencias`.
- **Demonstração:** 80 solicitações fictícias (eram 44). Todo exame já passado por uma fase tem o formulário dela preenchido, com textos que variam pelo material (`scripts/seed_textos.py`): macroscopias com cassetes por amostra, lâminas com colorações especiais, pré-laudos e diagnósticos, Congelação, IHQ (direta e pedida na Microscopia), revisão de lâmina, laudos aguardando liberação, liberados e arquivados, e ocorrências em texto. A Macroscopia já vem dividida entre residentes e técnico.

## Não lançado — Macroscopia e Processamento Técnico conforme a reunião de 18/11

- **Técnicos na macro:** o perfil Laboratório também edita e conclui a Macroscopia (o material é dividido entre residentes e técnicos). Ele entra na lista de responsáveis e no "Distribuir igualmente".
- **Cassetes padronizados:** cada cassete pertence a uma amostra do AGHU e recebe a letra do sistema, em sequência na solicitação inteira e na ordem das amostras (se a amostra 1 usou A e B, a amostra 2 começa em C). Sai a subnumeração A1/B2. Rascunhos e macros antigos são convertidos na leitura e no próximo salvamento, sem migração.
- **Por cassete:** descrição e fragmentos numa lista de 1 a 10 ou "vários" (mais de 10). A macro não trata de coloração.
- **Laudo macro sem campo à parte:** sai a caixa "Laudo macroscópico". O laudo é a descrição macroscópica com a divisão das amostras em cassetes e os fragmentos, e é montado assim em Arquivados (`laudo_macroscopico` em `macroscopia_cassetes.py`). Macros antigas que tinham o texto digitado não o perdem. A tela lembra que o laudo vai inteiro na primeira amostra e as demais recebem "Idem".
- **Processamento Técnico do HP:** os cassetes vêm da macro e o formulário já abre com uma lâmina HE por cassete. A coloração especial é decidida aqui: "Gerar nova lâmina" acrescenta outra com a coloração escolhida. Cada lâmina tem ID próprio (A-1, A-2...). Saem "Nº de blocos" e "Nº de lâminas" digitados; a conclusão exige lâmina em todo cassete. Citologia (CG/CCV) mantém os campos próprios.
- **Colorações:** lista provisória em `src/helpers/coloracoes.py` (HE, Giemsa, Alcian blue, PAS, Tricrômico...), até a lista oficial com nome e código do setor.

## Não lançado — Ocorrências e histórico

- **Ocorrências e histórico:** nova seção na tela do exame (e no lugar de "Material e histórico" em Solicitações de exames), com as ocorrências da solicitação e o histórico de movimentações, que saiu do topo do exame.
- **Devolução para correção:** o papel "Notificação de não conformidades" vira um registro com os 13 motivos do papel e "Outros", mais observação. Só na Recepção, depois de aberta no SAP e antes da retirada. A solicitação não se perde: fica em Não retirados com a etiqueta "Devolvida para correção", sem poder ser retirada, até a Recepção registrar o material corrigido. Rotas `POST /api/solicitacoes/{id}/ocorrencias/devolucao` e `.../{ocorrencia}/reapresentacao`.
- **Cancelamento:** `POST /api/solicitacoes/{id}/ocorrencias/cancelamento`, pelo perfil da fase em que a solicitação está, com motivo. Depois da retirada é a única saída para corrigir: nenhuma fase encaminha mais para a Recepção (transições inativas na migração `20261209_ocorrencias`).
- **Urgência:** marcar ou retirar continua com confirmação, mas a observação passou a ser opcional. A marcação aparece em Ocorrências, não no histórico.
- **Encaminhamentos com motivo à vista:** o histórico mostra o motivo de cada encaminhamento e retorno, e a tela do exame mostra de onde ele veio e por quê enquanto não retorna.
- **Solicitante:** unidade, especialidade e origem (Ambulatório, Internação, Paciente Externo, Cirurgia) copiadas do AGHU na abertura e mostradas no exame. O export do AGHU não traz o médico solicitante (pedido ao DBA).
- **Painel:** "Devoluções aguardando correção", "Devoluções registradas" e a contagem por motivo (cada motivo marcado conta uma vez).
- Sai a recusa antes do aceite na abertura (a devolução só existe depois de aberta). As rotas `/api/solicitacoes/aghu/{numero}/ocorrencias` foram removidas; os registros antigos continuam legíveis.

## Não lançado — Menu enxuto, urgência corrigida e amostras à vista

- **Menu:** uma entrada só, "Solicitações de exames", com Não retirados, Localizar exame, Retirados e Arquivados em abas na própria tela.
- **Revisão e liberação deixa de ser uma tela:** nas filas de Microscopia, Congelação e Revisão de Lâmina, a etiqueta "Aguardando validação" marca o pré-laudo salvo à espera do patologista. Depois de concluída, a solicitação continua na fila da fase que a concluiu, com "Aguardando liberação" ou "Laudo liberado", até ser arquivada. Simular a liberação (demonstração) e arquivar passam para a tela do exame. `/revisoes` leva à Microscopia.
- **Urgência sem origem "AGHU":** o AGHU não informa urgência. Só a Congelação abre urgente; as demais ficam urgentes por marcação no SAP, com justificativa. A migração `20261209_urgencia_sem_aghu` converte a antiga origem `AGHU` em marcação do SAP, mantendo a urgência (agora retirável com justificativa). O AGHU simulado deixou de trazer o campo `urgente`.
- **Urgência na tela do exame:** etiqueta ao lado do nome, com o motivo logo abaixo e a ação de marcar ou retirar discreta, no lugar do bloco.
- **Amostras com o número do AGHU** (`900020-1`, `900020-2`): logo abaixo do nome na tela do exame e uma por linha nas filas e nas listas de solicitações (`amostras` nas respostas de `/api/fases/{etapa}/fila` e `/api/solicitacoes`).
- **Filas:** filtro de tipo de exame só no Processamento Técnico (nas demais filas passa um tipo só); sai a linha "Edita / Conclui"; colunas compactas para caber em monitores de 1366 px.
- `Revisoes.vue` não é mais usada (pode ser apagada).

## Não lançado — Identidade visual e nome

- **Nome:** o sistema passa a se chamar **SAP — Sistema de Anatomia Patológica** (`src/version.py`, título da aba e README).
- **Identidade visual:** paleta tirada da coloração das lâminas. Hematoxilina (azul-violeta escuro) para a marca, as ações e o progresso; DAB (marrom) só para o IHQ; vermelho só para urgência; neutros frios de fundo. Linhas finas no lugar de sombras e nenhuma caixa colorida sem significado.
- **Tipografia:** IBM Plex Sans, empacotada com o frontend (`@fontsource-variable/ibm-plex-sans`, sem depender do Google Fonts na rede do hospital). Algarismos tabulares em códigos, prontuários e datas; `1`, `I`, `l`, `0` e `O` não se confundem.
- **Marca:** uma lâmina de vidro inclinada (`MarcaSap.vue` e `favicon.svg`).
- **Menu lateral claro**, grupos em caixa normal e item ativo marcado em tinta; o título da tela fica só com o nome da tela.
- **Tela do exame:** trilha das fases com nós e linha em tinta até a fase atual e o IHQ em tracejado marrom; ficha do paciente com o nome em caixa normal.
- **Filas e solicitações:** menos colunas (código e número AGHU juntos; paciente e prontuário juntos; datas juntas), selo único de urgência e barra vermelha na linha urgente no lugar do fundo rosado.
- As famílias `gray`, `blue`, `red`, `green`, `emerald` e `amber` do Tailwind foram remapeadas em `src/index.css`: as telas que não foram redesenhadas herdam a paleta nova.

## Não lançado — Tela do exame e IHQ em paralelo

- **Tela do exame:** o "Abrir" das filas e da revisão leva a `/exames/{id}?fase=ETAPA` no lugar do pop-up. No topo, os dados do paciente e da solicitação, com a urgência destacada ao lado (fora dos formulários); abaixo, o histórico recolhível e a linha do tempo das fases.
- **Linha do tempo por tipo de exame:** `GET /api/solicitacoes/{id}/linha-do-tempo` monta as fases pelo caminho cadastrado em `fluxo_transicoes` (HP: Macroscopia, Processamento Técnico, Microscopia; Congelação e Revisão de Lâmina: uma fase) e acrescenta as fases abertas fora dele, como a IHQ. Clicar numa fase mostra o formulário dela; a tela abre na fase da fila de origem e as demais ficam só para leitura.
- **IHQ em paralelo:** pedida na Microscopia, a IHQ não tira a solicitação da Microscopia; ela aparece nas duas filas (e nas duas contagens do Início) até a IHQ ser concluída. Concluir a IHQ só fecha o formulário dela (`CONCLUSAO_IHQ` no histórico). A Microscopia pode concluir com IHQ em andamento, depois de uma confirmação na tela.
- **Perfis da IHQ:** Residentes e Preceptoria preenchem e concluem (antes, Laboratório), até o setor definir a equipe.
- Pendente: herança de campos entre as fases (o que cada fase mostra da anterior).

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
