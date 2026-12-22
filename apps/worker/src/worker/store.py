"""Read what earlier runs saved; write a History in one transaction, safe to repeat."""

from collections.abc import Sequence

import psycopg
from psycopg.rows import TupleRow

from worker.github import Commit
from worker.history import History, Known

SELECT_DEPLOYMENTS = "SELECT sha FROM deployments"
SELECT_SHIPPED_COMMITS = (
    "SELECT sha FROM commits WHERE first_deployment_sha IS NOT NULL"
)


INSERT_DEPLOYMENT = """
    INSERT INTO deployments (sha, deployed_at, author, message, web_tag, worker_tag)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (sha) DO NOTHING
"""

INSERT_COMMIT = """
    INSERT INTO commits
        (sha, committed_at, authored_at, author, message, first_deployment_sha)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (sha) DO UPDATE
    SET first_deployment_sha = EXCLUDED.first_deployment_sha,
        authored_at = EXCLUDED.authored_at
"""

INSERT_INCIDENT = """
    INSERT INTO incidents (source, failed_deployment_sha, resolved_by_deployment_sha)
    VALUES ('revert', %s, %s)
    ON CONFLICT (failed_deployment_sha) DO NOTHING
"""


def load_known(conn: psycopg.Connection[TupleRow]) -> Known:
    with conn.transaction(), conn.cursor() as cur:
        deployments = frozenset(sha for (sha,) in cur.execute(SELECT_DEPLOYMENTS))
        shipped = frozenset(sha for (sha,) in cur.execute(SELECT_SHIPPED_COMMITS))
    return Known(deployments=deployments, shipped_commits=shipped)


def save_history(
    conn: psycopg.Connection[TupleRow],
    app_commits: Sequence[Commit],
    history: History,
) -> None:
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            INSERT_DEPLOYMENT,
            [
                (d.sha, d.deployed_at, d.author, d.message, d.web_tag, d.worker_tag)
                for d in history.deployments
            ],
        )
        cur.executemany(
            INSERT_COMMIT,
            [
                (
                    c.sha,
                    c.committed_at,
                    c.authored_at,
                    c.author,
                    c.message,
                    history.first_deployment_by_commit.get(c.sha),
                )
                for c in app_commits
            ],
        )
        cur.executemany(
            INSERT_INCIDENT,
            [
                (i.failed_deployment_sha, i.resolved_by_deployment_sha)
                for i in history.incidents
            ],
        )
