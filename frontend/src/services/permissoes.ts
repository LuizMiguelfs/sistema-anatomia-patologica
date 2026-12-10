/** Matriz inicial de consulta, edição, revisão e liberação conforme perfil local ativo. */
import api from './api';
export interface PermissoesSAP {
  matriz: {
    versao: string;
    homologada_pelo_hc: boolean;
    consulta: string[];
    retirada_credencial: string[];
    desfazer_retirada_credencial: string[];
    liberar_laudo: string[];
    arquivar: string[];
    marcar_urgencia: string[];
    configuracoes: string[];
  };
  usuario: {
    perfil: string;
    pode_consultar: boolean;
    pode_confirmar_retirada: boolean;
    pode_liberar_laudo: boolean;
    pode_arquivar: boolean;
    pode_marcar_urgencia: boolean;
    /** Filas que o perfil vê no menu (a sua parte do setor; a Chefia vê todas). */
    fases_no_menu: string[];
    fases: Record<string, { pode_consultar: boolean; pode_editar: boolean; pode_concluir: boolean }>;
  };
  simulacao_disponivel: boolean;
}
export async function consultarPermissoes(): Promise<PermissoesSAP> {
  return (await api.get<PermissoesSAP>('/api/permissoes')).data;
}

let filasDoPerfil: { chave: string; fases: Promise<string[]> } | null = null;

/**
 * Filas (etapas) que o usuário logado vê no menu, consultadas uma vez por login/perfil.
 * Em erro, nenhuma fila (o servidor também recusa as filas de outra parte do setor).
 */
export function fasesDoMenu(chave: string): Promise<string[]> {
  if (!filasDoPerfil || filasDoPerfil.chave !== chave) {
    const fases = consultarPermissoes()
      .then((p) => p.usuario.fases_no_menu ?? [])
      .catch(() => {
        filasDoPerfil = null;
        return [] as string[];
      });
    filasDoPerfil = { chave, fases };
  }
  return filasDoPerfil.fases;
}
