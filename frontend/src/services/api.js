// src/services/api.js

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const getErrorMessage = async (response) => {
  try {
    const data = await response.json();
    // FastAPI 422 returns detail as an array of validation error objects.
    // All other errors return detail as a plain string.
    if (Array.isArray(data.detail)) {
      // Extract the human-readable message from the first validation error
      return data.detail
        .map((e) => {
          const field = e.loc ? e.loc.slice(1).join('.') : '';
          return field ? `${field}: ${e.msg}` : e.msg;
        })
        .join('; ');
    }
    return data.detail || data.message || `Server error ${response.status}`;
  } catch {
    return `Request failed with status ${response.status}`;
  }
};

/**
 * Send chat message to backend.
 * Uses the DB-persisted endpoint: POST /api/chat
 * Body: { session_id, message }
 * The backend fetches conversation history from DB itself.
 * @param {{ session_id: string, message: string, token?: string }} params
 */
export async function sendChatMessage({ session_id, message, token }) {
  try {
    const headers = { 'Content-Type': 'application/json' };
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(`${API_BASE}/api/chat`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ session_id, message }),
      signal: AbortSignal.timeout(30000),
    });

    if (!response.ok) {
      const errorMsg = await getErrorMessage(response);
      throw new Error(errorMsg);
    }

    return response.json();
  } catch (error) {
    console.error('Chat API failed:', error);
    throw new Error(error.message || 'Failed to connect to chat API');
  }
}

/**
 * Request PDF export using the provided content
 */
export async function sendPdfRequest(
  content,
  title = "Career Roadmap",
  filename = "roadmap.pdf"
) {
  if (!content || typeof content !== 'string' || content.trim() === '') {
    throw new Error("Cannot export empty or invalid content to PDF");
  }

  try {
    const response = await fetch(`${API_BASE}/api/export-pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content, title, filename }),
      signal: AbortSignal.timeout(30000),
    });

    if (!response.ok) {
      const errorMsg = await getErrorMessage(response);
      throw new Error(errorMsg);
    }

    return response.blob();
  } catch (error) {
    throw new Error(error.message || 'Failed to generate or download PDF');
  }
}

// ── Authentication API ────────────────────────────────────────────────────────

/**
 * Register a new user account.
 * @param {{ name: string, email: string, password: string }} data
 * @returns {Promise<{ access_token: string, token_type: string, user_name: string, user_email: string }>}
 */
export async function registerUser(data) {
  const response = await fetch(`${API_BASE}/api/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
    signal: AbortSignal.timeout(15000),
  });

  if (!response.ok) {
    const errorMsg = await getErrorMessage(response);
    throw new Error(errorMsg);
  }

  return response.json();
}

/**
 * Log in with email and password.
 * @param {{ email: string, password: string }} data
 * @returns {Promise<{ access_token: string, token_type: string, user_name: string, user_email: string }>}
 */
export async function loginUser(data) {
  const response = await fetch(`${API_BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
    signal: AbortSignal.timeout(15000),
  });

  if (!response.ok) {
    const errorMsg = await getErrorMessage(response);
    throw new Error(errorMsg);
  }

  return response.json();
}

/**
 * Fetch the authenticated user's profile.
 * @param {string} token - Bearer token
 */
export async function getMyProfile(token) {
  const response = await fetch(`${API_BASE}/api/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
    signal: AbortSignal.timeout(10000),
  });

  if (!response.ok) {
    const errorMsg = await getErrorMessage(response);
    throw new Error(errorMsg);
  }

  return response.json();
}

/**
 * Fetch the authenticated user's debate history sessions.
 * @param {string} token
 */
export async function getHistory(token) {
  const response = await fetch(`${API_BASE}/api/history`, {
    headers: { Authorization: `Bearer ${token}` },
    signal: AbortSignal.timeout(10000),
  });

  if (!response.ok) {
    const errorMsg = await getErrorMessage(response);
    throw new Error(errorMsg);
  }

  return response.json();
}
