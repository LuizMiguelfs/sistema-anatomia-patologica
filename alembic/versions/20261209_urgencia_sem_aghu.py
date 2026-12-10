"""Urgência sem origem "AGHU": o AGHU não informa urgência ao SAP.

A urgência vem só da Congelação (sempre urgente) ou da marcação no SAP, com justificativa.
As solicitações que estavam com a origem AGHU continuam urgentes (nenhuma prioridade é retirada
sem alguém decidir) e passam a ser marcações do SAP, que a Recepção ou a Preceptoria podem
retirar. O motivo fica como estava (a justificativa é opcional).

Revision ID: 20261209_urgencia_sem_aghu
Revises: 20261202_urgencia
"""
from alembic import op

revision = "20261209_urgencia_sem_aghu"
down_revision = "20261202_urgencia"
branch_labels = None
depends_on = None

def upgrade() -> None:
    """Converte a origem AGHU em marcação do SAP, preservando a urgência."""
    op.execute(
        "UPDATE solicitacoes_exame "
        "SET urgencia_origem = 'MANUAL' "
        "WHERE urgencia_origem = 'AGHU'"
    )


def downgrade() -> None:
    """Sem volta automática: não há como saber quais marcações eram da origem AGHU."""
