"""No test may reach the config or database of whoever runs the suite (#715)."""

import os
import pwd
from pathlib import Path

from movie_planner import config as config_module
from movie_planner.mail_import import config as mail_config_module

REAL_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)


def test_default_paths_are_outside_the_real_home() -> None:
    for path in (
        Path.home(),
        Path("~").expanduser(),
        config_module.default_config_path(),
        mail_config_module.default_config_path(),
    ):
        assert not path.is_relative_to(REAL_HOME), path


def test_no_movie_planner_variable_reaches_a_test() -> None:
    # Each one overrides the config file, even one passed with --config.
    assert [
        name for name in os.environ if name.startswith(("MOVIE_PLANNER_", "PATHE_MAIL_IMPORT_"))
    ] == []
