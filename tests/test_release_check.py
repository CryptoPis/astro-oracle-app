"""The release check's own checks keep working (the slow browser steps are not run here)."""
from scripts import release_check as R


def test_render_yaml_is_parsed_and_has_no_secret_values():
    env = R.render_env()
    assert env["BOT_TOKEN"]["sync"] == "false" and env["WEBHOOK_SECRET"]["generateValue"] == "true"
    assert env["ECONOMY_CHARGING"]["value"] == "true"
    assert not [n for n, spec in env.items() if R.SECRET_NAME.search(n) and "value" in spec and "generateValue" not in spec]


def test_budget_env_docs_secrets_and_migrations_steps_pass():
    for step in (R.step_budget, R.step_secrets, R.step_env_docs):
        ok, detail = step()
        assert ok, (step.__name__, detail)


def test_the_env_check_notices_an_undocumented_setting(monkeypatch):
    monkeypatch.setattr(R, "env_names_in_example", lambda: set())
    ok, detail = R.step_env_docs()
    assert not ok and ".env.example lacks" in detail
