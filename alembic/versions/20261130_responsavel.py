"""Responsável atual pela macroscopia."""
import sqlalchemy as sa
from alembic import op

revision = "20261130_responsavel"
down_revision = "20261125_thiago_laudos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Adiciona atribuição opcional a exames novos e existentes."""
    colunas = sa.inspect(op.get_bind()).get_columns("solicitacoes_exame")
    if "responsavel" not in {c["name"] for c in colunas}:
        op.add_column("solicitacoes_exame", sa.Column("responsavel", sa.String(128)))


def downgrade() -> None:
    """Remove a coluna de atribuição."""
    op.drop_column("solicitacoes_exame", "responsavel")
