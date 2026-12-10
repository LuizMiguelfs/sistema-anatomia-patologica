"""Tira o texto padrão posto nas urgências que vinham com a origem "AGHU".

A migração 20261209_urgencia_sem_aghu preenchia o motivo dessas urgências com "Urgência
registrada antes de o SAP exigir justificativa.", porque a justificativa era obrigatória na época.
Ela passou a ser opcional, e o texto não foi escrito por ninguém: o motivo volta a ficar vazio.

Revision ID: 20261210_urgencia_sem_texto_padrao
Revises: 20261209_ocorrencias
"""
from alembic import op

revision = "20261210_urgencia_sem_texto_padrao"
down_revision = "20261209_ocorrencias"
branch_labels = None
depends_on = None

TEXTO_PADRAO = "Urgência registrada antes de o SAP exigir justificativa."


def upgrade() -> None:
    """Esvazia o motivo que só tinha o texto padrão."""
    op.execute(
        "UPDATE solicitacoes_exame SET urgencia_motivo = NULL WHERE urgencia_motivo = '" + TEXTO_PADRAO + "'"
    )


def downgrade() -> None:
    """Sem volta: o texto não foi escrito por nenhum usuário."""
