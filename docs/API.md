# API Documentation

This file is accessible to Claude Code via the `project-docs` MCP server.

When you ask Claude "What does the API endpoint `/users/:id` do?", it can read this file
automatically through the MCP server, without you having to paste the docs.

## User Endpoints

### GET /users
List all users with optional filtering.

**Query Parameters:**
- `status` (optional) — Filter by status (active, inactive)
- `role` (optional) — Filter by role (admin, user)
- `limit` (optional, default: 10) — Pagination limit
- `offset` (optional, default: 0) — Pagination offset

**Response:**
```json
{
  "data": [
    { "id": "1", "name": "Alice", "email": "alice@example.com", "role": "admin" },
    { "id": "2", "name": "Bob", "email": "bob@example.com", "role": "user" }
  ],
  "error": null,
  "meta": { "total": 2, "limit": 10, "offset": 0 }
}
```

### GET /users/:id
Get a single user by ID.

**Parameters:**
- `id` (path) — User ID

**Response:**
```json
{
  "data": { "id": "1", "name": "Alice", "email": "alice@example.com", "role": "admin" },
  "error": null,
  "meta": { "timestamp": "2024-01-15T10:30:00Z" }
}
```

**Error Responses:**
- `404` — User not found
- `401` — Unauthorized

### POST /users
Create a new user.

**Request Body:**
```json
{
  "name": "Charlie",
  "email": "charlie@example.com",
  "role": "user"
}
```

**Response:** `201 Created`
```json
{
  "data": { "id": "3", "name": "Charlie", "email": "charlie@example.com", "role": "user" },
  "error": null
}
```

---

## How Claude Uses This File

The `project-docs` MCP server gives Claude read-only access to this docs/ folder.

When you ask Claude a question like:
> "What parameters does the /users endpoint accept?"

Claude can:
1. Read this file automatically via the MCP server
2. Find the relevant section (GET /users)
3. Answer with current, accurate documentation

No need to paste docs into the chat — they're always available.

---

## Adding More Documentation

Create more files in the `docs/` folder:
- `docs/DATABASE.md` — Database schema
- `docs/ARCHITECTURE.md` — System design
- `docs/DEPLOYMENT.md` — How to deploy
- `docs/TROUBLESHOOTING.md` — Common issues

All will be accessible to Claude via the MCP server.
