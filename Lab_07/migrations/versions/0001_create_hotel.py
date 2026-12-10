from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "rooms", sa.Column("number", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("room_type", sa.String(50), nullable=False),
        sa.Column("price", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="available"),
        sa.CheckConstraint("number > 0"), sa.CheckConstraint("price >= 0"),
        sa.CheckConstraint("status IN ('available', 'booked')"),
    )
    op.create_table("guests", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("name", sa.String(120), nullable=False))
    op.create_table(
        "reservations", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_number", sa.Integer(), sa.ForeignKey("rooms.number"), nullable=False),
        sa.Column("guest_id", sa.Integer(), sa.ForeignKey("guests.id"), nullable=False),
        sa.Column("check_in", sa.Date(), nullable=False),
        sa.Column("check_out", sa.Date(), nullable=False),
        sa.Column("cancelled", sa.Boolean(), nullable=False, server_default="0"),
        sa.CheckConstraint("check_out > check_in"),
    )
    op.create_index("ix_reservations_room_dates", "reservations",
                    ["room_number", "check_in", "check_out"])


def downgrade() -> None:
    op.drop_table("reservations")
    op.drop_table("guests")
    op.drop_table("rooms")
