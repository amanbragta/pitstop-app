from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import pytest
from pydantic import ValidationError

from worker.github import Commit, GitHub, make_client

NEXT_PAGE = "https://api.github.com/repositories/1/commits?sha=main&per_page=100&page=2"


def commit_json(
    sha: str,
    *,
    login: str | None = "amanbragta",
    name: str = "amanbragta",
    authored: str = "2026-10-21T07:16:13Z",
    committed: str = "2026-10-21T07:21:22Z",
    message: str = "a change",
    parents: tuple[str, ...] = (),
) -> dict[str, object]:
    return {
        "sha": sha,
        "commit": {
            "message": message,
            "author": {"name": name, "date": authored},
            "committer": {"name": name, "date": committed},
        },
        "author": {"login": login} if login else None,
        "parents": [{"sha": parent} for parent in parents],
    }


Handler = Callable[[httpx.Request], httpx.Response]


def github(handler: Handler) -> GitHub:
    return GitHub(make_client("test-token", transport=httpx.MockTransport(handler)))


def test_sends_the_token_api_version_and_filters() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[])

    list(github(handler).commits("owner/config", "main", path="envs/prod/images.yaml"))

    request = seen[0]
    assert request.url.path == "/repos/owner/config/commits"
    assert request.url.params["sha"] == "main"
    assert request.url.params["per_page"] == "100"
    assert request.url.params["path"] == "envs/prod/images.yaml"
    assert request.headers["Authorization"] == "Bearer test-token"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"


def test_follows_next_links_without_losing_their_query() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("sha") == "main", "query was dropped"
        if request.url.params.get("page") == "2":
            return httpx.Response(200, json=[commit_json("older")])
        return httpx.Response(
            200,
            json=[commit_json("newer")],
            headers={"Link": f'<{NEXT_PAGE}>; rel="next"'},
        )

    commits = github(handler).commits("owner/app", "main")

    assert [commit.sha for commit in commits] == ["newer", "older"]


def test_turns_the_github_shape_into_a_flat_commit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        item = commit_json("abc", message="fix: thing", parents=("p1",))
        return httpx.Response(200, json=[item])

    [commit] = github(handler).commits("owner/app", "main")

    assert commit == Commit(
        sha="abc",
        message="fix: thing",
        author="amanbragta",
        committed_at=datetime(2026, 10, 21, 7, 21, 22, tzinfo=UTC),
        authored_at=datetime(2026, 10, 21, 7, 16, 13, tzinfo=UTC),
        parent_shas=("p1",),
    )


def test_uses_the_git_name_when_github_has_no_account_for_the_author() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=[commit_json("abc", login=None, name="receipt-app-ci")]
        )

    [commit] = github(handler).commits("owner/config", "main")

    assert commit.author == "receipt-app-ci"


def test_rejects_a_response_without_the_expected_shape() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"sha": "abc"}])

    with pytest.raises(ValidationError):
        list(github(handler).commits("owner/app", "main"))


def test_raises_when_github_refuses() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "Not Found"})

    with pytest.raises(httpx.HTTPStatusError):
        list(github(handler).commits("owner/private-repo", "main"))


def test_reads_a_file_as_raw_text_at_a_commit() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text="web:\n  image:\n    tag: sha-abc\n")

    text = github(handler).file_at("owner/config", "envs/prod/images.yaml", "c0ffee")

    assert text.startswith("web:")
    assert seen[0].url.path == "/repos/owner/config/contents/envs/prod/images.yaml"
    assert seen[0].url.params["ref"] == "c0ffee"
    assert seen[0].headers["Accept"] == "application/vnd.github.raw+json"


def test_fetches_the_next_page_only_when_the_caller_reads_past_this_one() -> None:
    pages: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        pages.append(request.url.params.get("page"))
        return httpx.Response(
            200,
            json=[commit_json("newest"), commit_json("older")],
            headers={"Link": f'<{NEXT_PAGE}>; rel="next"'},
        )

    commits = github(handler).commits("owner/app", "main")
    assert pages == [], "nothing is fetched before the first commit is read"

    assert next(commits).sha == "newest"
    assert next(commits).sha == "older"
    assert pages == [None], "the second page was fetched without being read"
