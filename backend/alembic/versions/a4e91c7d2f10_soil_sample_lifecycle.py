"""Add secure collection and soil report lifecycle fields."""
import hashlib
import hmac
import secrets

from alembic import op
import sqlalchemy as sa

revision = "a4e91c7d2f10"
down_revision = "5b2c4a91e710"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("soil_samples", sa.Column("agent_id", sa.Integer(), nullable=True))
    op.create_index("ix_soil_samples_agent_id", "soil_samples", ["agent_id"])
    op.add_column("soil_samples", sa.Column("collected_latitude", sa.Float(), nullable=True))
    op.add_column("soil_samples", sa.Column("collected_longitude", sa.Float(), nullable=True))
    op.add_column("soil_samples", sa.Column("location_recorded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("soil_samples", sa.Column("otp_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("soil_samples", sa.Column("otp_attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("soil_reports", sa.Column("soil_analysis", sa.JSON(), nullable=True))
    op.add_column("soil_reports", sa.Column("fertilizer_recommendations", sa.JSON(), nullable=True))
    op.add_column("soil_reports", sa.Column("crop_recommendations", sa.JSON(), nullable=True))
    # Old QR strings contained predictable booking and field identifiers. Revoke them;
    # farmers can issue a fresh one-time OTP against active bookings after upgrade.
    from app.core.config import settings
    connection = op.get_bind()
    rows = connection.execute(sa.text("SELECT id, booking_code FROM soil_bookings")).mappings().all()
    for row in rows:
        qr_digest = hmac.new(settings.SECRET_KEY.encode(), f"soil:qr:revoked-{secrets.token_urlsafe(32)}".encode(), hashlib.sha256).hexdigest()
        otp_digest = hmac.new(settings.SECRET_KEY.encode(), f"soil:otp:revoked-{secrets.token_urlsafe(32)}".encode(), hashlib.sha256).hexdigest()
        has_report = connection.execute(sa.text("SELECT 1 FROM soil_reports WHERE booking_id=:id LIMIT 1"), {"id": row["id"]}).first()
        connection.execute(sa.text("UPDATE soil_bookings SET qr_payload=:qr, otp_code=:otp, qr_image_path=NULL, status=:status WHERE id=:id"),
                           {"qr": qr_digest, "otp": otp_digest, "status": "Report Generated" if has_report else "Expired", "id": row["id"]})


def downgrade() -> None:
    op.drop_column("soil_reports", "crop_recommendations")
    op.drop_column("soil_reports", "fertilizer_recommendations")
    op.drop_column("soil_reports", "soil_analysis")
    op.drop_column("soil_samples", "otp_attempts")
    op.drop_column("soil_samples", "otp_verified_at")
    op.drop_column("soil_samples", "location_recorded_at")
    op.drop_column("soil_samples", "collected_longitude")
    op.drop_column("soil_samples", "collected_latitude")
    op.drop_index("ix_soil_samples_agent_id", table_name="soil_samples")
    op.drop_column("soil_samples", "agent_id")
