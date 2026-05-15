const API_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");


export class ApiError extends Error {
	constructor(message, status, payload = null) {
		super(message);
		this.name = "ApiError";
		this.status = status;
		this.payload = payload;
	}
}


async function readResponsePayload(response) {
	const contentType = response.headers.get("content-type") || "";
	if (response.status === 204) {
		return null;
	}
	if (contentType.includes("application/json")) {
		return response.json();
	}
	return response.text();
}


async function request(path, options = {}) {
	const { headers: optionHeaders = {}, body, credentials = "include", ...restOptions } = options;
	const headers = { ...optionHeaders };
	const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
	if (body !== undefined && !isFormData && !headers["Content-Type"] && !headers["content-type"]) {
		headers["Content-Type"] = "application/json";
	}

	const response = await fetch(`${API_URL}${path}`, {
		...restOptions,
		body,
		credentials,
		headers,
	});
	const payload = await readResponsePayload(response);

	if (!response.ok) {
		const message = typeof payload === "string"
			? payload
			: payload?.detail ?? payload?.message ?? `Request failed: ${response.status}`;
		throw new ApiError(message, response.status, payload);
	}
	if (typeof payload === "string") {
		throw new ApiError("API вернул не JSON. Проверьте VITE_API_URL и доступность API Gateway.", response.status, payload);
	}

	return payload;
}


function expectArray(payload, label) {
	if (!Array.isArray(payload)) {
		throw new ApiError(`${label}: API вернул неверный формат данных`, 200, payload);
	}
	return payload;
}


function expectObject(payload, label) {
	if (!payload || Array.isArray(payload) || typeof payload !== "object") {
		throw new ApiError(`${label}: API вернул неверный формат данных`, 200, payload);
	}
	return payload;
}


export function getAuthHeaders(token) {
	return token ? { Authorization: `Bearer ${token}` } : {};
}


function getCookieValue(name) {
	const escapedName = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
	const match = document.cookie.match(new RegExp(`(?:^|; )${escapedName}=([^;]*)`));
	return match ? decodeURIComponent(match[1]) : "";
}


export function getCsrfHeaders() {
	const csrfToken = getCookieValue("beatquest_csrf_token");
	return csrfToken ? { "X-CSRF-Token": csrfToken } : {};
}


export function hasCsrfToken() {
	return Boolean(getCookieValue("beatquest_csrf_token"));
}


export function clearCsrfToken() {
	document.cookie = "beatquest_csrf_token=; Max-Age=0; path=/; SameSite=Lax";
	document.cookie = "beatquest_csrf_token=; Max-Age=0; path=/api/users; SameSite=Lax";
}


export const api = {
	request,
	login: (payload) =>
		request("/users/auth/login", {
			method: "POST",
			body: JSON.stringify(payload),
		}),
	register: (payload) =>
		request("/users/auth/register", {
			method: "POST",
			body: JSON.stringify(payload),
		}),
	refresh: () => request("/users/auth/refresh", { method: "POST", headers: getCsrfHeaders() }),
	logout: () => request("/users/auth/logout", { method: "POST", headers: getCsrfHeaders() }),
	logoutAll: (token) =>
		request("/users/auth/logout-all", {
			method: "POST",
			headers: { ...getAuthHeaders(token), ...getCsrfHeaders() },
		}),
	passwordResetRequest: (payload) =>
		request("/users/auth/password-reset/request", {
			method: "POST",
			body: JSON.stringify(payload),
		}),
	passwordResetConfirm: (payload) =>
		request("/users/auth/password-reset/confirm", {
			method: "POST",
			body: JSON.stringify(payload),
		}),
	changePassword: (token, payload) =>
		request("/users/auth/change-password", {
			method: "POST",
			headers: { ...getAuthHeaders(token), ...getCsrfHeaders() },
			body: JSON.stringify(payload),
		}),
	devLogin: () => request("/users/auth/dev-login", { method: "POST" }),
	me: (token) => request("/users/me", { headers: getAuthHeaders(token) }),
	artistApplication: (token) => request("/music/me/artist-application", { headers: getAuthHeaders(token) }),
	createArtistApplication: (token, payload) =>
		request("/music/me/artist-application", {
			method: "POST",
			headers: getAuthHeaders(token),
			body: JSON.stringify(payload),
		}),
	artistProfile: (token) => request("/music/me/artist-profile", { headers: getAuthHeaders(token) }),
	uploadArtistTrack: (token, formData) =>
		request("/music/me/artist/upload-track", {
			method: "POST",
			headers: getAuthHeaders(token),
			body: formData,
		}),
	uploadArtistAlbum: (token, formData) =>
		request("/music/me/artist/upload-album", {
			method: "POST",
			headers: getAuthHeaders(token),
			body: formData,
		}),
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
	musicHome: async () => expectObject(await request("/music/home"), "Главная"),
	tracks: async (params = "", options = {}) => expectArray(await request(`/music/tracks${params ? `?${params}` : ""}`, options), "Треки"),
	albums: async (params = "") => expectArray(await request(`/music/albums${params ? `?${params}` : ""}`), "Альбомы"),
	artists: async (params = "") => expectArray(await request(`/music/artists${params ? `?${params}` : ""}`), "Артисты"),
	genres: async () => expectArray(await request("/music/genres"), "Жанры"),
	search: (query, options = {}) => request(`/music/search?q=${encodeURIComponent(query)}`, options),
	recommendations: (token, userId) => request(`/recommendations/${userId}`, { headers: getAuthHeaders(token) }),
	wave: (token, userId, mode, limit = 30, seed = Date.now()) =>
		request(`/recommendations/${userId}/wave?mode=${encodeURIComponent(mode)}&limit=${encodeURIComponent(limit)}&seed=${encodeURIComponent(seed)}`, {
			headers: getAuthHeaders(token),
		}),
};
