<!--
  Solicitações de Exames (MVP): abas "Não retirados", "Localizar exame", "Retirados" e "Arquivados".

  - Não retirados: urgentes no topo; dentro de cada prioridade, da data da solicitação mais antiga para a
    mais recente (pedido no AGHU ou, sem ele, a abertura no SAP). Alerta com as urgentes que aguardam.
    Recepção e Preceptoria marcam (ou retiram) a urgência à mão, com justificativa auditada.
  - Retirados: da retirada mais recente para a mais antiga.
  - Só a Recepção marca (ou desfaz) a retirada, sempre com confirmação; o backend registra e audita.
  - A Recepção abre no SAP uma solicitação recebida no AGHU: digita o número, faz a conferência (paciente,
    exame, origem, amostras com ID e as datas do AGHU), marca os itens conferidos e só então aceita.
    Com pendência (ex.: tipos conflitantes), não abre.
  - Marco de abertura aprovado: o aceite no SAP. O código interno é gerado nesse momento, uma única vez,
    e aparece em seguida. Pedido e recebimento no AGHU são datas diferentes e aparecem à parte.
  A aba vem de `route.meta.situacao`.
-->
<template>
  <div class="space-y-5">
    <!-- Abas -->
    <nav class="flex gap-1 border-b border-gray-200" aria-label="Abas de solicitações">
      <router-link
        v-for="aba in ABAS"
        :key="aba.rota"
        :to="aba.rota"
        class="-mb-px border-b-2 px-4 py-2 text-sm font-medium"
        :class="aba.situacao === situacao ? 'border-paper-primary text-paper-primary' : 'border-transparent text-gray-500 hover:text-gray-700'"
      >
        {{ aba.rotulo }}
      </router-link>
    </nav>

      <div v-if="auth.role === 'RECEPCAO' && situacao === 'NAO_RETIRADO'" class="flex justify-end">
        <Button v-if="auth.role === 'RECEPCAO' && situacao === 'NAO_RETIRADO'" variant="primary" @click="abrirModalAghu">
          Abrir solicitação do AGHU
        </Button>
      </div>

      <!-- Filtros -->
      <div class="grid grid-cols-1 gap-3 rounded-lg border border-gray-200 bg-white p-4 md:grid-cols-12">
        <input
          v-model="filtros.busca"
          class="rounded-md border bg-white px-3 py-2 text-sm md:col-span-4"
          aria-label="Buscar solicitação ou amostra"
          :placeholder="situacao === 'TODAS' ? 'Prontuário ou código do exame ou da amostra' : 'Prontuário, código AGHU ou código interno'"
          @keyup.enter="pesquisar(1)"
        />
        <select v-model="filtros.tipo_exame" class="rounded-md border bg-white px-3 py-2 text-sm md:col-span-3" aria-label="Tipo de exame">
          <option value="">Todos os tipos de exame</option>
          <option v-for="t in TIPOS_EXAME" :key="t.valor" :value="t.valor">{{ t.rotulo }}</option>
        </select>
        <div class="flex items-center gap-2 text-sm text-gray-600 md:col-span-4">
          <span class="shrink-0">{{ situacao === 'RETIRADO' ? 'Retirado entre' : situacao === 'ARQUIVADO' ? 'Atualizado entre' : 'Aberto no SAP entre' }}</span>
          <input v-model="filtros.de" type="date" class="min-w-0 flex-1 rounded-md border bg-white px-3 py-2 text-sm" aria-label="Data inicial" />
          <span class="shrink-0">e</span>
          <input v-model="filtros.ate" type="date" class="min-w-0 flex-1 rounded-md border bg-white px-3 py-2 text-sm" aria-label="Data final" />
        </div>
        <div class="flex gap-2 md:col-span-1">
          <Button variant="primary" :loading="carregando" @click="pesquisar(1)">Buscar</Button>
        </div>
        <template v-if="situacao === 'TODAS'">
          <select v-model="filtros.etapa" class="rounded-md border bg-white px-3 py-2 text-sm md:col-span-3" aria-label="Etapa">
            <option value="">Todas as etapas</option>
            <option v-for="(rotulo, codigo) in ETAPAS" :key="codigo" :value="codigo">{{ rotulo }}</option>
          </select>
          <select v-model="filtros.status" class="rounded-md border bg-white px-3 py-2 text-sm md:col-span-3" aria-label="Status">
            <option value="">Todos os status</option>
            <option v-for="(rotulo, codigo) in STATUS" :key="codigo" :value="codigo">{{ rotulo }}</option>
          </select>
        </template>
        <div class="md:col-span-12">
          <button class="text-sm text-paper-primary hover:underline" @click="limpar">Limpar filtros</button>
        </div>
      </div>

      <AlertaUrgencia v-if="situacao === 'NAO_RETIRADO'" :alerta="alerta" onde="retirada na recepção" />

      <p v-if="erro" class="rounded bg-red-50 p-3 text-sm text-red-700" role="alert">{{ erro }}</p>
      <p v-if="aviso" class="rounded bg-green-50 p-3 text-sm text-green-800" role="status">{{ aviso }}</p>

      <!-- Lista -->
      <div class="w-full overflow-x-auto rounded-lg border border-gray-200 bg-white">
        <table class="w-full text-left">
          <thead>
            <tr class="border-b border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500">
              <th class="px-4 py-2.5">Exame</th>
              <th class="px-4 py-2.5">Paciente</th>
              <th class="px-4 py-2.5">Amostras</th>
              <th class="px-4 py-2.5">{{ situacao === 'RETIRADO' ? 'Retirado em' : situacao === 'ARQUIVADO' ? 'Arquivado em' : 'Aberto no SAP em' }}</th>
              <th v-if="situacao === 'TODAS'" class="px-4 py-2.5">Retirada e responsável</th>
              <th v-if="situacao === 'RETIRADO' || situacao === 'TODAS'" class="px-4 py-2.5">Fase atual</th>
              <th v-if="estacaoAutenticada" class="px-4 py-2.5"><span class="sr-only">Ações</span></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100">
            <tr v-if="carregando"><td :colspan="colunas" class="px-3 py-4 text-center text-sm text-gray-500">Carregando...</td></tr>
            <tr v-else-if="!itens.length"><td :colspan="colunas" class="px-3 py-6 text-center text-sm text-gray-500">Nenhuma solicitação encontrada.</td></tr>
            <tr
              v-for="s in itens"
              v-else
              :key="s.id"
              class="align-top text-sm text-gray-700"
              :class="s.urgente && situacao === 'NAO_RETIRADO' ? 'linha-urgente hover:bg-gray-50' : 'hover:bg-gray-50'"
            >
              <td class="px-4 py-3">
                <span class="flex flex-wrap items-center gap-2">
                  <span class="whitespace-nowrap font-mono font-semibold text-gray-900">{{ s.identificador_interno }}</span>
                  <span v-if="s.urgente" class="selo-urgente" :title="origemDaUrgencia(s.urgencia_origem, s.urgencia_motivo)">Urgente</span>
                  <span v-if="s.devolvida" class="etiqueta border-amber-300 bg-amber-50 text-amber-900">Devolvida para correção</span>
                </span>
                <span class="block whitespace-nowrap text-xs text-gray-500">{{ s.tipo_exame }}, AGHU <span class="font-mono">{{ s.solicitacao_aghu }}</span></span>
                <UrgenciaSolicitacao
                  v-if="situacao === 'NAO_RETIRADO' && podeMarcarUrgencia"
                  class="mt-1 block"
                  compacto
                  :solicitacao-id="s.id"
                  :identificador="s.identificador_interno"
                  :urgente="s.urgente"
                  :origem="s.urgencia_origem ?? null"
                  :motivo="s.urgencia_motivo ?? null"
                  :pode-marcar="!s.urgente"
                  :pode-retirar="s.urgente && s.urgencia_origem === 'MANUAL'"
                  @alterado="urgenciaAlterada(s)"
                />
              </td>
              <td class="min-w-[11rem] px-4 py-3">
                <span class="block text-gray-900">{{ formatarNome(s.paciente_nome) }}</span>
                <span class="block text-xs text-gray-500">Prontuário <span class="font-mono">{{ s.prontuario_aghu || '—' }}</span></span>
              </td>
              <td class="min-w-[12rem] max-w-[20rem] px-4 py-3">
                <ListaAmostras :amostras="s.amostras ?? []" :quantidade="s.qtd_amostras" />
              </td>
              <td class="whitespace-nowrap px-4 py-3">
                {{ formatarDataHora(situacao === 'RETIRADO' ? s.retirado_em : situacao === 'ARQUIVADO' ? s.atualizado_em : s.criado_em) }}
                <span v-if="situacao === 'RETIRADO' && s.retirado_por" class="block text-xs text-gray-500">por {{ nomeDe(s.retirado_por) }}</span>
                <template v-if="situacao === 'NAO_RETIRADO'">
                  <span class="block text-xs text-gray-500">Pedido no AGHU {{ formatarDataAghu(s.pedido_aghu_em, '— (vale a abertura no SAP)') }}</span>
                  <span class="block text-xs text-gray-500">Recebido no AGHU {{ formatarDataAghu(s.recebido_aghu_em, '—') }}</span>
                </template>
              </td>
              <td v-if="situacao === 'TODAS'" class="px-4 py-3">Retirado por {{ nomeDe(s.retirado_por) || '—' }}<span class="block text-xs text-gray-500">Responsável: {{ nomeDe(s.responsavel) || 'sem atribuição registrada' }}</span></td>
              <td v-if="situacao === 'RETIRADO' || situacao === 'TODAS'" class="px-4 py-3">
                {{ rotuloEtapa(s.etapa_atual) }}
                <span v-if="situacao === 'TODAS'" class="block text-xs text-gray-500">{{ STATUS[s.status] ?? s.status }}</span>
              </td>
              <td v-if="estacaoAutenticada" class="px-4 py-3">
                <!-- Largura fixa: os botões ficam do mesmo tamanho em todas as linhas -->
                <div class="ml-auto flex w-48 flex-col gap-2">
                <Button v-if="situacao === 'NAO_RETIRADO' && !s.devolvida" variant="primary" class="w-full" @click="pedirConfirmacao(s, 'retirar')">Confirmar retirada</Button>
                <Button v-if="situacao === 'RETIRADO' && s.etapa_atual !== 'RECEPCAO'" variant="default" class="w-full" @click="pedirConfirmacao(s, 'desfazer')">Desfazer retirada</Button>
                <Button v-if="situacao !== 'ARQUIVADO'" :variant="s.devolvida ? 'primary' : 'default'" class="w-full" @click="abrirHistorico(s)">Ocorrências e histórico</Button>
                <Button v-else variant="default" class="w-full" @click="abrirArquivo(s.id)">Histórico e laudos</Button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex items-center justify-between text-sm text-gray-600">
        <span>{{ total }} {{ total === 1 ? 'solicitação' : 'solicitações' }}, página {{ pagina }} de {{ totalPaginas }}</span>
        <div class="flex gap-2">
          <Button variant="default" :disabled="pagina <= 1 || carregando" @click="pesquisar(pagina - 1)">Anterior</Button>
          <Button variant="default" :disabled="pagina >= totalPaginas || carregando" @click="pesquisar(pagina + 1)">Próxima</Button>
        </div>
      </div>

    <Modal :show="historicoId !== null" largura="xl" @close="fecharHistorico">
      <template #header>
        <span v-if="exameHistorico" class="font-mono">{{ exameHistorico.identificador_interno }}</span>
        <span v-if="exameHistorico" class="ml-2 font-normal text-gray-600">{{ formatarNome(exameHistorico.paciente_nome) }}</span>
      </template>
      <p v-if="erroMaterial" class="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{{ erroMaterial }}</p>
      <div v-if="amostras.length" class="mb-4 rounded-md border border-gray-200 text-sm">
        <ul class="divide-y divide-gray-100">
          <li v-for="a in amostras" :key="String(a.amostra_aghu)" class="flex gap-3 px-3 py-2">
            <span class="font-mono font-semibold text-gray-900">{{ a.id_aghu ?? a.amostra_aghu }}</span>
            <span class="text-gray-800">{{ a.descricao || 'Sem descrição no AGHU' }}</span>
          </li>
        </ul>
      </div>
      <ul v-if="cassetes.length" class="mb-4 text-sm text-gray-700" aria-label="Cassetes da macroscopia">
        <li v-for="(c, i) in cassetes" :key="i">
          Cassete {{ c.identificacao || 'sem identificação' }}<template v-if="c.amostra_aghu"> (amostra {{ c.amostra_aghu }})</template>: {{ c.descricao }}
        </li>
      </ul>
      <OcorrenciasExame
        v-if="historicoId && exameHistorico"
        :solicitacao-id="historicoId"
        :identificador="exameHistorico.identificador_interno"
        :paciente-nome="exameHistorico.paciente_nome"
        :numero-aghu="exameHistorico.solicitacao_aghu"
        :urgente="exameHistorico.urgente"
        :urgencia-origem="exameHistorico.urgencia_origem ?? null"
        :urgencia-motivo="exameHistorico.urgencia_motivo ?? null"
        @alterado="ocorrenciaRegistrada"
      />
      <template #footer>
        <Button variant="default" @click="fecharHistorico">Fechar</Button>
        <Button v-if="historicoId" variant="primary" @click="router.push({ name: 'Exame', params: { id: historicoId } })">Abrir exame</Button>
      </template>
    </Modal>
    <!-- Abrir solicitação do AGHU (Recepção) -->
    <Modal :show="modalAghu" largura="xl" @close="fecharModalAghu">
      <template #header>{{ aberta ? 'Solicitação aberta no SAP' : 'Abrir solicitação do AGHU' }}</template>

      <!-- Resultado do aceite: o código interno gerado (uma única vez) -->
      <div v-if="aberta" class="space-y-4 text-sm" role="status">
        <div class="rounded border border-green-200 bg-green-50 p-4">
          <p class="text-gray-600">Código interno gerado para a solicitação AGHU <span class="font-mono">{{ aberta.solicitacao_aghu }}</span>:</p>
          <p class="mt-1 font-mono text-2xl font-bold text-green-800">{{ aberta.identificador_interno }}</p>
          <p class="mt-1 text-xs text-gray-600">Gerado uma única vez, no aceite. Use este código nas etiquetas; ele não muda depois.</p>
        </div>
        <dl class="grid grid-cols-1 gap-2 md:grid-cols-3">
          <div v-for="d in datasDaEntrada(aberta)" :key="d.rotulo" class="rounded border border-gray-200 p-2">
            <dt class="text-xs text-gray-500">{{ d.rotulo }}</dt>
            <dd class="font-medium">{{ d.valor }}</dd>
          </div>
        </dl>
        <div>
          <p class="mb-1 font-semibold text-gray-700">Amostras ({{ aberta.amostras.length }})</p>
          <ul class="ml-5 list-disc">
            <li v-for="a in aberta.amostras" :key="String(a.amostra_aghu)">
              <span class="font-mono">{{ a.identificador || a.amostra_aghu }}</span>
              <span v-if="a.descricao" class="text-gray-600"> — {{ a.descricao }}</span>
            </li>
          </ul>
        </div>
      </div>

      <div v-else class="space-y-4 text-sm">
        <form class="flex gap-2" @submit.prevent="consultarAghu">
          <input
            v-model="numeroAghu"
            class="min-w-0 flex-1 rounded-md border bg-white px-3 py-2 font-mono"
            inputmode="numeric"
            placeholder="Número da solicitação no AGHU"
            aria-label="Número da solicitação no AGHU"
          />
          <Button variant="default" type="submit" :loading="consultando">Consultar</Button>
        </form>

        <p v-if="erroAghu" class="rounded bg-red-50 p-3 text-red-700" role="alert">{{ erroAghu }}</p>

        <template v-if="previa">
          <div class="grid grid-cols-2 gap-x-4 gap-y-1 rounded border border-gray-200 bg-gray-50 p-3 md:grid-cols-3">
            <p><span class="text-gray-500">Solicitação AGHU:</span> <span class="font-mono">{{ previa.solicitacao_aghu }}</span></p>
            <p>
              <span class="text-gray-500">Exame:</span>
              <strong>{{ previa.tipo_exame || (previa.tipos_exame.length ? previa.tipos_exame.join(' + ') : '—') }}</strong>
              <span v-if="previa.urgente" class="selo-urgente ml-1">Urgente</span>
            </p>
            <p><span class="text-gray-500">Origem:</span> {{ previa.origem || '—' }}</p>
            <p><span class="text-gray-500">Unidade:</span> {{ previa.unidade || '—' }}</p>
            <p><span class="text-gray-500">Especialidade:</span> {{ previa.especialidade || '—' }}</p>
            <p><span class="text-gray-500">Status no AGHU:</span> {{ previa.status_descricao || previa.status_aghu || '—' }}</p>
            <p><span class="text-gray-500">Paciente:</span> {{ previa.paciente_nome }}</p>
            <p><span class="text-gray-500">Prontuário:</span> <span class="font-mono">{{ previa.prontuario_aghu || '—' }}</span></p>
          </div>

          <!-- As três datas da entrada, sempre separadas -->
          <dl class="grid grid-cols-1 gap-2 md:grid-cols-3">
            <div v-for="d in datasDaEntrada({ pedido_aghu_em: previa.data_solicitacao, recebido_aghu_em: previa.data_recebimento })" :key="d.rotulo" class="rounded border border-gray-200 p-2">
              <dt class="text-xs text-gray-500">{{ d.rotulo }}</dt>
              <dd class="font-medium">{{ d.valor }}</dd>
            </div>
          </dl>

          <div v-if="previa.pendencias.length" class="rounded border border-red-200 bg-red-50 p-3 text-red-800" role="alert">
            <p class="font-semibold">Esta solicitação não pode ser aberta no SAP:</p>
            <ul class="ml-5 list-disc">
              <li v-for="p in previa.pendencias" :key="p">{{ textoPendencia(p) }}</li>
            </ul>
            <p class="mt-1 text-xs">Acione a TI para conferir a solicitação no AGHU.</p>
          </div>
          <p v-else-if="previa.solicitacao_existente" class="rounded bg-amber-50 p-3 text-amber-800">
            Já aberta no SAP como <strong class="font-mono">{{ previa.solicitacao_existente }}</strong>.
          </p>

          <div>
            <p class="mb-1 font-semibold text-gray-700">
              Amostras destinadas à Anatomia ({{ previa.amostras.length }})
              <span v-if="previa.amostras_canceladas" class="font-normal text-gray-500">
                · {{ previa.amostras_canceladas }} cancelada(s) no AGHU, fora da abertura
              </span>
            </p>
            <div class="overflow-x-auto rounded border border-gray-200">
              <table class="w-full text-left">
                <thead>
                  <tr class="bg-gray-50 text-xs font-medium text-gray-500">
                    <th class="px-2 py-1">ID</th>
                    <th class="px-2 py-1">Código</th>
                    <th class="px-2 py-1">Exame</th>
                    <th class="px-2 py-1">Descrição do material</th>
                    <th class="px-2 py-1">Status</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100">
                  <tr v-if="!previa.amostras.length"><td colspan="5" class="px-2 py-2 text-center text-gray-500">Nenhuma amostra vigente.</td></tr>
                  <tr v-for="a in previa.amostras" :key="a.id_amostra || String(a.amostra_aghu)">
                    <td class="px-2 py-1 font-mono whitespace-nowrap">{{ a.id_amostra || a.amostra_aghu }}</td>
                    <td class="px-2 py-1 font-mono">{{ a.codigo_exame || '—' }}<span v-if="a.tipo_exame" class="text-gray-500"> ({{ a.tipo_exame }})</span></td>
                    <td class="px-2 py-1">{{ a.nome_exame || '—' }}</td>
                    <td class="px-2 py-1">{{ a.descricao || 'Sem descrição no AGHU' }}</td>
                    <td class="px-2 py-1">{{ a.status_descricao || a.status || '—' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
          <!-- Conferência antes do aceite -->
          <fieldset v-if="podeAbrir(previa)" class="space-y-2 rounded border border-amber-200 bg-amber-50 p-3">
            <legend class="px-1 font-semibold text-gray-700">Conferência antes do aceite</legend>
            <label v-for="item in ITENS_CONFERENCIA" :key="item.chave" class="flex items-start gap-2">
              <input v-model="conferidos[item.chave]" type="checkbox" class="mt-0.5" />
              <span>{{ item.texto }}</span>
            </label>
            <p class="text-xs text-gray-600">
              Ao aceitar, o SAP registra a <strong>abertura</strong> (marco de abertura) com seu usuário, data e hora e gera o
              código interno <span class="font-mono">{{ padraoCodigoInterno(previa.tipo_exame) }}</span> uma única vez.
            </p>
          </fieldset>
          <p class="text-xs text-gray-500">Os dados vêm do AGHU e não podem ser editados no SAP.</p>
        </template>
      </div>
      <template #footer>
        <Button variant="default" @click="fecharModalAghu">Fechar</Button>
        <Button v-if="!aberta" variant="primary" :disabled="!podeAceitar(previa, conferidos)" :loading="abrindo" @click="confirmarAbertura">
          Aceitar e abrir no SAP
        </Button>
      </template>
    </Modal>

    <!-- Confirmação de retirar / desfazer -->
    <Modal :show="!!confirmacao" @close="cancelarConfirmacao">
      <template #header>{{ confirmacao?.acao === 'retirar' ? 'Marcar como retirado' : 'Desfazer retirada' }}</template>
      <div v-if="confirmacao" class="space-y-2 text-sm">
        <p v-if="confirmacao.acao === 'retirar'">
          Confirma que o material da solicitação <strong class="font-mono">{{ confirmacao.item.identificador_interno }}</strong>
          ({{ confirmacao.item.paciente_nome }}) foi retirado da recepção? Ela seguirá para a próxima fase.
        </p>
        <p v-else>
          Desfazer a retirada da solicitação <strong class="font-mono">{{ confirmacao.item.identificador_interno }}</strong>?
          Ela voltará para "Não retirados".
        </p>
        <label class="block">Login do profissional responsável
          <input v-model.trim="credencial.username" type="text" autocomplete="off" class="mt-1 w-full rounded-md border bg-white px-2 py-1 py-1" />
        </label>
        <label class="block">Senha institucional do responsável
          <input v-model="credencial.password" type="password" autocomplete="off" class="mt-1 w-full rounded-md border bg-white px-2 py-1 py-1" />
        </label>
        <p class="text-xs text-gray-500">A retirada será atribuída a quem confirmar com a própria credencial, mesmo em estação de outra pessoa. A senha não será armazenada.</p>
      </div>
      <template #footer>
        <Button variant="default" @click="cancelarConfirmacao">Cancelar</Button>
        <Button :variant="confirmacao?.acao === 'retirar' ? 'primary' : 'warning'" :loading="processando" :disabled="!credencial.username || !credencial.password" @click="confirmar">Confirmar</Button>
      </template>
    </Modal>
    <Modal :show="arquivoAberto !== null" @close="arquivoAberto = null">
      <template #header>Histórico e laudos disponíveis</template>
      <p v-if="carregandoArquivo" class="text-sm">Carregando...</p>
      <p v-else-if="!arquivoDados" class="text-sm text-gray-500">Histórico indisponível.</p>
      <div v-else-if="arquivoDados" class="space-y-3 text-sm">
        <p class="text-xs text-gray-500">{{ arquivoDados.aviso }}</p>
        <p>Estado: <strong>{{ arquivoDados.estado }}</strong></p>
        <p v-if="arquivoDados.liberacao">Evento: {{ arquivoDados.liberacao.referencia }} · {{ formatarDataHora(arquivoDados.liberacao.liberado_em) }}</p>
        <div v-for="(doc, i) in arquivoDados.documentos" :key="i" class="rounded-md border bg-white px-3 py-2">
          <p class="font-semibold">{{ rotuloEtapa(doc.fase) }} · {{ doc.tipo }}</p>
          <p class="whitespace-pre-wrap">{{ doc.conteudo }}</p>
          <p class="text-xs text-gray-500">Validado por {{ nomeDe(doc.validado_por) }} · {{ formatarDataHora(doc.validado_em) }}</p>
        </div>
        <LinhaDoTempo v-if="arquivoAberto" :solicitacao-id="arquivoAberto" />
      </div>
      <template #footer><Button variant="default" @click="arquivoAberto = null">Fechar</Button></template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { nomeDe } from '../services/nomes';
import { computed, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import Button from '../components/Button.vue';
import ListaAmostras from '../components/ListaAmostras.vue';
import OcorrenciasExame from '../components/OcorrenciasExame.vue';
import Modal from '../components/Modal.vue';
import LinhaDoTempo from '../components/LinhaDoTempo.vue';
import { consultarLaudos, type HistoricoLaudo } from '../services/laudos';
import { useAuthStore } from '../stores/auth';
import AlertaUrgencia from '../components/AlertaUrgencia.vue';
import UrgenciaSolicitacao from '../components/UrgenciaSolicitacao.vue';
import { consultarPermissoes } from '../services/permissoes';
import type { AlertaUrgencia as Alerta } from '../services/urgencia';
import { origemDaUrgencia } from '../services/urgencia';
import type { PreviaAghu, SituacaoRetirada, SolicitacaoAberta, SolicitacaoExame } from '../services/solicitacoes';
import {
  ITENS_CONFERENCIA, TIPOS_EXAME, abrirSolicitacao, consultarSolicitacaoAghu, datasDaEntrada, desfazerRetirada,
  ETAPAS, consultarExame, formatarDataAghu, formatarDataHora, formatarNome, listarSolicitacoes, marcarRetirado, mensagemErro, padraoCodigoInterno,
  podeAbrir, podeAceitar, rotuloEtapa, textoPendencia,
} from '../services/solicitacoes';

const ABAS = [
  { rota: '/solicitacoes/nao-retirados', rotulo: 'Não retirados', situacao: 'NAO_RETIRADO' },
  { rota: '/solicitacoes/localizar', rotulo: 'Localizar exame', situacao: 'TODAS' },
  { rota: '/solicitacoes/retirados', rotulo: 'Retirados', situacao: 'RETIRADO' },
  { rota: '/solicitacoes/arquivados', rotulo: 'Arquivados', situacao: 'ARQUIVADO' },
] as const;
const STATUS: Readonly<Record<string, string>> = {
  EM_ANDAMENTO: 'Em andamento', AGUARDANDO_LIBERACAO: 'Aguardando liberação',
  LAUDO_LIBERADO: 'Laudo liberado', ARQUIVADO: 'Arquivado', DEVOLVIDA: 'Devolvida', CANCELADA: 'Cancelada',
};
const LIMITE = 20;

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const situacao = computed(() => String(route.meta.situacao || 'NAO_RETIRADO'));
// A ação pode ser iniciada de qualquer estação autenticada; o backend reautentica o profissional Recepção.
const estacaoAutenticada = computed(() => auth.isAuthenticated);
const colunas = computed(() => 4 + (situacao.value === 'TODAS' ? 2 : situacao.value === 'RETIRADO' ? 1 : 0) + (estacaoAutenticada.value ? 1 : 0));
const filtros = reactive({ busca: '', tipo_exame: '', de: '', ate: '', etapa: '', status: '' });
const itens = ref<SolicitacaoExame[]>([]);
const total = ref(0);
const pagina = ref(1);
const carregando = ref(false);
const erro = ref('');
const aviso = ref('');
const totalPaginas = computed(() => Math.max(1, Math.ceil(total.value / LIMITE)));
const alerta = ref<Alerta | null>(null);
/** Perfil pode marcar urgência (matriz da API). */
const podeMarcarUrgencia = ref(false);
consultarPermissoes().then((p) => {
  podeMarcarUrgencia.value = p.usuario.pode_marcar_urgencia;
}).catch(() => { podeMarcarUrgencia.value = false; });

/** Depois de marcar/retirar a urgência: avisa e recarrega a página (a ordem da lista muda). */
async function urgenciaAlterada(item: SolicitacaoExame): Promise<void> {
  erro.value = '';
  aviso.value = item.urgente
    ? `Urgência da solicitação ${item.identificador_interno} retirada.`
    : `Solicitação ${item.identificador_interno} marcada como urgente.`;
  await pesquisar(pagina.value);
}

const confirmacao = ref<{ item: SolicitacaoExame; acao: 'retirar' | 'desfazer' } | null>(null);
const processando = ref(false);
const credencial = reactive({ username: '', password: '' });
const historicoId = ref<number | null>(null);
const amostras = ref<SolicitacaoAberta['amostras']>([]);
const cassetes = ref<NonNullable<SolicitacaoAberta['cassetes']>>([]);
const erroMaterial = ref('');
const exameHistorico = ref<SolicitacaoExame | null>(null);
/** Depois de registrar uma ocorrência (devolução, cancelamento, urgência): atualiza a lista e a linha aberta. */
async function ocorrenciaRegistrada(): Promise<void> {
  const id = historicoId.value;
  await pesquisar(pagina.value);
  const atual = itens.value.find((i) => i.id === id);
  if (atual && historicoId.value === id) exameHistorico.value = atual;
}

function fecharHistorico(): void {
  historicoId.value = null;
  exameHistorico.value = null;
}

async function abrirHistorico(exame: SolicitacaoExame): Promise<void> {
  const id = exame.id;
  exameHistorico.value = exame;
  historicoId.value = id;
  amostras.value = [];
  cassetes.value = [];
  erroMaterial.value = '';
  try {
    const data = await consultarExame(id);
    if (historicoId.value === id) {
      amostras.value = data.amostras;
      cassetes.value = data.cassetes || [];
    }
  } catch (e) { if (historicoId.value === id) erroMaterial.value = mensagemErro(e); }
}
const arquivoAberto = ref<number | null>(null);
const arquivoDados = ref<HistoricoLaudo | null>(null);
const carregandoArquivo = ref(false);
function cancelarConfirmacao(): void {
  confirmacao.value = null;
  credencial.username = '';
  credencial.password = '';
}
async function abrirArquivo(id: number): Promise<void> {
  arquivoAberto.value = id;
  arquivoDados.value = null;
  carregandoArquivo.value = true;
  try { arquivoDados.value = await consultarLaudos(id); }
  catch (e) { erro.value = mensagemErro(e); arquivoAberto.value = null; }
  finally { carregandoArquivo.value = false; }
}

let requisicaoLista = 0;

/** Carrega a página pedida da aba atual com os filtros. */
async function pesquisar(novaPagina: number): Promise<void> {
  const requisicao = ++requisicaoLista;
  carregando.value = true;
  erro.value = '';
  try {
    const dados = await listarSolicitacoes(situacao.value as SituacaoRetirada, filtros, novaPagina, LIMITE);
    if (requisicao !== requisicaoLista) return;
    const ultimaPagina = Math.max(1, Math.ceil(dados.total / LIMITE));
    if (novaPagina > ultimaPagina) {
      await pesquisar(ultimaPagina);
      return;
    }
    itens.value = dados.items;
    total.value = dados.total;
    pagina.value = dados.pagina;
    alerta.value = dados.alerta_urgencia ?? null;
  } catch (e) {
    if (requisicao === requisicaoLista) erro.value = mensagemErro(e, 'Não foi possível carregar as solicitações.');
  } finally {
    if (requisicao === requisicaoLista) carregando.value = false;
  }
}

/** Limpa os filtros e recarrega. */
function limpar(): void {
  Object.assign(filtros, { busca: '', tipo_exame: '', de: '', ate: '', etapa: '', status: '' });
  pesquisar(1);
}

/** Abre a confirmação de retirar ou desfazer. */
function pedirConfirmacao(item: SolicitacaoExame, acao: 'retirar' | 'desfazer'): void {
  aviso.value = '';
  erro.value = '';
  credencial.username = '';
  credencial.password = '';
  confirmacao.value = { item, acao };
}

/** Executa a ação confirmada e recarrega a lista. */
async function confirmar(): Promise<void> {
  if (!confirmacao.value) return;
  const { item, acao } = confirmacao.value;
  processando.value = true;
  try {
    if (acao === 'retirar') {
      await marcarRetirado(item.id, { ...credencial });
      aviso.value = `Solicitação ${item.identificador_interno} marcada como retirada.`;
    } else {
      await desfazerRetirada(item.id, { ...credencial });
      aviso.value = `Retirada da solicitação ${item.identificador_interno} desfeita.`;
    }
    cancelarConfirmacao();
    await pesquisar(pagina.value);
  } catch (e) {
    cancelarConfirmacao();
    erro.value = mensagemErro(e);
  } finally {
    processando.value = false;
  }
}

// --- Abrir solicitação do AGHU (Recepção) ---------------------------------
const modalAghu = ref(false);
const numeroAghu = ref('');
const previa = ref<PreviaAghu | null>(null);
const erroAghu = ref('');
const consultando = ref(false);
let requisicaoAghu = 0;
const abrindo = ref(false);
/** Itens da conferência marcados pela Recepção (zerados a cada nova consulta). */
const conferidos = reactive<Record<string, boolean>>({});
/** Solicitação aberta no aceite: mostra o código gerado e impede um segundo envio. */
const aberta = ref<SolicitacaoAberta | null>(null);

/** Desmarca a conferência (ela vale só para a prévia exibida). */
function limparConferencia(): void {
  ITENS_CONFERENCIA.forEach((item) => { conferidos[item.chave] = false; });
}

/** Abre o modal limpo. */
function abrirModalAghu(): void {
  aviso.value = '';
  erro.value = '';
  numeroAghu.value = '';
  previa.value = null;
  aberta.value = null;
  limparConferencia();
  erroAghu.value = '';
  modalAghu.value = true;
}

/** Fecha o modal. */
function fecharModalAghu(): void {
  if (abrindo.value) return;
  requisicaoAghu++;
  consultando.value = false;
  modalAghu.value = false;
}

/** Consulta a solicitação no AGHU (somente leitura) e mostra a prévia. */
async function consultarAghu(): Promise<void> {
  const requisicao = ++requisicaoAghu;
  const numero = numeroAghu.value.trim();
  previa.value = null;
  limparConferencia();
  erroAghu.value = '';
  if (!/^\d+$/.test(numero)) {
    consultando.value = false;
    erroAghu.value = 'Informe o número da solicitação (só dígitos).';
    return;
  }
  consultando.value = true;
  try {
    const resultado = await consultarSolicitacaoAghu(numero);
    if (requisicao === requisicaoAghu) previa.value = resultado;
  } catch (e) {
    if (requisicao === requisicaoAghu) erroAghu.value = mensagemErro(e, 'Não foi possível consultar o AGHU.');
  } finally {
    if (requisicao === requisicaoAghu) consultando.value = false;
  }
}

/** Aceite: abre a solicitação no SAP (uma vez só) e mostra o código interno gerado e os IDs das amostras. */
async function confirmarAbertura(): Promise<void> {
  if (!previa.value || !podeAceitar(previa.value, conferidos) || abrindo.value || aberta.value) return;
  abrindo.value = true;
  erroAghu.value = '';
  try {
    aberta.value = await abrirSolicitacao(String(previa.value.solicitacao_aghu));
    const ids = aberta.value.amostras.map((a) => a.identificador || a.amostra_aghu).join(', ');
    aviso.value = `Solicitação ${aberta.value.identificador_interno} aberta com ${aberta.value.amostras.length} amostra(s): ${ids}.`;
    await pesquisar(1);
  } catch (e) {
    erroAghu.value = mensagemErro(e, 'Não foi possível abrir a solicitação.');
  } finally {
    abrindo.value = false;
  }
}

watch(situacao, () => {
  aviso.value = '';
  Object.assign(filtros, { busca: '', tipo_exame: '', de: '', ate: '', etapa: '', status: '' });
  pesquisar(1);
}, { immediate: true });
</script>
