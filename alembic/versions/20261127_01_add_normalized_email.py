"""Add normalized email and enforce uniqueness.

Revision ID: 20261127_01
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "20261127_01"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # Intentionally incomplete: this naive backfill does not resolve NULL,
    # blank, malformed, or duplicate normalized values in the legacy dataset.
    op.add_column("customers", sa.Column("normalized_email", sa.String(255), nullable=True))
    op.execute("UPDATE customers SET normalized_email = lower(trim(email))")
    op.alter_column("customers", "normalized_email", nullable=False)
    op.create_unique_constraint("uq_customers_normalized_email", "customers", ["normalized_email"])

def downgrade():
    op.drop_constraint("uq_customers_normalized_email", "customers", type_="unique")
    op.drop_column("customers", "normalized_email")
