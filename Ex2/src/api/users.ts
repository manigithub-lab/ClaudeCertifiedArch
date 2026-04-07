/**
 * User API endpoints
 *
 * @method GET /users - List all users
 * @method GET /users/:id - Get user by ID
 * @method POST /users - Create a new user
 * @method PUT /users/:id - Update a user
 * @method DELETE /users/:id - Delete a user
 */

interface User {
  id: string;
  name: string;
  email: string;
  createdAt: string;
}

interface CreateUserRequest {
  name: string;
  email: string;
}

// Route handlers would go here
// This is a scaffold file to trigger api-conventions.md rules
