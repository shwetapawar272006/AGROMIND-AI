"""add model training dataset provenance

Revision ID: 5b2c4a91e710
Revises: d3f3a7a7f5e4
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "5b2c4a91e710"
down_revision: Union[str, None] = "d3f3a7a7f5e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("model_registry", sa.Column("training_dataset", sa.Text(), nullable=True))
    op.add_column("model_registry", sa.Column("training_dataset_license_note", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("model_registry", "training_dataset_license_note")
    op.drop_column("model_registry", "training_dataset")

