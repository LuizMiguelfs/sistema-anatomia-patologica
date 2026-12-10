/**
 * Serviço das fases do setor (MVP): fila de cada fase e formulário com Salvar e Concluído.
 *
 * Fala com /api/fases. As definições de campos vêm do backend (provisórias até a reunião com
 * o setor), então a tela não precisa mudar quando os campos mudarem.
 */
import api from './api';
import { letrar, validarCassetes } from './cassetes';
import type { AmostraAghu, Cassete, Coloracao } from './cassetes';
import { normalizarLaminas, validarLaminas } from './laminas';
import type { Lamina } from './laminas';
import { faltando as faltandoNaMascara, quantidadeDaAmostra } from './mascaras';
import type { CardMacro, Mascara } from './mascaras';
import type { AlertaUrgencia } from './urgencia';

export type TipoCampo = 'texto' | 'texto_longo' | 'numero' | 'sim_nao' | 'opcao' | 'cassetes' | 'laminas' | 'descricao_amostras';
export type ValorCampo = string | number | boolean | null | Cassete[] | Lamina[] | CardMacro[];

export interface CampoFormulario {
  nome: string;
  rotulo: string;
  tipo: TipoCampo;
  obrigatorio: boolean;
  opcoes?: string[];
  /** Campos de cassetes e lâminas: as colorações que podem ser escolhidas. */
  coloracoes?: Coloracao[];
  /** Descrição macroscópica: as máscaras de cada tipo de material. */
  mascaras?: Mascara[];
  /** Explicação curta mostrada abaixo do campo. */
  ajuda?: string;
  tipos_exame?: string[];
  perfis?: string[];
  /** Presente no formulário de uma solicitação: se o perfil logado pode editar o campo agora. */
  editavel?: boolean;
}

export interface DefinicaoFase {
  etapa: string;
  rotulo: string;
  grupo: 'PRE_ANALITICA' | 'ANALITICA';
  salvar: string[];
  concluir: string[];
  campos: CampoFormulario[];
  dias_edicao_apos_conclusao: number;
}

export interface ItemFila {
  id: number;
  identificador_interno: string;
  solicitacao_aghu: string | number;
  paciente_nome: string;
  prontuario_aghu: string | number | null;
  tipo_exame: string;
  etapa_atual: string;
  urgente: boolean;
  /** Por que é urgente: TIPO_EXAME (Congelação) ou MANUAL (marcada no SAP). */
  urgencia_origem?: string | null;
  urgencia_motivo?: string | null;
  status?: string;
  pendente: boolean;
  /** Pré-laudo salvo pelo residente, esperando o patologista validar e concluir. */
  aguardando_validacao?: boolean;
  /** Concluída nesta fase, esperando a liberação do laudo ou o arquivamento. */
  aguardando_liberacao?: boolean;
  /** Cada amostra com o número do AGHU (<solicitação>-<n>). */
  amostras?: AmostraSolicitacao[];
  situacao_fase: 'RASCUNHO' | 'CONCLUIDA' | null;
  entrou_em: string | null;
  /** Data do pedido no AGHU. */
  pedido_aghu_em?: string | null;
  /** Critério da fila: pedido no AGHU ou, sem ele, a abertura no SAP. */
  data_solicitacao?: string | null;
  salvo_em: string | null;
  salvo_por: string | null;
  concluido_em: string | null;
  concluido_por: string | null;
  editavel_ate: string | null;
  responsavel?: string | null;
  qtd_amostras: number;
  descricao_amostras: string | null;
}

export interface PaginaFila {
  items: ItemFila[];
  total: number;
  pagina: number;
  limite: number;
  /** Urgentes aguardando na fila toda (independe dos filtros e da página). */
  alerta_urgencia?: AlertaUrgencia;
}

/** Amostra da solicitação: ID na origem (`<solicitação AGHU>-<amostra>`) e rótulo no SAP (`HP-0001/26-A2`). */
export interface AmostraSolicitacao {
  id: number;
  amostra_aghu: string | number;
  descricao?: string | null;
  id_aghu?: string;
  identificador?: string;
}

export interface FormularioFase {
  etapa: string;
  rotulo: string;
  solicitacao: {
    id: number;
    identificador_interno: string;
    solicitacao_aghu: string | number;
    paciente_nome: string;
    prontuario_aghu: string | number | null;
    tipo_exame: string;
    etapa_atual: string;
    status?: string | null;
    urgente: boolean;
    urgencia_origem?: string | null;
    urgencia_motivo?: string | null;
    urgencia_por?: string | null;
    urgencia_em?: string | null;
    pedido_aghu_em?: string | null;
    recebido_aghu_em?: string | null;
    criado_em?: string | null;
    retirado_em?: string | null;
    retirado_por?: string | null;
    responsavel?: string | null;
    /** Quem pediu (cópia do AGHU): origem, unidade e especialidade. */
    origem_aghu?: string | null;
    unidade_solicitante?: string | null;
    especialidade_solicitante?: string | null;
    /** O perfil logado pode marcar / retirar a urgência (a API confere de novo). */
    pode_marcar_urgencia?: boolean;
    pode_retirar_urgencia?: boolean;
    amostras: AmostraSolicitacao[];
  };
  situacao: 'RASCUNHO' | 'CONCLUIDA' | null;
  dados: Record<string, ValorCampo>;
  salvo_por: string | null;
  salvo_em: string | null;
  concluido_por: string | null;
  concluido_em: string | null;
  editavel_ate: string | null;
  pendente: boolean;
  pode_salvar: boolean;
  pode_concluir: boolean;
  /** Há IHQ pedida em paralelo e ainda não concluída (a tela confirma antes de concluir). */
  ihq_em_andamento?: boolean;
  /** Processamento do HP: os cassetes registrados na macro (A, B, C...). */
  cassetes_macro?: Cassete[] | null;
  campos: CampoFormulario[];
}

/** Estado de uma fase na linha do tempo do exame. */
export type EstadoEtapa = 'CONCLUIDA' | 'ATUAL' | 'EM_ANDAMENTO' | 'INICIADA' | 'FUTURA';

export interface EtapaLinhaDoTempo {
  etapa: string;
  rotulo: string;
  estado: EstadoEtapa;
  /** IHQ pedida a partir de outra fase (corre em paralelo). */
  paralela: boolean;
  concluido_por: string | null;
  concluido_em: string | null;
}

/** Tela do exame: dados do paciente e da solicitação e as fases que ele percorre. */
export interface LinhaDoTempoExame {
  solicitacao: FormularioFase['solicitacao'];
  etapas: EtapaLinhaDoTempo[];
}

/** Fases do exame conforme o tipo, com o estado de cada uma. */
export async function obterLinhaDoTempo(id: number): Promise<LinhaDoTempoExame> {
  return (await api.get<LinhaDoTempoExame>(`/api/solicitacoes/${id}/linha-do-tempo`)).data;
}

/**
 * Fase que a tela abre: a pedida (fila de onde a pessoa veio) se existir na linha do tempo;
 * senão a atual, a IHQ em andamento ou a última fase registrada.
 */
export function etapaInicial(etapas: EtapaLinhaDoTempo[], pedida?: string | null): string | null {
  if (pedida && etapas.some((e) => e.etapa === pedida)) return pedida;
  const aberta = etapas.find((e) => e.estado === 'ATUAL') ?? etapas.find((e) => e.estado === 'EM_ANDAMENTO');
  if (aberta) return aberta.etapa;
  const registradas = etapas.filter((e) => e.estado !== 'FUTURA');
  return (registradas[registradas.length - 1] ?? etapas[0])?.etapa ?? null;
}

/** Definições das fases (rótulos, perfis e campos). */
export async function listarFases(): Promise<DefinicaoFase[]> {
  return (await api.get<DefinicaoFase[]>('/api/fases')).data;
}

/** Fila da fase: pendentes (urgentes no topo; dentro de cada prioridade, a data da solicitação mais antiga primeiro) e concluídas recentes. */
/** Quem pode ficar responsável pelos exames da fase (usuários ativos dos perfis que a editam). */
export interface Profissional {
  login: string;
  nome: string;
  perfil: string;
}

export async function listarResponsaveis(etapa: string): Promise<Profissional[]> {
  return (await api.get<Profissional[]>(`/api/fases/${etapa}/responsaveis`)).data;
}

export interface ResultadoDistribuicao {
  distribuidos: number;
  por_responsavel: { login: string; nome: string; recebidos: number; pendentes: number }[];
}

/**
 * Divide igualmente os pendentes sem responsável da fase (só Macroscopia) entre os profissionais
 * escolhidos. `simular` devolve a prévia sem gravar.
 */
export async function distribuirIgualmente(etapa: string, logins: string[], simular = false): Promise<ResultadoDistribuicao> {
  return (await api.post<ResultadoDistribuicao>(`/api/fases/${etapa}/distribuicao`, { logins, simular })).data;
}

export async function listarFila(
  etapa: string, filtros: { tipo_exame?: string; busca?: string }, pagina = 1, limite = 50,
): Promise<PaginaFila> {
  const params: Record<string, string | number> = { pagina, limite };
  Object.entries(filtros).forEach(([chave, valor]) => {
    if (valor && String(valor).trim()) params[chave] = String(valor).trim();
  });
  return (await api.get<PaginaFila>(`/api/fases/${etapa}/fila`, { params })).data;
}

/** Formulário da fase para a solicitação, com o que o perfil logado pode fazer. */
export async function obterFormulario(etapa: string, id: number): Promise<FormularioFase> {
  return (await api.get<FormularioFase>(`/api/fases/${etapa}/solicitacoes/${id}`)).data;
}

/** Salvar: grava sem exigir os campos obrigatórios. */
export async function salvarFormulario(etapa: string, id: number, dados: Record<string, ValorCampo>): Promise<FormularioFase> {
  return (await api.put<FormularioFase>(`/api/fases/${etapa}/solicitacoes/${id}`, { dados })).data;
}

/** Concluído: exige os obrigatórios e envia a solicitação para a próxima fase. */
export async function concluirFormulario(etapa: string, id: number, dados: Record<string, ValorCampo>): Promise<FormularioFase> {
  return (await api.post<FormularioFase>(`/api/fases/${etapa}/solicitacoes/${id}/concluir`, { dados })).data;
}

/** Valor vazio para o formulário (mesma regra do backend). Lista sem itens também é vazia. */
export function vazio(valor: ValorCampo | undefined): boolean {
  return valor === null || valor === undefined
    || (typeof valor === 'string' && !valor.trim())
    || (Array.isArray(valor) && valor.length === 0);
}

/**
 * Rótulos dos campos obrigatórios ainda vazios (mesma regra do backend, para avisar antes de enviar).
 * Cassetes: acrescenta os problemas da lista (amostra, descrição, fragmentos, amostra sem cassete).
 * Lâminas: cassete sem lâmina ou lâmina de cassete que não existe na macro.
 */
export function camposFaltando(
  campos: CampoFormulario[], dados: Record<string, ValorCampo>, amostras: AmostraAghu[] = [],
  cassetesMacro: Cassete[] = [],
): string[] {
  const faltando: string[] = [];
  campos.forEach((c) => {
    if (c.obrigatorio && vazio(dados[c.nome])) {
      faltando.push(c.rotulo);
    } else if (c.tipo === 'cassetes' && Array.isArray(dados[c.nome])) {
      const lista = letrar(dados[c.nome] as Cassete[], amostras);
      validarCassetes(amostras, lista).forEach((e) => faltando.push(`${c.rotulo}: ${e}`));
    } else if (c.tipo === 'descricao_amostras' && Array.isArray(dados[c.nome])) {
      const mascaras = new Map((c.mascaras ?? []).map((m) => [m.codigo, m]));
      const cards = dados[c.nome] as CardMacro[];
      const cassetes = Array.isArray(dados.cassetes) ? (dados.cassetes as Cassete[]) : [];
      if (!cards.some((card) => !faltandoNaMascara(mascaras.get(card.mascara), card.valores,
        quantidadeDaAmostra(cassetes, card.amostra_aghu)).length)) {
        faltando.push(`${c.rotulo}: descreva pelo menos uma amostra`);
      }
    } else if (c.tipo === 'laminas' && Array.isArray(dados[c.nome])) {
      validarLaminas(cassetesMacro, normalizarLaminas(dados[c.nome])).forEach((e) => faltando.push(`${c.rotulo}: ${e}`));
    }
  });
  return faltando;
}

/** Só os campos que o perfil pode editar entram no envio; números chegam como número. */
export function dadosParaEnvio(campos: CampoFormulario[], dados: Record<string, ValorCampo>): Record<string, ValorCampo> {
  const saida: Record<string, ValorCampo> = {};
  campos.filter((c) => c.editavel !== false).forEach((c) => {
    const valor = dados[c.nome];
    if (c.tipo === 'cassetes') {
      const lista = Array.isArray(valor) ? (valor as Cassete[]) : [];
      saida[c.nome] = lista.length ? lista.map((x) => ({ ...x, descricao: x.descricao.trim() })) : null;
    } else if (c.tipo === 'laminas') {
      const lista = normalizarLaminas(valor).map(({ cassete, coloracao }) => ({ cassete, coloracao, identificacao: '' }));
      saida[c.nome] = lista.length ? lista : null;
    } else if (c.tipo === 'numero' && typeof valor === 'string') {
      saida[c.nome] = valor.trim() === '' ? null : Number(valor);
    } else {
      saida[c.nome] = vazio(valor) ? null : (valor as ValorCampo);
    }
  });
  return saida;
}

/**
 * Texto de uma amostra na tela: rótulo do SAP (ou número do AGHU) e a descrição do material.
 * Exemplo: `HP-0001/26-A2 — Biópsia gástrica`.
 */
export function rotuloAmostra(amostra: AmostraSolicitacao): string {
  const id = amostra.identificador || `Amostra ${amostra.amostra_aghu}`;
  const descricao = (amostra.descricao || '').trim();
  return descricao ? `${id} — ${descricao}` : id;
}
