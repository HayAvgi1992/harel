"""Runtime settings read from environment variables (DECISIONS §5)."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, get_args

from dotenv import find_dotenv, load_dotenv

Effort = Literal["low", "medium", "high", "xhigh", "max"]

DEFAULT_MODEL = "claude-opus-5-6"
# The model's own default is medium; extraction feeds a clinical decision, so we set it
# explicitly and favor accuracy over cost (DECISIONS §5).
DEFAULT_EFFORT: Effort = "high"

MODEL_ENV_VAR = "PRIORAUTH_MODEL"
EFFORT_ENV_VAR = "PRIORAUTH_EFFORT"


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

    model = environ.get(MODEL_ENV_VAR, "").strip() or DEFAULT_MODEL
    effort = environ.get(EFFORT_ENV_VAR, "").strip() or DEFAULT_EFFORT

    allowed_efforts = get_args(Effort)
    if effort not in allowed_efforts:
        raise SettingsError(
            f"{EFFORT_ENV_VAR} must be one of {', '.join(allowed_efforts)}; got {effort!r}."
        )

    return Settings(model=model, effort=effort)
