/**
 * Utility helper functions
 * These are general utilities that don't belong to any specific domain
 */

/**
 * Formats a date string to ISO format
 * @param date - The date to format
 * @returns ISO formatted date string
 */
export function formatDate(date: Date): string {
  return date.toISOString();
}

/**
 * Trims whitespace from a string
 * @param str - The string to trim
 * @returns Trimmed string
 */
export function trimString(str: string): string {
  return str.trim();
}

// General utility file - will trigger general-standards.md only
// (not api-conventions.md because it doesn't match src/api/**)
