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
| `REFLEX_MODE` | `sandbox` | `sandbox` \| `staging` \| `production` |
| `REFLEX_TENANT_ID` | `default` | Tenant header for multi-tenant deployments |

### API keys on reflex-api

Generate keys in `.env`:

```env
# Single dev key (all scopes)
REFLEX_API_KEY=dev-secret-change-me
REFLEX_API_KEY_SCOPES=read,approve,chaos,write,admin

# Or disable auth locally
REFLEX_AUTH_DISABLED=true
```

Multi-key format:

```env
REFLEX_API_KEYS=mcp-read:secret1:read;mcp-ops:secret2:read,approve,chaos
```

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
        "REFLEX_MODE": "sandbox"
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
| `reflex_chaos_inject` | chaos | Disabled in `production` mode |
| `reflex_learning_effectiveness` | read | Learning table |

## Production mode

Set `REFLEX_MODE=production` on the MCP server to block chaos inject tools client-side. Also set `REFLEX_ENV=production` on `reflex-api` to block chaos at the API layer.

## Dev

```bash
pip install -e ".[dev]"  # optional
REFLEX_API_URL=http://localhost:8080 REFLEX_AUTH_DISABLED=true python -m reflex_mcp.server
```

Use `mcp dev src/reflex_mcp/server.py` if you have MCP CLI installed.
