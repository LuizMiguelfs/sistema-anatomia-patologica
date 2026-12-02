"""Urgência das solicitações: origem registrada, marcação manual auditada e Congelação sempre urgente.

- `urgencia_origem`: TIPO_EXAME (Congelação), AGHU (veio no pedido) ou MANUAL (marcada no SAP).
- `urgencia_motivo`, `urgencia_por`, `urgencia_em`: última marcação ou retirada manual.
- Correção de dados: toda Congelação (CO) passa a urgente, e as urgentes antigas recebem a origem.
- Triggers que impedem gravar uma Congelação sem urgência.

Revision ID: 20261202_urgencia
Revises: 20261130_entrada_codigo
"""
import sqlalchemy as sa
from alembic import op

from src.models.solicitacao import instalar_protecao_urgencia_congelacao

revision = "20261202_urgencia"
down_revision = "20261130_entrada_codigo"
branch_labels = None
depends_on = None

_COLUNAS = {
    "urgencia_origem": sa.String(20),
    "urgencia_motivo": sa.Text(),
    "urgencia_por": sa.String(100),
    "urgencia_em": sa.String(40),
}


def _colunas_existentes() -> set:
    """Colunas atuais de `solicitacoes_exame` (o create_all pode já tê-las criado em desenvolvimento)."""
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns("solicitacoes_exame")}


def upgrade() -> None:
    """Acrescenta a origem da urgência, corrige Congelações sem urgência e instala os triggers."""
    existentes = _colunas_existentes()
    for coluna, tipo in _COLUNAS.items():
        if coluna not in existentes:
            op.add_column("solicitacoes_exame", sa.Column(coluna, tipo, nullable=True))
    # Congelação é sempre urgente: corrige registros antigos antes de o trigger passar a exigir.
    op.execute("UPDATE solicitacoes_exame SET urgente = 1 WHERE tipo_exame = 'CO' AND urgente = 0")
    op.execute("UPDATE solicitacoes_exame SET urgencia_origem = 'TIPO_EXAME' "
               "WHERE tipo_exame = 'CO' AND urgencia_origem IS NULL")
    # Antes desta versão só o AGHU marcava as demais como urgentes.
    op.execute("UPDATE solicitacoes_exame SET urgencia_origem = 'AGHU' "
               "WHERE urgente = 1 AND urgencia_origem IS NULL")
    instalar_protecao_urgencia_congelacao(op.get_bind())


def downgrade() -> None:
    """Remove os triggers e as colunas desta entrega (exige backup antes de aplicar)."""
    op.execute("DROP TRIGGER IF EXISTS solicitacoes_exame_congelacao_urgente_ins")
    op.execute("DROP TRIGGER IF EXISTS solicitacoes_exame_congelacao_urgente_upd")
    existentes = _colunas_existentes()
    with op.batch_alter_table("solicitacoes_exame") as batch:
        for coluna in _COLUNAS:
            if coluna in existentes:
                batch.drop_column(coluna)
