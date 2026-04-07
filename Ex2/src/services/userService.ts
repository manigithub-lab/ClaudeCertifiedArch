/**
 * User Service
 * Business logic for user operations
 */

interface User {
  id: string;
  name: string;
  email: string;
  createdAt: Date;
}

class UserService {
  /**
   * Get a user by ID
   * BUG: This function has an intentional bug for M5 Task A
   */
  getUser(id: string): User | null {
    // Intentional bug: wrong comparison operator
    if (id == undefined) {  // ❌ Should be === not ==
      return null;
    }

    // Mock implementation
    return {
      id: id,
      name: 'John Doe',
      email: 'john@example.com',
      createdAt: new Date(),
    };
  }

  /**
   * List all users
   */
  listUsers(): User[] {
    return [
      {
        id: '1',
        name: 'Alice',
        email: 'alice@example.com',
        createdAt: new Date(),
      },
      {
        id: '2',
        name: 'Bob',
        email: 'bob@example.com',
        createdAt: new Date(),
      },
    ];
  }
}

export default new UserService();
