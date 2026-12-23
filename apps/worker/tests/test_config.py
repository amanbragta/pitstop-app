import pytest

from worker.config import load_settings

VALID = {
    "DATABASE_URL": "postgresql://pitstop:pitstop@127.0.0.1:5435/pitstop",
    "GITHUB_TOKEN": "github_pat_example",
    "APP_REPO": "amanbragta/pitstop-app",
    "CONFIG_REPO": "amanbragta/pitstop-config",
}


def error_for(environ: dict[str, str]) -> str:
    with pytest.raises(ValueError) as caught:
        load_settings(environ)
    return str(caught.value)


def test_accepts_a_complete_environment() -> None:
    settings = load_settings(VALID)

    assert settings.database_url == VALID["DATABASE_URL"]
    assert settings.github_token.get_secret_value() == "github_pat_example"
    assert settings.app_repo == "amanbragta/pitstop-app"


def test_ignores_variables_it_does_not_know() -> None:
    settings = load_settings({**VALID, "PATH": "/usr/bin"})

    assert not hasattr(settings, "PATH")


@pytest.mark.parametrize(
    "name", ["DATABASE_URL", "GITHUB_TOKEN", "APP_REPO", "CONFIG_REPO"]
)
def test_rejects_a_missing_variable(name: str) -> None:
    environ = {key: value for key, value in VALID.items() if key != name}

    assert name in error_for(environ)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DATABASE_URL", "https://db.example.com/pitstop"),
        ("GITHUB_TOKEN", ""),
        ("APP_REPO", "pitstop-app"),
        ("CONFIG_REPO", "https://github.com/amanbragta/pitstop-config"),
    ],
)
def test_rejects_a_malformed_variable(name: str, value: str) -> None:
    assert name in error_for({**VALID, name: value})


def test_never_puts_secrets_into_the_error() -> None:
    message = error_for(
        {
            **VALID,
            "DATABASE_URL": "https://pitstop:s3cret-password@db.example.com",
            "APP_REPO": "bad",
        }
    )

    assert "s3cret-password" not in message
    assert "github_pat_example" not in message


def test_hides_the_token_when_settings_are_printed() -> None:
    settings = load_settings(VALID)

    assert "github_pat_example" not in repr(settings)
