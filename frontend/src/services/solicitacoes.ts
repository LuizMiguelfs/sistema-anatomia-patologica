/**
 * Serviço de Solicitações de Exames (MVP): listas "Não retirados" e "Retirados".
 *
 * Fala com /api/solicitacoes. Só a Recepção marca (ou desfaz) a retirada; o backend confere.
 */
import api from './api';
import type { AlertaUrgencia } from './urgencia';

export type SituacaoRetirada = 'NAO_RETIRADO' | 'RETIRADO' | 'ARQUIVADO' | 'TODAS';
export interface CredencialResponsavel { username: string; password: string; }

/** Linha das listas de solicitações. */
export interface SolicitacaoExame {
  id: number;
  identificador_interno: string;
  solicitacao_aghu: string | number;
  paciente_nome: string;
  prontuario_aghu: string | number | null;
  tipo_exame: string;
  etapa_atual: string;
  status: string;
  urgente: boolean;
  /** Por que é urgente: TIPO_EXAME (Congelação) ou MANUAL (marcada no SAP). */
  urgencia_origem?: string | null;
  urgencia_motivo?: string | null;
  /** Abertura no SAP (aceite da Recepção): marco de abertura aprovado. */
  criado_em: string;
  atualizado_em: string | null;
  retirado_em: string | null;
  retirado_por: string | null;
  responsavel?: string | null;
  /** Data do pedido no AGHU. */
  pedido_aghu_em?: string | null;
  /** Recebimento no AGHU (vazio quando o AGHU não informa). */
  recebido_aghu_em?: string | null;
  qtd_amostras: number;
  descricao_amostras: string | null;
  /** Cada amostra com o número do AGHU (<solicitação>-<n>). */
  amostras?: { amostra_aghu: string | number; descricao?: string | null; id_aghu: string; identificador: string }[];
  /** Devolvida para correção, aguardando o material reapresentado. */
  devolvida?: boolean;
}

export interface PaginaSolicitacoes {
  items: SolicitacaoExame[];
  total: number;
  pagina: number;
  limite: number;
  /** Só em "Não retirados": urgentes aguardando retirada (independe dos filtros e da página). */
  alerta_urgencia?: AlertaUrgencia | null;
}

/** Filtros das duas abas: tipo de exame, período e busca pelos três códigos do dia a dia. */
export interface FiltrosSolicitacoes {
  etapa?: string;
  status?: string;
  tipo_exame?: string;
  de?: string;
  ate?: string;
  busca?: string;
}

/** Tipos de exame com o rótulo usado nas telas. */
export const TIPOS_EXAME: ReadonlyArray<{ valor: string; rotulo: string }> = [
  { valor: 'HP', rotulo: 'Histopatológico (HP)' },
  { valor: 'CO', rotulo: 'Congelação (CO)' },
  { valor: 'CG', rotulo: 'Citologia Geral (CG)' },
  { valor: 'CCV', rotulo: 'Cérvico-vaginal (CCV)' },
  { valor: 'IHQ', rotulo: 'Imunohistoquímico (IHQ)' },
  { valor: 'RL', rotulo: 'Revisão de Lâmina (RL)' },
];

/** Rótulos das etapas do fluxo. */
export const ETAPAS: Readonly<Record<string, string>> = {
  RECEPCAO: 'Recepção',
  MACROSCOPIA: 'Macroscopia',
  CONGELACAO: 'Congelação',
  PROCESSAMENTO: 'Processamento Técnico',
  IHQ: 'IHQ',
  MICROSCOPIA: 'Microscopia',
  REVISAO: 'Revisão de Lâmina',
  REDE_EXTERNA: 'Rede externa',
  ARQUIVO: 'Arquivada',
  DEVOLVIDA: 'Devolvida ao setor de origem',
  CANCELADA: 'Cancelada',
  AGUARDANDO_LIBERACAO: 'Aguardando liberação do laudo',
};

/** Rótulo legível de uma etapa; devolve o próprio valor se for desconhecida. */
export function rotuloEtapa(etapa: string): string {
  return ETAPAS[etapa] ?? etapa;
}

/** Monta os parâmetros da consulta, sem enviar filtros vazios. */
export function paramsDaBusca(
  situacao: SituacaoRetirada, filtros: FiltrosSolicitacoes, pagina: number, limite: number,
): Record<string, string | number> {
  const params: Record<string, string | number> = { situacao, pagina, limite };
  Object.entries(filtros).forEach(([chave, valor]) => {
    if (valor && String(valor).trim()) params[chave] = String(valor).trim();
  });
  return params;
}

/** Lista "Não retirados" (urgentes no topo; dentro de cada prioridade, a data da solicitação mais antiga primeiro) ou "Retirados" (mais recente primeiro). */
export async function listarSolicitacoes(
  situacao: SituacaoRetirada, filtros: FiltrosSolicitacoes, pagina = 1, limite = 20,
): Promise<PaginaSolicitacoes> {
  const { data } = await api.get<PaginaSolicitacoes>('/api/solicitacoes', {
    params: paramsDaBusca(situacao, filtros, pagina, limite),
  });
  return data;
}

/** Recepção marca o material como retirado (a solicitação segue para a próxima fase). */
export async function marcarRetirado(id: number, credencial: CredencialResponsavel): Promise<void> {
  await api.post(`/api/solicitacoes/${id}/retirar`, credencial);
}

/** Recepção desfaz a retirada (a solicitação volta para "Não retirados"). */
export async function desfazerRetirada(id: number, credencial: CredencialResponsavel): Promise<void> {
  await api.post(`/api/solicitacoes/${id}/desfazer-retirada`, credencial);
}

/** Amostra como vem do AGHU, com ID da origem (`<solicitação>-<amostra>`), código do exame e descrição. */
export interface AmostraAghu {
  amostra_aghu: string | number;
  id_amostra?: string | null;
  codigo_exame?: string | null;
  nome_exame?: string | null;
  tipo_exame?: string | null;
  descricao?: string | null;
  status?: string | null;
  status_descricao?: string | null;
  data_recebimento?: string | null;
}

/** Pré-visualização da solicitação do AGHU antes de abri-la no SAP. */
export interface PreviaAghu {
  solicitacao_aghu: string | number;
  paciente_nome: string;
  prontuario_aghu: string | number | null;
  tipo_exame: string | null;
  tipos_exame: string[];
  pendencias: string[];
  urgente: boolean | null;
  /** Data do pedido no AGHU. */
  data_solicitacao: string | null;
  /** Recebimento no AGHU (o primeiro item vigente recebido), quando o export trouxer. */
  data_recebimento?: string | null;
  origem: string | null;
  unidade: string | null;
  especialidade: string | null;
  convenio: string | null;
  status_aghu: string | null;
  status_descricao: string | null;
  qtd_amostras: number | null;
  amostras_canceladas: number | null;
  amostras: AmostraAghu[];
  solicitacao_existente: string | null;
}

/** Amostra da solicitação aberta no SAP, com rótulo interno (`HP-0001/26-A2`). */
export interface SolicitacaoAberta {
  acoes?: { pode_retornar: boolean; destinos_encaminhamento: string[] };
  cassetes?: { identificacao: string; descricao: string; amostra_aghu?: string | null }[];
  id: number;
  identificador_interno: string;
  solicitacao_aghu?: string | number;
  tipo_exame: string;
  urgente: boolean;
  criado_em: string;
  pedido_aghu_em?: string | null;
  recebido_aghu_em?: string | null;
  amostras: { amostra_aghu: string | number; descricao?: string | null; id_aghu?: string; identificador?: string }[];
  /** Encaminhada por outra fase e ainda sem retorno: de onde veio, por quê, quem e quando. */
  encaminhamento?: { etapa_origem: string; motivo: string | null; usuario: string | null; criado_em: string | null } | null;
  /** Devolvida para correção, aguardando o material reapresentado. */
  devolvida?: boolean;
}

/** Motivos que impedem a abertura (mesmas pendências do backend), em texto para a Recepção. */
export const PENDENCIAS_AGHU: Readonly<Record<string, string>> = {
  TIPOS_CONFLITANTES: 'As amostras desta solicitação são de tipos de exame diferentes.',
  SIGLA_NAO_MAPEADA: 'Há exame do AGHU sem tipo mapeado no SAP.',
  AMOSTRA_DUPLICADA: 'O AGHU trouxe a mesma amostra mais de uma vez.',
  PACIENTE_DIVERGENTE: 'As linhas da solicitação trazem pacientes diferentes.',
  SEM_AMOSTRA_VIGENTE: 'Todas as amostras estão canceladas no AGHU.',
};

/** Texto de uma pendência; devolve o próprio código se for desconhecida. */
export function textoPendencia(codigo: string): string {
  return PENDENCIAS_AGHU[codigo] ?? codigo;
}

/** A solicitação do AGHU pode ser aberta no SAP? (tem tipo, nenhuma pendência, amostras e ainda não foi aberta). */
export function podeAbrir(previa: PreviaAghu | null): boolean {
  return Boolean(
    previa && previa.tipo_exame && !previa.pendencias?.length && previa.amostras.length && !previa.solicitacao_existente,
  );
}

/** Itens que a Recepção confere antes do aceite (todos obrigatórios). */
export const ITENS_CONFERENCIA: ReadonlyArray<{ chave: string; texto: string }> = [
  { chave: 'paciente', texto: 'Paciente e prontuário conferem com a requisição e as etiquetas do material.' },
  { chave: 'amostras', texto: 'Quantidade e descrição das amostras conferem com o material recebido.' },
  { chave: 'exame', texto: 'O tipo de exame e a origem conferem com a requisição.' },
];

/** O aceite só é liberado com a solicitação apta a abrir e todos os itens da conferência marcados. */
export function podeAceitar(previa: PreviaAghu | null, conferidos: Readonly<Record<string, boolean>>): boolean {
  return podeAbrir(previa) && ITENS_CONFERENCIA.every((item) => conferidos[item.chave] === true);
}

/** Padrão do código interno que será gerado no aceite (o número só é reservado ao aceitar). */
export function padraoCodigoInterno(tipo: string | null | undefined): string {
  return tipo ? `${tipo}-NNNN/AA` : '—';
}

/**
 * Data que vem do AGHU, sem conversão de fuso (é a hora local registrada no AGHU):
 * `aaaa-mm-dd` vira `dd/mm/aaaa` e `aaaa-mm-ddThh:mm[:ss]` vira `dd/mm/aaaa hh:mm`.
 */
export function formatarDataAghu(iso: string | null | undefined, vazio = 'Não informado no AGHU'): string {
  if (!iso) return vazio;
  const [data, hora] = iso.split('T');
  const dia = formatarData(data);
  return hora ? `${dia} ${hora.slice(0, 5)}` : dia;
}

/** As três datas da entrada, sempre separadas: pedido no AGHU, recebimento no AGHU e abertura no SAP. */
export function datasDaEntrada(dados: {
  pedido_aghu_em?: string | null; recebido_aghu_em?: string | null; criado_em?: string | null;
}): { rotulo: string; valor: string }[] {
  return [
    { rotulo: 'Pedido no AGHU', valor: formatarDataAghu(dados.pedido_aghu_em) },
    { rotulo: 'Recebimento no AGHU', valor: formatarDataAghu(dados.recebido_aghu_em) },
    { rotulo: 'Abertura no SAP', valor: dados.criado_em ? formatarDataHora(dados.criado_em) : 'No aceite' },
  ];
}

/** Data `aaaa-mm-dd` em `dd/mm/aaaa`; traço se vazia. */
export function formatarData(iso: string | null | undefined): string {
  if (!iso) return '—';
  const [ano, mes, dia] = iso.split('-');
  return dia && mes && ano ? `${dia}/${mes}/${ano}` : iso;
}

/** Recepção consulta a solicitação no AGHU (somente leitura) antes de abri-la. */
export async function consultarSolicitacaoAghu(numero: string): Promise<PreviaAghu> {
  const { data } = await api.get<PreviaAghu>(`/api/solicitacoes/aghu/solicitacao/${encodeURIComponent(numero.trim())}`);
  return data;
}

/** Recepção abre no SAP a solicitação recebida no AGHU (só o número vai no corpo; o resto vem do AGHU). */
export async function abrirSolicitacao(numero: string): Promise<SolicitacaoAberta> {
  const { data } = await api.post<SolicitacaoAberta>('/api/solicitacoes', { solicitacao_aghu: numero.trim() });
  return data;
}

/** Extrai a mensagem padrão {"detail": "..."} devolvida pela API. */
export function mensagemErro(error: unknown, padrao = 'Não foi possível concluir a operação.'): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  return padrao;
}

/** O AGHU manda o nome em maiúsculas; nas telas, em caixa normal (preposições em minúsculas). */
export function formatarNome(nome: string | null | undefined): string {
  const menores = new Set(['da', 'de', 'do', 'das', 'dos', 'e']);
  return (nome || '').trim().toLocaleLowerCase('pt-BR').split(/\s+/).map((parte, i) => (
    i > 0 && menores.has(parte) ? parte : parte.charAt(0).toLocaleUpperCase('pt-BR') + parte.slice(1)
  )).join(' ');
}

/** Dia/mês e hora, sem o ano, no fuso do hospital (para colunas estreitas das filas). */
export function formatarDiaHora(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('pt-BR', {
    timeZone: 'America/Recife', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
  });
}

/** Data e hora no fuso do hospital (America/Recife). */
export function formatarDataHora(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('pt-BR', {
    timeZone: 'America/Recife', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}


/** Carrega o exame e as ações autorizadas para a etapa atual. */
export async function consultarExame(id: number): Promise<SolicitacaoAberta> {
  return (await api.get<SolicitacaoAberta>(`/api/solicitacoes/${id}`)).data;
}

/** Executa um encaminhamento ou o retorno à etapa de origem. */
export async function movimentarExame(id: number, destino: string, motivo: string): Promise<SolicitacaoAberta> {
  const acao = destino ? 'encaminhar' : 'retornar';
  const dados = destino ? { destino, motivo } : { motivo };
  return (await api.post<SolicitacaoAberta>(`/api/solicitacoes/${id}/${acao}`, dados)).data;
}
