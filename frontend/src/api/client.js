const API_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");


async function request(path, options = {}) {
  const { headers: optionHeaders = {}, ...restOptions } = options;
  const response = await fetch(`${API_URL}${path}`, {
    ...restOptions,
    headers: {
      "Content-Type": "application/json",
      ...optionHeaders,
    },
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed: ${response.status}`);
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}


export async function loginDemo() {
  return request("/users/auth/login", {
    method: "POST",
    body: JSON.stringify({
      email: "demo@beatquest.local",
      password: "demo12345",
    }),
  });
}


export function getAuthHeaders(token) {
  return token ? { Authorization: `Bearer ${token}` } : {};
}


export const api = {
  request,
  me: (token) => request("/users/me", { headers: getAuthHeaders(token) }),
  likes: (token) => request("/users/me/likes", { headers: getAuthHeaders(token) }),
  addLike: (token, trackId) => request(`/users/me/likes/${trackId}`, { method: "POST", headers: getAuthHeaders(token) }),
  removeLike: (token, trackId) => request(`/users/me/likes/${trackId}`, { method: "DELETE", headers: getAuthHeaders(token) }),
  history: (token) => request("/users/me/history?limit=12", { headers: getAuthHeaders(token) }),
  addHistory: (token, trackId) =>
    request("/users/me/history", {
      method: "POST",
      headers: getAuthHeaders(token),
      body: JSON.stringify({ trackId }),
    }),
  follows: (token) => request("/users/me/follows", { headers: getAuthHeaders(token) }),
  followArtist: (token, artistId) => request(`/users/me/follows/${artistId}`, { method: "POST", headers: getAuthHeaders(token) }),
  unfollowArtist: (token, artistId) => request(`/users/me/follows/${artistId}`, { method: "DELETE", headers: getAuthHeaders(token) }),
  playlists: (token) => request("/users/me/playlists", { headers: getAuthHeaders(token) }),
  createPlaylist: (token, payload) =>
    request("/users/me/playlists", {
      method: "POST",
      headers: getAuthHeaders(token),
      body: JSON.stringify(payload),
    }),
  updatePlaylist: (token, playlistId, payload) =>
    request(`/users/me/playlists/${playlistId}`, {
      method: "PATCH",
      headers: getAuthHeaders(token),
      body: JSON.stringify(payload),
    }),
  addTrackToPlaylist: (token, playlistId, trackId) =>
    request(`/users/me/playlists/${playlistId}/tracks/${trackId}`, {
      method: "POST",
      headers: getAuthHeaders(token),
    }),
  removeTrackFromPlaylist: (token, playlistId, trackId) =>
    request(`/users/me/playlists/${playlistId}/tracks/${trackId}`, {
      method: "DELETE",
      headers: getAuthHeaders(token),
    }),
  musicHome: () => request("/music/home"),
  tracks: (params = "") => request(`/music/tracks${params ? `?${params}` : ""}`),
  albums: (params = "") => request(`/music/albums${params ? `?${params}` : ""}`),
  artists: (params = "") => request(`/music/artists${params ? `?${params}` : ""}`),
  genres: () => request("/music/genres"),
  search: (query) => request(`/music/search?q=${encodeURIComponent(query)}`),
  recommendations: (userId) => request(`/recommendations/${userId}`),
};
