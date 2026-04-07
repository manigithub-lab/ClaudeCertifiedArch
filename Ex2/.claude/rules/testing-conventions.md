---
description: Testing conventions for unit and integration tests
paths:
  - "**/*.test.*"
  - "**/*.spec.*"
---

# Testing Conventions

**This rule is loaded ONLY when you edit test files (`*.test.ts`, `*.spec.ts`)**
General standards still apply; this adds testing-specific rules.

## Test File Naming

- **Colocation:** Test file lives next to the code it tests
  ```
  src/
  ├── services/
  │   ├── userService.ts       ← source file
  │   └── userService.test.ts  ← test file (same folder)
  ├── utils/
  │   ├── helpers.ts
  │   └── helpers.test.ts
  ```

- **Extensions:** Use `.test.ts` or `.spec.ts` consistently
  ```
  // ✓ Good (pick one and stick with it)
  userService.test.ts
  // OR
  userService.spec.ts
  
  // ❌ Bad (don't mix)
  userService.test.ts
  userHelper.spec.ts
  ```

## Test Structure (AAA Pattern)

Every test should follow **Arrange → Act → Assert**:

```typescript
describe('UserService', () => {
  describe('getUser', () => {
    it('should return a user by ID', async () => {
      // ARRANGE: Set up test data
      const userId = '123';
      const expectedUser = { id: '123', name: 'Alice', email: 'alice@example.com' };
      
      // ACT: Execute the function being tested
      const result = await userService.getUser(userId);
      
      // ASSERT: Check the result
      expect(result).toEqual(expectedUser);
    });
  });
});
```

## Test Naming

- **Describe blocks:** What are we testing?
  ```typescript
  describe('UserService', () => { ... })
  describe('Email validation', () => { ... })
  ```

- **It/test blocks:** What should happen?
  ```typescript
  // ✓ Good (describes the expected behavior)
  it('should return a user by ID', () => { ... })
  it('should throw if user not found', () => { ... })
  it('should trim whitespace from email input', () => { ... })
  
  // ❌ Bad (unclear what's being tested)
  it('works', () => { ... })
  it('test 1', () => { ... })
  it('getUserTest', () => { ... })
  ```

## Test Cases

Cover these scenarios:

### Happy Path
```typescript
it('should create a user successfully', async () => {
  const user = await userService.create({
    email: 'alice@example.com',
    name: 'Alice',
  });
  expect(user.id).toBeDefined();
  expect(user.email).toBe('alice@example.com');
});
```

### Error Cases
```typescript
it('should throw if email is invalid', async () => {
  await expect(
    userService.create({ email: 'not-an-email', name: 'Alice' })
  ).rejects.toThrow('Invalid email');
});

it('should throw if user already exists', async () => {
  // Arrange: User exists
  await userService.create({ email: 'alice@example.com', name: 'Alice' });
  
  // Act & Assert
  await expect(
    userService.create({ email: 'alice@example.com', name: 'Alice' })
  ).rejects.toThrow('User already exists');
});
```

### Edge Cases
```typescript
it('should handle empty arrays', () => {
  const result = userService.filterByRole([], 'admin');
  expect(result).toEqual([]);
});

it('should handle null values gracefully', () => {
  const result = userService.formatUser(null);
  expect(result).toEqual('N/A');
});

it('should handle very large inputs', () => {
  const largeArray = new Array(100000).fill({ id: '1', name: 'User' });
  const result = userService.processUsers(largeArray);
  expect(result.length).toBe(100000);
});
```

## Mocking & Stubbing

- **Mock external dependencies** (database, APIs, file system)
- **Don't mock the function being tested**
  ```typescript
  // ✓ Good (mock the database, test the service)
  const mockDb = {
    getUser: jest.fn().mockResolvedValue({ id: '123', name: 'Alice' }),
  };
  const userService = new UserService(mockDb);
  const result = await userService.getUser('123');
  expect(result.name).toBe('Alice');
  
  // ❌ Bad (mocking the thing you're testing)
  jest.mock('../services/userService');
  const userService = require('../services/userService');
  userService.getUser.mockResolvedValue(...);
  ```

- **Verify mock calls** when needed
  ```typescript
  const mockDb = { save: jest.fn() };
  await userService.createUser(userData, mockDb);
  expect(mockDb.save).toHaveBeenCalledWith(userData);
  expect(mockDb.save).toHaveBeenCalledTimes(1);
  ```

## Assertions

Be specific with assertions:

```typescript
// ❌ Bad (not descriptive)
expect(user).toBeTruthy();
expect(users.length).toBe(1);

// ✓ Good (clear what's expected)
expect(user).toEqual({ id: '123', name: 'Alice', email: 'alice@example.com' });
expect(users).toHaveLength(1);
expect(users[0].name).toBe('Alice');
```

Use Jest matchers for clarity:
```typescript
// ✓ Good matchers
expect(email).toMatch(/^[^\s@]+@[^\s@]+\.[^\s@]+$/);
expect(users).toContain(alice);
expect(obj).toHaveProperty('id');
expect(fn).toHaveBeenCalledTimes(2);
expect(promise).rejects.toThrow('Error message');
```

## Test Data & Fixtures

Create reusable test data:

```typescript
// ✓ Good (centralized test data)
const mockUsers = {
  alice: { id: '1', name: 'Alice', email: 'alice@example.com', role: 'admin' },
  bob: { id: '2', name: 'Bob', email: 'bob@example.com', role: 'user' },
};

describe('UserService', () => {
  it('should find admin users', () => {
    const admins = userService.filterByRole([mockUsers.alice, mockUsers.bob], 'admin');
    expect(admins).toHaveLength(1);
    expect(admins[0]).toEqual(mockUsers.alice);
  });
});
```

## Setup & Teardown

Use `beforeEach` and `afterEach` for common setup:

```typescript
describe('UserService', () => {
  let userService: UserService;
  let mockDb: any;

  beforeEach(() => {
    // Setup before each test
    mockDb = { getUser: jest.fn(), saveUser: jest.fn() };
    userService = new UserService(mockDb);
  });

  afterEach(() => {
    // Cleanup after each test
    jest.clearAllMocks();
  });

  it('should get user', () => {
    mockDb.getUser.mockResolvedValue({ id: '1', name: 'Alice' });
    const user = await userService.getUser('1');
    expect(user.name).toBe('Alice');
  });
});
```

## Rules for Committed Tests

- ❌ **NO `test.only()`** — prevents other tests from running, breaks CI
- ❌ **NO `test.skip()`** — skipped tests get ignored, use `@Ignore` or delete
- ❌ **NO `console.log()`** — use proper logging or remove
- ✓ **All tests pass** before committing — `npm test`
- ✓ **No flaky tests** — same test shouldn't sometimes pass, sometimes fail

Broken test example:
```typescript
// ❌ Bad (this breaks CI when someone forgets to remove .only)
describe('UserService', () => {
  it.only('should create user', () => { ... });  // Only this test runs!
  it('should delete user', () => { ... });       // This is skipped silently
});

// ✓ Good
describe('UserService', () => {
  it('should create user', () => { ... });
  it('should delete user', () => { ... });
});
```

## Test Coverage

- **Target: >80%** for critical paths (business logic, error handling)
- **Not required: 100%** — don't test trivial getters/setters
- **Focus on meaningful tests** — test behavior, not implementation

Run coverage check:
```bash
npm test -- --coverage
```

Example output:
```
 PASS  src/services/userService.test.ts
  UserService
    ✓ should create user (5ms)
    ✓ should throw if email invalid (3ms)
    ✓ should update user (4ms)

Test Suites: 1 passed, 1 total
Tests:       3 passed, 3 total
Coverage:
  Lines       : 85% (34/40)
  Branches    : 78% (7/9)
  Functions   : 90% (9/10)
  Statements  : 85% (34/40)
```

---

**This rule is scoped to test files only (`**/*.test.ts`, `**/*.spec.ts`).**
When editing `src/services/userService.ts`, this won't load — you'll see general-standards
and (if in `src/api/`) api-conventions.
