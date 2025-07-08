"""add user_id to platform_posts

Revision ID: 6a7b8c9d0e1f
Revises: 5868b56204d7
Create Date: 2025-06-30 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6a7b8c9d0e1f'
down_revision: str = '5868b56204d7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('platform_posts', sa.Column('user_id', sa.UUID(), nullable=False))
    op.create_foreign_key(
        op.f('fk_platform_posts_user_id_users'),
        'platform_posts', 'users',
        ['user_id'], ['id'],
        ondelete='CASCADE'
    )


def downgrade() -> None:
    op.drop_constraint(op.f('fk_platform_posts_user_id_users'), 'platform_posts', type_='foreignkey')
    op.drop_column('platform_posts', 'user_id')
