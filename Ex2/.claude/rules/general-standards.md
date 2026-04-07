---
description: Universal TypeScript coding standards (always loaded)
---

# General TypeScript Standards

**This rule is loaded at session start for ALL files in the project.**
No glob pattern = always active.

## Type Safety

- **No implicit `any`** — all variables, parameters, returns must have explicit types
  ```typescript
  // ❌ Bad
  function processUser(user) { ... }
  
  // ✓ Good
  function processUser(user: User): void { ... }
  ```

- **No `@ts-ignore` without reason** — if you must suppress a type error, explain why
  ```typescript
  // ✓ Good
  // @ts-ignore — external library has incomplete types, safe to use
  const result = externalLib.doSomething();
  ```

- **Use `unknown` instead of `any`** for truly unknown types
  ```typescript
  // ❌ Bad
  function handle(input: any) { ... }
  
  // ✓ Good
  function handle(input: unknown) {
    if (typeof input === 'string') { ... }
  }
  ```

## Import Organization

Keep imports organized and consistent:

```typescript
// 1. External libraries (alphabetical)
import express from 'express';
import * as fs from 'fs';

// 2. Internal modules (alphabetical by path)
import { UserService } from '../services/userService';
import { logger } from '../utils/logger';

// 3. Relative imports (alphabetical by path)
import { validateEmail } from './validators';
import { formatDate } from './formatters';
```

## Naming Conventions

- **Variables & functions:** camelCase
  ```typescript
  const userName = 'Alice';
  function getUserById(id: string) { ... }
  ```

- **Classes & types:** PascalCase
  ```typescript
  class UserService { ... }
  interface User { ... }
  type UserRole = 'admin' | 'user';
  ```

- **Constants:** UPPER_SNAKE_CASE
  ```typescript
  const MAX_USERS = 1000;
  const DEFAULT_TIMEOUT = 5000;
  ```

## Error Handling

- **Always handle errors** — no silent failures
  ```typescript
  // ❌ Bad
  const result = await fetchData();
  
  // ✓ Good
  try {
    const result = await fetchData();
  } catch (error) {
    logger.error('Failed to fetch data', { error });
    throw new Error('Data fetch failed');
  }
  ```

- **Use typed error handling** if possible
  ```typescript
  // ✓ Good
  try {
    // ...
  } catch (error) {
    if (error instanceof ValidationError) {
      return res.status(400).json({ message: error.message });
    }
    throw error;
  }
  ```

- **Never expose internal details** in error messages
  ```typescript
  // ❌ Bad
  catch (error) {
    res.status(500).json({ error: error.message });
  }
  
  // ✓ Good
  catch (error) {
    logger.error('Internal server error', { error });
    res.status(500).json({ message: 'An unexpected error occurred' });
  }
  ```

## Async/Await Patterns

- **Use async/await** instead of `.then()` chains
- **Always await** async operations
  ```typescript
  // ❌ Bad
  fetchUser(id); // Fire and forget
  
  // ✓ Good
  const user = await fetchUser(id);
  ```

- **Handle promise rejections**
  ```typescript
  // ❌ Bad
  Promise.all([task1(), task2()]); // Unhandled rejections
  
  // ✓ Good
  try {
    await Promise.all([task1(), task2()]);
  } catch (error) {
    logger.error('Promise failed', { error });
  }
  ```

## Comments & Documentation

- **Explain WHY, not WHAT** — readers can read code, they need context
  ```typescript
  // ❌ Bad
  // Loop through users
  for (const user of users) { ... }
  
  // ✓ Good
  // Process users in order to maintain database consistency
  // (some DBs require sequential inserts for foreign keys)
  for (const user of users) { ... }
  ```

- **Document complex logic with examples**
  ```typescript
  /**
   * Calculates pagination offset using cursor-based approach
   * This avoids the "offset skipping items" problem in concurrent systems
   * 
   * @example
   * // After returning 10 items, next page starts at cursor "id_42"
   * const offset = getOffset(10, 'id_42'); // returns { limit: 10, cursor: 'id_42' }
   */
  function getOffset(limit: number, cursor: string) { ... }
  ```

## Code Quality

- **No commented-out code** — if it's not used, delete it (it's in git history)
- **No `console.log` in production code** — use a proper logger
- **Keep functions small** — ideally <20 lines, <5 parameters
- **DRY principle** — don't repeat yourself, extract common logic

## Running Code Quality Checks

Before committing, always run:
```bash
npm run lint    # Checks for style/logical errors
npm run build   # Checks TypeScript compilation
npm test        # Runs unit tests
```

Fix all errors before committing. Warnings should be addressed.
