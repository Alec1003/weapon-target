# Weapon-Target-Assignment MCP 文档

## 1. 服务简介

本服务基于 `FastMCP`，用于通过 MCP 工具执行武器目标分配（WTA）遗传算法。

- 服务入口：`mcp_server.py`
- 传输方式：支持 `stdio`、`streamable-http`、`sse`
- 工具列表：
  - `list_instances`
  - `run_experiment`
  - `summarize_instance`

启动命令：

```bash
# 默认 stdio
python mcp_server.py

# 显式 stdio
python mcp_server.py --transport stdio

# streamable HTTP
python mcp_server.py --transport streamable-http --host 0.0.0.0 --port 8000 --path /mcp

# SSE
python mcp_server.py --transport sse --host 0.0.0.0 --port 8000 --path /sse --mount-path /
```

---

## 2. 工具输入输出

### 2.1 `list_instances`

用途：列出 `data/` 下可用的旧版实例文件。

输入：无

输出：`string[]`

---

### 2.2 `run_experiment`

用途：使用 JSON 输入执行一次 WTA 求解。

函数签名：

```python
run_experiment(problem: dict, ga: dict | None = None, write_results: bool = True) -> dict
```

`problem` 字段：

- `weapon_counts: int[]` 必填，长度为 `m`
- `target_values: float[]` 必填，长度为 `n`
- `kill_prob: float[][]` 必填，维度必须为 `m x n`
- `max_weapons_per_target: int` 可选
- `weapon_costs: float[]` 可选，长度 `m`
- `cost_limit: float` 可选（提供时必须同时提供 `weapon_costs`）

`ga` 字段（全部可选）：

- `population_size` 默认 `250`
- `max_iterations` 默认 `20`
- `tournament_size` 默认 `0.05`
- `selection_probability` 默认 `0.5`
- `selection_size` 默认 `0.2`
- `mutation_probability` 默认 `0.5`
- `mutation_method` 默认 `"swap"`，可选 `"swap" | "random"`
- `seed` 默认 `0`

返回字段：

- `assignment: int[][]`，`m x n` 武器分配矩阵
- `target_kill_probs: float[]`，每个目标毁伤概率
- `total_expected_value: float`，总期望收益
- `constraints_satisfied: bool`，是否满足约束
- `constraint_violations: string[]`，约束违规明细
- `best_fitness: float`
- `best_assignment: int[][]`
- `reports: string[]`
- `population_size: int`
- `iterations: int`
- `seed: int`
- `solve_time_sec: float`
- `result_file: string`（仅 `write_results=true` 时返回）

示例请求：

```json
{
  "problem": {
    "weapon_counts": [3, 3],
    "target_values": [10, 20, 15],
    "kill_prob": [[0.7, 0.4, 0.6], [0.5, 0.8, 0.3]],
    "max_weapons_per_target": 3
  },
  "ga": {
    "population_size": 60,
    "max_iterations": 40,
    "seed": 7
  },
  "write_results": false
}
```

---

### 2.3 `summarize_instance`

用途：按实例编号汇总旧版结果文件（兼容保留）。

输入：

- `instance: int`，实例编号

输出：

- `instance`
- `count`
- `mean`
- `stdev`
- `max`
- `min`

---

## 3. 服务启动参数

- `--transport`: `stdio | streamable-http | sse`，默认 `stdio`
- `--host`: HTTP/SSE 模式监听地址，默认 `127.0.0.1`
- `--port`: HTTP/SSE 模式端口，默认 `8000`
- `--path`: HTTP/SSE 端点路径
  - `streamable-http` 默认 `/mcp`
  - `sse` 默认 `/sse`
- `--mount-path`: 仅 SSE 模式使用，默认 `/`

---

## 4. 常见错误

- `missing required field: ...`
  - 原因：`problem` 缺失必填字段。
- `kill_prob row count must equal len(weapon_counts)`
  - 原因：`kill_prob` 行数与武器类型数不一致。
- `each kill_prob row must be an array with len(target_values) elements`
  - 原因：`kill_prob` 列数与目标数不一致。
- `weapon_costs is required when cost_limit is provided`
  - 原因：提供了成本上限但没有提供武器成本数组。
