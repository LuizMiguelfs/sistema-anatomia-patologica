"""Textos FICTÍCIOS da carga de demonstração, variados pelo material de cada amostra.

Servem só para a demonstração ter macroscopias, lâminas, pré-laudos e diagnósticos diferentes
entre os exames (não são modelos de laudo do setor). Tudo é determinístico: o mesmo número de
solicitação gera sempre o mesmo texto.
"""
import random
from typing import Any, Dict, List, Tuple

from src.helpers import mascaras_macro
from src.helpers.macroscopia_cassetes import amostras_ordenadas

#: Materiais pequenos: vão inteiros em um cassete por amostra.
_PEQUENOS = ("biópsia", "pólipo", "curetagem", "core", "lesão", "fragmentos de ressecção", "endométrio")

#: Diagnósticos fictícios por palavra do material: (pré-laudo do residente, diagnóstico validado).
_MICRO: List[Tuple[str, str, str]] = [
    ("gástrica", "Mucosa gástrica com infiltrado linfoplasmocitário na lâmina própria e estruturas bacilares sugestivas de H. pylori.",
     "Gastrite crônica moderada, em atividade leve, associada a Helicobacter pylori. Ausência de metaplasia intestinal."),
    ("duodeno", "Mucosa duodenal com vilosidades preservadas e relação vilo-cripta habitual.",
     "Mucosa duodenal sem alterações histológicas significativas."),
    ("esôfago", "Epitélio escamoso com hiperplasia da camada basal e raros eosinófilos intraepiteliais.",
     "Esofagite de refluxo leve. Negativo para metaplasia intestinal e displasia."),
    ("colo uterino", "Epitélio escamoso com atipias coilocitóticas restritas ao terço inferior.",
     "Lesão intraepitelial escamosa de baixo grau (NIC I). Margens não avaliáveis em biópsia."),
    ("pele", "Proliferação de células basaloides em ninhos com paliçada periférica, restrita à derme superficial.",
     "Carcinoma basocelular nodular. Margens laterais e profunda livres."),
    ("lábio", "Epitélio escamoso com queratinização e atipias leves, sem invasão do córion.",
     "Queilite actínica com displasia leve. Ausência de invasão."),
    ("pólipo", "Pólipo com glândulas alongadas, núcleos pseudoestratificados e displasia de baixo grau.",
     "Adenoma tubular com displasia de baixo grau. Base de implantação livre."),
    ("próstata", "Fragmentos de próstata com glândulas pequenas e infiltrativas em parte das amostras.",
     "Adenocarcinoma acinar de próstata, Gleason 3+3=6 (grupo de grau 1), em 2 de 6 fragmentos."),
    ("mama", "Neoplasia de padrão ductal infiltrativo, com formação tubular em menos de 10% da lesão.",
     "Carcinoma invasivo de tipo não especial, grau histológico 2. Pesquisar receptores hormonais (IHQ)."),
    ("apendicectomia", "Parede apendicular com infiltrado neutrofílico transmural e serosite fibrinopurulenta.",
     "Apendicite aguda supurativa com periapendicite."),
    ("colecistectomia", "Parede vesicular espessada por fibrose, com seios de Rokitansky-Aschoff.",
     "Colecistite crônica calculosa."),
    ("vesícula", "Parede vesicular espessada por fibrose, com seios de Rokitansky-Aschoff.",
     "Colecistite crônica calculosa."),
    ("histerectomia", "Miométrio com nódulos de células fusiformes em feixes, sem atipias ou mitoses.",
     "Leiomiomas uterinos. Endométrio em fase proliferativa. Colo uterino com cervicite crônica."),
    ("miomectomia", "Nódulo de células musculares lisas em feixes entrelaçados, sem atipias.",
     "Leiomioma uterino."),
    ("endométrio", "Glândulas endometriais tubulares com mitoses e estroma celular.",
     "Endométrio proliferativo. Ausência de hiperplasia atípica."),
    ("tireoid", "Nódulo com papilas revestidas por células com núcleos claros e fendas nucleares.",
     "Carcinoma papilífero de tireoide, variante clássica, medindo 1,2 cm. Margens livres."),
    ("linfonodo", "Linfonodo com arquitetura preservada e hiperplasia folicular reacional.",
     "Linfadenite reacional inespecífica. Negativo para neoplasia."),
    ("hepática", "Parênquima hepático com esteatose macrovesicular em cerca de 30% dos hepatócitos.",
     "Esteato-hepatite leve, sem fibrose significativa (estadiamento 1)."),
    ("colectomia", "Neoplasia glandular infiltrando até a subserosa, com necrose suja.",
     "Adenocarcinoma de cólon moderadamente diferenciado (pT3). Ver avaliação dos linfonodos."),
    ("ressecção transuretral", "Fragmentos com hiperplasia glandular e estromal da próstata.",
     "Hiperplasia nodular da próstata. Negativo para neoplasia nos fragmentos examinados."),
    ("mastectomia", "Neoplasia ductal infiltrativa medindo 2,3 cm, com componente in situ associado.",
     "Carcinoma invasivo de tipo não especial, grau 2, medindo 2,3 cm. Margens livres."),
]
_MICRO_PADRAO = ("Tecido com processo inflamatório crônico inespecífico.",
                 "Processo inflamatório crônico inespecífico. Ausência de malignidade nesta amostra.")

_CITO: List[Tuple[str, str, str]] = [
    ("esfregaço", "Células escamosas superficiais e intermediárias, sem atipias. Flora de bacilos de Döderlein.",
     "Negativo para lesão intraepitelial ou malignidade (Bethesda)."),
    ("tireoide", "Coloide abundante e células foliculares em arranjos planos, sem atipias.",
     "Bethesda II: benigno, compatível com nódulo coloide."),
    ("linfonodo", "População linfoide polimórfica, com macrófagos de corpos tingíveis.",
     "Esfregaço compatível com linfonodo reacional. Negativo para células neoplásicas."),
    ("pleural", "Células mesoteliais reativas, linfócitos e macrófagos.",
     "Negativo para células neoplásicas. Derrame de padrão linfocitário."),
    ("ascítico", "Células mesoteliais e macrófagos em fundo proteináceo.",
     "Negativo para células neoplásicas."),
    ("brônquico", "Células colunares ciliadas e macrófagos alveolares.",
     "Negativo para células neoplásicas."),
]

_DESCRICOES_CASSETE = ["Margem cirúrgica", "Lesão - corte central", "Lesão e superfície externa", "Parênquima adjacente",
                       "Base de implantação", "Área macroscopicamente normal"]


def _sorteio(numero: Any) -> random.Random:
    return random.Random(int(str(numero)[-6:]) if str(numero)[-6:].isdigit() else 0)


def _pequeno(descricao: str) -> bool:
    texto = descricao.lower()
    return any(p in texto for p in _PEQUENOS)


def _medida(r: random.Random, de: int, ate: int) -> str:
    return f"0,{r.randint(de, ate)}"


def _dimensoes(r: random.Random, maior: int) -> str:
    return f"{r.randint(maior // 2, maior)},{r.randint(0, 9)} x {r.randint(1, 4)},{r.randint(0, 9)} x {r.randint(1, 3)},{r.randint(0, 9)}"


def _card(amostra: Dict[str, Any], r: random.Random) -> Dict[str, Any]:
    """Card da máscara do material, com valores fictícios nas lacunas (como a pessoa digitaria)."""
    card = mascaras_macro.card_padrao(amostra)
    v = card["valores"]
    m = card["mascara"]
    opcoes = {c["nome"]: c.get("opcoes") or [] for c in mascaras_macro.POR_CODIGO[m]["campos"]}
    for nome, lista in opcoes.items():
        if lista and nome not in ("inclusao",):
            v[nome] = r.choice(lista[:3])
    if m == "BIOPSIA":
        v.update(quantidade=r.randint(1, 6), medida=f"{_medida(r, 1, 2)} a {_medida(r, 3, 6)}")
    elif m == "PROSTATA":
        v.update(quantidade=r.randint(1, 3), medida=f"{r.randint(0, 1)},{r.randint(4, 9)} a 1,{r.randint(0, 8)}")
    elif m == "POLIPO":
        v.update(dimensoes=_dimensoes(r, 2), pediculo=_medida(r, 2, 8))
    elif m == "VESICULA":
        v.update(dimensoes=_dimensoes(r, 9), espessura=_medida(r, 2, 6))
    else:
        v.update(dimensoes=_dimensoes(r, 9), achado=r.choice([
            f"nódulo brancacento e firme de {r.randint(1, 3)},{r.randint(0, 9)} cm, distando {r.randint(2, 9)} mm da margem",
            "parênquima pardo-avermelhado, homogêneo, sem lesões macroscópicas",
            f"área irregular e endurecida de {r.randint(1, 4)},{r.randint(0, 9)} cm, de limites imprecisos",
        ]))
    return card


def macroscopia(solicitacao: Dict[str, Any], completa: bool = True) -> Dict[str, Any]:
    """Descrição macroscópica (um card de máscara por amostra) e cassetes, variados pelo material.

    Biópsias e pólipos vão inteiros num cassete; peças maiores geram dois a quatro cassetes, um
    deles com "vários" fragmentos. Em parte dos exames só a primeira amostra é descrita e as
    demais saem como "idem", como o setor faz. ``completa=False`` é um rascunho: só a primeira
    amostra descrita e com cassete.
    """
    r = _sorteio(solicitacao["solicitacao_aghu"])
    amostras = amostras_ordenadas(solicitacao["amostras"])
    so_a_primeira = not completa or r.random() < 0.4
    cards, cassetes = [], []
    for n, amostra in enumerate(amostras):
        desc = str(amostra.get("descricao") or "Material")
        numero = str(amostra["amostra_aghu"])
        cards.append(_card(amostra, r) if n == 0 or not so_a_primeira else mascaras_macro.card_padrao(amostra))
        if not completa and n > 0:
            continue
        if _pequeno(desc):
            frag = cards[-1]["valores"].get("quantidade") or r.randint(1, 6)
            cassetes.append({"amostra_aghu": numero, "descricao": "Fragmentos em totalidade",
                             "fragmentos": min(int(frag), 10), "fragmentos_varios": False})
        else:
            qtd = r.randint(2, 4)
            for k in range(qtd):
                varios = k == qtd - 1
                cassetes.append({"amostra_aghu": numero, "descricao": _DESCRICOES_CASSETE[k % len(_DESCRICOES_CASSETE)],
                                 "fragmentos": None if varios else r.randint(1, 4), "fragmentos_varios": varios})
    return {"descricao_macroscopica": cards, "cassetes": cassetes}


def coloracoes_especiais(solicitacao: Dict[str, Any]) -> List[str]:
    """Colorações especiais fictícias feitas no processamento (Giemsa no estômago, PAS na pele...)."""
    texto = " ".join(str(a.get("descricao") or "") for a in solicitacao["amostras"]).lower()
    if "gástrica" in texto:
        return ["GI"]
    if "pele" in texto or "hepática" in texto:
        return ["PAS"] if "pele" in texto else ["TRI", "PERLS"]
    return []


def microscopia(solicitacao: Dict[str, Any]) -> Dict[str, str]:
    """Pré-laudo e diagnóstico fictícios pelo material (citologia usa os textos de citologia)."""
    texto = " ".join(str(a.get("descricao") or "") for a in solicitacao["amostras"]).lower()
    banco = _CITO if solicitacao["tipo_exame"] in ("CG", "CCV") else _MICRO
    for chave, pre, diag in banco:
        if chave in texto:
            return {"pre_laudo": pre, "diagnostico": diag}
    pre, diag = _MICRO_PADRAO
    return {"pre_laudo": pre, "diagnostico": diag}


def processamento_cito(solicitacao: Dict[str, Any]) -> Dict[str, Any]:
    """Processamento citológico fictício: líquido centrifugado, às vezes com cell-block."""
    r = _sorteio(solicitacao["solicitacao_aghu"])
    texto = " ".join(str(a.get("descricao") or "") for a in solicitacao["amostras"]).lower()
    liquido = any(p in texto for p in ("líquido", "lavado", "urina"))
    return {"material_liquido": liquido, "cell_block": liquido and r.random() < 0.5,
            "qtd_laminas": r.randint(1, 4), "coloracao": "Papanicolaou" if solicitacao["tipo_exame"] == "CCV" else "Giemsa e Papanicolaou"}


def congelacao(solicitacao: Dict[str, Any], completa: bool = True) -> Dict[str, Any]:
    """Congelação fictícia."""
    r = _sorteio(solicitacao["solicitacao_aghu"])
    desc = str(solicitacao["amostras"][0].get("descricao") or "material")
    dados: Dict[str, Any] = {
        "analise_preliminar": f"{desc}: fragmento {r.choice(['firme', 'elástico'])}, {r.choice(['pardacento', 'brancacento'])}, "
                              f"medindo {r.randint(1, 3)},{r.randint(0, 9)} cm.",
    }
    if completa:
        dados["resultado"] = r.choice([
            "Negativo para malignidade na amostra examinada.",
            "Positivo para malignidade: carcinoma. Aguardar o exame em parafina.",
            "Margem livre de neoplasia na amostra examinada.",
        ])
        dados["bloco_avisado"] = True
    return dados


def ihq(solicitacao: Dict[str, Any], completa: bool = True) -> Dict[str, Any]:
    """IHQ fictícia pelo painel descrito no bloco."""
    texto = " ".join(str(a.get("descricao") or "") for a in solicitacao["amostras"]).lower()
    if "linfoma" in texto:
        marcadores, resultado = "CD20, CD3, CD10, BCL2, Ki-67", "CD20 positivo difuso; CD3 negativo nas células neoplásicas; Ki-67 em 40%. Compatível com linfoma B de grandes células."
    elif "mama" in texto or "receptores" in texto:
        marcadores, resultado = "RE, RP, HER2, Ki-67", "RE positivo (90%, forte); RP positivo (60%); HER2 escore 1+ (negativo); Ki-67 em 15%."
    elif "pulmão" in texto:
        marcadores, resultado = "TTF-1, napsina A, p40, CK7", "TTF-1 e napsina A positivos; p40 negativo. Perfil de adenocarcinoma pulmonar."
    elif "melanoc" in texto:
        marcadores, resultado = "S100, SOX10, Melan-A, HMB-45", "S100, SOX10 e Melan-A positivos. Compatível com lesão melanocítica."
    else:
        marcadores, resultado = "Ki-67", "Índice de proliferação Ki-67 em 20% das células neoplásicas."
    dados: Dict[str, Any] = {"marcadores": marcadores, "qtd_laminas": len(marcadores.split(","))}
    if completa:
        dados["resultado"] = resultado
    return dados


def revisao(solicitacao: Dict[str, Any]) -> Dict[str, Any]:
    """Revisão de lâminas externas fictícia."""
    r = _sorteio(solicitacao["solicitacao_aghu"])
    texto = str(solicitacao["amostras"][0].get("descricao") or "")
    qtd = int("".join(c for c in texto.split("(")[-1] if c.isdigit()) or 3)
    return {"qtd_laminas": qtd,
            "pre_laudo": "Lâminas externas coradas em HE, de boa qualidade técnica, representativas da lesão descrita.",
            "diagnostico": r.choice(["Concordante com o laudo de origem.",
                                     "Concordante com o laudo de origem; acrescenta-se invasão perineural.",
                                     "Discordante: os achados favorecem lesão benigna. Sugere-se IHQ."])}
