from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from worker.github import Commit
from worker.history import (
    History,
    ImageTags,
    Incident,
    Known,
    build_history,
    parse_image_tags,
    take_new_commits,
    take_new_deploys,
)

START = datetime(2026, 10, 21, 6, 0, tzinfo=UTC)


def sha(name: str) -> str:
    """A fake 40-character sha whose first 12 characters spell the name."""
    return name.encode().hex().ljust(40, "0")[:40]


def commit(
    name: str, minute: int, parents: tuple[str, ...] = (), message: str = ""
) -> Commit:
    return Commit(
        sha=sha(name),
        message=message or name,
        author="amanbragta",
        committed_at=START + timedelta(minutes=minute),
        authored_at=START + timedelta(minutes=minute),
        parent_shas=tuple(sha(parent) for parent in parents),
    )


def tags(web: str, worker: str | None = None) -> ImageTags:
    return ImageTags(
        web=f"sha-{sha(web)[:12]}", worker=f"sha-{sha(worker or web)[:12]}"
    )


# App history, oldest to newest:  a <- b <- c <- d <- e
APP = [
    commit("e", 50, ("d",)),
    commit("d", 40, ("c",)),
    commit("c", 20, ("b",)),
    commit("b", 10, ("a",)),
    commit("a", 0),
]


def test_each_commit_belongs_to_the_first_deploy_that_contains_it() -> None:
    deploys = [commit("deploy-2", 60), commit("deploy-1", 15)]
    history = build_history(
        APP, deploys, {sha("deploy-1"): tags("b"), sha("deploy-2"): tags("e")}
    )

    assert history.first_deployment_by_commit == {
        sha("a"): sha("deploy-1"),
        sha("b"): sha("deploy-1"),
        sha("c"): sha("deploy-2"),
        sha("d"): sha("deploy-2"),
        sha("e"): sha("deploy-2"),
    }


def test_commits_no_deploy_contains_yet_are_left_out() -> None:
    deploys = [commit("deploy-1", 25)]
    history = build_history(APP, deploys, {sha("deploy-1"): tags("c")})

    assert sha("d") not in history.first_deployment_by_commit
    assert sha("e") not in history.first_deployment_by_commit


def test_a_failure_test_and_its_revert_ship_nothing_and_make_one_incident() -> None:
    failure = commit("failure", 30)
    revert = commit(
        "revert", 35, message=f"Revert it\n\nThis reverts commit {sha('failure')}."
    )
    deploys = [revert, failure, commit("deploy-1", 25)]
    history = build_history(
        APP,
        deploys,
        {
            sha("deploy-1"): tags("c"),
            sha("failure"): ImageTags(web="sha-000000000000", worker=tags("c").worker),
            sha("revert"): tags("c"),
        },
    )

    shipped_by = set(history.first_deployment_by_commit.values())
    assert shipped_by == {sha("deploy-1")}
    assert history.incidents == (
        Incident(
            failed_deployment_sha=sha("failure"),
            resolved_by_deployment_sha=sha("revert"),
        ),
    )


def test_deploys_come_out_oldest_first_with_their_tags_and_commit_time() -> None:
    deploys = [commit("deploy-2", 60), commit("deploy-1", 15)]
    history = build_history(
        APP, deploys, {sha("deploy-1"): tags("b"), sha("deploy-2"): tags("e")}
    )

    assert [d.sha for d in history.deployments] == [sha("deploy-1"), sha("deploy-2")]
    assert history.deployments[0].deployed_at == START + timedelta(minutes=15)
    assert history.deployments[0].web_tag == f"sha-{sha('b')[:12]}"


def test_follows_both_parents_of_a_merge_commit() -> None:
    app = [
        commit("merge", 30, ("main-1", "branch-1")),
        commit("branch-1", 20, ("main-0",)),
        commit("main-1", 10, ("main-0",)),
        commit("main-0", 0),
    ]
    history = build_history(app, [commit("deploy", 40)], {sha("deploy"): tags("merge")})

    assert set(history.first_deployment_by_commit) == {
        sha("merge"),
        sha("branch-1"),
        sha("main-1"),
        sha("main-0"),
    }


def test_a_revert_of_something_that_was_not_a_deploy_is_not_an_incident() -> None:
    revert = commit(
        "revert", 30, message=f"Revert chart change\n\nThis reverts commit {'f' * 40}."
    )
    history = build_history(APP, [revert], {sha("revert"): tags("c")})

    assert history.incidents == ()


def test_parses_the_tags_out_of_images_yaml() -> None:
    text = "web:\n  image:\n    tag: sha-aaa\nworker:\n  image:\n    tag: sha-bbb\n"

    assert parse_image_tags(text) == ImageTags(web="sha-aaa", worker="sha-bbb")


@pytest.mark.parametrize(
    "text",
    [
        "web:\n  image:\n    tag: sha-aaa\n",
        "just a string",
        "",
    ],
)
def test_rejects_an_images_yaml_without_both_tags(text: str) -> None:
    with pytest.raises(ValidationError):
        parse_image_tags(text)


def shipped(*names: str) -> Known:
    return Known(shipped_commits=frozenset(sha(name) for name in names))


def test_takes_deploys_up_to_the_first_one_already_saved() -> None:
    deploys = [commit("deploy-3", 60), commit("deploy-2", 40), commit("deploy-1", 20)]
    known = Known(deployments=frozenset({sha("deploy-2")}))

    assert take_new_deploys(deploys, known) == [deploys[0]]


def test_takes_commits_up_to_the_shipped_ones_on_a_straight_history() -> None:
    assert [c.sha for c in take_new_commits(APP, shipped("c", "b", "a"))] == [
        sha("e"),
        sha("d"),
    ]


def test_takes_nothing_when_the_newest_commit_is_already_shipped() -> None:
    assert take_new_commits(APP, shipped("e", "d", "c", "b", "a")) == []


MERGED = [
    commit("merge", 40, ("main-2", "branch-1")),
    commit("main-2", 25, ("main-1",)),
    commit("main-1", 15, ("main-0",)),
    commit("branch-1", 12, ("main-0",)),
    commit("main-0", 0),
]


def test_reads_past_shipped_commits_until_a_merged_branch_is_read() -> None:
    new = take_new_commits(MERGED, shipped("main-2", "main-1", "main-0"))

    assert [c.sha for c in new] == [sha("merge"), sha("branch-1")]


def test_a_new_deploy_ships_only_commits_no_earlier_run_found_shipped() -> None:
    history = build_history(
        APP,
        [commit("deploy-2", 60)],
        {sha("deploy-2"): tags("e")},
        shipped("c", "b", "a"),
    )

    assert history.first_deployment_by_commit == {
        sha("d"): sha("deploy-2"),
        sha("e"): sha("deploy-2"),
    }


def test_a_redeploy_of_shipped_code_ships_nothing() -> None:
    history = build_history(
        APP, [commit("revert", 60)], {sha("revert"): tags("c")}, shipped("c", "b", "a")
    )

    assert history.first_deployment_by_commit == {}


def test_a_revert_of_a_deploy_saved_by_an_earlier_run_is_an_incident() -> None:
    revert = commit(
        "revert", 35, message=f"Revert it\n\nThis reverts commit {sha('failure')}."
    )
    known = Known(
        deployments=frozenset({sha("deploy-1"), sha("failure")}),
        shipped_commits=frozenset({sha("c"), sha("b"), sha("a")}),
    )
    history = build_history([], [revert], {sha("revert"): tags("c")}, known)

    assert history.incidents == (
        Incident(
            failed_deployment_sha=sha("failure"),
            resolved_by_deployment_sha=sha("revert"),
        ),
    )


def run(
    app: list[Commit],
    deploys: list[Commit],
    tags_by_deploy: dict[str, ImageTags],
    known: Known,
) -> History:
    """One backfill, as main.py does it, without GitHub or Postgres."""
    new_deploys = take_new_deploys(deploys, known)
    return build_history(
        take_new_commits(app, known),
        new_deploys,
        {deploy.sha: tags_by_deploy[deploy.sha] for deploy in new_deploys},
        known,
    )


def remember(known: Known, history: History) -> Known:
    """What the database holds after saving this run."""
    return Known(
        deployments=known.deployments | {d.sha for d in history.deployments},
        shipped_commits=known.shipped_commits
        | history.first_deployment_by_commit.keys(),
    )


def test_two_incremental_runs_give_the_same_answer_as_one_full_run() -> None:
    reverts_d2 = f"Revert d2\n\nThis reverts commit {sha('d2')}."
    tags_by_deploy = {
        sha("d1"): tags("main-1"),
        sha("d2"): tags("main-2"),
        sha("d3"): tags("merge"),
        sha("revert"): tags("merge"),
    }
    app_now = [commit("waiting", 50, ("merge",)), *MERGED]
    deploys_now = [
        commit("revert", 60, message=reverts_d2),
        commit("d3", 45),
        commit("d2", 30),
        commit("d1", 20),
    ]
    # What GitHub showed at the first run: the branch was not on main yet.
    app_then = [c for c in MERGED if c.sha not in {sha("merge"), sha("branch-1")}]
    deploys_then = deploys_now[2:]

    full = run(app_now, deploys_now, tags_by_deploy, Known())
    first = run(app_then, deploys_then, tags_by_deploy, Known())
    second = run(app_now, deploys_now, tags_by_deploy, remember(Known(), first))

    assert first.deployments + second.deployments == full.deployments
    assert {
        **first.first_deployment_by_commit,
        **second.first_deployment_by_commit,
    } == full.first_deployment_by_commit
    assert first.incidents + second.incidents == full.incidents
    assert sha("branch-1") in second.first_deployment_by_commit
