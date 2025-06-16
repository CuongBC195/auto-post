"""merge heads

Revision ID: ee7cac9ab88e
Revises: 20240609_remove_post_and_postmedia_add_prompt_and_m2m, 01e95d307e82
Create Date: 2025-06-16 16:04:37.017253

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ee7cac9ab88e'
down_revision: Union[str, None] = ('20240609_remove_post_and_postmedia_add_prompt_and_m2m', '01e95d307e82')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
