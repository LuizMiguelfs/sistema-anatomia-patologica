"""Máscaras da descrição macroscópica (HC5 RF015; reunião de 18/11).

Uma máscara é o texto que se repete na macro de um tipo de material, com lacunas só para o que
costuma mudar (quantidade, medida, cor...). Na tela, cada amostra da solicitação vira um card já
com a máscara do seu material e com o que veio do AGHU preenchido; quem faz a macro completa as
lacunas e o texto sai pronto.

LISTA PROVISÓRIA: a Jaque ficou de separar os exemplos do setor (carimbos de próstata, mama...).
Até lá, ficam as máscaras abaixo, escritas a partir dos exemplos da reunião. A ideia combinada é
cadastrá-las em Configurações; por ora, trocar só este arquivo (o front lê as definições da API).

Formato do texto da máscara:
  * ``{campo}`` é trocado pelo valor do campo; com ``"concorda": True`` vai para o plural quando a
    quantidade de fragmentos é maior que 1.
  * ``{quantidade}`` não é digitado no card: vem dos cassetes da amostra (soma dos fragmentos, ou
    "vários"), para a quantidade não ser preenchida duas vezes.
  * ``(singular|plural)`` escolhe a forma pela mesma quantidade.
Pontuação e espaços sobrando (campo opcional vazio) são limpos no fim.
"""
import re
from typing import Any, Dict, Iterable, List, Optional

_CORES = ["pardacento", "brancacento", "pardo-acastanhado", "acinzentado", "amarelado"]
_COMPLEMENTO = {"nome": "complemento", "rotulo": "Complemento", "tipo": "texto", "obrigatorio": False}

MASCARAS: List[Dict[str, Any]] = [
    {
        "codigo": "BIOPSIA", "nome": "Biópsia (fragmentos)",
        "materiais": ["biópsia", "core", "curetagem", "endométrio", "fragmento", "lesão"],
        "texto": "{quantidade} (fragmento|fragmentos) {forma}, {cor}, {consistencia}, medindo {medida} cm. "
                 "(Incluído|Incluídos) {inclusao}. {complemento}",
        "campos": [
            {"nome": "medida", "rotulo": "Medida (cm)", "tipo": "texto", "obrigatorio": True, "exemplo": "0,2 a 0,5"},
            {"nome": "forma", "rotulo": "Forma", "tipo": "opcao", "obrigatorio": True, "concorda": True,
             "opcoes": ["irregular", "filiforme", "laminar"]},
            {"nome": "cor", "rotulo": "Cor", "tipo": "opcao", "obrigatorio": True, "concorda": True, "opcoes": _CORES},
            {"nome": "consistencia", "rotulo": "Consistência", "tipo": "opcao", "obrigatorio": True, "concorda": True,
             "opcoes": ["elástico", "firme", "amolecido"]},
            {"nome": "inclusao", "rotulo": "Inclusão", "tipo": "opcao", "obrigatorio": True,
             "opcoes": ["em totalidade", "parcialmente"]},
            _COMPLEMENTO,
        ],
    },
    {
        "codigo": "PROSTATA", "nome": "Biópsia de próstata",
        "materiais": ["biópsia de próstata"],
        "texto": "{quantidade} (fragmento filiforme|fragmentos filiformes), {cor}, (elástico|elásticos), medindo {medida} cm "
                 "de comprimento e 0,1 cm de diâmetro. (Incluído|Incluídos) em totalidade. {complemento}",
        "campos": [
            {"nome": "medida", "rotulo": "Comprimento (cm)", "tipo": "texto", "obrigatorio": True, "exemplo": "0,8 a 1,6"},
            {"nome": "cor", "rotulo": "Cor", "tipo": "opcao", "obrigatorio": True, "concorda": True, "opcoes": _CORES},
            _COMPLEMENTO,
        ],
    },
    {
        "codigo": "POLIPO", "nome": "Pólipo",
        "materiais": ["pólipo"],
        "texto": "Pólipo de superfície {superficie}, medindo {dimensoes} cm, com pedículo de {pediculo} cm. "
                 "Base de implantação marcada com tinta nanquim. Incluído em totalidade. {complemento}",
        "campos": [
            {"nome": "dimensoes", "rotulo": "Dimensões (cm)", "tipo": "texto", "obrigatorio": True, "exemplo": "1,2 x 0,8 x 0,6"},
            {"nome": "pediculo", "rotulo": "Pedículo (cm)", "tipo": "texto", "obrigatorio": True, "exemplo": "0,3"},
            {"nome": "superficie", "rotulo": "Superfície", "tipo": "opcao", "obrigatorio": True,
             "opcoes": ["lobulada", "lisa", "granular"]},
            _COMPLEMENTO,
        ],
    },
    {
        "codigo": "VESICULA", "nome": "Vesícula biliar",
        "materiais": ["vesícula", "colecistectomia"],
        "texto": "Vesícula biliar medindo {dimensoes} cm, serosa {serosa}. Parede com {espessura} cm de espessura "
                 "e mucosa aveludada. Contém {conteudo}. {complemento}",
        "campos": [
            {"nome": "dimensoes", "rotulo": "Dimensões (cm)", "tipo": "texto", "obrigatorio": True, "exemplo": "8,0 x 3,0 x 2,5"},
            {"nome": "espessura", "rotulo": "Parede (cm)", "tipo": "texto", "obrigatorio": True, "exemplo": "0,3"},
            {"nome": "serosa", "rotulo": "Serosa", "tipo": "opcao", "obrigatorio": True,
             "opcoes": ["lisa e brilhante", "opaca", "com aderências"]},
            {"nome": "conteudo", "rotulo": "Conteúdo", "tipo": "opcao", "obrigatorio": True,
             "opcoes": ["cálculos amarelados", "cálculos enegrecidos", "bile esverdeada, sem cálculos"]},
            _COMPLEMENTO,
        ],
    },
    {
        "codigo": "PECA", "nome": "Peça cirúrgica",
        "materiais": [],  # padrão para o que não é biópsia, pólipo ou vesícula
        "texto": "{material} medindo {dimensoes} cm, superfície externa {superficie}. Aos cortes, {achado}. {complemento}",
        "campos": [
            {"nome": "material", "rotulo": "Material", "tipo": "texto", "obrigatorio": True, "do_aghu": True},
            {"nome": "dimensoes", "rotulo": "Dimensões (cm)", "tipo": "texto", "obrigatorio": True, "exemplo": "6,5 x 4,0 x 2,5"},
            {"nome": "superficie", "rotulo": "Superfície externa", "tipo": "opcao", "obrigatorio": True,
             "opcoes": ["lisa e brilhante", "irregular", "com área cruenta"]},
            {"nome": "achado", "rotulo": "Aos cortes", "tipo": "texto", "obrigatorio": True,
             "exemplo": "nódulo brancacento e firme de 1,8 cm"},
            _COMPLEMENTO,
        ],
    },
    {
        "codigo": "LIVRE", "nome": "Texto livre", "materiais": [],
        "texto": "{texto}",
        "campos": [{"nome": "texto", "rotulo": "Descrição", "tipo": "texto_longo", "obrigatorio": True}],
    },
]

POR_CODIGO: Dict[str, Dict[str, Any]] = {m["codigo"]: m for m in MASCARAS}
MASCARA_LIVRE = "LIVRE"
MAX_VALOR = 500


def mascara_do_material(descricao: Optional[str]) -> str:
    """Máscara sugerida pelo material do AGHU (a mais específica primeiro; peça cirúrgica no resto)."""
    texto = str(descricao or "").lower()
    candidatas = [(len(chave), m["codigo"]) for m in MASCARAS for chave in m["materiais"] if chave in texto]
    return max(candidatas)[1] if candidatas else "PECA"


def _chave_amostra(valor: Any):
    v = str(valor if valor is not None else "")
    return (0, int(v), v) if v.isdigit() else (1, 0, v)


def card_padrao(amostra: Dict[str, Any]) -> Dict[str, Any]:
    """Card de uma amostra: a máscara do material, a primeira opção de cada lista e o que vem do AGHU."""
    mascara = POR_CODIGO[mascara_do_material(amostra.get("descricao"))]
    valores: Dict[str, Any] = {}
    for campo in mascara["campos"]:
        if campo.get("do_aghu"):
            valores[campo["nome"]] = str(amostra.get("descricao") or "").strip()
        elif campo["tipo"] == "opcao":
            valores[campo["nome"]] = campo["opcoes"][0]
    return {"amostra_aghu": str(amostra.get("amostra_aghu")), "mascara": mascara["codigo"], "valores": valores}


def cards_padrao(amostras: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Um card por amostra da solicitação, na ordem do AGHU."""
    return [card_padrao(a) for a in sorted(amostras, key=lambda a: _chave_amostra(a.get("amostra_aghu")))]


def completar(cards: Optional[List[Dict[str, Any]]], amostras: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Os cards gravados, mais um card padrão para cada amostra que ainda não tem (na ordem do AGHU)."""
    lista = list(amostras)
    gravados = {str(c.get("amostra_aghu")): c for c in cards or []}
    saida = [gravados.get(str(a.get("amostra_aghu"))) or card_padrao(a)
             for a in sorted(lista, key=lambda a: _chave_amostra(a.get("amostra_aghu")))]
    # Descrição geral (texto antigo, sem amostra) fica no topo.
    return [c for c in cards or [] if c.get("amostra_aghu") in (None, "")] + saida


def normalizar_descricao(valor: Any) -> Optional[List[Dict[str, Any]]]:
    """Confere o formato dos cards e devolve só o que se conhece. ValueError em português.

    Texto solto (descrições antigas, digitadas numa caixa só) vira um card de texto livre sem amostra.
    """
    if valor is None or valor == [] or (isinstance(valor, str) and not valor.strip()):
        return None
    if isinstance(valor, str):
        return [{"amostra_aghu": None, "mascara": MASCARA_LIVRE, "valores": {"texto": valor.strip()[:5000]}}]
    if not isinstance(valor, list) or not all(isinstance(c, dict) for c in valor) or len(valor) > 100:
        raise ValueError("a descrição por amostra está em formato inválido.")
    saida = []
    for card in valor:
        mascara = POR_CODIGO.get(str(card.get("mascara") or ""))
        if not mascara:
            raise ValueError(f"máscara não prevista: {card.get('mascara') or 'vazia'}.")
        valores = card.get("valores") or {}
        if not isinstance(valores, dict):
            raise ValueError("os valores da máscara estão em formato inválido.")
        limpos: Dict[str, Any] = {}
        for campo in mascara["campos"]:
            bruto = valores.get(campo["nome"])
            if bruto in (None, ""):
                continue
            if isinstance(bruto, bool) or not isinstance(bruto, (str, int)):
                raise ValueError(f"valor inválido em '{campo['rotulo']}'.")
            texto = str(bruto).strip()
            limite = 5000 if campo["tipo"] == "texto_longo" else MAX_VALOR
            if len(texto) > limite:
                raise ValueError(f"'{campo['rotulo']}' passa de {limite} caracteres.")
            if campo["tipo"] == "numero":
                if not texto.isdigit() or not 1 <= int(texto) <= 999:
                    raise ValueError(f"'{campo['rotulo']}' deve ser um número de 1 a 999.")
                limpos[campo["nome"]] = int(texto)
            elif campo["tipo"] == "opcao" and texto not in campo["opcoes"]:
                raise ValueError(f"opção inválida em '{campo['rotulo']}'.")
            elif texto:
                limpos[campo["nome"]] = texto
        amostra = card.get("amostra_aghu")
        saida.append({"amostra_aghu": None if amostra in (None, "") else str(amostra)[:10],
                      "mascara": mascara["codigo"], "valores": limpos})
    return saida


VARIOS = "vários"


def usa_quantidade(card: Dict[str, Any]) -> bool:
    """A máscara do card fala da quantidade de fragmentos (que vem dos cassetes)."""
    mascara = POR_CODIGO.get(card.get("mascara") or "", POR_CODIGO[MASCARA_LIVRE])
    return "{quantidade}" in mascara["texto"]


def quantidade_da_amostra(cassetes: Optional[Iterable[Dict[str, Any]]], amostra: Any) -> Any:
    """Fragmentos da amostra somados dos seus cassetes: um número, "vários" ou None (sem cassete)."""
    proprios = [c for c in cassetes or [] if str(c.get("amostra_aghu")) == str(amostra)]
    if not proprios:
        return None
    if any(c.get("fragmentos_varios") for c in proprios):
        return VARIOS
    total = sum(int(c.get("fragmentos") or 0) for c in proprios)
    return total or None


def faltando(card: Dict[str, Any], quantidade: Any = None) -> List[str]:
    """Rótulos dos campos obrigatórios ainda vazios no card (e os fragmentos, se a máscara os usa)."""
    mascara = POR_CODIGO.get(card.get("mascara") or "", POR_CODIGO[MASCARA_LIVRE])
    valores = card.get("valores") or {}
    falta = [c["rotulo"] for c in mascara["campos"] if c.get("obrigatorio") and valores.get(c["nome"]) in (None, "")]
    if usa_quantidade(card) and quantidade in (None, ""):
        falta.insert(0, "Fragmentos nos cassetes")
    return falta


def _plural(palavra: str) -> str:
    return " ".join(p + ("es" if p.endswith(("r", "z")) else "s") for p in palavra.split(" ")) if palavra else palavra


def texto_do_card(card: Dict[str, Any], quantidade: Any = None) -> str:
    """Texto da máscara com os valores do card e a quantidade de fragmentos dos cassetes."""
    mascara = POR_CODIGO.get(card.get("mascara") or "", POR_CODIGO[MASCARA_LIVRE])
    valores = {**(card.get("valores") or {}), "quantidade": "" if quantidade is None else quantidade}
    plural = quantidade == VARIOS or (isinstance(quantidade, int) and quantidade > 1)
    concorda = {c["nome"] for c in mascara["campos"] if c.get("concorda")}

    def valor(m: "re.Match[str]") -> str:
        nome = m.group(1)
        v = str(valores.get(nome) if valores.get(nome) is not None else "").strip()
        return _plural(v) if plural and nome in concorda else v

    texto = re.sub(r"\(([^()|]*)\|([^()|]*)\)", lambda m: m.group(2 if plural else 1), mascara["texto"])
    texto = re.sub(r"\{(\w+)\}", valor, texto)
    texto = re.sub(r"\s+([.,])", r"\1", texto)
    texto = re.sub(r"\s{2,}", " ", texto).strip()
    return texto[:1].upper() + texto[1:]


def descricao_texto(cards: Any, amostras: Iterable[Dict[str, Any]],
                    cassetes: Optional[Iterable[Dict[str, Any]]] = None) -> str:
    """Descrição macroscópica corrida: uma linha por amostra com o card completo.

    Amostras sem descrição levam "Idem" (o setor descreve tudo na primeira e repete nas demais).
    A quantidade de fragmentos de cada amostra vem dos cassetes.
    """
    if isinstance(cards, str):  # descrições antigas, digitadas numa caixa só
        return cards.strip()
    lista = cards or []
    cassetes = list(cassetes or [])
    qtd = {str(a.get("amostra_aghu")): quantidade_da_amostra(cassetes, a.get("amostra_aghu")) for a in amostras}
    amostras_ord = sorted(amostras, key=lambda a: _chave_amostra(a.get("amostra_aghu")))
    linhas = [texto_do_card(c) for c in lista if c.get("amostra_aghu") in (None, "") and not faltando(c)]
    por_amostra = {str(c.get("amostra_aghu")): c for c in lista if c.get("amostra_aghu") not in (None, "")}
    alguma = bool(linhas) or any(not faltando(c, qtd.get(n)) for n, c in por_amostra.items())
    for a in amostras_ord:
        numero = str(a.get("amostra_aghu"))
        desc = str(a.get("descricao") or "").strip()
        card = por_amostra.get(numero)
        rotulo = f"Amostra {numero}" + (f" ({desc})" if desc else "")
        if card and not faltando(card, qtd.get(numero)):
            linhas.append(f"{rotulo}: {texto_do_card(card, qtd.get(numero))}")
        elif alguma:
            linhas.append(f"{rotulo}: idem.")
    return "\n".join(linhas)


def validar_descricao(cards: Optional[List[Dict[str, Any]]],
                      cassetes: Optional[Iterable[Dict[str, Any]]] = None) -> List[str]:
    """Ao concluir: pelo menos uma amostra descrita por completo (com os fragmentos nos cassetes)."""
    cassetes = list(cassetes or [])
    if cards and any(not faltando(c, quantidade_da_amostra(cassetes, c.get("amostra_aghu"))) for c in cards):
        return []
    return ["descreva pelo menos uma amostra (preencha os campos da máscara e os cassetes)."]
