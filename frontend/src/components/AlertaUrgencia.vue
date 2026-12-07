<!--
  Alerta de urgência de uma fila: quantas urgentes aguardam (na fila toda, sem filtros) e a solicitação
  mais antiga entre elas. Em ambiente de demonstração, avisa que os dados são fictícios.
  Props: `alerta` (da API), `onde` (ex.: "na Macroscopia") e `demonstracao`.
-->
<template>
  <div
    v-if="texto"
    class="flex flex-wrap items-start gap-3 rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-900"
    role="alert"
  >
    <ExclamationTriangleIcon class="h-5 w-5 shrink-0 text-red-600" aria-hidden="true" />
    <div class="min-w-0 flex-1">
      <p class="font-semibold">{{ texto }}</p>
      <p class="text-xs text-red-800">Ficam no topo da lista; dentro de cada prioridade, a solicitação mais antiga vem primeiro.</p>
    </div>
    <span v-if="demonstracao" class="rounded bg-amber-200 px-2 py-0.5 text-xs font-semibold text-amber-900">
      Demonstração · dados fictícios
    </span>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { PropType } from 'vue';
import { ExclamationTriangleIcon } from '@heroicons/vue/24/outline';
import type { AlertaUrgencia } from '../services/urgencia';
import { textoAlerta } from '../services/urgencia';

const props = defineProps({
  alerta: { type: Object as PropType<AlertaUrgencia | null>, default: null },
  onde: { type: String, required: true },
  demonstracao: { type: Boolean, default: false },
});
const texto = computed(() => textoAlerta(props.alerta, props.onde));
</script>
