"""brands: unique (service_id, service_code), drop unique service_code

Revision ID: 85f014248969
Revises: 8038e8b896f3
Create Date: 2025-09-13 14:49:15.143505

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '85f014248969'
down_revision: Union[str, Sequence[str], None] = '8038e8b896f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: drop unique on service_code; add unique on (service_id, service_code)."""
    # Always use IF EXISTS to avoid transaction aborts if the object does not exist
    op.execute("ALTER TABLE brands DROP CONSTRAINT IF EXISTS brands_service_code_key;")
    # In case a unique index (not a constraint) was created, try dropping common index names safely
    op.execute("DROP INDEX IF EXISTS brands_service_code_key;")
    op.execute("DROP INDEX IF EXISTS brands_service_code_idx;")

    # Create the new composite unique constraint
    op.create_unique_constraint(
        'uq_brands_service_service_code',
        'brands',
        ['service_id', 'service_code']
    )


def downgrade() -> None:
    """Downgrade schema: revert to unique on service_code only."""
    # Drop the composite unique constraint (robust)
    op.execute("ALTER TABLE brands DROP CONSTRAINT IF EXISTS uq_brands_service_service_code;")

    # Recreate the old global unique constraint on service_code
    op.create_unique_constraint('brands_service_code_key', 'brands', ['service_code'])
