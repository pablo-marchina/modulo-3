"""post-stratified plan_mix and drop plan_city

Revision ID: 20261001014546
Revises: 629b433faa20
Create Date: 2026-10-01 01:45:46.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


# revision identifiers, used by Alembic.
revision: str = '20261001014546'
down_revision: Union[str, Sequence[str], None] = '629b433faa20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'plan_mix',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('period_id', sa.Integer(), nullable=False),
        sa.Column('cd_municipio', sa.String(length=16), nullable=False),
        sa.Column('sg_uf', sa.String(length=2), nullable=False),
        sa.Column('sexo', sa.String(length=16), nullable=False),
        sa.Column('age_bucket', sa.String(length=16), nullable=False),
        sa.Column('cd_operadora', sa.String(length=32), nullable=False),
        sa.Column('cd_plano', sa.String(length=32), nullable=False),
        sa.Column('modalidade', sa.String(length=64), nullable=True),
        sa.Column('beneficiarios', sa.Integer(), nullable=False),
        sa.Column('share', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['period_id'], ['periods.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('period_id', 'cd_municipio', 'sexo', 'age_bucket', 'cd_operadora', 'cd_plano', name='uq_plan_mix_grain'),
    )
    op.create_index(op.f('ix_plan_mix_cd_municipio'), 'plan_mix', ['cd_municipio'], unique=False)
    op.create_index(op.f('ix_plan_mix_cd_operadora'), 'plan_mix', ['cd_operadora'], unique=False)
    op.create_index(op.f('ix_plan_mix_cd_plano'), 'plan_mix', ['cd_plano'], unique=False)
    op.create_index(op.f('ix_plan_mix_age_bucket'), 'plan_mix', ['age_bucket'], unique=False)
    op.create_index(op.f('ix_plan_mix_period_id'), 'plan_mix', ['period_id'], unique=False)
    op.create_index(op.f('ix_plan_mix_sexo'), 'plan_mix', ['sexo'], unique=False)
    op.create_index(op.f('ix_plan_mix_sg_uf'), 'plan_mix', ['sg_uf'], unique=False)
    op.create_index('ix_plan_mix_period_operator', 'plan_mix', ['period_id', 'cd_operadora'], unique=False)
    op.create_index('ix_plan_mix_period_plan', 'plan_mix', ['period_id', 'cd_plano'], unique=False)
    op.create_index('ix_plan_mix_period_stratum', 'plan_mix', ['period_id', 'cd_municipio', 'sexo', 'age_bucket'], unique=False)

    # Dropping the table takes its indexes with it, so they are not dropped first.
    op.drop_table('plan_city')


def downgrade() -> None:
    op.create_table(
        'plan_city',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('period_id', sa.Integer(), nullable=False),
        sa.Column('cd_municipio', sa.String(length=16), nullable=False),
        sa.Column('sg_uf', sa.String(length=2), nullable=False),
        sa.Column('nm_municipio', sa.String(length=128), nullable=True),
        sa.Column('tier', sa.String(length=16), nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('rank', sa.Integer(), nullable=False),
        sa.Column('recommended_service', sa.String(length=64), nullable=True),
        sa.Column('rationale', sa.String(length=256), nullable=True),
        sa.Column('model_id', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['model_id'], ['model_card.model_id'], ),
        sa.ForeignKeyConstraint(['period_id'], ['periods.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_plan_city_cd_municipio'), 'plan_city', ['cd_municipio'], unique=False)
    op.create_index(op.f('ix_plan_city_period_id'), 'plan_city', ['period_id'], unique=False)
    op.create_index(op.f('ix_plan_city_sg_uf'), 'plan_city', ['sg_uf'], unique=False)

    # Dropping the table takes its indexes with it, so they are not dropped first.
    op.drop_index('ix_plan_mix_period_stratum', table_name='plan_mix')
    op.drop_index('ix_plan_mix_period_plan', table_name='plan_mix')
    op.drop_index('ix_plan_mix_period_operator', table_name='plan_mix')
    op.drop_index(op.f('ix_plan_mix_sg_uf'), table_name='plan_mix')
    op.drop_index(op.f('ix_plan_mix_sexo'), table_name='plan_mix')
    op.drop_index(op.f('ix_plan_mix_period_id'), table_name='plan_mix')
    op.drop_index(op.f('ix_plan_mix_age_bucket'), table_name='plan_mix')
    op.drop_index(op.f('ix_plan_mix_cd_plano'), table_name='plan_mix')
    op.drop_index(op.f('ix_plan_mix_cd_operadora'), table_name='plan_mix')
    op.drop_index(op.f('ix_plan_mix_cd_municipio'), table_name='plan_mix')
    op.drop_table('plan_mix')
