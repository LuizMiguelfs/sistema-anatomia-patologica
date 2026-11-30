"""Regras da macroscopia por amostra e cassete (RF008, RF012, UC006).

Módulo PURO: sem banco, sem FastAPI. Recebe listas de dicionários e devolve
erros ou texto, para ser chamado pelo formulário da fase (Macroscopia).

LEITURA PROVISÓRIA das regras (confirmar com o contrato de amostras e os
exemplos do setor; cada ponto está isolado em UMA constante/função):
  * Identificação do cassete = letra da amostra + número sequencial: "B1", "B2".
  * Numeração por amostra começa em 1, sem lacunas e sem repetição.
  * Fragmentos: número inteiro >= 1 OU "vários" (nunca os dois, nunca nenhum).
  * Toda amostra do pedido gera ao menos um cassete (ver exigir_cassete_por_amostra).
"""
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

PADRAO_IDENTIFICACAO = re.compile(r"^([A-Z]{1,2})(\d{1,3})$")  # PONTO A CONFIRMAR: formato B1/B2
TEXTO_VARIOS = "vários"  # PONTO A CONFIRMAR: grafia usada no laudo do setor


def _erro(identificacao: Optional[str], campo: str, mensagem: str) -> Dict[str, Optional[str]]:
    return {"identificacao": identificacao, "campo": campo, "mensagem": mensagem}


def normalizar_identificacao(valor: Any) -> str:
    """'  b1 ' -> 'B1'. Não valida; apenas padroniza para comparação."""
    return str(valor or "").strip().upper()


def _quebrar(identificacao: str) -> Optional[Tuple[str, int]]:
    m = PADRAO_IDENTIFICACAO.match(identificacao)
    return (m.group(1), int(m.group(2))) if m else None


def validar_cassetes(
    amostras: Iterable[Dict[str, Any]],
    cassetes: Iterable[Dict[str, Any]],
    exigir_cassete_por_amostra: bool = True,
) -> List[Dict[str, Optional[str]]]:
    """Devolve a lista de erros (vazia = válido). Nunca lança exceção.

    amostras: [{"codigo": "A", "descricao": "..."}]
    cassetes: [{"identificacao": "B1", "descricao": "...", "fragmentos": 3, "fragmentos_varios": False}]
    """
    erros: List[Dict[str, Optional[str]]] = []
    letras = {normalizar_identificacao(a.get("codigo")) for a in amostras}
    vistos: set = set()
    numeros_por_letra: Dict[str, List[int]] = {}

    for c in cassetes:
        ident = normalizar_identificacao(c.get("identificacao"))
        partes = _quebrar(ident)
        if not partes:
            erros.append(_erro(ident or None, "identificacao", "Identificação inválida. Use letra da amostra + número (ex.: B1)."))
        else:
            letra, numero = partes
            if letras and letra not in letras:
                erros.append(_erro(ident, "identificacao", f"A amostra {letra} não existe nesta solicitação."))
            if numero < 1:
                erros.append(_erro(ident, "identificacao", "A numeração começa em 1."))
            if ident in vistos:
                erros.append(_erro(ident, "identificacao", f"Cassete {ident} repetido."))
            else:
                numeros_por_letra.setdefault(letra, []).append(numero)
            vistos.add(ident)

        if not str(c.get("descricao") or "").strip():
            erros.append(_erro(ident or None, "descricao", "A descrição do cassete é obrigatória."))

        qtd, varios = c.get("fragmentos"), bool(c.get("fragmentos_varios"))
        if varios and qtd not in (None, ""):
            erros.append(_erro(ident or None, "fragmentos", "Informe a quantidade OU marque 'vários', não os dois."))
        elif not varios:
            if qtd in (None, ""):
                erros.append(_erro(ident or None, "fragmentos", "Informe a quantidade de fragmentos ou marque 'vários'."))
            elif isinstance(qtd, bool) or not isinstance(qtd, int) or qtd < 1:
                erros.append(_erro(ident or None, "fragmentos", "A quantidade de fragmentos deve ser um inteiro maior que zero."))

    for letra, numeros in sorted(numeros_por_letra.items()):
        esperados = list(range(1, max(numeros) + 1))
        faltando = [f"{letra}{n}" for n in esperados if n not in numeros]
        if faltando:
            erros.append(_erro(faltando[0], "sequencia", f"Sequência incompleta na amostra {letra}: falta(m) {', '.join(faltando)}."))

    if exigir_cassete_por_amostra:
        for letra in sorted(l for l in letras if l):
            if letra not in numeros_por_letra:
                erros.append(_erro(None, "amostra", f"A amostra {letra} não tem cassete registrado."))
    return erros


def _ordenar(cassetes: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    def chave(c: Dict[str, Any]):
        partes = _quebrar(normalizar_identificacao(c.get("identificacao")))
        return (partes[0], partes[1]) if partes else ("~", 0)
    return sorted(cassetes, key=chave)


def _frase_fragmentos(c: Dict[str, Any]) -> str:
    if c.get("fragmentos_varios"):
        return f"{TEXTO_VARIOS} fragmentos"
    n = c.get("fragmentos")
    return f"{n} fragmento" + ("" if n == 1 else "s")


def montar_laudo_macroscopico(amostras: Iterable[Dict[str, Any]], cassetes: Iterable[Dict[str, Any]]) -> str:
    """Laudo macroscópico consolidado (uma seção por amostra, na ordem das amostras).

    Formato PROVISÓRIO: trocar pelo modelo dos exemplos do setor. Não inclui
    dados do paciente (RNF007).
    """
    ordenados = _ordenar(cassetes)
    linhas: List[str] = []
    total = 0
    for a in amostras:
        letra = normalizar_identificacao(a.get("codigo"))
        proprios = [c for c in ordenados if (_quebrar(normalizar_identificacao(c.get("identificacao"))) or ("", 0))[0] == letra]
        total += len(proprios)
        desc = str(a.get("descricao") or "").strip()
        linhas.append(f"Amostra {letra}" + (f" - {desc}" if desc else "") + ":")
        for c in proprios:
            linhas.append(f"  {normalizar_identificacao(c['identificacao'])}: {str(c.get('descricao')).strip()} ({_frase_fragmentos(c)}).")
        if not proprios:
            linhas.append("  Sem cassetes registrados.")
    linhas.append(f"Total: {total} cassete" + ("" if total == 1 else "s") + ".")
    return "\n".join(linhas)


# --------------------------------------------------------------------------- #
# Integração com o formulário da fase (formularios_fase.py)                    #
# --------------------------------------------------------------------------- #
def _letra(indice: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA (o padrão de identificação aceita até 2 letras)."""
    texto = ""
    n = indice
    while True:
        texto = chr(ord("A") + n % 26) + texto
        n = n // 26 - 1
        if n < 0:
            return texto


def amostras_com_codigo(amostras_aghu: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Atribui a letra A, B, C... às amostras do AGHU, na ordem de ``amostra_aghu``.

    PONTO A CONFIRMAR (contrato de amostras): o AGHU só traz um número sequencial por
    amostra, sem letra. Esta é a regra provisória; o front aplica a MESMA regra.
    """
    def chave(a: Dict[str, Any]):
        valor = str(a.get("amostra_aghu", ""))
        return (0, int(valor), valor) if valor.isdigit() else (1, 0, valor)

    return [
        {"codigo": _letra(i), "descricao": a.get("descricao"), "amostra_aghu": a.get("amostra_aghu")}
        for i, a in enumerate(sorted(amostras_aghu, key=chave))
    ]


def _mensagem(erro: Dict[str, Optional[str]]) -> str:
    ident = erro.get("identificacao")
    return f"{ident}: {erro['mensagem']}" if ident else str(erro["mensagem"])


def validar_dados_macroscopia(
    amostras_aghu: Iterable[Dict[str, Any]], dados: Dict[str, Any], concluindo: bool
) -> List[str]:
    """Mensagens de erro do campo ``cassetes`` do formulário de Macroscopia.

    * Salvar (concluindo=False): só confere o formato; rascunho incompleto é permitido.
    * Concluído (concluindo=True): aplica todas as regras de ``validar_cassetes``.
    """
    cassetes = dados.get("cassetes")
    if cassetes in (None, []):
        return ["Registre ao menos um cassete."] if concluindo else []
    if not isinstance(cassetes, list) or not all(isinstance(c, dict) for c in cassetes):
        return ["A lista de cassetes está em formato inválido."]
    if not concluindo:
        return []
    return [_mensagem(e) for e in validar_cassetes(amostras_com_codigo(amostras_aghu), cassetes)]


# --------------------------------------------------------------------------- #
# Normalização do valor recebido da API (usada por fase_controller._normalizar_valor)
# --------------------------------------------------------------------------- #
MAX_CASSETES = 200
MAX_DESCRICAO = 500
MAX_FRAGMENTOS = 10000


def normalizar_cassetes(valor: Any) -> Optional[List[Dict[str, Any]]]:
    """Valida o FORMATO da lista recebida e devolve só os 4 campos conhecidos.

    Lista vazia vira None (campo vazio). NÃO aplica as regras de negócio (sequência,
    fragmentos obrigatórios...): "Salvar" aceita rascunho incompleto e quem exige é o
    "Concluído" (``validar_dados_macroscopia``). Levanta ValueError com mensagem em português.
    """
    if valor is None or valor == []:
        return None
    if not isinstance(valor, list) or not all(isinstance(c, dict) for c in valor):
        raise ValueError("a lista de cassetes está em formato inválido.")
    if len(valor) > MAX_CASSETES:
        raise ValueError(f"no máximo {MAX_CASSETES} cassetes por solicitação.")
    saida: List[Dict[str, Any]] = []
    for c in valor:
        ident = normalizar_identificacao(c.get("identificacao"))
        descricao = str(c.get("descricao") or "").strip()
        if len(ident) > 5 or len(descricao) > MAX_DESCRICAO:
            raise ValueError("identificação ou descrição de cassete longa demais.")
        varios = c.get("fragmentos_varios", False)
        if not isinstance(varios, bool):
            raise ValueError("'vários' deve ser sim ou não.")
        qtd = c.get("fragmentos")
        if qtd in (None, ""):
            qtd = None
        elif isinstance(qtd, bool) or not isinstance(qtd, (int, str)) or not str(qtd).strip().lstrip("-").isdigit():
            raise ValueError("a quantidade de fragmentos deve ser um número inteiro.")
        else:
            qtd = int(str(qtd).strip())
            if not 0 <= qtd <= MAX_FRAGMENTOS:
                raise ValueError(f"a quantidade de fragmentos deve estar entre 0 e {MAX_FRAGMENTOS}.")
        saida.append({"identificacao": ident, "descricao": descricao, "fragmentos": qtd, "fragmentos_varios": varios})
    return saida