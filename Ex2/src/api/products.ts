/**
 * Products API endpoints
 *
 * These endpoints use the old-http-client library.
 * For Task B, we'll migrate this to new-http-client.
 */

// Current imports (will be migrated)
import { oldHttpClient } from '../clients/old-http-client';

interface Product {
  id: string;
  name: string;
  price: number;
}

/**
 * GET /products - List all products
 * Uses old-http-client to fetch from external service
 */
export async function getProducts() {
  const response = await oldHttpClient.get('/api/products');
  return response.data;
}

/**
 * GET /products/:id - Get a product by ID
 * Uses old-http-client
 */
export async function getProductById(id: string) {
  const response = await oldHttpClient.get(`/api/products/${id}`);
  return response.data;
}

/**
 * POST /products - Create a new product
 * Uses old-http-client
 */
export async function createProduct(product: Omit<Product, 'id'>) {
  const response = await oldHttpClient.post('/api/products', product);
  return response.data;
}

/**
 * PUT /products/:id - Update a product
 * Uses old-http-client
 */
export async function updateProduct(id: string, product: Partial<Product>) {
  const response = await oldHttpClient.put(`/api/products/${id}`, product);
  return response.data;
}

/**
 * DELETE /products/:id - Delete a product
 * Uses old-http-client
 */
export async function deleteProduct(id: string) {
  await oldHttpClient.delete(`/api/products/${id}`);
  return { success: true };
}
