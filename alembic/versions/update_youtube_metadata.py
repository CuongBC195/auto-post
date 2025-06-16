"""update youtube metadata table

Revision ID: update_youtube_metadata
Revises: 
Create Date: 2024-03-19

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'update_youtube_metadata'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # Create enum type
    op.execute("CREATE TYPE youtube_content_type AS ENUM ('regular', 'shorts')")
    
    # Add new columns
    op.add_column('youtube_metadata', sa.Column('content_type', sa.Enum('regular', 'shorts', name='youtube_content_type'), nullable=False, server_default='regular'))
    op.add_column('youtube_metadata', sa.Column('shorts_hashtags', postgresql.ARRAY(sa.String()), nullable=True))
    op.add_column('youtube_metadata', sa.Column('shorts_music', sa.String(), nullable=True))

def downgrade():
    # Drop new columns
    op.drop_column('youtube_metadata', 'content_type')
    op.drop_column('youtube_metadata', 'shorts_hashtags')
    op.drop_column('youtube_metadata', 'shorts_music')
    
    # Drop enum type
    op.execute("DROP TYPE youtube_content_type") 