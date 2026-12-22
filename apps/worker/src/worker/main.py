"""Command line entry point. `worker backfill` copies delivery history into Postgres."""

import argparse
import logging
from collections.abc import Sequence

import psycopg

from worker.config import Settings, load_settings
from worker.github import Commit, GitHub, make_client
from worker.history import (
    NOTHING_KNOWN,
    History,
    Known,
    build_history,
    parse_image_tags,
    take_new_commits,
    take_new_deploys,
)
from worker.store import load_known, save_history

log = logging.getLogger("worker")

BRANCH = "main"
IMAGES_FILE = "envs/prod/images.yaml"


def read_history(
    github: GitHub, app_repo: str, config_repo: str, known: Known
) -> tuple[list[Commit], History]:
    # Config first: a deploy can only point at an app commit pushed before it, so
    # every deploy read here finds its commit in the app list read next.
    deploys = take_new_deploys(
        github.commits(config_repo, BRANCH, path=IMAGES_FILE), known
    )
    app_commits = take_new_commits(github.commits(app_repo, BRANCH), known)
    tags_by_deploy = {
        deploy.sha: parse_image_tags(
            github.file_at(config_repo, IMAGES_FILE, deploy.sha)
        )
        for deploy in deploys
    }
    return app_commits, build_history(app_commits, deploys, tags_by_deploy, known)


def backfill(settings: Settings, full: bool) -> None:
    with psycopg.connect(settings.database_url, connect_timeout=5) as conn:
        known = NOTHING_KNOWN if full else load_known(conn)
        with make_client(settings.github_token.get_secret_value()) as client:
            app_commits, history = read_history(
                GitHub(client), settings.app_repo, settings.config_repo, known
            )
        save_history(conn, app_commits, history)

    log.info(
        "backfill (%s): %d deploys, %d commits read, %d shipped, %d incidents",
        "full" if full else "incremental",
        len(history.deployments),
        len(app_commits),
        len(history.first_deployment_by_commit),
        len(history.incidents),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="worker")
    commands = parser.add_subparsers(dest="command", required=True)
    backfill_command = commands.add_parser(
        "backfill", help="copy both repos' new history into Postgres"
    )
    backfill_command.add_argument(
        "--full",
        action="store_true",
        help="ignore what earlier runs saved and read the whole history again",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    try:
        settings = load_settings()
    except ValueError as error:
        log.error("%s", error)
        return 1

    backfill(settings, full=args.full)
    return 0
