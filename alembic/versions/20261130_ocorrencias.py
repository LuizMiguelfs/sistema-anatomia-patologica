"""Vínculo de ocorrências anteriores ao aceite pelo número AGHU."""
import sqlalchemy as sa
from alembic import op

revision = "20261130_ocorrencias"
down_revision = "20261130_responsavel"
branch_labels = None
depends_on = None
TABELA = "solicitacao_inconformidades"


def upgrade() -> None:
    """Preserva as pendências já vinculadas aos exames existentes."""
    if "numero_aghu" in {c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABELA)}:
        return
    with op.batch_alter_table(TABELA) as tabela:
        tabela.add_column(sa.Column("numero_aghu", sa.String(20)))
        tabela.alter_column("solicitacao_id", existing_type=sa.Integer(), nullable=True)
        tabela.create_index("ix_solicitacao_inconformidades_numero_aghu", ["numero_aghu"])


def downgrade() -> None:
    """O esquema anterior exige vínculo com um exame para cada ocorrência."""
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM solicitacao_inconformidades WHERE solicitacao_id IS NULL")):
        raise RuntimeError("Existem ocorrências anteriores à abertura. Preserve a triagem antes do downgrade.")
    with op.batch_alter_table(TABELA) as tabela:
        tabela.drop_index("ix_solicitacao_inconformidades_numero_aghu")
        tabela.drop_column("numero_aghu")
        tabela.alter_column("solicitacao_id", existing_type=sa.Integer(), nullable=False)
