# Weapon Target Assignment (WTA)

This repository implements a genetic algorithm for Weapon-Target Assignment and exposes it as an MCP server.

## Local CLI

### 1) JSON problem input (recommended)

Create a JSON file, for example:

```json
{
  "weapon_counts": [3, 3],
  "target_values": [10, 20, 15],
  "kill_prob": [[0.7, 0.4, 0.6], [0.5, 0.8, 0.3]],
  "max_weapons_per_target": 3
}
```

Run one experiment:

```bash
python main.py \
  --input-json problem.json \
  --population-size 250 \
  --max-iterations 20 \
  --tournament-size 0.05 \
  --selection-probability 0.5 \
  --selection-size 0.2 \
  --mutation-probability 0.5 \
  --mutation-method swap \
  --seed 0
```

### 2) Legacy file input (still supported)

```bash
python main.py --instance-file data/WTA1 --population-size 250 --max-iterations 20
```

Run tests:

```bash
python -m unittest -v
```

## MCP Server

Install dependency:

```bash
pip install -r requirements.txt
```

Start server (stdio transport, default):

```bash
python mcp_server.py
# or
python mcp_server.py --transport stdio
```

Start server (streamable HTTP transport):

```bash
python mcp_server.py --transport streamable-http --host 0.0.0.0 --port 8000 --path /mcp
```

Optional SSE transport:

```bash
python mcp_server.py --transport sse --host 0.0.0.0 --port 8000 --path /sse --mount-path /
```

Exposed tools:
- `list_instances`
- `run_experiment` (JSON-driven)
- `summarize_instance` (legacy summary)

Detailed MCP I/O documentation:
- `docs/mcp-service.md`
