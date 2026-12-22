import httpx
import pytest

from worker.github import GitHub, make_client
from worker.main import main, read_history

SHA_A = "a" * 40
SHA_B = "b" * 40
DEPLOY = "d" * 40


def commit_json(sha: str, committed: str, parents: tuple[str, ...] = ()) -> object:
    return {
        "sha": sha,
        "commit": {
            "message": f"commit {sha[:7]}",
            "author": {"name": "amanbragta", "date": committed},
            "committer": {"name": "amanbragta", "date": committed},
        },
        "author": {"login": "amanbragta"},
        "parents": [{"sha": parent} for parent in parents],
    }


def fake_github(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/repos/owner/app/commits":
        return httpx.Response(
            200,
            json=[
                commit_json(SHA_B, "2026-10-21T07:00:00Z", (SHA_A,)),
                commit_json(SHA_A, "2026-10-21T06:00:00Z"),
            ],
        )
    if path == "/repos/owner/config/commits":
        assert request.url.params["path"] == "envs/prod/images.yaml"
        return httpx.Response(200, json=[commit_json(DEPLOY, "2026-10-21T06:30:00Z")])
    if path == "/repos/owner/config/contents/envs/prod/images.yaml":
        assert request.url.params["ref"] == DEPLOY
        tag = f"sha-{SHA_A[:12]}"
        return httpx.Response(
            200,
            text=f"web:\n  image:\n    tag: {tag}\nworker:\n  image:\n    tag: {tag}\n",
        )
    return httpx.Response(404)


def test_reads_both_repos_and_the_tags_at_each_deploy() -> None:
    github = GitHub(
        make_client("test-token", transport=httpx.MockTransport(fake_github))
    )

    app_commits, history = read_history(github, "owner/app", "owner/config")

    assert [c.sha for c in app_commits] == [SHA_B, SHA_A]
    assert [d.sha for d in history.deployments] == [DEPLOY]
    assert history.first_deployment_by_commit == {SHA_A: DEPLOY}


@pytest.mark.parametrize("argv", [[], ["nonsense"]])
def test_needs_a_known_command(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(argv)

    assert exit_info.value.code == 2


def test_bad_settings_exit_with_1_and_a_readable_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert main(["backfill"]) == 1
    assert "DATABASE_URL" in caplog.text
