<!--
  "Distribuir igualmente" (Macroscopia): divide os exames pendentes que ainda não estão com um
  profissional da macro (residente ou técnico) entre os escolhidos. Cada exame (urgentes e mais antigos primeiro) vai para quem estiver
  com menos pendentes na fase, então quem já tem mais recebe menos. Quem já tem responsável da fase
  não muda de mão. A tabela é a prévia calculada pelo servidor; nada é gravado até confirmar.
-->
<template>
  <Button variant="default" @click="abrir">Distribuir igualmente</Button>

  <Modal :show="aberto" largura="lg" @close="aberto = false">
    <template #header>Distribuir igualmente</template>
    <div class="space-y-4 text-sm">
      <p class="text-gray-600">
        Os exames pendentes sem responsável são divididos entre as pessoas marcadas. Quem já tem mais
        exames na fila recebe menos, para todos ficarem com a mesma quantidade.
      </p>

      <table class="w-full">
        <thead>
          <tr class="border-b border-gray-200 text-left text-xs font-medium text-gray-500">
            <th class="py-2 pr-3 font-medium">Profissional</th>
            <th class="py-2 pr-3 text-right font-medium">Já tem</th>
            <th class="py-2 pr-3 text-right font-medium">Recebe</th>
            <th class="py-2 text-right font-medium">Fica com</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in profissionais" :key="p.login" class="border-b border-gray-100 last:border-0">
            <td class="py-2 pr-3">
              <label class="flex items-center gap-2.5">
                <input v-model="escolhidos" type="checkbox" :value="p.login" class="h-4 w-4 accent-blue-800" @change="prever" />
                <span :class="escolhidos.includes(p.login) ? 'text-gray-900' : 'text-gray-400'">{{ formatarNome(p.nome) }}</span>
              </label>
            </td>
            <template v-if="linha(p.login)">
              <td class="py-2 pr-3 text-right tabular-nums text-gray-600">{{ linha(p.login)!.pendentes - linha(p.login)!.recebidos }}</td>
              <td class="py-2 pr-3 text-right tabular-nums font-medium text-gray-900">{{ linha(p.login)!.recebidos ? `+${linha(p.login)!.recebidos}` : '0' }}</td>
              <td class="py-2 text-right tabular-nums text-gray-900">{{ linha(p.login)!.pendentes }}</td>
            </template>
            <td v-else colspan="3" class="py-2 text-right text-gray-400">fora da divisão</td>
          </tr>
        </tbody>
      </table>

      <p v-if="previa && previa.distribuidos === 0 && !erro" class="rounded-md bg-gray-50 px-3 py-2 text-gray-600">
        Nenhum exame pendente sem responsável.
      </p>
      <p v-if="erro" class="rounded-md bg-red-50 px-3 py-2 text-red-700" role="alert">{{ erro }}</p>
    </div>
    <template #footer>
      <Button variant="default" @click="aberto = false">Voltar</Button>
      <Button variant="primary" :loading="gravando" :disabled="!previa?.distribuidos || !escolhidos.length" @click="confirmar">
        {{ previa?.distribuidos ? `Distribuir ${previa.distribuidos} ${previa.distribuidos === 1 ? 'exame' : 'exames'}` : 'Distribuir' }}
      </Button>
    </template>
  </Modal>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import Button from './Button.vue';
import Modal from './Modal.vue';
import type { Profissional, ResultadoDistribuicao } from '../services/fases';
import { distribuirIgualmente } from '../services/fases';
import { formatarNome, mensagemErro } from '../services/solicitacoes';

const props = defineProps<{ etapa: string; profissionais: Profissional[] }>();
const emit = defineEmits<{ distribuido: [resultado: ResultadoDistribuicao] }>();

const aberto = ref(false);
const escolhidos = ref<string[]>([]);
const previa = ref<ResultadoDistribuicao | null>(null);
const erro = ref('');
const gravando = ref(false);
let consulta = 0;

const linha = (login: string) => previa.value?.por_responsavel.find((r) => r.login === login) ?? null;

async function prever(): Promise<void> {
  const atual = ++consulta;
  erro.value = '';
  if (!escolhidos.value.length) {
    previa.value = null;
    erro.value = 'Marque pelo menos uma pessoa.';
    return;
  }
  try {
    const r = await distribuirIgualmente(props.etapa, escolhidos.value, true);
    if (atual === consulta) previa.value = r;
  } catch (e) {
    if (atual === consulta) erro.value = mensagemErro(e, 'Não foi possível calcular a divisão.');
  }
}

function abrir(): void {
  escolhidos.value = props.profissionais.map((p) => p.login);
  previa.value = null;
  aberto.value = true;
  prever();
}

async function confirmar(): Promise<void> {
  if (gravando.value) return;
  gravando.value = true;
  erro.value = '';
  try {
    const r = await distribuirIgualmente(props.etapa, escolhidos.value);
    aberto.value = false;
    emit('distribuido', r);
  } catch (e) {
    erro.value = mensagemErro(e, 'Não foi possível distribuir os exames.');
  } finally {
    gravando.value = false;
  }
}
</script>
