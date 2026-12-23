# Reflex MCP

Model Context Protocol server for [Reflex](https://github.com/ChitrangiBhatnagar/reflex) — expose incidents, approvals, chaos, memory, and system health to MCP clients (Cursor, Claude Desktop, internal agents).

## Install

```bash
cd reflex-mcp
pip install -e .
```

## Configure

| Variable | Default | Description |
|----------|---------|-------------|
| `REFLEX_API_URL` | `http://localhost:8080` | Reflex API base URL |
| `REFLEX_API_KEY` | (empty) | API key (`X-Reflex-Api-Key`) |
| `REFLEX_ENV` | `sandbox` | `sandbox` \| `staging` \| `production` |
| `REFLEX_TENANT_ID` | `default` | Tenant header for multi-tenant deployments |
| `REFLEX_HTTP_TIMEOUT` | `30` | HTTP client timeout (seconds) |

`REFLEX_MODE` is accepted as a legacy alias for `REFLEX_ENV`.

### API keys on reflex-api

Generate keys in `.env`:

```env
# Auth on by default — configure at least one key (no shipped default secret)
REFLEX_AUTH_DISABLED=false
REFLEX_API_KEYS=console:your-console-secret:read,approve,chaos,write;mcp-ops:your-mcp-secret:read,approve,chaos
```

For local-only bypass: `REFLEX_AUTH_DISABLED=true` on reflex-api (not for shared hosts).
Legacy single-key form: `REFLEX_API_KEY` + `REFLEX_API_KEY_SCOPES`.

Scopes: `read`, `approve`, `chaos`, `write`, `admin`.

## Cursor MCP config

Add to `.cursor/mcp.json` (project) or user MCP settings:

```json
{
  "mcpServers": {
    "reflex": {
      "command": "reflex-mcp",
      "args": [],
      "env": {
        "REFLEX_API_URL": "http://localhost:8080",
        "REFLEX_API_KEY": "dev-secret-change-me",
        "REFLEX_ENV": "sandbox"
      }
    }
  }
}
```

Or run via module:

```json
{
  "mcpServers": {
    "reflex": {
      "command": "python",
      "args": ["-m", "reflex_mcp.server"],
      "cwd": "C:/Users/you/reflex/reflex-mcp/src",
      "env": {
        "PYTHONPATH": "C:/Users/you/reflex/reflex-mcp/src",
        "REFLEX_API_URL": "http://localhost:8080",
        "REFLEX_API_KEY": "dev-secret-change-me"
      }
    }
  }
}
```

## Tools

| Tool | Scope | Notes |
|------|-------|-------|
| `reflex_health` | read | API health |
| `reflex_system_graph` | read | Live mesh |
| `reflex_list_incidents` | read | Incident list |
| `reflex_get_incident` | read | Full detail |
| `reflex_pending_approvals` | read | Approval inbox |
| `reflex_decide_approval` | approve | Resume graph |
| `reflex_chaos_inject` | chaos | Disabled when `REFLEX_ENV=production` |
| `reflex_learning_effectiveness` | read | Learning table |

## Production mode

Set `REFLEX_ENV=production` on the MCP server to block chaos inject client-side. Also set `REFLEX_ENV=production` on `reflex-api` to block chaos at the API layer.

## Dev

```bash
pip install -e ".[dev]"  # optional
REFLEX_API_URL=http://localhost:8080 REFLEX_AUTH_DISABLED=true python -m reflex_mcp.server
```

Use `mcp dev src/reflex_mcp/server.py` if you have MCP CLI installed.
