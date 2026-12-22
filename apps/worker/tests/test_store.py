from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from psycopg.pq import TransactionStatus
from psycopg.rows import TupleRow

from worker.github import Commit
from worker.history import Deployment, History, Incident, Known
from worker.store import load_known, save_history

START = datetime(2026, 10, 21, 6, 0, tzinfo=UTC)


def commit(sha: str, minute: int) -> Commit:
    return Commit(
        sha=sha,
        message=f"commit {sha}",
        author="amanbragta",
        committed_at=START + timedelta(minutes=minute),
        authored_at=START + timedelta(minutes=minute - 5),
        parent_shas=(),
    )


def deployment(sha: str, minute: int) -> Deployment:
    return Deployment(
        sha=sha,
        deployed_at=START + timedelta(minutes=minute),
        author="receipt-app-ci",
        message=f"deploy {sha}",
        web_tag="sha-aaa",
        worker_tag="sha-aaa",
    )


APP = [commit("c2", 20), commit("c1", 10)]
DEPLOYS = (deployment("d1", 15), deployment("failure", 30), deployment("revert", 35))
HISTORY = History(
    deployments=DEPLOYS,
    first_deployment_by_commit={"c1": "d1"},
    incidents=(
        Incident(failed_deployment_sha="failure", resolved_by_deployment_sha="revert"),
    ),
)

Conn = psycopg.Connection[TupleRow]


def rows(conn: Conn, query: str) -> list[TupleRow]:
    return conn.execute(query).fetchall()


def test_saves_deploys_commits_and_incidents(conn: Conn) -> None:
    save_history(conn, APP, HISTORY)

    assert rows(
        conn, "SELECT sha, deployed_at FROM deployments ORDER BY deployed_at"
    ) == [
        ("d1", START + timedelta(minutes=15)),
        ("failure", START + timedelta(minutes=30)),
        ("revert", START + timedelta(minutes=35)),
    ]
    assert rows(conn, "SELECT sha, first_deployment_sha FROM commits ORDER BY sha") == [
        ("c1", "d1"),
        ("c2", None),
    ]
    assert rows(
        conn,
        "SELECT source, failed_deployment_sha, resolved_by_deployment_sha"
        " FROM incidents",
    ) == [("revert", "failure", "revert")]


def test_running_twice_changes_nothing(conn: Conn) -> None:
    save_history(conn, APP, HISTORY)
    save_history(conn, APP, HISTORY)

    assert rows(conn, "SELECT count(*) FROM deployments") == [(3,)]
    assert rows(conn, "SELECT count(*) FROM commits") == [(2,)]
    assert rows(conn, "SELECT count(*) FROM incidents") == [(1,)]


def test_a_waiting_commit_is_linked_once_a_later_run_finds_its_deploy(
    conn: Conn,
) -> None:
    save_history(conn, APP, HISTORY)

    later = History(
        deployments=(*DEPLOYS, deployment("d2", 40)),
        first_deployment_by_commit={"c1": "d1", "c2": "d2"},
        incidents=HISTORY.incidents,
    )
    save_history(conn, APP, later)

    assert rows(conn, "SELECT sha, first_deployment_sha FROM commits ORDER BY sha") == [
        ("c1", "d1"),
        ("c2", "d2"),
    ]


def test_a_failure_part_way_writes_nothing(conn: Conn) -> None:
    broken = History(
        deployments=DEPLOYS,
        first_deployment_by_commit={"c1": "d1"},
        incidents=(
            Incident(
                failed_deployment_sha="missing", resolved_by_deployment_sha="revert"
            ),
        ),
    )

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        save_history(conn, APP, broken)

    assert rows(conn, "SELECT count(*) FROM deployments") == [(0,)]
    assert rows(conn, "SELECT count(*) FROM commits") == [(0,)]


def test_knows_nothing_about_an_empty_database(conn: Conn) -> None:
    assert load_known(conn) == Known()


def test_knows_every_saved_deploy_but_only_the_shipped_commits(conn: Conn) -> None:
    save_history(conn, APP, HISTORY)

    assert load_known(conn) == Known(
        deployments=frozenset({"d1", "failure", "revert"}),
        shipped_commits=frozenset({"c1"}),
    )


def test_reading_leaves_no_transaction_open(conn: Conn) -> None:
    load_known(conn)

    assert conn.info.transaction_status == TransactionStatus.IDLE


def test_saves_both_commit_times(conn: Conn) -> None:
    save_history(conn, APP, HISTORY)

    assert rows(
        conn, "SELECT sha, committed_at, authored_at FROM commits ORDER BY sha"
    ) == [
        ("c1", START + timedelta(minutes=10), START + timedelta(minutes=5)),
        ("c2", START + timedelta(minutes=20), START + timedelta(minutes=15)),
    ]


def test_saving_again_corrects_the_author_time_of_a_saved_row(conn: Conn) -> None:
    conn.execute(
        "INSERT INTO commits (sha, committed_at, authored_at, author, message)"
        " VALUES ('c1', %s, %s, 'amanbragta', 'saved with a wrong author time')",
        (START, START),
    )
    conn.commit()

    save_history(conn, APP, HISTORY)

    assert rows(conn, "SELECT authored_at FROM commits WHERE sha = 'c1'") == [
        (START + timedelta(minutes=5),)
    ]
