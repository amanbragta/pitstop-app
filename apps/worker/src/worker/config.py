"""Settings read from the environment once at startup, and checked."""

import os
from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

REPO_PATTERN = r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    database_url: str = Field(alias="DATABASE_URL", pattern=r"^postgres(ql)?://")
    github_token: SecretStr = Field(alias="GITHUB_TOKEN", min_length=1)
    app_repo: str = Field(alias="APP_REPO", pattern=REPO_PATTERN)
    config_repo: str = Field(alias="CONFIG_REPO", pattern=REPO_PATTERN)


def load_settings(environ: Mapping[str, str] = os.environ) -> Settings:
    try:
        return Settings.model_validate(dict(environ))
    except ValidationError as error:
        problems = [
            f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
            for problem in error.errors(include_input=False, include_url=False)
        ]
        raise ValueError("invalid environment:\n  " + "\n  ".join(problems)) from None
