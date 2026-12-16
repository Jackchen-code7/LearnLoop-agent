"""接口测试：平台的对外承诺（健康、插件自省、设置、任务）。"""


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["checks"]["database"]["ok"] is True
    # 插件贡献的健康项必须出现
    assert "plugin_items" in body["checks"]
    assert body["checks"]["plugin_items"]["demo_hello"]["ok"] is True


def test_platform_plugins(client):
    body = client.get("/api/platform/plugins").get_json()
    assert body["success"] is True
    ids = [p["id"] for p in body["data"]["plugins"]]
    assert "demo.hello" in ids
    assert body["data"]["summary"]["enabled"] >= 4


def test_platform_contracts(client):
    body = client.get("/api/platform/contracts").get_json()["data"]
    assert "tools" in body["extension_points"]
    assert any(t["name"] == "demo_echo" for t in body["tools"])
    assert any(g["key"] == "demo" for g in body["settings_groups"])


def test_platform_errors_contains_plugin_codes(client):
    body = client.get("/api/platform/errors").get_json()["data"]
    codes = [item["code"] for item in body["items"]]
    assert "DEMO_HELLO_EMPTY" in codes


def test_meta_task_types(client):
    body = client.get("/api/meta/task-types").get_json()["data"]
    assert any(t["code"] == "demo_run" for t in body["items"])


def test_settings_snapshot_has_plugin_group(client):
    body = client.get("/api/settings").get_json()["data"]
    assert any(g["key"] == "demo" for g in body["groups"])
    assert body["values"]["demo.echo_text"]
    # 密钥只回布尔
    assert isinstance(body["secrets"], dict)


def test_settings_reject_undeclared_key(client):
    resp = client.put("/api/settings", json={"values": {"nope.key": 1}})
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["code"] == "CONFIG_INVALID"
    assert body["details"][0]["key"] == "nope.key"


def test_settings_reject_bad_value(client):
    resp = client.put("/api/settings", json={"values": {"demo.echo_text": ""}})
    assert resp.status_code == 400


def test_settings_cross_field_validation(client):
    """插件的 validate 钩子必须被调用：upper 与 keep_case 互斥。"""
    resp = client.put(
        "/api/settings",
        json={"values": {"demo.upper": True, "demo.keep_case": True}},
    )
    assert resp.status_code == 400
    keys = [d["key"] for d in resp.get_json()["details"]]
    assert "demo.keep_case" in keys


def test_settings_save_ok(client):
    resp = client.put("/api/settings", json={"values": {"demo.echo_text": "改成这个"}})
    assert resp.status_code == 200
    body = resp.get_json()["data"]
    assert body["values"]["demo.echo_text"] == "改成这个"
    assert any("示例插件设置已更新" in n for n in body.get("notes", []))


def test_task_lifecycle(client, execute):
    """提交 -> 执行 -> 成功，且轨迹连续、记录落表。"""
    resp = client.post("/api/tasks", json={"type": "demo_run", "params": {"text": "hello"}})
    assert resp.status_code == 201
    task_id = resp.get_json()["data"]["id"]

    result = execute(task_id)
    assert result["state"] == "SUCCEEDED"

    detail = client.get(f"/api/tasks/{task_id}").get_json()["data"]
    assert detail["state"] == "SUCCEEDED"
    assert detail["step_count"] == 2

    turns = client.get(f"/api/tasks/{task_id}/turns").get_json()["data"]
    assert turns["consistent"] is True
    assert [t["tool"] for t in turns["items"]] == ["demo_echo", "demo_full_note"]

    notes = client.get("/api/plugins/demo.full/notes").get_json()
    assert notes["count"] >= 1


def test_task_rejects_unknown_type(client):
    resp = client.post("/api/tasks", json={"type": "no_such_type"})
    assert resp.status_code == 400
    assert resp.get_json()["code"] == "BAD_TYPE"


def test_plugin_api_ping(client):
    body = client.get("/api/plugins/demo.hello/ping").get_json()
    assert body["ok"] is True

    echo = client.post("/api/plugins/demo.hello/echo", json={"text": "abc"}).get_json()
    assert echo["ok"] is True
    assert echo["data"]["length"] == 3


def test_plugin_api_rejects_empty(client):
    resp = client.post("/api/plugins/demo.hello/echo", json={"text": ""})
    assert resp.status_code == 400
    assert resp.get_json()["code"] == "DEMO_HELLO_EMPTY"
