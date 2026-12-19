"""Turn raw GitHub history into deploys, first-shipped links and incidents.

Pure functions: no network, no database. Everything the DORA numbers depend on
is decided here.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import takewhile

import yaml
from pydantic import BaseModel

from worker.github import Commit

REVERT_PATTERN = re.compile(r"This reverts commit ([0-9a-f]{40})")
TAG_PATTERN = re.compile(r"^sha-([0-9a-f]{7,40})$")


@dataclass(frozen=True)
class ImageTags:
    web: str
    worker: str


@dataclass(frozen=True)
class Deployment:
    sha: str
    deployed_at: datetime
    author: str
    message: str
    web_tag: str
    worker_tag: str


@dataclass(frozen=True)
class Incident:
    failed_deployment_sha: str
    resolved_by_deployment_sha: str


@dataclass(frozen=True)
class Known:
    """What earlier runs saved: deploy shas, and app commits already shipped."""

    deployments: frozenset[str] = frozenset()
    shipped_commits: frozenset[str] = frozenset()


NOTHING_KNOWN = Known()


@dataclass(frozen=True)
class History:
    deployments: tuple[Deployment, ...]
    first_deployment_by_commit: Mapping[str, str]
    incidents: tuple[Incident, ...]


class _Image(BaseModel):
    tag: str


class _Service(BaseModel):
    image: _Image


class _ImagesFile(BaseModel):
    web: _Service
    worker: _Service


def parse_image_tags(text: str) -> ImageTags:
    images = _ImagesFile.model_validate(yaml.safe_load(text))
    return ImageTags(web=images.web.image.tag, worker=images.worker.image.tag)


def take_new_deploys(deploys: Iterable[Commit], known: Known) -> list[Commit]:
    """Newest first, up to the first deploy an earlier run saved.

    The config repo's main is a straight line (tag commits and reverts, no merges),
    so everything after the first known deploy is known too.
    """
    return list(takewhile(lambda deploy: deploy.sha not in known.deployments, deploys))


def build_history(
    app_commits: Sequence[Commit],
    deploy_commits: Sequence[Commit],
    tags_by_deploy: Mapping[str, ImageTags],
    known: Known = NOTHING_KNOWN,
) -> History:
    """Commits come newest first, as GitHub lists them. With `known`, they are only
    the new ones: walks stop at commits an earlier run already found shipped."""
    parents = {commit.sha: commit.parent_shas for commit in app_commits}

    deployments: list[Deployment] = []
    first_deployment_by_commit: dict[str, str] = {}
    for deploy in reversed(deploy_commits):
        tags = tags_by_deploy[deploy.sha]
        deployments.append(
            Deployment(
                sha=deploy.sha,
                deployed_at=deploy.committed_at,
                author=deploy.author,
                message=deploy.message,
                web_tag=tags.web,
                worker_tag=tags.worker,
            )
        )
        for tag in (tags.web, tags.worker):
            head = _commit_for_tag(tag, parents)
            if head is None:
                continue
            for sha in _ancestors(head, parents, known.shipped_commits):
                first_deployment_by_commit.setdefault(sha, deploy.sha)

    return History(
        deployments=tuple(deployments),
        first_deployment_by_commit=first_deployment_by_commit,
        incidents=_incidents(deployments, known),
    )


def take_new_commits(commits: Iterable[Commit], known: Known) -> list[Commit]:
    """Newest first, until every commit read has its parents shipped or read.

    Stopping at the first shipped commit is not enough: the list is in date order, so
    a branch commit merged after it can sit further down. Every ancestor of a shipped
    commit is shipped, so once no parent is left unaccounted for, nothing new remains.
    """
    new: list[Commit] = []
    read: set[str] = set()
    unread_parents: set[str] = set()
    for commit in commits:
        if commit.sha in known.shipped_commits:
            if unread_parents:
                continue
            break
        new.append(commit)
        read.add(commit.sha)
        unread_parents.discard(commit.sha)
        unread_parents.update(
            parent
            for parent in commit.parent_shas
            if parent not in known.shipped_commits and parent not in read
        )
        if not unread_parents:
            break
    return new


def _commit_for_tag(tag: str, parents: Mapping[str, tuple[str, ...]]) -> str | None:
    match = TAG_PATTERN.match(tag)
    if match is None:
        return None
    prefix = match.group(1)
    found = [sha for sha in parents if sha.startswith(prefix)]
    return found[0] if len(found) == 1 else None


def _ancestors(
    head: str, parents: Mapping[str, tuple[str, ...]], shipped: frozenset[str]
) -> set[str]:
    seen: set[str] = set()
    to_visit = [head]
    while to_visit:
        sha = to_visit.pop()
        if sha in seen or sha in shipped or sha not in parents:
            continue
        seen.add(sha)
        to_visit.extend(parents[sha])
    return seen


def _incidents(deployments: Sequence[Deployment], known: Known) -> tuple[Incident, ...]:
    deployed = known.deployments | {deployment.sha for deployment in deployments}
    incidents: dict[str, Incident] = {}
    for deployment in deployments:
        match = REVERT_PATTERN.search(deployment.message)
        if match is None:
            continue
        failed = match.group(1)
        if failed in deployed and failed not in incidents:
            incidents[failed] = Incident(
                failed_deployment_sha=failed,
                resolved_by_deployment_sha=deployment.sha,
            )
    return tuple(incidents.values())
