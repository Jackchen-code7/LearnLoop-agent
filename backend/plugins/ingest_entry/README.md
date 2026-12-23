# W2 · 资料库

从侧栏「资料库」进入 `/ingest`。拖入或选择课件，点击「解析并入库」。选择列表中的资料可以查看分块原文、页码或段落范围、知识库出处和质量提醒。PDF 和 PPTX 的图片页需要先做文字识别。

## 本地运行

使用与后端相同的 Python 环境，在项目根目录执行。第一行安装 Office 和 PDF 解析依赖，第二行安装 W1 本地向量化依赖。已配置且能正常运行 W1 的环境只需要第一行。

```powershell
python -m pip install "python-docx>=1.1" python-pptx pdfplumber
python -m pip install numpy onnxruntime "tokenizers==0.22.2"
```

启动平台后，在「设置 → 知识库」填写 `kb.embedding_dir`。选中的 BGE 中文模型目录下需包含 `onnx/model.onnx` 和 `tokenizer.json`。模型文件单独准备。上传格式和分块长度在「资料摄入」设置中修改，文件大小由平台的 `storage.max_upload_mb` 控制。

## 接口与任务

入口依赖 `ingest.chunk` 和 `kb.store`。前者依赖 `ingest.parse`。入库时通过 `resolve_tool` 调用 `kb.embed` 提供的 `kb_ingest_chunks`。

| 方法 | 路径 | 行为 |
| --- | --- | --- |
| POST | `/api/plugins/ingest/upload` | multipart 字段 `file`，成功返回 202 和 `material_id`、`file_id`、`task_id`、`state` |
| GET | `/api/plugins/ingest/materials` | `limit` 为 1 至 100，`offset` 从 0 开始，返回 `items` 和 `total` |
| GET | `/api/plugins/ingest/materials/<id>` | 返回资料、已写入块数、告警、带原文位置的文本块和失败原因 |
| DELETE | `/api/plugins/ingest/materials/<id>` | 删除本插件记录及预览。处理中的资料返回 409。平台原始上传和 W1 已入库条目保留 |

任务台可用 `ingest_document` 提交已有的 `file_id`。每份资料沿用平台上传标识作为主键和 W1 的 `material_ref`。平台启动时创建 `plg_ingest_material` 和 `plg_ingest_chunk`。任务按 `ingest_parse → ingest_chunk → kb_ingest_chunks` 执行。每批最多写入 32 块，确认成功后推进进度。成功摘要包含总块数。

资料状态按 `queued → processing → indexed` 推进。中止、预算耗尽或处理失败时，页面展示 `failed`、`error_code` 和 `reason`。平台任务台把决策器终止统一记录为 `DECIDE_ERROR`，具体的 `INGEST_*` 或 `KB_*` 错误可在资料详情和任务摘要中查看。修复后在资料库点击「重新入库」，用相同文件标识提交新任务。已经生成的块沿用原始出处，从首个未确认的批次继续。

## 验证

进入 `backend` 目录后运行下列测试。PDF 样本生成测试还使用 `reportlab`。真实模型测试读取 `KB_TEST_MODEL_DIR` 环境变量，使用独立测试数据库。

```powershell
python -m pytest tests/contract_ingest.py plugins/ingest_parse/tests plugins/ingest_chunk/tests -rs
```

现场验证可以上传一份写有「光合作用释放氧气」的 DOCX。待状态显示「已入库」后，进入「知识库」检索「光合作用释放什么气体」，核对原文和出处。再上传一份含空白页的 PPTX，确认空白页提示与前后页码一致。
