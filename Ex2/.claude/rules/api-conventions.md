---
description: REST API design conventions
paths:
  - "src/api/**/*"
---

# REST API Design Conventions

**This rule is loaded ONLY when you edit files matching `src/api/**/*`**
General standards still apply; this adds API-specific rules.

## Route Naming & Structure

- **Use plural nouns for resources**
  ```typescript
  // ❌ Bad
  app.get('/getUser/:id', ...);
  app.post('/createUser', ...);
  
  // ✓ Good
  app.get('/users/:id', ...);
  app.post('/users', ...);
  ```

- **Avoid verbs in routes** — HTTP method is the verb
  ```typescript
  // ❌ Bad
  POST /users/deleteUser/123
  GET  /products/filterByPrice
  
  // ✓ Good
  DELETE /users/123
  GET    /products?minPrice=10&maxPrice=100
  ```

- **Use lowercase with hyphens for multi-word resources**
  ```typescript
  // ✓ Good
  GET /user-profiles/:id
  GET /product-categories
  ```

- **Nested resources max 2 levels deep**
  ```typescript
  // ✓ Good
  GET /users/123/posts/456
  
  // ❌ Bad (too nested)
  GET /users/123/posts/456/comments/789/replies/456
  // Instead, make comments its own endpoint: GET /posts/456/comments
  ```

## HTTP Status Codes

Use the correct status code for each scenario:

| Code | Meaning | When to use |
|------|---------|-------------|
| 200 | OK | GET/PUT/PATCH succeeded |
| 201 | Created | POST succeeded, new resource created |
| 204 | No Content | DELETE succeeded (no response body) |
| 400 | Bad Request | Invalid input, validation failed |
| 401 | Unauthorized | Missing/invalid authentication token |
| 403 | Forbidden | Authenticated but not allowed to access |
| 404 | Not Found | Resource doesn't exist |
| 409 | Conflict | Resource already exists (e.g., duplicate email) |
| 422 | Unprocessable Entity | Valid JSON but semantic errors |
| 429 | Too Many Requests | Rate limited |
| 500 | Internal Server Error | Unexpected server error |
| 503 | Service Unavailable | External dependency down |

Example:
```typescript
// Create a user
// ✓ Good
const user = await userService.create(req.body);
res.status(201).json(user);

// Delete a user
// ✓ Good
await userService.delete(userId);
res.status(204).send();

// User not found
// ✓ Good
const user = await userService.getById(userId);
if (!user) {
  return res.status(404).json({ error: 'User not found' });
}

// Validation failed
// ✓ Good
if (!req.body.email) {
  return res.status(400).json({ error: 'Email is required' });
}
```

## Request/Response Shape

All responses follow this envelope:

```typescript
interface ApiResponse<T> {
  data: T;           // The actual payload (null on error)
  error: ErrorInfo | null;  // Error if present; null on success
  meta: {
    timestamp: string;  // ISO timestamp
    path: string;       // Request path
    method: string;     // HTTP method
  };
}

interface ErrorInfo {
  code: string;       // Machine-readable: VALIDATION_ERROR, NOT_FOUND, etc.
  message: string;    // Human-readable explanation
  details?: Record<string, string>;  // Field-level errors for validation
}
```

**Success response:**
```json
{
  "data": { "id": "123", "name": "Alice" },
  "error": null,
  "meta": {
    "timestamp": "2024-01-15T10:30:00Z",
    "path": "/users/123",
    "method": "GET"
  }
}
```

**Error response:**
```json
{
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Validation failed",
    "details": {
      "email": "Invalid email format",
      "age": "Must be 18 or older"
    }
  },
  "meta": {
    "timestamp": "2024-01-15T10:30:00Z",
    "path": "/users",
    "method": "POST"
  }
}
```

## Query Parameters

Use consistent conventions for filtering and pagination:

```typescript
// Filtering
GET /users?status=active&role=admin

// Pagination (offset-based)
GET /products?limit=10&offset=20

// Sorting
GET /users?sort=createdAt:-1   // -1 for descending, 1 for ascending

// Searching
GET /users?search=alice

// Combined
GET /posts?status=published&author=123&limit=10&offset=0&sort=createdAt:-1
```

## Input Validation

All endpoint inputs must be validated:

```typescript
import { z } from 'zod';

// Define schema
const createUserSchema = z.object({
  email: z.string().email(),
  name: z.string().min(1),
  age: z.number().min(18).optional(),
});

// Use in route
app.post('/users', async (req, res) => {
  try {
    const validData = createUserSchema.parse(req.body);
    // Process validData
  } catch (error) {
    // Zod validation failed
    return res.status(400).json({
      error: {
        code: 'VALIDATION_ERROR',
        message: 'Invalid input',
        details: error.flatten().fieldErrors,
      },
    });
  }
});
```

## Authentication & Authorization

- **Check auth before processing**
  ```typescript
  // ✓ Good
  app.delete('/users/:id', authenticate, authorize('admin'), async (req, res) => {
    // Only authenticated admins reach here
  });
  ```

- **Return 401 if auth missing, 403 if auth fails authorization**
  ```typescript
  // ✓ Good
  const token = req.headers.authorization?.split(' ')[1];
  if (!token) {
    return res.status(401).json({ error: 'Missing authentication token' });
  }
  
  if (!user.isAdmin) {
    return res.status(403).json({ error: 'Admin access required' });
  }
  ```

## Error Responses in Endpoints

**Never expose internal details:**
```typescript
// ❌ Bad
app.get('/users/:id', async (req, res) => {
  try {
    const user = await db.query('SELECT * FROM users WHERE id = ?', [req.params.id]);
  } catch (error) {
    res.status(500).json({ error: error.message }); // Exposes query details!
  }
});

// ✓ Good
app.get('/users/:id', async (req, res) => {
  try {
    const user = await userService.getById(req.params.id);
    if (!user) {
      return res.status(404).json({
        error: {
          code: 'NOT_FOUND',
          message: 'User not found',
        },
      });
    }
    res.status(200).json({ data: user, error: null });
  } catch (error) {
    logger.error('Failed to fetch user', { userId: req.params.id, error });
    res.status(500).json({
      error: {
        code: 'INTERNAL_ERROR',
        message: 'An unexpected error occurred',
      },
    });
  }
});
```

## Rate Limiting

If implemented, include rate limit headers:
```typescript
res.set({
  'X-RateLimit-Limit': '100',
  'X-RateLimit-Remaining': '95',
  'X-RateLimit-Reset': '1610700000',
});
```

## Documentation (JSDoc)

All endpoints must have JSDoc comments:

```typescript
/**
 * Create a new user
 * 
 * @method POST
 * @route /users
 * @param {string} req.body.email - User's email (required)
 * @param {string} req.body.name - User's name (required)
 * @param {number} req.body.age - User's age (optional)
 * @returns {User} The created user object
 * @throws {400} VALIDATION_ERROR if input is invalid
 * @throws {409} CONFLICT if email already exists
 * @throws {500} INTERNAL_ERROR if server fails
 * 
 * @example
 * POST /users
 * {
 *   "email": "alice@example.com",
 *   "name": "Alice",
 *   "age": 25
 * }
 * 
 * Response 201:
 * {
 *   "data": { "id": "123", "email": "alice@example.com", "name": "Alice" },
 *   "error": null
 * }
 */
app.post('/users', async (req, res) => {
  // implementation
});
```

---

**This rule is scoped to `src/api/**/*` files only.**
When editing `src/utils/helpers.ts`, this won't load — you'll only see general-standards.
