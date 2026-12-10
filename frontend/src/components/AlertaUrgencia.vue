<!--
  Alerta de urgência de uma fila: quantas urgentes aguardam (na fila toda, sem filtros).
  Props: `alerta` (da API) e `onde` (ex.: "na Macroscopia").
-->
<template>
  <div
    v-if="texto"
    class="flex items-center gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-900"
    role="alert"
  >
    <ExclamationTriangleIcon class="h-5 w-5 shrink-0 text-red-600" aria-hidden="true" />
    <p class="font-medium">{{ texto }}</p>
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
});
const texto = computed(() => textoAlerta(props.alerta, props.onde));
</script>
