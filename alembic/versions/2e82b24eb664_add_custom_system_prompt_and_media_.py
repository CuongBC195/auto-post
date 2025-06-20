"""add_custom_system_prompt_and_media_asset_fields

Revision ID: 2e82b24eb664
Revises: ee7cac9ab88e
Create Date: 2025-06-20 08:46:20.127372

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2e82b24eb664'
down_revision: Union[str, None] = 'ee7cac9ab88e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add custom_system_prompt column to users table
    op.add_column('users', sa.Column('custom_system_prompt', sa.Text(), nullable=True))
    
    # Add brand_name and posting_purpose columns to media_assets table
    op.add_column('media_assets', sa.Column('brand_name', sa.String(), nullable=True))
    op.add_column('media_assets', sa.Column('posting_purpose', sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # Remove custom_system_prompt column from users table
    op.drop_column('users', 'custom_system_prompt')
    
    # Remove brand_name and posting_purpose columns from media_assets table
    op.drop_column('media_assets', 'brand_name')
    op.drop_column('media_assets', 'posting_purpose')
