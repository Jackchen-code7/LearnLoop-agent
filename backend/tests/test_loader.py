"""加载器测试：发现、校验、依赖、半装回滚。"""

import pytest


def _states():
    from core import loader

    report = loader.last()
    assert report is not None
    return {r.id: r.state for r in report.plugins}


def test_demo_plugins_all_enabled(app):
    states = _states()
    assert states["demo.hello"] == "enabled"
    assert states["demo.page"] == "enabled"
    assert states["demo.settings"] == "enabled"
    assert states["demo.full"] == "enabled"


def test_tools_registered(app):
    from core.registry import tools as tool_reg

    names = tool_reg.registry().names()
    assert "demo_echo" in names
    assert "demo_full_note" in names
    assert tool_reg.registry().owner_of("demo_echo") == "demo.hello"


def test_task_type_registered(app):
    from core.registry import tasks as task_reg

    assert "demo_run" in task_reg.registry().codes()
    assert task_reg.registry().get("demo_run").owner == "demo.full"


def test_settings_groups_merged(app):
    from core.registry import settings as settings_reg

    keys = [g["key"] for g in settings_reg.groups()]
    assert "demo" in keys and "demofull" in keys
    assert settings_reg.field_rules()["demo.echo_text"]["label"] == "回显文本"


def test_plugin_table_created(app):
    from infra import db as infra_db

    with app.app_context():
        assert "plg_demo_full_note" in infra_db.table_names()


def test_plugin_state_persisted(app):
    from infra.models import PluginState, db

    with app.app_context():
        row = db.session.get(PluginState, "demo.hello")
        assert row is not None
        assert row.state == "enabled"


def test_dir_name_must_match_plugin_id(tmp_path, monkeypatch):
    """目录名与 id 不一致必须拒绝：这是"复制目录后忘改 id"的典型事故。"""
    plugins = tmp_path / "plugins"
    bad = plugins / "wrong_dir"
    bad.mkdir(parents=True)
    (bad / "__init__.py").write_text("", encoding="utf-8")
    (bad / "manifest.py").write_text(
        "MANIFEST = {'id': 'demo.wrong', 'version': '1.0.0', "
        "'entries': {'health': 'health.py:ITEMS'}}\n",
        encoding="utf-8",
    )
    (bad / "health.py").write_text(
        "from core.host import HealthItem\n"
        "ITEMS = [HealthItem(name='x', check=lambda: (True, 'ok'))]\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("MKAP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MKAP_PLUGINS_DIR", str(plugins))

    from core.registry import reset_all

    reset_all()

    from app import create_app

    create_app(start_runner=False)

    from core import loader

    report = loader.last()
    assert report is not None
    assert any(r.state == "failed" and "目录名" in r.reason for r in report.plugins)


def test_manifest_invalid_is_reported(tmp_path, monkeypatch):
    plugins = tmp_path / "plugins"
    bad = plugins / "demo_bad"
    bad.mkdir(parents=True)
    (bad / "__init__.py").write_text("", encoding="utf-8")
    (bad / "manifest.py").write_text(
        "MANIFEST = {'id': 'demo.bad', 'version': 'not-semver', 'entries': {}}\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("MKAP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MKAP_PLUGINS_DIR", str(plugins))

    from core.registry import reset_all

    reset_all()

    from app import create_app

    create_app(start_runner=False)

    from core import loader

    report = loader.last()
    assert any(r.state == "failed" for r in report.plugins)


def test_dependency_missing_is_reported(tmp_path, monkeypatch):
    plugins = tmp_path / "plugins"
    dep = plugins / "demo_needy"
    dep.mkdir(parents=True)
    (dep / "__init__.py").write_text("", encoding="utf-8")
    (dep / "manifest.py").write_text(
        "MANIFEST = {'id': 'demo.needy', 'version': '1.0.0', "
        "'requires': ['not.exists'], 'entries': {'health': 'health.py:ITEMS'}}\n",
        encoding="utf-8",
    )
    (dep / "health.py").write_text(
        "from core.host import HealthItem\n"
        "ITEMS = [HealthItem(name='needy', check=lambda: (True, 'ok'))]\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("MKAP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MKAP_PLUGINS_DIR", str(plugins))

    from core.registry import reset_all

    reset_all()

    from app import create_app

    create_app(start_runner=False)

    from core import loader

    report = loader.last()
    failed = [r for r in report.plugins if r.state == "failed"]
    assert failed and "依赖" in failed[0].reason


def test_disabled_plugin_is_skipped(tmp_path, monkeypatch):
    """写 settings.json 的 plugins.disabled，插件应被标记禁用而不是失败。"""
    import json
    import shutil
    from pathlib import Path

    # 临时插件目录里需要有一个真实插件，否则没有被禁用的对象可标记
    backend = Path(__file__).resolve().parents[1]
    plugins = tmp_path / "plugins"
    shutil.copytree(backend / "plugins" / "demo_hello", plugins / "demo_hello")

    data = tmp_path / "data"
    data.mkdir(parents=True)
    (data / "settings.json").write_text(
        json.dumps({"plugins": {"disabled": ["demo.hello", "demo.full"]}}), encoding="utf-8"
    )

    monkeypatch.setenv("MKAP_DATA_DIR", str(data))
    monkeypatch.setenv("MKAP_PLUGINS_DIR", str(plugins))

    from core.registry import reset_all

    reset_all()

    from app import create_app

    create_app(start_runner=False)

    from core import loader

    states = {r.id: r.state for r in loader.last().plugins}
    assert states.get("demo.hello") == "disabled"
