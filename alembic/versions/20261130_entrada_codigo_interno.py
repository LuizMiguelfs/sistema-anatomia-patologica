"""Entrada da solicitação: datas do AGHU separadas da abertura no SAP e código interno imutável.

- `pedido_aghu_em`: data do pedido no AGHU (`data_solicitacao`), copiada na abertura.
- `recebido_aghu_em`: recebimento/aceite no AGHU, quando o export trouxer (senão fica nulo).
- A abertura no SAP continua em `criado_em` (marco de abertura aprovado); nada é recalculado.
- Trigger que bloqueia a alteração de `identificador_interno` depois da abertura.

Solicitações já abertas ficam com as duas datas do AGHU nulas: o SAP não inventa datas.

Revision ID: 20261130_entrada_codigo
Revises: 20261130_ocorrencias
"""
import sqlalchemy as sa
from alembic import op

from src.models.solicitacao import instalar_protecao_codigo_interno

revision = "20261130_entrada_codigo"
down_revision = "20261130_ocorrencias"
branch_labels = None
depends_on = None

_COLUNAS = ("pedido_aghu_em", "recebido_aghu_em")


def _colunas_existentes() -> set:
    """Colunas atuais de `solicitacoes_exame` (o create_all pode já tê-las criado em desenvolvimento)."""
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns("solicitacoes_exame")}


def upgrade() -> None:
    """Acrescenta as datas do AGHU (nulas para as solicitações antigas) e protege o código interno."""
    existentes = _colunas_existentes()
    for coluna in _COLUNAS:
        if coluna not in existentes:
            op.add_column("solicitacoes_exame", sa.Column(coluna, sa.String(40), nullable=True))
    instalar_protecao_codigo_interno(op.get_bind())


def downgrade() -> None:
    """Remove o trigger e as duas colunas desta entrega (exige backup antes de aplicar)."""
    op.execute("DROP TRIGGER IF EXISTS solicitacoes_exame_codigo_imutavel")
    existentes = _colunas_existentes()
    with op.batch_alter_table("solicitacoes_exame") as batch:
        for coluna in _COLUNAS:
            if coluna in existentes:
                batch.drop_column(coluna)
