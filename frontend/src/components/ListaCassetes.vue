<!--
  Lista de cassetes da Macroscopia, agrupados por amostra (B1, B2...).

  Props: `modelValue` (lista de cassetes), `amostras` (do AGHU) e `disabled`.
  Eventos: `update:modelValue` e `gerar-laudo` (texto consolidado, para o campo do laudo).
  As regras vêm de services/cassetes.ts (espelho do backend); aqui só se avisa, o backend decide.
-->
<template>
  <div class="space-y-3">
    <p v-if="!lista.length" class="rounded border border-dashed border-gray-300 p-3 text-gray-500">
      Nenhum cassete registrado. Escolha a amostra e clique em "Adicionar cassete".
    </p>

    <div v-else class="overflow-x-auto">
      <table class="w-full text-left">
        <thead class="text-xs uppercase text-gray-500">
          <tr>
            <th class="w-24 pb-1 pr-2">Cassete</th>
            <th class="pb-1 pr-2">Descrição</th>
            <th class="w-44 pb-1 pr-2">Fragmentos</th>
            <th class="w-12 pb-1"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(c, i) in lista" :key="i" class="align-top">
            <td class="py-1 pr-2">
              <input
                :value="c.identificacao"
                :disabled="disabled"
                maxlength="5"
                aria-label="Identificação do cassete"
                class="w-full rounded border border-gray-300 p-2 font-mono uppercase disabled:bg-gray-100"
                @input="alterar(i, { identificacao: valorDe($event).toUpperCase() })"
              />
            </td>
            <td class="py-1 pr-2">
              <input
                :value="c.descricao"
                :disabled="disabled"
                aria-label="Descrição do cassete"
                class="w-full rounded border border-gray-300 p-2 disabled:bg-gray-100"
                @input="alterar(i, { descricao: valorDe($event) })"
              />
            </td>
            <td class="py-1 pr-2">
              <div class="flex items-center gap-2">
                <input
                  :value="c.fragmentos ?? ''"
                  :disabled="disabled || c.fragmentos_varios"
                  type="number"
                  min="1"
                  aria-label="Quantidade de fragmentos"
                  class="w-20 rounded border border-gray-300 p-2 disabled:bg-gray-100"
                  @input="alterar(i, { fragmentos: numeroDe($event) })"
                />
                <label class="flex items-center gap-1 whitespace-nowrap">
                  <input
                    type="checkbox"
                    :checked="c.fragmentos_varios"
                    :disabled="disabled"
                    @change="alterar(i, { fragmentos_varios: marcadoEm($event), fragmentos: null })"
                  />
                  vários
                </label>
              </div>
            </td>
            <td class="py-1">
              <Button v-if="!disabled" variant="default" @click="remover(i)">Remover</Button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="lista.length && erros.length" class="rounded border border-amber-300 bg-amber-50 p-3 text-amber-900" role="alert">
      <p class="font-medium">Ajuste os cassetes para poder concluir:</p>
      <ul class="ml-5 list-disc">
        <li v-for="e in erros" :key="e">{{ e }}</li>
      </ul>
    </div>

    <div v-if="!disabled" class="flex flex-wrap items-center gap-2">
      <select v-model="escolhida" class="rounded border border-gray-300 p-2" aria-label="Amostra do novo cassete">
        <option v-for="a in amostrasCodigo" :key="a.codigo" :value="a.codigo">
          {{ a.codigo }} · {{ a.descricao || `Amostra ${a.amostra_aghu}` }}
        </option>
      </select>
      <Button variant="info" :disabled="!amostrasCodigo.length" @click="adicionar">Adicionar cassete</Button>
      <Button variant="default" :disabled="!lista.length" @click="emit('gerar-laudo', montarLaudo(amostrasCodigo, lista))">
        Gerar laudo a partir dos cassetes
      </Button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { PropType } from 'vue';
import Button from './Button.vue';
import {
  amostrasComCodigo, mensagemDoErro, montarLaudo, proximaIdentificacao, validarCassetes,
  type AmostraAghu, type Cassete,
} from '../services/cassetes';

const props = defineProps({
  modelValue: { type: Array as PropType<Cassete[] | null>, default: null },
  amostras: { type: Array as PropType<AmostraAghu[]>, default: () => [] },
  disabled: { type: Boolean, default: false },
});
const emit = defineEmits<{
  (e: 'update:modelValue', lista: Cassete[]): void;
  (e: 'gerar-laudo', texto: string): void;
}>();

const lista = computed<Cassete[]>(() => props.modelValue ?? []);
const amostrasCodigo = computed(() => amostrasComCodigo(props.amostras));
const erros = computed(() => validarCassetes(amostrasCodigo.value, lista.value).map(mensagemDoErro));

const escolhida = ref('');
watch(
  amostrasCodigo,
  (codigos) => { if (!codigos.some((a) => a.codigo === escolhida.value)) escolhida.value = codigos[0]?.codigo ?? ''; },
  { immediate: true },
);

const valorDe = (e: Event): string => (e.target as HTMLInputElement).value;
const marcadoEm = (e: Event): boolean => (e.target as HTMLInputElement).checked;
const numeroDe = (e: Event): number | null => {
  const v = valorDe(e).trim();
  return v === '' ? null : Number(v);
};

function emitir(nova: Cassete[]): void {
  emit('update:modelValue', nova);
}
function alterar(indice: number, parte: Partial<Cassete>): void {
  emitir(lista.value.map((c, i) => (i === indice ? { ...c, ...parte } : c)));
}
function remover(indice: number): void {
  emitir(lista.value.filter((_, i) => i !== indice));
}
function adicionar(): void {
  emitir([
    ...lista.value,
    { identificacao: proximaIdentificacao(lista.value, escolhida.value), descricao: '', fragmentos: null, fragmentos_varios: false },
  ]);
}
</script>