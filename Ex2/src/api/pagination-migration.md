# Pagination Implementation Plan

## Task: Add pagination to the users API endpoint

### Background
The `/users` endpoint currently returns all users. We need to add pagination support.

### Design Decisions to Make

There are multiple valid approaches:

#### Option A: Offset-based pagination (simplest)
```
GET /users?limit=10&offset=0
GET /users?limit=10&offset=10
```
Pros: Simple, predictable
Cons: Doesn't handle concurrent adds/deletes well

#### Option B: Cursor-based pagination (robust)
```
GET /users?limit=10&cursor=abc123
GET /users?limit=10&cursor=def456
```
Pros: Handles concurrent changes, efficient
Cons: More complex implementation

#### Option C: Keyset pagination
```
GET /users?limit=10&lastId=5
GET /users?limit=10&lastId=15
```
Pros: Efficient for large datasets
Cons: Requires sortable key

### Questions to Answer

1. **Which approach should we use?** (A, B, or C)
2. **Should it be in query params or body?** (query is RESTful)
3. **Should we sort by creation date or ID?**
4. **What's the default limit and max limit?**

### Files That Will Change

- `src/api/users.ts` — Add pagination params and logic
- `src/services/userService.ts` — Add offset/cursor logic
- `tests/users.test.ts` — Test pagination scenarios
- Possibly `docs/API.md` — Document the new pagination

---

**This is a multi-concern task with design decisions.**
**Plan mode should show you the options before implementing.**
