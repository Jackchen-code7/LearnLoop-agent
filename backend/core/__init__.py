"""平台内核。

分层与依赖方向（**单向，不得反向**）：

    api  ->  agent  ->  core  ->  infra  ->  config
                  \\->  plugins（通过 core.contracts / core.host）

- `core.contracts`：插件与平台之间的数据契约，只有形状没有实现。
- `core.registry`：运行期注册表（工具/任务/接口/设置/健康/错误码）。
- `core.loader`：发现、校验、装配插件。
- `core.host`：插件可用的能力面。
- `core.boundary`：依赖边界扫描（CI 与本地脚本共用同一份规则）。

插件**只能** import `core.contracts.*` 与 `core.host`；
其余内核模块对插件是封闭的。
"""
