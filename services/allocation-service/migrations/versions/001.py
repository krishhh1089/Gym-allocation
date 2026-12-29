from alembic import op

revision = "allocation_001"
down_revision = None


def upgrade():
    op.execute(
        "CREATE TYPE category AS ENUM ('window','member','review','appeal','outbox')"
    )
    for statement in """
CREATE TABLE entries (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 seq bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
 kind category NOT NULL, key text NOT NULL,
 owner_id uuid, parent uuid REFERENCES entries(id),
 data jsonb NOT NULL, created timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(kind,key));
CREATE INDEX by_owner ON entries(kind,owner_id);
CREATE INDEX by_parent ON entries(parent,seq);
CREATE INDEX by_data ON entries USING gin(data);
CREATE UNIQUE INDEX one_live ON entries(owner_id) WHERE kind='member' AND data->>'status' IN ('ACTIVE','UNDER_REVIEW','WAITLISTED');
CREATE TABLE audit (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor text, action text, resource uuid, previous jsonb, updated jsonb, reason text, at timestamptz DEFAULT clock_timestamp())
""".strip().split(";"):
        op.execute(statement)
    op.execute("""CREATE FUNCTION journal() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_TABLE_NAME='audit' THEN RAISE EXCEPTION 'immutable'; END IF;
      IF TG_OP!='INSERT' AND OLD.kind::text='ledger' THEN RAISE EXCEPTION 'immutable'; END IF;
      IF COALESCE(NEW.kind,OLD.kind)::text NOT IN ('session_secret','state','outbox') THEN
        INSERT INTO audit(actor,action,resource,previous,updated,reason)
        VALUES(current_setting('gym.actor',true),TG_OP,coalesce(NEW.id,OLD.id),OLD.data,NEW.data,current_setting('gym.reason',true));
      END IF;
      RETURN NULL;
    END $$""")
    op.execute(
        "CREATE TRIGGER log AFTER INSERT OR UPDATE OR DELETE ON entries FOR EACH ROW EXECUTE FUNCTION journal()"
    )
    op.execute(
        "CREATE TRIGGER immutable AFTER UPDATE OR DELETE ON audit FOR EACH ROW EXECUTE FUNCTION journal()"
    )
