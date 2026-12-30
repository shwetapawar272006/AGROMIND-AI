"""Remove old synthetic soil samples from local demonstration users."""
from alembic import op
import sqlalchemy as sa

revision = "d17a6ce48b30"
down_revision = "c9f0a2b71d44"
branch_labels = None
depends_on = None


def upgrade() -> None:
    demo_bookings = "SELECT id FROM soil_bookings WHERE farmer_id IN (SELECT id FROM users WHERE is_demo = true)"
    conn = op.get_bind()
    conn.execute(sa.text(f"DELETE FROM soil_samples WHERE booking_id IN ({demo_bookings})"))
    conn.execute(sa.text(f"DELETE FROM soil_bookings WHERE id IN ({demo_bookings})"))


def downgrade() -> None:
    # Synthetic samples are not recreated during downgrade.
    pass
