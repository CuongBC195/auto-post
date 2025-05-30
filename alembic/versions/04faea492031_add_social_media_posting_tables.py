"""add_social_media_posting_tables

Revision ID: 04faea492031
Revises: 
Create Date: 2025-05-30 15:20:37.095473

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '04faea492031'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Table: social_accounts
    op.create_table(
        'social_accounts',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('platform', sa.String(), nullable=False),
        sa.Column('account_name', sa.String(), nullable=False),
        sa.Column('account_id', sa.String(), nullable=True),
        sa.Column('access_token', sa.String(), nullable=True),
        sa.Column('refresh_token', sa.String(), nullable=True),
        sa.Column('token_expires_at', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Cập nhật bảng media_assets
    op.add_column('media_assets', sa.Column('url', sa.String(), nullable=True))
    op.add_column('media_assets', sa.Column('duration', sa.Integer(), nullable=True))
    op.add_column('media_assets', sa.Column('updated_at', sa.DateTime(), nullable=True))
    
    # Table: posts
    op.create_table(
        'posts',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('title', sa.String(), nullable=True),
        sa.Column('content', sa.Text(), nullable=True),
        sa.Column('brand', sa.String(), nullable=True),
        sa.Column('scheduled_time', sa.DateTime(), nullable=True),
        sa.Column('is_content_generated', sa.Boolean(), nullable=True),
        sa.Column('generation_prompt', sa.Text(), nullable=True),
        sa.Column('background_image_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['background_image_id'], ['media_assets.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Table: post_media
    op.create_table(
        'post_media',
        sa.Column('post_id', sa.UUID(), nullable=False),
        sa.Column('media_id', sa.UUID(), nullable=False),
        sa.Column('media_type', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['media_id'], ['media_assets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['post_id'], ['posts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('post_id', 'media_id')
    )
    
    # Table: platform_posts
    op.create_table(
        'platform_posts',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('post_id', sa.UUID(), nullable=False),
        sa.Column('social_account_id', sa.UUID(), nullable=False),
        sa.Column('platform', sa.String(), nullable=False),
        sa.Column('platform_post_id', sa.String(), nullable=True),
        sa.Column('post_url', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('platform_specific_data', sa.JSON(), nullable=True),
        sa.Column('published_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['post_id'], ['posts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['social_account_id'], ['social_accounts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Table: youtube_metadata
    op.create_table(
        'youtube_metadata',
        sa.Column('platform_post_id', sa.UUID(), nullable=False),
        sa.Column('title', sa.String(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('tags', sa.ARRAY(sa.String()), nullable=True),
        sa.Column('category_id', sa.String(), nullable=True),
        sa.Column('privacy_status', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['platform_post_id'], ['platform_posts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('platform_post_id')
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Drop các bảng theo thứ tự ngược
    op.drop_table('youtube_metadata')
    op.drop_table('platform_posts')
    op.drop_table('post_media')
    op.drop_table('posts')
    op.drop_table('social_accounts')
    
    # Khôi phục bảng media_assets về trạng thái cũ
    op.drop_column('media_assets', 'updated_at')
    op.drop_column('media_assets', 'duration')
    op.drop_column('media_assets', 'url')
