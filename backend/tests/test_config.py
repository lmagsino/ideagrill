from ideagrill.config import load, read_env_file

KEY_IN_FILE = "key-from-the-file"
KEY_IN_SHELL = "key-from-the-shell"


def write(tmp_path, text):
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    return path


def test_env_file_lines_are_read_and_comments_skipped(tmp_path):
    path = write(tmp_path, '# a comment\nANTHROPIC_API_KEY="abc"\n\nIDEAGRILL_MODEL = claude-haiku-5-5 \nnot a setting\n')
    assert read_env_file(path) == {"ANTHROPIC_API_KEY": "abc", "IDEAGRILL_MODEL": "claude-haiku-5-5"}


def test_a_missing_file_gives_no_settings(tmp_path):
    assert read_env_file(tmp_path / "nothing-here") == {}


def test_the_key_comes_from_the_file(tmp_path):
    settings = load(env_file=write(tmp_path, f"ANTHROPIC_API_KEY={KEY_IN_FILE}\n"), environ={})
    assert settings.api_key == KEY_IN_FILE
    assert settings.live


def test_a_key_in_the_shell_is_ignored(tmp_path):
    settings = load(env_file=write(tmp_path, ""), environ={"ANTHROPIC_API_KEY": KEY_IN_SHELL})
    assert settings.api_key == ""
    assert not settings.live


def test_no_file_means_demo_mode():
    settings = load(env_file=None, environ={"ANTHROPIC_API_KEY": KEY_IN_SHELL})
    assert not settings.live


def test_defaults_match_the_spec():
    settings = load(env_file=None, environ={})
    assert (settings.max_questions, settings.max_searches, settings.window_days) == (5, 10, 14)
    assert (settings.max_cost_report, settings.max_cost_day, settings.max_cost_total) == (0.50, 2.00, 5.00)


def test_limits_can_be_set_in_the_file_and_overridden_by_the_shell(tmp_path):
    path = write(tmp_path, "IDEAGRILL_MAX_SEARCHES=6\nIDEAGRILL_MAX_COST_PER_DAY=1.25\n")
    assert load(env_file=path, environ={}).max_searches == 6
    assert load(env_file=path, environ={}).max_cost_day == 1.25
    assert load(env_file=path, environ={"IDEAGRILL_MAX_SEARCHES": "3"}).max_searches == 3


def test_the_key_never_shows_when_settings_are_printed(tmp_path):
    settings = load(env_file=write(tmp_path, f"ANTHROPIC_API_KEY={KEY_IN_FILE}\n"), environ={})
    assert KEY_IN_FILE not in repr(settings)
    assert KEY_IN_FILE not in str(settings)
