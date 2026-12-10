<!--
  Lâminas do Processamento Técnico do HP (reunião de 18/11).

  - Os cassetes vêm da macro (o técnico não digita quantos são).
  - Cada cassete já vem com uma lâmina em HE.
  - A coloração especial é decidida aqui: "Gerar nova lâmina" acrescenta outra lâmina ao cassete,
    com a coloração escolhida (Giemsa, PAS...).
  - Cada lâmina tem ID próprio (A-1, A-2...), pensando na futura etiqueta de lâmina.

  Props: `modelValue` (lâminas), `cassetes` (da macro), `coloracoes` (todas, com o HE) e `disabled`.
-->
<template>
  <div class="space-y-3">
    <p v-if="!cassetes.length" class="rounded-md border border-dashed border-gray-300 p-3 text-gray-500">
      A macroscopia ainda não registrou cassetes para esta solicitação.
    </p>

    <ul v-else class="divide-y divide-gray-100 rounded-md border border-gray-200">
      <li
        v-for="c in cassetes"
        :key="c.identificacao"
        class="grid grid-cols-[2.25rem_1fr] gap-x-3 gap-y-2 px-3 py-2.5 lg:grid-cols-[2.25rem_minmax(0,14rem)_1fr_auto] lg:items-center"
      >
        <span class="flex h-9 w-9 items-center justify-center rounded-md bg-blue-800 font-mono text-sm font-semibold text-white">{{ c.identificacao }}</span>
        <p class="min-w-0 text-sm leading-snug">
          <span class="block truncate text-gray-900">{{ c.descricao || 'Sem descrição' }}</span>
          <span class="text-xs text-gray-500">Amostra {{ c.amostra_aghu }} · {{ fraseFragmentos(c) }}</span>
        </p>
        <div class="col-start-2 flex flex-wrap gap-1.5 lg:col-start-auto" :aria-label="`Lâminas do cassete ${c.identificacao}`">
          <span
            v-for="l in doCassete(c.identificacao)"
            :key="l.identificacao"
            class="inline-flex items-center gap-1.5 rounded border px-2 py-1 text-xs"
            :class="l.coloracao === COLORACAO_PADRAO ? 'border-blue-200 bg-blue-50 text-blue-900' : 'border-gray-300 bg-white text-gray-800'"
          >
            <span class="font-mono font-semibold">{{ l.identificacao }}</span>
            <span>{{ nomeCurto(l.coloracao) }}</span>
            <button
              v-if="!disabled"
              type="button"
              class="text-gray-500 hover:text-red-700"
              :aria-label="`Remover a lâmina ${l.identificacao}`"
              @click="remover(l)"
            >×</button>
          </span>
          <span v-if="!doCassete(c.identificacao).length" class="text-xs text-amber-800">Sem lâmina</span>
        </div>
        <div v-if="!disabled" class="col-start-2 flex items-center gap-1.5 lg:col-start-auto">
          <select
            :value="escolha[c.identificacao] ?? COLORACAO_PADRAO"
            :aria-label="`Coloração da nova lâmina do cassete ${c.identificacao}`"
            class="w-40 rounded-md border border-gray-300 bg-white px-2 py-1.5 text-sm"
            @change="escolha[c.identificacao] = ($event.target as HTMLSelectElement).value"
          >
            <option v-for="col in coloracoes" :key="col.codigo" :value="col.codigo">{{ nomeCurto(col.codigo) }}</option>
          </select>
          <button
            type="button"
            class="whitespace-nowrap rounded-md px-2 py-1.5 text-sm font-medium text-blue-800 hover:bg-blue-50"
            @click="gerar(c.identificacao)"
          >Gerar nova lâmina</button>
        </div>
      </li>
    </ul>

    <div v-if="erros.length" class="rounded-md border border-amber-300 bg-amber-50 p-3 text-amber-900" role="alert">
      <p v-for="e in erros" :key="e">{{ e }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive } from 'vue';
import type { PropType } from 'vue';
import { fraseFragmentos, type Cassete, type Coloracao } from '../services/cassetes';
import { COLORACAO_PADRAO, normalizarLaminas, numerar, validarLaminas, type Lamina } from '../services/laminas';

const props = defineProps({
  modelValue: { type: Array as PropType<Lamina[] | null>, default: null },
  cassetes: { type: Array as PropType<Cassete[]>, default: () => [] },
  coloracoes: { type: Array as PropType<Coloracao[]>, default: () => [] },
  disabled: { type: Boolean, default: false },
});
const emit = defineEmits<{ (e: 'update:modelValue', lista: Lamina[]): void }>();

const lista = computed(() => normalizarLaminas(props.modelValue ?? []));
const erros = computed(() => (props.cassetes.length ? validarLaminas(props.cassetes, lista.value) : []));
const doCassete = (letra: string) => lista.value.filter((l) => l.cassete === letra);

/** Coloração escolhida para a próxima lâmina de cada cassete (começa no HE). */
const escolha = reactive<Record<string, string>>({});
const nomes = computed(() => new Map(props.coloracoes.map((c) => [c.codigo, c.nome])));
/** "Hematoxilina-eosina (HE)" vira "HE" no chip; as demais ficam pelo nome. */
const nomeCurto = (codigo: string) => (codigo === COLORACAO_PADRAO ? 'HE' : nomes.value.get(codigo) ?? codigo);

function gerar(cassete: string): void {
  emit('update:modelValue', numerar([...lista.value, { cassete, coloracao: escolha[cassete] || COLORACAO_PADRAO }]));
}
function remover(lamina: Lamina): void {
  emit('update:modelValue', numerar(lista.value.filter((l) => l.identificacao !== lamina.identificacao)));
}
</script>
