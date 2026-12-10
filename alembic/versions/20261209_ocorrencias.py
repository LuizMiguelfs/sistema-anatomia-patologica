"""Ocorrências da solicitação: devolução para correção (motivos do papel de não conformidade),
reapresentação e cancelamento; solicitante do AGHU na solicitação; sem encaminhamento à Recepção.

- `solicitacao_inconformidades` ganha `tipo` (DEVOLUCAO ou CANCELAMENTO), `motivos` (JSON com os
  códigos dos motivos padronizados), `observacao` e `resolvido_por`. Registros antigos ficam com
  `tipo` nulo e continuam legíveis.
- `solicitacoes_exame` ganha `origem_aghu`, `unidade_solicitante` e `especialidade_solicitante`,
  copiados do AGHU na abertura (o export não traz o médico solicitante).
- Depois da retirada, nenhuma fase devolve o exame à Recepção: para corrigir, a solicitação é
  cancelada e o setor de origem abre outra no AGHU. As transições ENCAMINHAMENTO -> RECEPCAO
  ficam inativas (o histórico continua apontando para elas).

Revision ID: 20261209_ocorrencias
Revises: 20261209_urgencia_sem_aghu
"""
import sqlalchemy as sa
from alembic import op

revision = "20261209_ocorrencias"
down_revision = "20261209_urgencia_sem_aghu"
branch_labels = None
depends_on = None

_OCORRENCIAS = {
    "tipo": sa.String(20),
    "motivos": sa.Text(),
    "observacao": sa.Text(),
    "resolvido_por": sa.String(100),
}
_SOLICITACAO = {
    "origem_aghu": sa.String(40),
    "unidade_solicitante": sa.String(120),
    "especialidade_solicitante": sa.String(120),
}


def _colunas(tabela: str) -> set:
    """Colunas atuais da tabela (o create_all pode já tê-las criado em desenvolvimento)."""
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabela)}


def upgrade() -> None:
    """Acrescenta as colunas e desativa o encaminhamento de volta à Recepção."""
    for tabela, colunas in (("solicitacao_inconformidades", _OCORRENCIAS), ("solicitacoes_exame", _SOLICITACAO)):
        existentes = _colunas(tabela)
        for nome, tipo in colunas.items():
            if nome not in existentes:
                op.add_column(tabela, sa.Column(nome, tipo, nullable=True))
    op.execute("UPDATE fluxo_transicoes SET ativo = 0 WHERE tipo = 'ENCAMINHAMENTO' AND etapa_destino = 'RECEPCAO'")


def downgrade() -> None:
    """Reativa o encaminhamento à Recepção e remove as colunas (exige backup antes)."""
    op.execute("UPDATE fluxo_transicoes SET ativo = 1 WHERE tipo = 'ENCAMINHAMENTO' AND etapa_destino = 'RECEPCAO'")
    for tabela, colunas in (("solicitacao_inconformidades", _OCORRENCIAS), ("solicitacoes_exame", _SOLICITACAO)):
        existentes = _colunas(tabela)
        with op.batch_alter_table(tabela) as batch:
            for nome in colunas:
                if nome in existentes:
                    batch.drop_column(nome)
