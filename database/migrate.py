"""One-shot upgrade and restricted login provisioning for new and existing clusters."""

import asyncio
import os
import sys
import subprocess
import re
import asyncpg
from common.peers import services


async def migrate():
    admin = await asyncpg.connect(
        host="db",
        user="postgres",
        database="postgres",
        password=os.environ["POSTGRES_PASSWORD"],
        timeout=8,
    )
    try:
        await admin.execute("SELECT pg_advisory_lock(609537)")
        for service in services:
            owner = "gym_" + service
            role = "api_" + service
            password = os.environ[service.upper() + "_API_PASSWORD"]
            if not re.fullmatch("[a-f0-9]{64}", password):
                raise ValueError("Invalid runtime secret for " + service)
            if not await admin.fetchval(
                "SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=$1)", role
            ):
                await admin.execute(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'")
            await admin.execute(f"GRANT CONNECT ON DATABASE {owner} TO {role}")
            owner_password = os.environ[service.upper() + "_PASSWORD"]
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd="services/" + service + "-service",
                env=dict(
                    os.environ,
                    SERVICE=service,
                    PASSWORD=owner_password,
                    DB_USER=owner,
                    ORIGIN="http://localhost",
                ),
                check=True,
                timeout=100,
            )
            conn = await asyncpg.connect(
                host="db",
                user=owner,
                database=owner,
                password=owner_password,
                timeout=8,
            )
            try:
                async with conn.transaction():
                    await conn.execute(f"""
                        REVOKE CREATE ON SCHEMA public FROM PUBLIC;
                        GRANT USAGE ON SCHEMA public TO {role};
                        GRANT SELECT, INSERT, UPDATE, DELETE ON entries TO {role};
                        GRANT SELECT ON audit, alembic_version TO {role};
                        GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {role};
                        ALTER FUNCTION journal() SET search_path TO pg_catalog,public,pg_temp;
                        ALTER FUNCTION journal() SECURITY DEFINER;
                        REVOKE EXECUTE ON FUNCTION journal() FROM PUBLIC;
                    """)
            finally:
                await conn.close()
            runtime = await asyncpg.connect(
                host="db", user=role, database=owner, password=password, timeout=8
            )
            try:
                if await runtime.fetchval(
                    "SELECT has_schema_privilege('public','CREATE') OR has_table_privilege('audit','UPDATE') OR has_table_privilege('entries','TRUNCATE')"
                ):
                    raise RuntimeError("Unexpected application grants")
                print(
                    service,
                    await runtime.fetchval("SELECT version_num FROM alembic_version"),
                    flush=True,
                )
            finally:
                await runtime.close()
    finally:
        await admin.close()


asyncio.run(migrate())
