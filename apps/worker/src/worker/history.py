"""Turn raw GitHub history into deploys, first-shipped links and incidents.

Pure functions: no network, no database. Everything the DORA numbers depend on
is decided here.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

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


def build_history(
    app_commits: Sequence[Commit],
    deploy_commits: Sequence[Commit],
    tags_by_deploy: Mapping[str, ImageTags],
) -> History:
    """Commits come newest first, as GitHub lists them."""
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
            for sha in _ancestors(head, parents):
                first_deployment_by_commit.setdefault(sha, deploy.sha)

    return History(
        deployments=tuple(deployments),
        first_deployment_by_commit=first_deployment_by_commit,
        incidents=_incidents(deployments),
    )


def _commit_for_tag(tag: str, parents: Mapping[str, tuple[str, ...]]) -> str | None:
    match = TAG_PATTERN.match(tag)
    if match is None:
        return None
    prefix = match.group(1)
    found = [sha for sha in parents if sha.startswith(prefix)]
    return found[0] if len(found) == 1 else None


def _ancestors(head: str, parents: Mapping[str, tuple[str, ...]]) -> set[str]:
    seen: set[str] = set()
    to_visit = [head]
    while to_visit:
        sha = to_visit.pop()
        if sha in seen or sha not in parents:
            continue
        seen.add(sha)
        to_visit.extend(parents[sha])
    return seen


def _incidents(deployments: Sequence[Deployment]) -> tuple[Incident, ...]:
    deployed = {deployment.sha for deployment in deployments}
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
