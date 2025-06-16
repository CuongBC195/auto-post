"""Remove Post and PostMedia, add prompt_for_content to MediaAsset, add many-to-many PlatformPost<->MediaAsset

Revision ID: 20240609_remove_post_and_postmedia_add_prompt_and_m2m
Revises: 94542a3fa093
Create Date: 2024-06-09 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '20240609_remove_post_and_postmedia_add_prompt_and_m2m'
down_revision = '04faea492031'
branch_labels = None
depends_on = None

def upgrade():
    # 1. Drop post_media table if exists
    op.drop_table('post_media')
    # 2. Drop posts table if exists
    op.drop_table('posts')
    # 3. Add prompt_for_content to media_assets
    op.add_column('media_assets', sa.Column('prompt_for_content', sa.String(), nullable=True))
    # 4. Create new many-to-many table
    op.create_table(
        'platform_post_media_asset',
        sa.Column('platform_post_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('platform_posts.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('media_asset_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('media_assets.id', ondelete='CASCADE'), primary_key=True),
    )

def downgrade():
    # 1. Drop new m2m table
    op.drop_table('platform_post_media_asset')
    # 2. Remove prompt_for_content from media_assets
    op.drop_column('media_assets', 'prompt_for_content')
    # 3. Recreate posts table (structure simplified, adjust as needed)
    op.create_table(
        'posts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        # Add other columns as needed...
    )
    # 4. Recreate post_media table (structure simplified, adjust as needed)
    op.create_table(
        'post_media',
        sa.Column('post_id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('media_id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('media_type', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
    )