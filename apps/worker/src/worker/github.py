"""Read-only GitHub client: only the requests the backfill needs."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime

import httpx
from pydantic import BaseModel, TypeAdapter

API_URL = "https://api.github.com"
API_VERSION = "2022-11-28"
PAGE_SIZE = 100


@dataclass(frozen=True)
class Commit:
    sha: str
    message: str
    author: str
    committed_at: datetime
    authored_at: datetime
    parent_shas: tuple[str, ...]


class _Person(BaseModel):
    name: str
    date: datetime


class _GitData(BaseModel):
    message: str
    author: _Person
    committer: _Person


class _Account(BaseModel):
    login: str


class _Parent(BaseModel):
    sha: str


class _CommitItem(BaseModel):
    sha: str
    commit: _GitData
    author: _Account | None
    parents: list[_Parent]


_commit_page = TypeAdapter(list[_CommitItem])


def make_client(
    token: str, transport: httpx.BaseTransport | None = None
) -> httpx.Client:
    return httpx.Client(
        base_url=API_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
        },
        timeout=10.0,
        transport=transport,
    )


class GitHub:
    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def commits(
        self, repo: str, branch: str, path: str | None = None
    ) -> Iterator[Commit]:
        """Newest first. The next page is fetched only when the caller reads past
        this one, so a caller that stops early saves the remaining requests."""
        query = {"sha": branch, "per_page": str(PAGE_SIZE)}
        if path is not None:
            query["path"] = path

        url: str | None = f"/repos/{repo}/commits"
        params: dict[str, str] | None = query
        while url is not None:
            response = self._client.get(url, params=params)
            response.raise_for_status()
            page = _commit_page.validate_json(response.content)
            for item in page:
                yield _to_commit(item)
            url = response.links.get("next", {}).get("url")
            params = None

    def file_at(self, repo: str, path: str, ref: str) -> str:
        response = self._client.get(
            f"/repos/{repo}/contents/{path}",
            params={"ref": ref},
            headers={"Accept": "application/vnd.github.raw+json"},
        )
        response.raise_for_status()
        return response.text


def _to_commit(item: _CommitItem) -> Commit:
    return Commit(
        sha=item.sha,
        message=item.commit.message,
        author=item.author.login if item.author else item.commit.author.name,
        committed_at=item.commit.committer.date,
        authored_at=item.commit.author.date,
        parent_shas=tuple(parent.sha for parent in item.parents),
    )
