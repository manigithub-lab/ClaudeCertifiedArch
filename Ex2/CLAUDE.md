# Exercise 2: TypeScript REST API Standards

**This file appends to the root CLAUDE.md when you're editing files inside Ex2/.**
The root standards (git, secrets, testing) still apply; this document adds TypeScript/REST-specific rules.

## Language & Tooling

- **Language:** TypeScript (strict mode enabled)
- **Runtime:** Node.js (v18+)
- **Build:** `npm run build` (compiles TS to JS)
- **Test:** `npm test` (runs Jest)
- **Lint:** `npm run lint` (ESLint + Prettier)
- **Package Manager:** npm

## TypeScript Configuration

All code must pass these checks:
- **Strict Mode:** `strict: true` in `tsconfig.json`
  - No implicit `any` types — all variables, parameters, returns are typed explicitly
  - Null checks enabled
  - Strict property initialization
- **No `@ts-ignore` or `@ts-expect-error`** without explicit reason in a comment
  - Example: `// @ts-ignore — external library missing types, safe to ignore`
- **Import organization:**
  - `import` statements before `require` statements
  - Alphabetical ordering within each group
  - Groups: external libs → internal modules → relative imports

## REST API Conventions

All endpoints in `src/api/` must follow these patterns.

### Naming & Routes
- Resource routes use **plural nouns:** `GET /users`, `POST /users`, `GET /users/:id`
- Avoid verbs in routes: ❌ `/createUser`, ✓ `POST /users`
- Nested resources flatten at 1-2 levels: `GET /users/:userId/posts/:postId` (OK), deeper = new endpoint
- Query parameters for filtering/pagination: `GET /users?status=active&limit=10&offset=20`

### HTTP Status Codes
- `200 OK` — success (GET, PUT, PATCH)
- `201 Created` — resource created (POST successful)
- `204 No Content` — success with no response body (DELETE successful)
- `400 Bad Request` — invalid input, missing required fields
- `401 Unauthorized` — missing/invalid authentication
- `403 Forbidden` — authenticated but not allowed
- `404 Not Found` — resource doesn't exist
- `500 Internal Server Error` — server failure (log the error)
- `503 Service Unavailable` — external dependency down

### Response Shape
All responses use a standard envelope:
```json
{
  "data": {},         // The actual response payload
  "error": null,      // Error if present; null on success
  "meta": {}          // Pagination, timestamps, etc.
}
```

Error response:
```json
{
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Missing required field: email"
  },
  "meta": null
}
```

### Input Validation
- All user inputs must be validated before processing
- Use a validation library (zod, joi) for schema validation
- Return 400 Bad Request with clear error messages on validation failure
- No SQL injection: use parameterized queries or ORM
- No XSS: sanitize HTML inputs or treat as plain text

### Error Handling
- All async functions must have try/catch or `.catch()` handlers
- Log errors with full stack trace (use a logger, not console.log)
- **Never expose internal error details to the client**
  - ❌ `{ error: "Database connection failed at 192.168.1.1:5432" }`
  - ✓ `{ error: "INTERNAL_ERROR", message: "An unexpected error occurred" }`
- Handle transient errors with exponential backoff (connection retries)
- Handle business logic errors distinctly from system errors

## Code Organization

```
src/
├── api/                    # REST endpoints
│   ├── users.ts           # User routes + handlers
│   ├── products.ts        # Product routes + handlers
│   └── index.ts           # Route registration
├── middleware/            # Express middleware
│   ├── auth.ts            # Authentication
│   ├── validation.ts      # Request validation
│   └── error.ts           # Error handling
├── services/              # Business logic
│   ├── userService.ts     # User business logic
│   └── productService.ts
├── models/                # Data models/types
│   ├── user.ts
│   └── product.ts
├── utils/                 # Shared utilities
│   ├── logger.ts
│   ├── db.ts              # Database connection
│   └── helpers.ts
└── index.ts               # Entry point
```

## Testing Conventions

**File naming:** `{module}.test.ts` or `{module}.spec.ts`

**Test structure:**
```typescript
describe('UserService', () => {
  describe('getUser', () => {
    it('should return a user by ID', async () => {
      // Arrange
      const userId = '123';
      
      // Act
      const result = await userService.getUser(userId);
      
      // Assert
      expect(result).toBeDefined();
      expect(result.id).toBe(userId);
    });

    it('should throw if user not found', async () => {
      // Arrange
      const userId = 'nonexistent';
      
      // Act & Assert
      await expect(userService.getUser(userId)).rejects.toThrow();
    });
  });
});
```

**Coverage requirements:**
- Aim for >80% coverage for critical paths
- 100% coverage not required; focus on meaningful tests
- Test edge cases: null, empty array, boundary conditions
- No `test.only()` or `test.skip()` in committed code
- All tests must pass before committing (`npm test`)

## Logging

- Use a proper logging library (pino, winston), not `console.log`
- Log levels:
  - `debug` — detailed diagnostic info (variable values, loop iterations)
  - `info` — normal operation milestones ("user logged in", "data sync completed")
  - `warn` — something unexpected but recoverable ("retry attempt 2/3")
  - `error` — failures that need attention ("database down", "request failed")
  - `fatal` — application cannot continue
- Never log sensitive data (passwords, tokens, API keys)

Example:
```typescript
logger.info('Processing user request', { userId, action: 'login' });
logger.error('Database connection failed', { error: err.message });
```

## OpenAPI Documentation

All API endpoints must include JSDoc comments with types and examples:

```typescript
/**
 * Get a user by ID
 * @param {string} userId - The user ID
 * @returns {Promise<User>} The user object
 * @throws {NotFoundError} If user doesn't exist
 *
 * @example
 * GET /users/123
 * Response: 200 { data: { id: '123', name: 'Alice' }, error: null, meta: null }
 */
router.get('/users/:userId', async (req, res) => {
  // implementation
});
```

---

## Checklist Before Committing

- [ ] All tests pass: `npm test`
- [ ] No TypeScript errors: `npm run build`
- [ ] Linted: `npm run lint`
- [ ] No hardcoded secrets or API keys
- [ ] Error messages don't expose internal details
- [ ] API responses follow the standard envelope shape
- [ ] All new endpoints documented with JSDoc
- [ ] No `console.log` in code (use logger)
- [ ] Commit message follows format: `[Ex2-MileN] Brief description — Why`

---

## Notes for Claude Code

When editing API files (`src/api/*.ts`), Claude will also see the `api-conventions.md` rule file
which provides additional path-specific guidance. That file is triggered by glob pattern matching
and loads on demand when you're editing REST endpoints.

Similarly, test files (`*.test.ts`) will trigger the `testing-conventions.md` rule file.

The general standards (in `.claude/rules/general-standards.md`) always apply.
