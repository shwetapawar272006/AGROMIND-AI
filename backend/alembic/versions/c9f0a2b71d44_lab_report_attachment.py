"""Store private signed laboratory report attachments."""
from alembic import op
import sqlalchemy as sa

revision = "c9f0a2b71d44"
down_revision = "b6d2f140a931"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("soil_reports", sa.Column("lab_attachment_path", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("soil_reports", "lab_attachment_path")
