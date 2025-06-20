"""update youtube metadata table

Revision ID: update_youtube_metadata
Revises: update_posts_table
Create Date: 2024-06-12 22:19:16.143407

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'update_youtube_metadata'
down_revision: Union[str, None] = 'update_posts_table'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Kiểm tra xem column đã tồn tại chưa
    try:
        # Create enum
        youtube_content_type = postgresql.ENUM('regular', 'shorts', name='youtube_content_type', create_type=True)
        youtube_content_type.create(op.get_bind(), checkfirst=True)
        
        # Add column
        op.add_column('youtube_metadata', sa.Column('content_type', sa.Enum('regular', 'shorts', name='youtube_content_type'), nullable=False, server_default='regular'))
    except Exception:
        pass  # Column might already exist


def downgrade() -> None:
    """Downgrade schema."""
    pass 