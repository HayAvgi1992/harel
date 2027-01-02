"""Runtime settings read from environment variables (DECISIONS §5)."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, get_args

from dotenv import find_dotenv, load_dotenv

from priorauth import config

Effort = Literal["low", "medium", "high", "xhigh", "max"]


class SettingsError(ValueError):
    """A setting from the environment is invalid."""


@dataclass(frozen=True)
class Settings:
    model: str
    effort: Effort


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Build settings from the environment, using defaults for unset or empty variables.

    Without an explicit mapping, a `.env` file in the working directory (or a parent) is
    loaded first. Variables already set in the shell take precedence over the file.
    """
    if environ is None:
        load_dotenv(find_dotenv(usecwd=True), override=False)
        environ = os.environ

    model = environ.get(config.Settings.MODEL_ENV_VAR, "").strip() or config.Settings.DEFAULT_MODEL
    effort = (
        environ.get(config.Settings.EFFORT_ENV_VAR, "").strip() or config.Settings.DEFAULT_EFFORT
    )

    allowed_efforts = get_args(Effort)
    if effort not in allowed_efforts:
        raise SettingsError(
            f"{config.Settings.EFFORT_ENV_VAR} must be one of {', '.join(allowed_efforts)}; "
            f"got {effort!r}."
        )

    return Settings(model=model, effort=effort)
