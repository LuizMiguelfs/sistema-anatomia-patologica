/**
 * Nome de exibição do próprio usuário no SAP. Login e senha são os da rede do hospital (AD).
 * As regras espelham `usuario_controller.validar_nome`; o backend sempre revalida.
 */
import api from './api';
import { carregarNomes } from './nomes';

export const NOME_MIN = 5;
export const NOME_MAX = 100;
const PARTICULAS = new Set(['de', 'da', 'do', 'dos', 'das', 'e', "d'"]);

export interface MeuPerfil { login: string; nome: string | null; perfil: string }

export function limparNome(bruto: string): string {
  return (bruto ?? '').replace(/\s+/g, ' ').trim();
}

/** Problema do nome digitado, ou null se ele cumpre os critérios. */
export function problemaDoNome(bruto: string): string | null {
  const nome = limparNome(bruto);
  if (nome.length < NOME_MIN || nome.length > NOME_MAX) return `O nome deve ter de ${NOME_MIN} a ${NOME_MAX} caracteres.`;
  if (!/^[\p{L} '-]+$/u.test(nome)) return 'Use só letras, espaço, hífen e apóstrofo no nome.';
  const palavras = nome.split(' ');
  if (palavras.length < 2) return 'Informe nome e sobrenome.';
  const semLetras = (p: string) => p.replace(/^['-]+|['-]+$/g, '');
  if (palavras.some((p) => !semLetras(p) || (semLetras(p).length < 2 && !PARTICULAS.has(p.toLowerCase())))) {
    return 'Escreva o nome por extenso, sem abreviações (ex.: "Ana Lima", não "Ana L.").';
  }
  return null;
}

export async function obterMeuPerfil(): Promise<MeuPerfil> {
  const r = await api.get<MeuPerfil>('/api/perfil');
  return r.data;
}

export async function alterarMeuNome(nome: string): Promise<MeuPerfil> {
  const r = await api.patch<MeuPerfil>('/api/perfil/nome', { nome: limparNome(nome) });
  await carregarNomes(true);
  return r.data;
}
