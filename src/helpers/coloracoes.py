"""Colorações das lâminas do Processamento Técnico (HE padrão e as especiais).

LISTA PROVISÓRIA: na reunião de 18/11 ficou combinado deixar a lista pronta no sistema (são
cerca de 20 e quase não mudam), com nome e código enviados pela Jaque/Silvana. Até a lista
oficial chegar, ficam as colorações especiais mais usadas em anatomia patológica; a planilha
interna usa "GI" (Giemsa) e "AB" (Alcian blue) na coluna "Col. Esp.". Trocar só este arquivo.
"""
from typing import Dict, List

#: Todo cassete gera uma lâmina em HE (a coloração padrão).
COLORACAO_PADRAO = "HE"

COLORACOES: List[Dict[str, str]] = [
    {"codigo": "HE", "nome": "Hematoxilina-eosina (HE)"},
    {"codigo": "GI", "nome": "Giemsa"},
    {"codigo": "AB", "nome": "Alcian blue"},
    {"codigo": "PAS", "nome": "PAS"},
    {"codigo": "PASD", "nome": "PAS com diastase"},
    {"codigo": "TRI", "nome": "Tricrômico de Masson"},
    {"codigo": "RET", "nome": "Reticulina"},
    {"codigo": "PERLS", "nome": "Perls (ferro)"},
    {"codigo": "ZN", "nome": "Ziehl-Neelsen"},
    {"codigo": "GRO", "nome": "Grocott"},
    {"codigo": "MUC", "nome": "Mucicarmim"},
    {"codigo": "VC", "nome": "Vermelho Congo"},
    {"codigo": "FM", "nome": "Fontana-Masson"},
    {"codigo": "VER", "nome": "Verhoeff (fibras elásticas)"},
    {"codigo": "GRAM", "nome": "Gram"},
]

CODIGOS = {c["codigo"] for c in COLORACOES}
NOME = {c["codigo"]: c["nome"] for c in COLORACOES}
