<!--
  Tela do exame (no lugar do pop-up das filas). Aberta por "Abrir" em uma fila de fase ou na
  revisão: /exames/:id?fase=ETAPA.

  - Topo: dados do paciente e da solicitação, com a urgência destacada ao lado.
  - Histórico de movimentações (quem fez o quê e quando), recolhível.
  - Linha do tempo com as fases que o exame percorre, conforme o tipo (HP: Macroscopia,
    Processamento Técnico, Microscopia; Congelação e Revisão de Lâmina: uma fase). Uma IHQ
    pedida na Microscopia aparece como etapa extra, em paralelo.
  - Clicar numa fase mostra o formulário dela. A tela abre na fase da fila de onde a pessoa
    veio (ou na fase atual); as demais ficam só para leitura.
  As filas continuam iguais: o exame aparece na fase em que está até o "Concluído".
-->
<template>
  <div class="space-y-5">
    <button type="button" class="-mt-2 flex items-center gap-1.5 text-sm text-gray-600 hover:text-gray-900" @click="voltar">
      <ArrowLeftIcon class="h-4 w-4" /> Voltar
    </button>

    <p v-if="erro" class="rounded bg-red-50 p-3 text-sm text-red-700" role="alert">{{ erro }}</p>
    <p v-if="carregando && !exame" class="text-sm text-gray-500">Carregando exame...</p>

    <template v-if="exame">
      <!-- Ficha: paciente, urgência (etiqueta) e amostras logo no topo -->
      <section class="rounded-lg border border-gray-200 bg-white p-6" aria-label="Paciente e solicitação">
        <div class="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h2 class="text-2xl font-semibold tracking-[-0.015em] text-gray-900">{{ formatarNome(exame.paciente_nome) }}</h2>
              <span v-if="exame.urgente" class="selo-urgente" :title="origemDaUrgencia(exame.urgencia_origem, exame.urgencia_motivo)">Urgente</span>
            </div>
            <p class="mt-1 text-[15px] text-gray-600">
              <span class="font-mono font-medium text-gray-900">{{ exame.identificador_interno }}</span>
              <span class="mx-2 text-gray-300" aria-hidden="true">/</span>{{ rotuloTipoExame(exame.tipo_exame) }}
              <span class="mx-2 text-gray-300" aria-hidden="true">/</span>{{ rotuloEtapa(exame.etapa_atual) }}
            </p>
          </div>
          <Button variant="default" class="shrink-0" @click="ocorrenciasAbertas = true">Ocorrências e histórico</Button>
        </div>

        <!-- Amostras: o número do AGHU (<solicitação>-<n>) diz qual amostra é qual -->
        <div class="mt-5 rounded-md border border-gray-200">
          <p class="border-b border-gray-200 bg-gray-50 px-4 py-2 text-xs font-medium text-gray-600">
            {{ exame.amostras.length }} {{ exame.amostras.length === 1 ? 'amostra' : 'amostras' }}
          </p>
          <ul class="divide-y divide-gray-100">
            <li v-for="a in exame.amostras" :key="a.id" class="grid grid-cols-[minmax(6.5rem,auto)_1fr] items-baseline gap-x-4 px-4 py-2.5 sm:grid-cols-[minmax(6.5rem,auto)_minmax(8rem,auto)_1fr]">
              <span class="font-mono text-[15px] font-semibold text-gray-900">{{ a.id_aghu ?? a.amostra_aghu }}</span>
              <span class="hidden font-mono text-xs text-gray-500 sm:block">{{ a.identificador }}</span>
              <span class="text-gray-900">{{ a.descricao || 'Sem descrição no AGHU' }}</span>
            </li>
            <li v-if="!exame.amostras.length" class="px-4 py-2.5 text-gray-500">Nenhuma amostra registrada.</li>
          </ul>
        </div>

        <dl class="mt-5 grid grid-cols-2 gap-x-8 gap-y-4 text-sm sm:grid-cols-4">
          <div><dt class="text-gray-500">Prontuário</dt><dd class="mt-0.5 font-mono text-gray-900">{{ exame.prontuario_aghu || '—' }}</dd></div>
          <div><dt class="text-gray-500">Solicitação AGHU</dt><dd class="mt-0.5 font-mono text-gray-900">{{ exame.solicitacao_aghu }}</dd></div>
          <div><dt class="text-gray-500">Solicitado em</dt><dd class="mt-0.5 text-gray-900">{{ exame.pedido_aghu_em ? formatarDataAghu(exame.pedido_aghu_em) : formatarDataHora(exame.criado_em) }}</dd></div>
          <div>
            <dt class="text-gray-500">Retirada</dt>
            <dd class="mt-0.5 text-gray-900">{{ exame.retirado_em ? formatarDataHora(exame.retirado_em) : 'Não retirado' }}</dd>
            <dd v-if="exame.retirado_por" class="text-xs text-gray-500">{{ nomeDe(exame.retirado_por) }}</dd>
          </div>
          <div class="col-span-2">
            <dt class="text-gray-500">Solicitante</dt>
            <dd class="mt-0.5 text-gray-900">{{ exame.unidade_solicitante || 'Unidade não informada pelo AGHU' }}</dd>
            <dd v-if="exame.especialidade_solicitante || exame.origem_aghu" class="text-xs text-gray-500">
              {{ [exame.especialidade_solicitante, exame.origem_aghu].filter(Boolean).join(', ') }}
            </dd>
          </div>
          <div v-if="exame.responsavel" class="col-span-2"><dt class="text-gray-500">Responsável agora</dt><dd class="mt-0.5 text-gray-900">{{ nomeDe(exame.responsavel) }}</dd></div>
        </dl>
      </section>

      <!-- Liberação do laudo e arquivamento (antes na tela "Revisão e liberação") -->
      <section v-if="aguardandoLiberacao" class="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-blue-200 bg-blue-50 px-5 py-4 text-sm" aria-label="Liberação do laudo">
        <div>
          <p class="font-medium text-blue-900">{{ exame.status === 'LAUDO_LIBERADO' ? 'Laudo liberado' : 'Aguardando a liberação do laudo' }}</p>
          <p class="mt-0.5 text-blue-900/80">
            {{ exame.status === 'LAUDO_LIBERADO' ? 'Falta arquivar a solicitação.' : 'A validação clínica terminou. O laudo oficial é liberado no AGHU.' }}
          </p>
        </div>
        <div v-if="podeLiberar && simulacao" class="flex gap-2">
          <Button v-if="exame.status === 'AGUARDANDO_LIBERACAO'" variant="default" :loading="liberando" @click="acaoLaudo = 'liberar'">Simular liberação</Button>
          <Button v-if="exame.status === 'LAUDO_LIBERADO'" variant="primary" :loading="liberando" @click="acaoLaudo = 'arquivar'">Arquivar</Button>
        </div>
      </section>

      <!-- Encaminhada por outra fase: de onde veio e por quê -->
      <section v-if="encaminhamento" class="rounded-lg border border-gray-200 bg-white px-5 py-4 text-sm" aria-label="Encaminhamento">
        <p class="font-medium text-gray-900">Encaminhado pela {{ rotuloEtapa(encaminhamento.etapa_origem) }}</p>
        <p v-if="encaminhamento.motivo" class="mt-0.5 text-gray-800">{{ encaminhamento.motivo }}</p>
        <p class="mt-0.5 text-xs text-gray-500">
          {{ formatarDataHora(encaminhamento.criado_em) }}<template v-if="encaminhamento.usuario">, {{ nomeDe(encaminhamento.usuario) }}</template>.
          Ao terminar, use "Retornar à etapa de origem".
        </p>
      </section>

      <!-- Trilha das fases: clicar abre o formulário da fase -->
      <nav aria-label="Fases do exame" class="overflow-x-auto rounded-lg border border-gray-200 bg-white px-2 pb-3 pt-5">
        <ol class="grid min-w-max" :style="{ gridTemplateColumns: `repeat(${etapas.length}, minmax(10rem, 1fr))` }">
          <li v-for="(item, i) in etapas" :key="item.etapa" class="relative">
            <!-- Trechos da linha: à esquerda vem da fase anterior, à direita vai para a próxima -->
            <span v-if="i > 0" class="trilho left-0 right-1/2" :class="classeTrilho(item)" aria-hidden="true"></span>
            <span v-if="i < etapas.length - 1" class="trilho left-1/2 right-0" :class="classeTrilho(etapas[i + 1])" aria-hidden="true"></span>
            <button
              type="button"
              class="etapa group relative flex w-full flex-col items-center gap-2 rounded-md px-2 pb-2 text-center"
              :class="{ 'etapa-selecionada': selecionada === item.etapa }"
              :disabled="item.estado === 'FUTURA'"
              :aria-current="selecionada === item.etapa ? 'step' : undefined"
              :title="dicaEtapa(item)"
              @click="selecionada = item.etapa"
            >
              <span class="no" :class="`no-${item.estado.toLowerCase()}`" aria-hidden="true">
                <CheckIcon v-if="item.estado === 'CONCLUIDA'" class="h-3 w-3" stroke-width="3" />
              </span>
              <span class="mt-1 text-sm font-medium" :class="item.estado === 'FUTURA' ? 'text-gray-400' : 'text-gray-900'">{{ item.rotulo }}</span>
              <span class="text-xs" :class="item.estado === 'EM_ANDAMENTO' ? 'text-dab-700' : item.estado === 'ATUAL' ? 'text-blue-700' : 'text-gray-500'">{{ legendaEtapa(item) }}</span>
            </button>
          </li>
        </ol>
      </nav>

      <!-- Encaminhar, pedir IHQ ou retornar (fase atual) -->
      <form
        v-if="podeMovimentar"
        class="space-y-3 rounded-lg border border-gray-200 bg-white p-5 text-sm"
        @submit.prevent="registrarMovimento"
      >
        <h2 class="font-semibold text-gray-900">Encaminhar ou retornar</h2>
        <div class="flex flex-wrap items-end gap-3">
          <label class="block text-gray-600">Ação
            <select v-model="destinoMovimento" required class="mt-1 block rounded-md border bg-white px-3 py-2 text-gray-900">
              <option value="" disabled>Selecione</option>
              <option v-if="acoes?.pode_retornar" value="RETORNO">Retornar à etapa de origem</option>
              <option v-for="d in acoes?.destinos_encaminhamento ?? []" :key="d" :value="d">
                {{ d === 'IHQ' ? 'Pedir IHQ (o exame continua nesta fase)' : `Encaminhar para ${rotuloEtapa(d)}` }}
              </option>
            </select>
          </label>
          <label class="block min-w-[16rem] flex-1 text-gray-600">Motivo
            <input v-model.trim="motivoMovimento" required maxlength="500" class="mt-1 block w-full rounded-md border px-3 py-2 text-gray-900" />
          </label>
          <Button type="submit" variant="primary" :loading="movimentando" :disabled="!destinoMovimento || !motivoMovimento">Registrar</Button>
        </div>
        <p v-if="avisoMovimento" role="status" class="text-green-800">{{ avisoMovimento }}</p>
      </form>

      <!-- Formulário da fase selecionada -->
      <FormularioFase
        v-if="selecionada"
        :key="`${selecionada}-${versaoFormulario}`"
        :etapa="selecionada"
        :solicitacao-id="exame.id"
        :somente-leitura="selecionada !== faseAberta"
        @alterado="atualizarTudo"
      />
    </template>
    <!-- Ocorrências (não conformidades, urgência, cancelamento) e o histórico de movimentações -->
    <Modal v-if="exame" :show="ocorrenciasAbertas" largura="xl" @close="ocorrenciasAbertas = false">
      <template #header>
        Ocorrências e histórico
        <span class="ml-2 font-mono font-normal text-gray-600">{{ exame.identificador_interno }}</span>
      </template>
      <OcorrenciasExame
        class="-mx-6 -my-5 !rounded-none !border-0"
        sem-titulo
        :solicitacao-id="exame.id"
        :identificador="exame.identificador_interno"
        :paciente-nome="exame.paciente_nome"
        :numero-aghu="exame.solicitacao_aghu"
        :urgente="exame.urgente"
        :urgencia-origem="exame.urgencia_origem ?? null"
        :urgencia-motivo="exame.urgencia_motivo ?? null"
        :versao="versao"
        @alterado="atualizarTudo"
      />
      <template #footer>
        <Button variant="default" @click="ocorrenciasAbertas = false">Fechar</Button>
      </template>
    </Modal>

    <Modal :show="acaoLaudo !== null" @close="acaoLaudo = null">
      <template #header>{{ acaoLaudo === 'liberar' ? 'Simular liberação do laudo' : 'Arquivar solicitação' }}</template>
      <p class="text-sm">
        <template v-if="acaoLaudo === 'liberar'">Registrar um evento <strong>fictício</strong> de liberação do laudo no AGHU para esta solicitação? Só existe no ambiente de demonstração.</template>
        <template v-else>Arquivar a solicitação <strong class="font-mono">{{ exame?.identificador_interno }}</strong>? Ela sai das filas e fica em Arquivados.</template>
      </p>
      <template #footer>
        <Button variant="default" @click="acaoLaudo = null">Cancelar</Button>
        <Button variant="primary" :loading="liberando" @click="confirmarAcaoLaudo">{{ acaoLaudo === 'liberar' ? 'Registrar liberação' : 'Arquivar' }}</Button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { nomeDe } from '../services/nomes';
import { computed, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ArrowLeftIcon, CheckIcon } from '@heroicons/vue/24/outline';
import Button from '../components/Button.vue';
import Modal from '../components/Modal.vue';
import FormularioFase from '../components/FormularioFase.vue';
import OcorrenciasExame from '../components/OcorrenciasExame.vue';
import type { EtapaLinhaDoTempo, LinhaDoTempoExame } from '../services/fases';
import { etapaInicial, obterLinhaDoTempo } from '../services/fases';
import { arquivarSolicitacao, simularLiberacao } from '../services/laudos';
import { consultarPermissoes } from '../services/permissoes';
import { origemDaUrgencia } from '../services/urgencia';
import {
  TIPOS_EXAME, consultarExame, formatarDataAghu, formatarDataHora, formatarNome, mensagemErro, movimentarExame, rotuloEtapa,
} from '../services/solicitacoes';
import type { SolicitacaoAberta } from '../services/solicitacoes';

const route = useRoute();
const router = useRouter();
const id = computed(() => Number(route.params.id));
const pedida = computed(() => (typeof route.query.fase === 'string' ? route.query.fase.toUpperCase() : null));

const dados = ref<LinhaDoTempoExame | null>(null);
const exame = computed(() => dados.value?.solicitacao ?? null);
const etapas = computed(() => dados.value?.etapas ?? []);
const selecionada = ref<string | null>(null);
/** Fase que pode ser editada nesta tela: a da fila de origem, ou a atual. As outras são consulta. */
const faseAberta = ref<string | null>(null);
const carregando = ref(false);
const erro = ref('');
/** Muda a cada alteração para o histórico recarregar. */
const versao = ref(0);
const versaoFormulario = ref(0);

const acoes = ref<{ pode_retornar: boolean; destinos_encaminhamento: string[] } | null>(null);
/** Encaminhada por outra fase e ainda sem retorno (motivo, quem e quando). */
const encaminhamento = ref<SolicitacaoAberta['encaminhamento']>(null);
const ocorrenciasAbertas = ref(false);
const destinoMovimento = ref('');
const motivoMovimento = ref('');
const movimentando = ref(false);
const avisoMovimento = ref('');
const podeMovimentar = computed(() => !!acoes.value
  && selecionada.value === exame.value?.etapa_atual
  && (acoes.value.pode_retornar || acoes.value.destinos_encaminhamento.length > 0));

/** Liberação (fictícia, só na demonstração) e arquivamento: Preceptoria, conforme a matriz. */
const podeLiberar = ref(false);
const simulacao = ref(false);
consultarPermissoes().then((p) => {
  podeLiberar.value = p.usuario.pode_liberar_laudo;
  simulacao.value = p.simulacao_disponivel;
}).catch(() => { podeLiberar.value = false; });
const aguardandoLiberacao = computed(() => ['AGUARDANDO_LIBERACAO', 'LAUDO_LIBERADO'].includes(String(exame.value?.status ?? '')));
const acaoLaudo = ref<'liberar' | 'arquivar' | null>(null);
const liberando = ref(false);

async function confirmarAcaoLaudo(): Promise<void> {
  if (!exame.value || !acaoLaudo.value) return;
  liberando.value = true;
  erro.value = '';
  try {
    if (acaoLaudo.value === 'liberar') await simularLiberacao(exame.value.id);
    else await arquivarSolicitacao(exame.value.id);
    acaoLaudo.value = null;
    await atualizarTudo();
  } catch (e) {
    acaoLaudo.value = null;
    erro.value = mensagemErro(e);
  } finally {
    liberando.value = false;
  }
}

function rotuloTipoExame(tipo: string): string {
  return TIPOS_EXAME.find((t) => t.valor === tipo)?.rotulo ?? tipo;
}

/** Trecho da trilha que chega a uma fase: tinta até onde o exame já passou, tracejado marrom para o IHQ em paralelo. */
function classeTrilho(destino: EtapaLinhaDoTempo): string {
  if (destino.paralela) return 'trilho-paralelo';
  return destino.estado === 'FUTURA' ? 'bg-gray-200' : 'bg-blue-800';
}

function legendaEtapa(item: EtapaLinhaDoTempo): string {
  switch (item.estado) {
    case 'CONCLUIDA': return item.concluido_em ? `Concluída em ${formatarDataHora(item.concluido_em)}` : 'Concluída';
    case 'ATUAL': return 'Fase atual';
    case 'EM_ANDAMENTO': return 'Em andamento, em paralelo';
    case 'INICIADA': return 'Rascunho salvo';
    default: return 'Ainda não chegou';
  }
}

function dicaEtapa(item: EtapaLinhaDoTempo): string {
  return item.concluido_por ? `Concluída por ${nomeDe(item.concluido_por)}` : legendaEtapa(item);
}

/** Carrega o exame, a linha do tempo e as ações de movimentação da fase atual. */
async function carregar(manterSelecao = false): Promise<void> {
  if (!id.value) return;
  carregando.value = true;
  erro.value = '';
  try {
    const [linha, detalhe] = await Promise.all([obterLinhaDoTempo(id.value), consultarExame(id.value)]);
    dados.value = linha;
    acoes.value = detalhe.acoes ?? null;
    encaminhamento.value = detalhe.encaminhamento ?? null;
    if (!manterSelecao || !selecionada.value || !linha.etapas.some((e) => e.etapa === selecionada.value)) {
      selecionada.value = etapaInicial(linha.etapas, pedida.value);
      faseAberta.value = selecionada.value;
    }
  } catch (e) {
    erro.value = mensagemErro(e, 'Não foi possível abrir o exame.');
  } finally {
    carregando.value = false;
  }
}

/** Depois de salvar, concluir, marcar urgência ou movimentar: atualiza a tela sem trocar de fase. */
async function atualizarTudo(): Promise<void> {
  versao.value += 1;
  await carregar(true);
}

async function registrarMovimento(): Promise<void> {
  if (!exame.value) return;
  movimentando.value = true;
  avisoMovimento.value = '';
  erro.value = '';
  try {
    const destino = destinoMovimento.value === 'RETORNO' ? '' : destinoMovimento.value;
    await movimentarExame(exame.value.id, destino, motivoMovimento.value);
    avisoMovimento.value = destino === 'IHQ'
      ? 'IHQ pedida. O exame continua nesta fase e aparece também na fila do IHQ.'
      : 'Movimentação registrada.';
    destinoMovimento.value = '';
    motivoMovimento.value = '';
    versaoFormulario.value += 1;
    await atualizarTudo();
  } catch (e) {
    erro.value = mensagemErro(e, 'Não foi possível registrar a movimentação.');
  } finally {
    movimentando.value = false;
  }
}

function voltar(): void {
  if (window.history.length > 1) router.back();
  else router.push('/');
}

watch(id, () => { selecionada.value = null; carregar(); }, { immediate: true });
</script>

<style scoped>
.trilho {
  position: absolute;
  top: 0.6875rem;
  height: 2px;
}
.trilho-paralelo {
  height: 0;
  border-top: 2px dashed var(--color-dab-500);
}
.no {
  position: relative;
  z-index: 1;
  display: flex;
  height: 1.5rem;
  width: 1.5rem;
  align-items: center;
  justify-content: center;
  border-radius: 9999px;
  background: #fff;
  transition: box-shadow 120ms ease;
}
.no-concluida { background: var(--color-blue-800); color: #fff; }
.no-atual { box-shadow: inset 0 0 0 2px var(--color-blue-800); }
.no-atual::after { content: ''; height: 0.5rem; width: 0.5rem; border-radius: 9999px; background: var(--color-blue-800); }
.no-em_andamento { box-shadow: inset 0 0 0 2px var(--color-dab-500); }
.no-em_andamento::after { content: ''; height: 0.5rem; width: 0.5rem; border-radius: 9999px; background: var(--color-dab-500); }
.no-iniciada { box-shadow: inset 0 0 0 2px var(--color-blue-300); }
.no-futura { box-shadow: inset 0 0 0 2px var(--color-gray-200); }
.etapa:not(:disabled):hover .no { box-shadow: 0 0 0 4px var(--color-blue-50), inset 0 0 0 2px var(--color-blue-800); }
.etapa:not(:disabled):hover .no-em_andamento { box-shadow: 0 0 0 4px var(--color-dab-50), inset 0 0 0 2px var(--color-dab-500); }
.etapa:disabled { cursor: default; }
/* Fase aberta no formulário abaixo: traço sob o nome */
.etapa-selecionada::after {
  content: '';
  position: absolute;
  bottom: -0.75rem;
  left: 25%;
  right: 25%;
  height: 2px;
  border-radius: 2px;
  background: var(--color-blue-800);
}
</style>
