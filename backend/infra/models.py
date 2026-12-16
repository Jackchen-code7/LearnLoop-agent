"""ORM 模型：**只有平台自身需要的表**。

业务表全部属于插件（谁做这个功能，谁在自己的插件里建 `plg_*` 表）。
这条边界是"功能可废止"的前提：删掉一个插件，平台库结构不需要动。

平台表只有 5 张：
  - task          任务本体与状态机
  - agent_turn    执行轨迹（轨迹是平台能力，不属于任何业务）
  - tool          工具契约的持久化登记
  - budget_log    预算与成本流水
  - plugin_state  插件加载结果（诊断与"废止"留痕）
"""

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

from utils.ids import new_id

db = SQLAlchemy()


def utcnow() -> datetime:
    """统一时间来源：UTC 无时区，避免 SQLite 时区存储的兼容问题。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _id():
    return new_id()


# ---------------------------------------------------------------------------
# 任务组
# ---------------------------------------------------------------------------
class Task(db.Model):
    """一次执行单元。状态只允许经 infra.state.transition 改写。"""

    __tablename__ = "task"

    id = db.Column(db.String(26), primary_key=True, default=_id)
    type = db.Column(db.String(40), nullable=False)           # 由插件注册的类型码
    state = db.Column(db.String(20), nullable=False, default="QUEUED", index=True)
    step_count = db.Column(db.Integer, default=0)
    token_used = db.Column(db.Integer, default=0)
    error_code = db.Column(db.String(50))
    params = db.Column(db.Text)                               # JSON：输入参数
    result = db.Column(db.Text)                               # JSON：结果摘要
    created_at = db.Column(db.DateTime, default=utcnow, index=True)
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)


class AgentTurn(db.Model):
    """一个决策回合。只追加不修改，序号在任务内连续。"""

    __tablename__ = "agent_turn"

    id = db.Column(db.String(26), primary_key=True, default=_id)
    task_id = db.Column(db.String(26), db.ForeignKey("task.id"), nullable=False, index=True)
    seq = db.Column(db.Integer, nullable=False)
    decision = db.Column(db.Text)                             # 决策摘要（含理由）
    tool_name = db.Column(db.String(80))
    input = db.Column(db.Text)
    output = db.Column(db.Text)
    duration_ms = db.Column(db.Integer, default=0)
    outcome = db.Column(db.String(16), default="ok")          # ok / failed / skipped
    created_at = db.Column(db.DateTime, default=utcnow, index=True)

    __table_args__ = (db.UniqueConstraint("task_id", "seq", name="uq_turn_seq"),)


class ToolRecord(db.Model):
    """工具契约的持久化登记。每次启动按插件注册结果覆盖（工具是代码事实）。"""

    __tablename__ = "tool"

    name = db.Column(db.String(80), primary_key=True)
    description = db.Column(db.Text)
    schema_json = db.Column(db.Text)                          # 入参结构
    timeout_ms = db.Column(db.Integer, nullable=False, default=60000)
    max_retry = db.Column(db.Integer, nullable=False, default=0)
    error_codes = db.Column(db.Text)
    owner = db.Column(db.String(80))                          # 提供该工具的插件 id
    enabled = db.Column(db.Boolean, default=True)


class BudgetLog(db.Model):
    """token 与费用流水。只追加不修改。"""

    __tablename__ = "budget_log"

    id = db.Column(db.String(26), primary_key=True, default=_id)
    task_id = db.Column(db.String(26), db.ForeignKey("task.id"), index=True)
    kind = db.Column(db.String(30), nullable=False)           # llm / embedding / 自定义
    tokens = db.Column(db.Integer, default=0)
    cost = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


# ---------------------------------------------------------------------------
# 插件状态组
# ---------------------------------------------------------------------------
class PluginState(db.Model):
    """最近一次加载结果。用于回答"这个插件为什么没生效"。"""

    __tablename__ = "plugin_state"

    id = db.Column(db.String(80), primary_key=True)           # 插件 id
    dirname = db.Column(db.String(80))
    version = db.Column(db.String(32))
    owner = db.Column(db.String(80))
    state = db.Column(db.String(16), nullable=False, default="pending")
    reason = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, index=True)
