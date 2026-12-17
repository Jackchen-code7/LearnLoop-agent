# tutor.entry · 作业辅导 · 入口

## 负责什么

- 组 `tutor` 的唯一前端入口（界面 `/tutor`），提供作业辅导页面
- 作业/规划/草稿 HTTP 接口：`/api/plugins/tutor.entry/assignments`、`/assignments/<id>`、`/plan`、`/steps/<seq>/draft`
- 任务类型 `tutoring`：对已解析作业执行 `tutor_plan_steps`（内部调用 `kb_search`）
- 健康项：核对组内关键工具是否全部注册

## 扩展点

- E2 接口：`/api/plugins/tutor.entry`（蓝图 `tutor_entry_api`）
- E4 任务：`tutoring`（决策源 `TutoringDecider`，工具失败时任务失败）
- E7 页面：`frontend/src/plugins/tutor_entry/`（路由 `/tutor`）
- E9 健康项：`tutor_entry_ready`

## 依赖

- `tutor.guide`、`tutor.draft`（传递依赖 `tutor.plan`、`tutor.parse`、`kb.search`）

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/plugins/tutor.entry/assignments` | 提交作业要求（成功 201） |
| GET | `/api/plugins/tutor.entry/assignments` | 作业列表（limit/offset） |
| GET | `/api/plugins/tutor.entry/assignments/<id>` | 作业详情（含作业级开关字段） |
| POST | `/api/plugins/tutor.entry/assignments/<id>/options` | 保存作业级双开关 `{web_search_enabled, kb_expand_enabled}` |
| POST | `/api/plugins/tutor.entry/assignments/<id>/plan` | 拆步骤并关联知识点/联网参考（返回 `warnings`） |
| GET | `/api/plugins/tutor.entry/assignments/<id>/steps` | 读取步骤与覆盖自检 |
| POST | `/api/plugins/tutor.entry/assignments/<id>/steps/<seq>/draft` | 草稿检查（L3+） |

级别切换与分级指导接口由 `tutor.guide` 提供（`/api/plugins/tutor.guide/...`）。

## 配置项

无独立设置项；设置组 `tutor` 由 `tutor.parse` 声明。

## 已知限制

- `tutoring` 任务参数只接收 `assignment_id`；parse 阶段由提交接口/工具完成，任务不重复解析
- 不做文件上传，前端使用平台 `POST /api/files` 上传后再提交 `file_id`
