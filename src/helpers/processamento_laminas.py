"""Lâminas do Processamento Técnico do HP (reunião de 18/11).

Módulo PURO. Regras:
  * Os cassetes vêm da macro: o técnico não digita quantos são.
  * Cada cassete gera uma lâmina em HE.
  * A coloração especial é decidida aqui, nas lâminas: "Gerar nova lâmina" acrescenta uma
    lâmina ao cassete, com a coloração escolhida (Giemsa, PAS...).
  * Cada lâmina tem ID próprio: letra do cassete + número da lâmina no cassete (A-1, A-2...),
    pensando na futura etiqueta de lâmina.
  * Não se gera laudo no processamento.
"""
from typing import Any, Dict, Iterable, List, Optional

from .coloracoes import CODIGOS, COLORACAO_PADRAO

MAX_LAMINAS = 500


def laminas_padrao(cassetes: Optional[Iterable[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Uma lâmina HE por cassete (as especiais são acrescentadas no próprio processamento)."""
    return numerar({"cassete": c["identificacao"], "coloracao": COLORACAO_PADRAO} for c in cassetes or [])


def numerar(laminas: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Agrupa por cassete (na ordem A, B... AA) e numera dentro de cada um: A-1, A-2, B-1..."""
    def chave(par):
        cassete = str(par[1].get("cassete") or "")
        return (len(cassete), cassete, par[0])
    contagem: Dict[str, int] = {}
    saida = []
    for _, lam in sorted(enumerate(laminas), key=chave):
        cassete = str(lam.get("cassete") or "")
        contagem[cassete] = contagem.get(cassete, 0) + 1
        saida.append({"identificacao": f"{cassete}-{contagem[cassete]}", "cassete": cassete, "coloracao": lam.get("coloracao")})
    return saida


def normalizar_laminas(valor: Any) -> Optional[List[Dict[str, Any]]]:
    """Confere o formato e devolve só os campos conhecidos, já numerados. ValueError em português."""
    if valor is None or valor == []:
        return None
    if not isinstance(valor, list) or not all(isinstance(x, dict) for x in valor):
        raise ValueError("a lista de lâminas está em formato inválido.")
    if len(valor) > MAX_LAMINAS:
        raise ValueError(f"no máximo {MAX_LAMINAS} lâminas por solicitação.")
    limpas = []
    for lam in valor:
        cassete = str(lam.get("cassete") or "").strip().upper()
        coloracao = str(lam.get("coloracao") or "").strip().upper()
        if not cassete or len(cassete) > 5:
            raise ValueError("toda lâmina precisa do cassete de origem.")
        if coloracao not in CODIGOS:
            raise ValueError(f"coloração não prevista: {coloracao or 'vazia'}.")
        limpas.append({"cassete": cassete, "coloracao": coloracao})
    return numerar(limpas)


def validar_laminas(cassetes: Iterable[Dict[str, Any]], laminas: Optional[Iterable[Dict[str, Any]]]) -> List[str]:
    """Ao concluir: toda lâmina é de um cassete da macro e todo cassete tem ao menos uma lâmina."""
    letras = [c["identificacao"] for c in cassetes or []]
    lista = list(laminas or [])
    erros = []
    if not letras:
        return ["A macroscopia não registrou cassetes; não há de onde gerar lâminas."]
    sobrando = sorted({lam["cassete"] for lam in lista} - set(letras))
    if sobrando:
        erros.append(f"Lâmina de cassete que não existe na macro: {', '.join(sobrando)}.")
    sem = [l for l in letras if not any(lam["cassete"] == l for lam in lista)]
    if sem:
        erros.append(f"Cassete sem lâmina: {', '.join(sem)}.")
    return erros
