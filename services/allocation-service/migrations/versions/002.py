from alembic import op

revision = "allocation_002"
down_revision = "allocation_001"


def upgrade():
    op.execute(
        "CREATE INDEX slot_state ON entries ((data->>'slot'), (data->>'status')) WHERE kind='member'"
    )


def downgrade():
    op.drop_index("slot_state", table_name="entries")
