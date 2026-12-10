/**
 * Nomes de exibição dos usuários: as telas mostram quem fez o quê pelo nome, não pelo login de rede.
 *
 * Carregados uma vez de /api/permissoes/nomes e guardados num mapa reativo; `nomeDe` devolve o
 * próprio login enquanto o mapa não chega (ou se o login não estiver cadastrado).
 */
import { ref } from 'vue';
import api from './api';

const nomes = ref<Record<string, string>>({});
let carregando: Promise<void> | null = null;

export function carregarNomes(forcar = false): Promise<void> {
  if (!carregando || forcar) {
    carregando = Promise.resolve()
      .then(() => api.get<Record<string, string>>('/api/permissoes/nomes'))
      .then((r) => { nomes.value = r?.data ?? {}; })
      .catch(() => { carregando = null; });
  }
  return carregando;
}

/** Nome salvo no SAP para o login, ou a `reserva` (ex.: o nome do AD) se a pessoa não definiu um. */
export function nomeProprio(login: string | null | undefined, reserva: string | null): string | null {
  if (!login) return reserva;
  if (!carregando) void carregarNomes();
  const salvo = nomes.value[login];
  return salvo && salvo !== login ? salvo : reserva;
}

/** Nome de exibição do login (ou o próprio login, se não houver). */
export function nomeDe(login: string | null | undefined): string {
  if (!login) return '';
  if (!carregando) void carregarNomes();
  return nomes.value[login] ?? login;
}
