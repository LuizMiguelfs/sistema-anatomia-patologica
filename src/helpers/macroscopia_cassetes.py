"""Regras da macroscopia por amostra e cassete (RF008, RF012, UC006; reunião de 18/11).

Módulo PURO: sem banco, sem FastAPI. Recebe listas de dicionários e devolve erros ou texto.

Regras combinadas com o setor:
  * Cada amostra do AGHU (final -1, -2...) é um frasco; cada frasco gera um ou mais cassetes.
  * Os cassetes recebem letras em sequência na solicitação inteira, na ordem das amostras:
    se a amostra 1 usou A e B, a amostra 2 começa em C. O sistema é quem dá a letra
    (padronizado; sem subnumeração B1, B2...).
  * Cada cassete tem a amostra de origem, uma descrição ("base direita") e os fragmentos
    (1 a 10, ou "vários" acima de 10). Coloração é assunto do Processamento Técnico (lâminas).
  * Toda amostra gera ao menos um cassete.
  * O laudo macro é a descrição macroscópica + a divisão das amostras em cassetes com os
    fragmentos (não há campo de laudo à parte). Vai inteiro na primeira amostra; as demais
    recebem "Idem" ao liberar.

Compatibilidade: rascunhos antigos guardavam "A1", "B2" (letra da amostra + número), sem a
amostra de origem. A amostra é deduzida da letra e as letras são refeitas no padrão novo.
"""
import re
from typing import Any, Dict, Iterable, List, Optional

TEXTO_VARIOS = "vários"
MAX_FRAGMENTOS = 10  # acima de 10 é "vários"
MAX_CASSETES = 200
MAX_DESCRICAO = 500
_PADRAO_ANTIGO = re.compile(r"^([A-Z]{1,2})(\d{1,3})$")


def letra(indice: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    texto, n = "", indice
    while True:
        texto = chr(ord("A") + n % 26) + texto
        n = n // 26 - 1
        if n < 0:
            return texto


def _chave_amostra(valor: Any):
    v = str(valor if valor is not None else "")
    return (0, int(v), v) if v.isdigit() else (1, 0, v)


def amostras_ordenadas(amostras_aghu: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Amostras na ordem do AGHU (1, 2, 3...)."""
    return sorted(amostras_aghu, key=lambda a: _chave_amostra(a.get("amostra_aghu")))


def _amostra_do_formato_antigo(cassete: Dict[str, Any], amostras: List[Dict[str, Any]]) -> Optional[str]:
    m = _PADRAO_ANTIGO.match(str(cassete.get("identificacao") or "").strip().upper())
    if not m:
        return None
    letras = {letra(i): str(a.get("amostra_aghu")) for i, a in enumerate(amostras)}
    return letras.get(m.group(1))


def letrar(cassetes: Optional[Iterable[Dict[str, Any]]], amostras_aghu: Iterable[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
    """Ordena os cassetes pela amostra (mantendo a ordem dentro de cada uma) e dá as letras A, B, C...

    Cassete sem amostra conhecida vai para o fim (o "Concluído" aponta o erro).
    """
    if not cassetes:
        return None
    amostras = amostras_ordenadas(amostras_aghu)
    posicao = {str(a.get("amostra_aghu")): i for i, a in enumerate(amostras)}
    lista = []
    for c in cassetes:
        amostra = c.get("amostra_aghu")
        amostra = str(amostra) if amostra not in (None, "") else _amostra_do_formato_antigo(c, amostras)
        lista.append({k: v for k, v in {**c, "amostra_aghu": amostra}.items() if k != "coloracoes"})
    ordenados = sorted(enumerate(lista), key=lambda par: (posicao.get(par[1]["amostra_aghu"], len(posicao)), par[0]))
    return [{**c, "identificacao": letra(i)} for i, (_, c) in enumerate(ordenados)]


def normalizar_cassetes(valor: Any) -> Optional[List[Dict[str, Any]]]:
    """Valida o FORMATO da lista recebida e devolve só os campos conhecidos.

    Lista vazia vira None (campo vazio). As regras de negócio (amostra, fragmentos...) são do
    "Concluído" (``validar_dados_macroscopia``); "Salvar" aceita rascunho incompleto.
    Levanta ValueError com mensagem em português.
    """
    if valor is None or valor == []:
        return None
    if not isinstance(valor, list) or not all(isinstance(c, dict) for c in valor):
        raise ValueError("a lista de cassetes está em formato inválido.")
    if len(valor) > MAX_CASSETES:
        raise ValueError(f"no máximo {MAX_CASSETES} cassetes por solicitação.")
    saida: List[Dict[str, Any]] = []
    for c in valor:
        descricao = str(c.get("descricao") or "").strip()
        identificacao = str(c.get("identificacao") or "").strip().upper()
        if len(descricao) > MAX_DESCRICAO or len(identificacao) > 5:
            raise ValueError("identificação ou descrição de cassete longa demais.")
        varios = c.get("fragmentos_varios", False)
        if not isinstance(varios, bool):
            raise ValueError("'vários' deve ser sim ou não.")
        qtd = c.get("fragmentos")
        if qtd in (None, "") or varios:
            qtd = None
        elif isinstance(qtd, bool) or not str(qtd).strip().isdigit():
            raise ValueError("a quantidade de fragmentos deve ser um número de 1 a 10, ou 'vários'.")
        else:
            qtd = int(str(qtd).strip())
            if not 1 <= qtd <= MAX_FRAGMENTOS:
                raise ValueError("a quantidade de fragmentos vai de 1 a 10; acima disso, marque 'vários'.")
        amostra = c.get("amostra_aghu")
        amostra = None if amostra in (None, "") else str(amostra).strip()[:10]
        saida.append({"identificacao": identificacao, "amostra_aghu": amostra, "descricao": descricao,
                      "fragmentos": qtd, "fragmentos_varios": varios})
    return saida


def validar_cassetes(amostras_aghu: Iterable[Dict[str, Any]], cassetes: Iterable[Dict[str, Any]],
                     exigir_cassete_por_amostra: bool = True) -> List[str]:
    """Mensagens de erro (vazia = válido). Espera os cassetes já com letra (``letrar``)."""
    amostras = amostras_ordenadas(amostras_aghu)
    numeros = {str(a.get("amostra_aghu")) for a in amostras}
    erros: List[str] = []
    usadas = set()
    for c in cassetes:
        ident = c.get("identificacao") or "?"
        amostra = c.get("amostra_aghu")
        if amostra not in numeros:
            erros.append(f"{ident}: escolha a amostra de origem.")
        else:
            usadas.add(amostra)
        if not str(c.get("descricao") or "").strip():
            erros.append(f"{ident}: descreva o cassete.")
        if not c.get("fragmentos_varios") and c.get("fragmentos") in (None, ""):
            erros.append(f"{ident}: informe os fragmentos (1 a 10 ou vários).")
    if exigir_cassete_por_amostra:
        for a in amostras:
            if str(a.get("amostra_aghu")) not in usadas:
                erros.append(f"A amostra {a.get('amostra_aghu')} não tem cassete registrado.")
    return erros


def validar_dados_macroscopia(amostras_aghu: Iterable[Dict[str, Any]], dados: Dict[str, Any], concluindo: bool) -> List[str]:
    """Mensagens de erro do campo ``cassetes`` (só no "Concluído")."""
    cassetes = dados.get("cassetes")
    if cassetes in (None, []):
        return ["Registre ao menos um cassete."] if concluindo else []
    if not concluindo:
        return []
    return validar_cassetes(amostras_aghu, letrar(cassetes, amostras_aghu) or [])


def frase_fragmentos(c: Dict[str, Any]) -> str:
    if c.get("fragmentos_varios"):
        return f"{TEXTO_VARIOS} fragmentos"
    n = c.get("fragmentos")
    return f"{n} fragmento" + ("" if n == 1 else "s")


def montar_laudo_macroscopico(amostras_aghu: Iterable[Dict[str, Any]], cassetes: Iterable[Dict[str, Any]]) -> str:
    """Divisão das amostras em cassetes: uma linha por amostra com os seus cassetes e fragmentos.

    Não inclui dados do paciente (RNF007).
    """
    amostras = amostras_ordenadas(amostras_aghu)
    lista = letrar(cassetes, amostras) or []
    linhas: List[str] = []
    for a in amostras:
        numero = str(a.get("amostra_aghu"))
        desc = str(a.get("descricao") or "").strip()
        linhas.append(f"Amostra {numero}" + (f" - {desc}" if desc else "") + ":")
        proprios = [c for c in lista if c["amostra_aghu"] == numero]
        for c in proprios:
            linhas.append(f"  Cassete {c['identificacao']}: {str(c.get('descricao') or '').strip()} ({frase_fragmentos(c)}).")
        if not proprios:
            linhas.append("  Sem cassetes registrados.")
    linhas.append(f"Total: {len(lista)} cassete" + ("" if len(lista) == 1 else "s") + ".")
    return "\n".join(linhas)


def laudo_macroscopico(dados: Dict[str, Any], amostras_aghu: Iterable[Dict[str, Any]]) -> str:
    """Laudo macro = descrição macroscópica + divisão das amostras em cassetes.

    Macros antigas tinham um campo "laudo_macroscopico" digitado; ele vem por último, se existir.
    """
    from .mascaras_macro import descricao_texto  # import local: os dois módulos são puros

    amostras = list(amostras_aghu)
    partes = [descricao_texto(dados.get("descricao_macroscopica"), amostras, letrar(dados.get("cassetes"), amostras))]
    if dados.get("cassetes"):
        partes.append(montar_laudo_macroscopico(amostras, dados["cassetes"]))
    partes.append(str(dados.get("laudo_macroscopico") or "").strip())
    return "\n\n".join(p for p in partes if p)
