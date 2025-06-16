"""merge heads

Revision ID: 01e95d307e82
Revises: update_posts_table, update_youtube_metadata
Create Date: 2025-06-16 16:02:07.162869

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '01e95d307e82'
down_revision: Union[str, None] = ('update_posts_table', 'update_youtube_metadata')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
