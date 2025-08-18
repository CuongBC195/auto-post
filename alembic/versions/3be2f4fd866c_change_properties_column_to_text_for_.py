"""change_properties_column_to_text_for_unicode_support

Revision ID: 3be2f4fd866c
Revises: 9e95e1cad888
Create Date: 2025-08-18 14:40:48.759466

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3be2f4fd866c'
down_revision: Union[str, None] = '9e95e1cad888'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
