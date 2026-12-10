"""Remove synthetic soil measurements and demo reports from demo accounts."""
from alembic import op
import sqlalchemy as sa

revision = "b6d2f140a931"
down_revision = "a4e91c7d2f10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    demo_users = "SELECT id FROM users WHERE is_demo = true"
    conn.execute(sa.text(f"DELETE FROM soil_reports WHERE farmer_id IN ({demo_users})"))
    conn.execute(sa.text(
        f"UPDATE fields SET latest_n=NULL, latest_p=NULL, latest_k=NULL, latest_ph=NULL, latest_oc=NULL, soil_data_source='Not Tested' WHERE farmer_id IN ({demo_users})"
    ))


def downgrade() -> None:
    # Removed synthetic measurements cannot be restored without inventing data.
    pass
