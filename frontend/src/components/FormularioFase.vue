<!--
  Formulário de uma fase para uma solicitação, dentro da tela do exame (views/Exame.vue).

  Props: `etapa`, `solicitacaoId`, `somenteLeitura` (fases que não são a aberta: só consulta).
  Evento: `alterado` (salvou ou concluiu).
- Salvar: grava sem exigir obrigatórios.
- Concluído: confere os obrigatórios (mostra os que faltam), pede confirmação e envia a
    solicitação para a próxima fase. Com IHQ em andamento, a confirmação avisa antes.
- Quem não é o perfil responsável vê tudo em modo somente leitura.
  Os dados do paciente, a urgência e o histórico ficam no topo da tela do exame.
  Os campos vêm do backend (src/helpers/formularios_fase.py).
-->
<template>
  <section class="rounded-lg border border-gray-200 bg-white p-6">
    <h2 class="mb-4 text-lg font-semibold tracking-[-0.01em] text-gray-900">{{ form?.rotulo ?? 'Formulário da fase' }}</h2>
    <p v-if="carregando" class="text-sm text-gray-500">Carregando...</p>
    <p v-else-if="!form && erro" class="rounded bg-red-50 p-3 text-sm text-red-700" role="alert">{{ erro }}</p>
    <div v-else-if="form" class="space-y-5 text-sm">
      <!-- Situação do formulário -->
      <div class="rounded-lg p-3" :class="situacaoClasse">
        <p class="font-medium">{{ situacaoTexto }}</p>
        <p v-if="somenteLeitura" class="text-xs">Consulta: esta não é a fase aberta do exame.</p>
        <p v-else-if="!podeSalvar" class="text-xs">Seu perfil só visualiza esta fase.</p>
      </div>

      <p v-if="erro" class="rounded bg-red-50 p-3 text-red-700" role="alert">{{ erro }}</p>
      <p v-if="form.ihq_em_andamento && podeConcluir" class="rounded border border-amber-300 bg-amber-50 p-3 text-amber-900">
        Há uma IHQ em andamento para esta solicitação.
      </p>
      <div v-if="faltando.length" class="rounded border border-amber-300 bg-amber-50 p-3 text-amber-900" role="alert">
        <p class="font-medium">Preencha os campos obrigatórios para concluir:</p>
        <ul class="ml-5 list-disc">
          <li v-for="f in faltando" :key="f">{{ f }}</li>
        </ul>
      </div>
      <p v-if="aviso" class="rounded bg-green-50 p-3 text-green-800" role="status">{{ aviso }}</p>

      <!-- Campos -->
      <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div
          v-for="campo in form.campos"
          :key="campo.nome"
          :class="['texto_longo', 'cassetes', 'laminas', 'descricao_amostras'].includes(campo.tipo) ? 'md:col-span-2' : ''"
        >
          <label :for="`campo-${campo.nome}`" class="mb-1 block font-medium text-gray-700">
            {{ campo.rotulo }}<span v-if="campo.obrigatorio" class="text-red-600"> *</span>
          </label>

          <ListaCassetes
            v-if="campo.tipo === 'cassetes'"
            :model-value="cassetesDe(campo.nome)"
            :amostras="form.solicitacao.amostras"
            :disabled="!editavel(campo)"
            @update:model-value="definirCassetes(campo.nome, $event)"
          />
          <DescricaoAmostras
            v-else-if="campo.tipo === 'descricao_amostras'"
            :model-value="cardsDe(campo.nome)"
            :amostras="form.solicitacao.amostras"
            :cassetes="cassetesDe('cassetes')"
            :mascaras="campo.mascaras ?? []"
            :disabled="!editavel(campo)"
            @update:model-value="dados[campo.nome] = $event"
          />
          <ListaLaminas
            v-else-if="campo.tipo === 'laminas'"
            :model-value="laminasDe(campo.nome)"
            :cassetes="form.cassetes_macro ?? []"
            :coloracoes="campo.coloracoes ?? []"
            :disabled="!editavel(campo)"
            @update:model-value="dados[campo.nome] = $event"
          />
          <textarea
            v-else-if="campo.tipo === 'texto_longo'"
            :id="`campo-${campo.nome}`"
            :value="textoDe(campo.nome)"
            @input="atualizar(campo.nome, $event)"
            rows="3"
            :disabled="!editavel(campo)"
            class="w-full rounded-md border bg-white px-3 py-2 text-gray-900 disabled:bg-gray-50 disabled:text-gray-700"
            :class="destaque(campo.rotulo)"
          ></textarea>
          <input
            v-else-if="campo.tipo === 'texto'"
            :id="`campo-${campo.nome}`"
            :value="textoDe(campo.nome)"
            @input="atualizar(campo.nome, $event)"
            :disabled="!editavel(campo)"
            class="w-full rounded-md border bg-white px-3 py-2 text-gray-900 disabled:bg-gray-50 disabled:text-gray-700"
            :class="destaque(campo.rotulo)"
          />
          <input
            v-else-if="campo.tipo === 'numero'"
            :id="`campo-${campo.nome}`"
            :value="textoDe(campo.nome)"
            @input="atualizar(campo.nome, $event)"
            type="number"
            min="0"
            :disabled="!editavel(campo)"
            class="w-full rounded-md border bg-white px-3 py-2 text-gray-900 disabled:bg-gray-50 disabled:text-gray-700"
            :class="destaque(campo.rotulo)"
          />
          <select
            v-else-if="campo.tipo === 'opcao'"
            :id="`campo-${campo.nome}`"
            v-model="dados[campo.nome]"
            :disabled="!editavel(campo)"
            class="w-full rounded-md border bg-white px-3 py-2 text-gray-900 disabled:bg-gray-50 disabled:text-gray-700"
            :class="destaque(campo.rotulo)"
          >
            <option :value="null">Selecione</option>
            <option v-for="o in campo.opcoes" :key="o" :value="o">{{ o }}</option>
          </select>
          <div v-else-if="campo.tipo === 'sim_nao'" :id="`campo-${campo.nome}`" class="flex gap-4 rounded-md border bg-white px-3 py-2" :class="destaque(campo.rotulo)">
            <label class="flex items-center gap-1"><input v-model="dados[campo.nome]" type="radio" :value="true" :disabled="!editavel(campo)" /> Sim</label>
            <label class="flex items-center gap-1"><input v-model="dados[campo.nome]" type="radio" :value="false" :disabled="!editavel(campo)" /> Não</label>
          </div>

          <p v-if="campo.ajuda" class="mt-1 text-xs text-gray-500">{{ campo.ajuda }}</p>
          <p v-if="campo.perfis && !editavel(campo) && podeSalvar" class="mt-1 text-xs text-gray-500">Preenchido pelo patologista (Preceptoria).</p>
        </div>
      </div>
      <p class="text-xs text-gray-500">* Obrigatório para concluir.</p>

      <div v-if="podeSalvar || podeConcluir" class="flex justify-end gap-2 border-t border-gray-100 pt-4">
        <Button v-if="podeSalvar" variant="info" :loading="salvando" @click="salvar">Salvar</Button>
        <Button v-if="podeConcluir" variant="success" :loading="concluindo" @click="pedirConclusao">Concluído</Button>
      </div>
    </div>
  </section>

  <!-- Confirmação de conclusão -->
  <Modal :show="confirmando" @close="confirmando = false">
    <template #header>Concluir {{ form?.rotulo }}</template>
    <p v-if="form?.ihq_em_andamento" class="mb-3 rounded border border-amber-300 bg-amber-50 p-3 text-sm font-medium text-amber-900" role="alert">
      O IHQ desta solicitação ainda não foi concluído. Concluir mesmo assim?
    </p>
    <p class="text-sm">
      Concluir a fase {{ form?.rotulo }} da solicitação
      <strong class="font-mono">{{ form?.solicitacao.identificador_interno }}</strong>?
      <template v-if="ihqParalela">A solicitação continua na fase em que está; só o IHQ é encerrado.</template>
      <template v-else>Ela seguirá na hora para a próxima fase.</template>
      Você ainda poderá editar este formulário por {{ diasEdicao }} dias.
    </p>
    <template #footer>
      <Button variant="default" @click="confirmando = false">Cancelar</Button>
      <Button variant="success" :loading="concluindo" @click="concluir">Confirmar conclusão</Button>
    </template>
  </Modal>
</template>

<script setup lang="ts">
import { nomeDe } from '../services/nomes';
import { computed, ref, watch } from 'vue';
import type { PropType } from 'vue';
import Button from './Button.vue';
import Modal from './Modal.vue';
import ListaCassetes from './ListaCassetes.vue';
import ListaLaminas from './ListaLaminas.vue';
import DescricaoAmostras from './DescricaoAmostras.vue';
import type { CardMacro } from '../services/mascaras';
import type { Cassete } from '../services/cassetes';
import type { Lamina } from '../services/laminas';
import type { CampoFormulario, FormularioFase, ValorCampo } from '../services/fases';
import {
  camposFaltando, concluirFormulario, dadosParaEnvio, obterFormulario, salvarFormulario,
} from '../services/fases';
import { formatarDataHora, mensagemErro } from '../services/solicitacoes';

const props = defineProps({
  etapa: { type: String, required: true },
  solicitacaoId: { type: Number as PropType<number | null>, default: null },
  diasEdicao: { type: Number, default: 6 },
  /** Fase consultada a partir da linha do tempo: nada é editável aqui. */
  somenteLeitura: { type: Boolean, default: false },
});
const emit = defineEmits(['alterado']);

const form = ref<FormularioFase | null>(null);
const dados = ref<Record<string, ValorCampo>>({});
const carregando = ref(false);
const salvando = ref(false);
const concluindo = ref(false);
const confirmando = ref(false);
const erro = ref('');
const aviso = ref('');
const faltando = ref<string[]>([]);
const podeSalvar = computed(() => !props.somenteLeitura && !!form.value?.pode_salvar);
const podeConcluir = computed(() => !props.somenteLeitura && !!form.value?.pode_concluir);
/** IHQ pedida a partir de outra fase: concluir não move a solicitação. */
const ihqParalela = computed(() => props.etapa === 'IHQ' && form.value?.solicitacao.etapa_atual !== 'IHQ');

function editavel(campo: CampoFormulario): boolean {
  return !props.somenteLeitura && !!campo.editavel;
}

const situacaoTexto = computed(() => {
  const f = form.value;
  if (!f) return '';
  if (f.situacao === 'CONCLUIDA') {
    const ate = f.editavel_ate ? ` Editável até ${formatarDataHora(f.editavel_ate)}.` : '';
    return `Concluída por ${nomeDe(f.concluido_por)} em ${formatarDataHora(f.concluido_em)}.${ate}`;
  }
  if (f.situacao === 'RASCUNHO') return `Pendente · salvo por ${nomeDe(f.salvo_por)} em ${formatarDataHora(f.salvo_em)}.`;
  return f.pendente ? 'Pendente · nada registrado ainda nesta fase.' : 'Nada registrado nesta fase.';
});
const situacaoClasse = computed(() => (form.value?.situacao === 'CONCLUIDA'
  ? 'border border-green-200 bg-green-50 text-green-900' : 'border border-blue-100 bg-blue-50 text-blue-900'));

/** Valor do campo como texto para inputs e textareas. */
function textoDe(nome: string): string {
  const valor = dados.value[nome];
  return valor === null || valor === undefined ? '' : String(valor);
}

/** Atualiza o campo a partir de um input ou textarea. */
function atualizar(nome: string, evento: Event): void {
  dados.value[nome] = (evento.target as HTMLInputElement | HTMLTextAreaElement).value;
}

/** Borda de alerta nos obrigatórios que faltam. */
function destaque(rotulo: string): string {
  return faltando.value.includes(rotulo) ? 'border-amber-500 ring-1 ring-amber-400' : 'border-gray-300';
}

function cassetesDe(nome: string): Cassete[] {
  const v = dados.value[nome];
  return Array.isArray(v) ? (v as Cassete[]) : [];
}

function cardsDe(nome: string): CardMacro[] {
  const v = dados.value[nome];
  return Array.isArray(v) ? (v as CardMacro[]) : [];
}

function laminasDe(nome: string): Lamina[] {
  const v = dados.value[nome];
  return Array.isArray(v) ? (v as Lamina[]) : [];
}

function definirCassetes(nome: string, lista: Cassete[]): void {
  dados.value[nome] = lista;
}

/** Carrega o formulário da solicitação. */
async function carregar(): Promise<void> {
  if (!props.solicitacaoId) return;
  carregando.value = true;
  erro.value = '';
  aviso.value = '';
  faltando.value = [];
  try {
    aplicar(await obterFormulario(props.etapa, props.solicitacaoId));
  } catch (e) {
    form.value = null;
    erro.value = mensagemErro(e, 'Não foi possível abrir o formulário.');
  } finally {
    carregando.value = false;
  }
}

/** Aplica a resposta da API na tela (cópia editável dos dados). */
function aplicar(resposta: FormularioFase): void {
  form.value = resposta;
  const copia: Record<string, ValorCampo> = {};
  resposta.campos.forEach((c) => { copia[c.nome] = resposta.dados[c.nome] ?? null; });
  dados.value = copia;
}

/** Salvar: sem exigir obrigatórios. */
async function salvar(): Promise<void> {
  if (!form.value || !props.solicitacaoId) return;
  salvando.value = true;
  erro.value = '';
  aviso.value = '';
  faltando.value = [];
  try {
    aplicar(await salvarFormulario(props.etapa, props.solicitacaoId, dadosParaEnvio(form.value.campos, dados.value)));
    aviso.value = 'Formulário salvo.';
    emit('alterado');
  } catch (e) {
    erro.value = mensagemErro(e, 'Não foi possível salvar.');
  } finally {
    salvando.value = false;
  }
}

/** Concluído: confere os obrigatórios antes de pedir confirmação. */
function pedirConclusao(): void {
  if (!form.value) return;
  aviso.value = '';
  erro.value = '';
  faltando.value = camposFaltando(form.value.campos, dados.value, form.value.solicitacao.amostras, form.value.cassetes_macro ?? []);
  if (!faltando.value.length) confirmando.value = true;
}

/** Envia a conclusão; a solicitação segue para a próxima fase. */
async function concluir(): Promise<void> {
  if (!form.value || !props.solicitacaoId) return;
  concluindo.value = true;
  try {
    aplicar(await concluirFormulario(props.etapa, props.solicitacaoId, dadosParaEnvio(form.value.campos, dados.value)));
    confirmando.value = false;
    aviso.value = ihqParalela.value
      ? 'IHQ concluída. A solicitação continua na fase em que está.'
      : 'Fase concluída. A solicitação seguiu para a próxima etapa; se houve validação clínica final, aguardará a liberação do laudo no AGHU.';
    emit('alterado');
  } catch (e) {
    confirmando.value = false;
    erro.value = mensagemErro(e, 'Não foi possível concluir.');
  } finally {
    concluindo.value = false;
  }
}

watch(() => [props.etapa, props.solicitacaoId], carregar, { immediate: true });
</script>