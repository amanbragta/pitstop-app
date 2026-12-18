"""Command line entry point. `worker backfill` copies delivery history into Postgres."""

import argparse
import logging
from collections.abc import Sequence

import psycopg

from worker.config import Settings, load_settings
from worker.github import Commit, GitHub, make_client
from worker.history import History, build_history, parse_image_tags
from worker.store import save_history

log = logging.getLogger("worker")

BRANCH = "main"
IMAGES_FILE = "envs/prod/images.yaml"


def read_history(
    github: GitHub, app_repo: str, config_repo: str
) -> tuple[list[Commit], History]:
    app_commits = list(github.commits(app_repo, BRANCH))
    deploy_commits = list(github.commits(config_repo, BRANCH, path=IMAGES_FILE))
    tags_by_deploy = {
        deploy.sha: parse_image_tags(
            github.file_at(config_repo, IMAGES_FILE, deploy.sha)
        )
        for deploy in deploy_commits
    }
    return app_commits, build_history(app_commits, deploy_commits, tags_by_deploy)


def backfill(settings: Settings) -> None:
    with make_client(settings.github_token.get_secret_value()) as client:
        app_commits, history = read_history(
            GitHub(client), settings.app_repo, settings.config_repo
        )

    with psycopg.connect(settings.database_url, connect_timeout=5) as conn:
        save_history(conn, app_commits, history)

    log.info(
        "backfill saved %d deploys, %d commits (%d shipped), %d incidents",
        len(history.deployments),
        len(app_commits),
        len(history.first_deployment_by_commit),
        len(history.incidents),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="worker")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backfill", help="copy both repos' history into Postgres")
    parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    try:
        settings = load_settings()
    except ValueError as error:
        log.error("%s", error)
        return 1

    backfill(settings)
    return 0
