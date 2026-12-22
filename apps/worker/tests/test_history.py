from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from worker.github import Commit
from worker.history import ImageTags, Incident, build_history, parse_image_tags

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
