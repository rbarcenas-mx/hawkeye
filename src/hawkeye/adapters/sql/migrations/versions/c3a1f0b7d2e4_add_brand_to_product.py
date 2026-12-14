"""add_brand_to_product

Revision ID: c3a1f0b7d2e4
Revises: 815e76bbc39e
Create Date: 2026-12-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3a1f0b7d2e4'
down_revision: Union[str, Sequence[str], None] = '815e76bbc39e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('product', sa.Column('brand', sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column('product', 'brand')
