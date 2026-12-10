"""Motivos padronizados da devolução para correção.

Vêm do papel "Notificação de não conformidades" do Serviço de Anatomia Patológica (HC-UFPE),
que a Recepção preenche hoje à mão. O código é o que fica gravado; o rótulo é o texto do papel.
Mudar um rótulo não muda o histórico; remover um código exige manter o rótulo para os registros antigos.
"""
from typing import Dict, List

MOTIVOS_DEVOLUCAO: List[Dict[str, str]] = [
    {"codigo": "SEM_SOLICITACAO_OU_ETIQUETA", "rotulo": "Amostra sem solicitação ou sem etiqueta do AGHU"},
    {"codigo": "MATERIAL_NAO_CORRESPONDE", "rotulo": "Solicitação do exame não corresponde ao tipo de material enviado"},
    {"codigo": "SEM_DESCRICAO_NO_FRASCO", "rotulo": "Falta descrição do material no frasco"},
    {"codigo": "IDENTIFICACAO_ILEGIVEL", "rotulo": "Etiqueta, identificação do paciente na peça ou requisição ilegível"},
    {"codigo": "NUMERACAO_DOS_FRASCOS", "rotulo": "Numeração dos frascos não corresponde à numeração do AGHU"},
    {"codigo": "QUANTIDADE_DE_FRASCOS", "rotulo": "Quantidade de frascos não confere com o descrito no AGHU"},
    {"codigo": "LATERALIDADE", "rotulo": "Lateralidade divergente ou não informada"},
    {"codigo": "SEM_CARIMBO_OU_ASSINATURA", "rotulo": "Falta carimbo e/ou assinatura do médico responsável"},
    {"codigo": "ACONDICIONAMENTO", "rotulo": "Acondicionamento inadequado ou sem fixador"},
    {"codigo": "SOLICITACOES_DUPLICADAS", "rotulo": "Várias solicitações do mesmo exame em códigos diferentes",
     "orientacao": "Unir os diversos materiais em uma única solicitação."},
    {"codigo": "SEM_INFORMACOES_CLINICAS", "rotulo": "Não descreveu as peças no campo informações clínicas"},
    {"codigo": "SISCAN", "rotulo": "Formulário do Siscan não preenchido corretamente"},
    {"codigo": "SEM_AGENDAMENTO_CMCE", "rotulo": "Sem agendamento no sistema CMCE (SES-PE)"},
    {"codigo": "OUTROS", "rotulo": "Outros"},
]

ROTULO_MOTIVO: Dict[str, str] = {m["codigo"]: m["rotulo"] for m in MOTIVOS_DEVOLUCAO}
MOTIVO_OUTROS = "OUTROS"
