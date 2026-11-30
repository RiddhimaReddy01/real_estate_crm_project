"""Record the underwriter responsible for a submitted loan."""

import sqlalchemy as sa
from alembic import op

revision = "e8f9a0b1c2d3"
down_revision = "3f0a759b847d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("assigned_underwriter", sa.String(255)))
    op.create_index("ix_applications_assigned_underwriter", "applications", ["assigned_underwriter"])


def downgrade() -> None:
    op.drop_index("ix_applications_assigned_underwriter", table_name="applications")
    op.drop_column("applications", "assigned_underwriter")
