# MCP Server Setup Guide

This document explains how the MCP (Model Context Protocol) servers are configured
and how to set them up locally.

## What is MCP?

MCP allows Claude to access tools beyond file reading:
- **Databases** — Query SQLite, PostgreSQL, etc.
- **Documentation** — Read project docs automatically
- **APIs** — Call external services
- **Code analysis** — Custom analysis tools

## Project-Level MCP Servers

The file `.mcp.json` (in the project root) defines MCP servers available to this project.

### Configured Servers

#### 1. `project-docs` — Project Documentation

Gives Claude read-only access to the `docs/` folder.

```json
{
  "project-docs": {
    "type": "stdio",
    "command": "npx",
    "args": ["-y", "@modelcontextprotocol/server-filesystem", "docs/"]
  }
}
```

**What this enables:**
- Ask Claude: "What does the API endpoint `/users/:id` do?"
- Claude reads `docs/API.md` automatically
- No need to paste documentation into chat

**How to use:**
1. Keep documentation updated in `docs/` folder
2. Ask Claude questions about your docs
3. Claude has instant, current documentation

#### 2. `project-sqlite` — SQLite Database

Gives Claude access to a local SQLite database.

```json
{
  "project-sqlite": {
    "type": "stdio",
    "command": "npx",
    "args": ["-y", "@modelcontextprotocol/server-sqlite", "${PROJECT_DB_PATH}"],
    "env": {
      "PROJECT_DB_PATH": "${PROJECT_DB_PATH}"
    }
  }
}
```

**What this enables:**
- Ask Claude: "Show me the schema of the users table"
- Claude queries the database automatically
- Schema inspection without manual queries

**How to set up:**

### Step 1: Create your local database

```bash
# Create a local directory for databases
mkdir ~/local_databases

# Copy the environment template
cp Ex2/.env.example Ex2/.env.local

# Edit .env.local and set:
PROJECT_DB_PATH=/c/Users/yourname/local_databases/ex2.db
```

### Step 2: Verify environment variable is set

```bash
# Check that Claude Code can see your env var
echo $PROJECT_DB_PATH
# Should output: /c/Users/yourname/local_databases/ex2.db
```

### Step 3: Test MCP server access

In Claude Code, run:
```
/mcp
```

You should see both servers listed:
- `project-docs` (Filesystem access to docs/)
- `project-sqlite` (SQLite access to your database)

### Step 4: Ask Claude to use the database

Example query:
```
> Can you show me the schema of the users table?
```

Claude will:
1. Connect to the database at `PROJECT_DB_PATH`
2. Query the schema
3. Show you the results

---

## User-Level MCP Servers

You can define personal MCP servers in `~/.claude.json` that apply to ALL projects.

**Example:** A personal MCP server for your personal notes

```json
{
  "mcpServers": {
    "my-notes": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "~/my-notes/"]
    }
  }
}
```

Now `my-notes` is available to this project AND all other projects.

---

## Project-level vs User-level

| Aspect | Project `.mcp.json` | User `~/.claude.json` |
|--------|-------|-------|
| Scope | This project only | All projects |
| Who sees it | Whole team (committed) | You only (not committed) |
| Credentials | Use env vars | Use env vars |
| Precedence | Overrides user if same name | Fallback if not in project |

**Example:** If both define `docs`:
- Project `.mcp.json` has `project-docs` → project version is used
- User `~/.claude.json` has `personal-docs` → also available
- If both had `docs` → project version wins

---

## Environment Variable Expansion

The `.mcp.json` file uses `${VAR_NAME}` syntax for env var substitution.

```json
{
  "project-sqlite": {
    "args": ["-y", "...", "${PROJECT_DB_PATH}"],
    "env": {
      "PROJECT_DB_PATH": "${PROJECT_DB_PATH}"
    }
  }
}
```

At runtime:
1. Claude Code reads `.mcp.json`
2. Sees `${PROJECT_DB_PATH}`
3. Looks up `PROJECT_DB_PATH` in your shell environment
4. Substitutes the actual path
5. Launches the MCP server with the real path

**Important:** If `PROJECT_DB_PATH` is not set, the MCP server fails silently.

Set it in your shell:
```bash
export PROJECT_DB_PATH=/path/to/db.sqlite
```

Or in `.env.local`:
```bash
PROJECT_DB_PATH=/path/to/db.sqlite
```

---

## Security Best Practices

### DO:
✓ Use env vars for credentials
✓ Put real values in `.env.local` (gitignored)
✓ Put templates in `.env.example` (committed)
✓ Use restrictive paths (don't give access to entire home directory)
✓ Document which env vars are needed

### DON'T:
✗ Hardcode credentials in `.mcp.json`
✗ Commit `.env.local` or other secret files
✗ Use overly broad paths like `/` or `~`
✗ Share personal `.claude.json` with credentials
✗ Store passwords in MCP configs

---

## Troubleshooting

### "MCP server not available"
- Check `.mcp.json` syntax (valid JSON?)
- Verify `command` executable exists (`npx` available?)
- Check `args` are correct

### "Cannot connect to database"
- Verify `PROJECT_DB_PATH` env var is set: `echo $PROJECT_DB_PATH`
- Check the database file exists at that path
- Verify file permissions (readable?)

### "MCP server times out"
- The MCP server package might be slow to install first time
- Retry in a few seconds
- Check npm/node are working: `npm --version`

### "MCP server not in list when I run /mcp"
- Close and reopen Claude Code (caches servers on startup)
- Check `.mcp.json` syntax with a JSON validator
- Verify the JSON doesn't have trailing commas

---

## Examples of What Claude Can Do with MCP Servers

With these servers configured:

**Ask Claude about documentation:**
> "Summarize the API endpoints available"
> "What parameters does POST /users accept?"
> "Show me examples for the /products endpoint"

**Ask Claude about the database:**
> "What tables exist in the database?"
> "What is the schema of the users table?"
> "How many columns does the products table have?"

**Combine queries:**
> "Read the API.md docs and verify our database schema matches the documented structure"

---

## Reference

- [MCP Documentation](https://modelcontextprotocol.io/)
- Claude Code MCP Configuration Guide: See `/help` → MCP section
- `.mcp.json` location: Project root (committed)
- `~/.claude.json` location: User home (personal, not committed)
