<!--
  Urgência de uma solicitação: mostra por que é urgente e, para os perfis da matriz, o botão de
  marcar ou retirar a urgência com justificativa obrigatória (o backend confere e audita).

  Props: `solicitacaoId`, `identificador`, `urgente`, `origem`, `motivo`, `podeMarcar`, `podeRetirar`
  e `compacto` (só o botão, para linhas de tabela). Evento: `alterado` depois de gravar.
-->
<template>
  <div :class="compacto ? '' : 'rounded-lg border p-3 text-sm'" :data-urgente="urgente">
    <template v-if="!compacto">
      <p v-if="urgente" class="font-medium text-red-800">{{ origemDaUrgencia(origem, motivo) }}</p>
      <p v-else class="text-gray-600">Prioridade normal.</p>
    </template>
    <button
      v-if="podeMarcar"
      type="button"
      class="text-sm font-medium text-red-700"
      :class="compacto ? 'hover:underline' : 'mt-3 rounded-md bg-red-600 px-3 py-2 font-semibold text-white shadow-sm hover:bg-red-700'"
      @click="abrir(true)"
    >Marcar como urgente</button>
    <button
      v-else-if="podeRetirar"
      type="button"
      class="text-sm font-medium text-gray-700"
      :class="compacto ? 'hover:underline' : 'mt-3 rounded-md border border-gray-300 bg-white px-3 py-2 hover:bg-gray-50'"
      @click="abrir(false)"
    >Retirar urgência</button>

    <Modal :show="acao !== null" @close="fechar">
      <template #header>{{ acao ? 'Marcar como urgente' : 'Retirar urgência' }} · <span class="font-mono">{{ identificador }}</span></template>
      <form class="space-y-3 text-sm" @submit.prevent="confirmar">
        <p v-if="acao">Marcar <strong class="font-mono">{{ identificador }}</strong> como urgente? A solicitação passa para o topo das filas e a marcação fica nas ocorrências.</p>
        <p v-else>Retirar a urgência de <strong class="font-mono">{{ identificador }}</strong>? A solicitação volta à prioridade normal e a retirada fica nas ocorrências.</p>
        <label :for="idCampo" class="block font-medium text-gray-700">Observação <span class="font-normal text-gray-500">(opcional)</span></label>
        <textarea
          :id="idCampo"
          v-model="justificativa"
          rows="3"
          :maxlength="MAX_MOTIVO_URGENCIA"
          class="w-full rounded border border-gray-300 p-2"
        ></textarea>
        <p v-if="erro" class="rounded bg-red-50 p-2 text-red-700" role="alert">{{ erro }}</p>
      </form>
      <template #footer>
        <Button variant="default" @click="fechar">Cancelar</Button>
        <Button :variant="acao ? 'danger' : 'primary'" :loading="gravando" @click="confirmar">
          {{ acao ? 'Marcar como urgente' : 'Retirar urgência' }}
        </Button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import type { PropType } from 'vue';
import Button from './Button.vue';
import Modal from './Modal.vue';
import { mensagemErro } from '../services/solicitacoes';
import { MAX_MOTIVO_URGENCIA, alterarUrgencia, origemDaUrgencia, validarMotivo } from '../services/urgencia';

const props = defineProps({
  solicitacaoId: { type: Number, required: true },
  identificador: { type: String, default: '' },
  urgente: { type: Boolean, default: false },
  origem: { type: String as PropType<string | null>, default: null },
  motivo: { type: String as PropType<string | null>, default: null },
  podeMarcar: { type: Boolean, default: false },
  podeRetirar: { type: Boolean, default: false },
  compacto: { type: Boolean, default: false },
});
const emit = defineEmits(['alterado']);

const acao = ref<boolean | null>(null);
const justificativa = ref('');
const erro = ref('');
const gravando = ref(false);
const idCampo = computed(() => `motivo-urgencia-${props.solicitacaoId}`);

function abrir(urgente: boolean): void {
  acao.value = urgente;
  justificativa.value = '';
  erro.value = '';
}

function fechar(): void {
  if (!gravando.value) acao.value = null;
}

async function confirmar(): Promise<void> {
  if (acao.value === null || gravando.value) return;
  erro.value = validarMotivo(justificativa.value);
  if (erro.value) return;
  gravando.value = true;
  try {
    await alterarUrgencia(props.solicitacaoId, acao.value, justificativa.value);
    acao.value = null;
    emit('alterado');
  } catch (e) {
    erro.value = mensagemErro(e, 'Não foi possível alterar a urgência.');
  } finally {
    gravando.value = false;
  }
}
</script>
