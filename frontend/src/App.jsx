import { useState, useEffect, useLayoutEffect, useCallback, useRef } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import Player from './components/Player';
import HomeView from './components/views/HomeView';
import SearchView from './components/views/SearchView';
import LibraryView from './components/views/LibraryView';
import WaveView from './components/views/WaveView';
import ProfileView from './components/views/ProfileView';
import PlaylistDetailView from './components/views/PlaylistDetailView';
import AlbumDetailView from './components/views/AlbumDetailView';
import ArtistDetailView from './components/views/ArtistDetailView';
import AllTracksView from './components/views/AllTracksView';
import CreatePlaylistModal from './components/modals/CreatePlaylistModal';
import EditPlaylistModal from './components/modals/EditPlaylistModal';
import AddTracksPanel from './components/modals/AddTracksPanel';
import QueuePanel from './components/QueuePanel';
import Toast from './components/Toast';
import AuthModal from './components/AuthModal';
import ResetPasswordPage from './components/ResetPasswordPage';
import { api, clearCsrfToken, hasCsrfToken } from './api/client';


const AUTH_DEBUG_ENABLED = String(import.meta.env.VITE_AUTH_DEBUG || '').toLowerCase() === 'true';


// We only need one explicit route for now: the email reset link should land on a dedicated password form.
function getAppRoute(locationLike = window.location) {
	const pathname = locationLike.pathname.replace(/\/+$/, '') || '/';
	const searchParams = new URLSearchParams(locationLike.search);

	if (pathname === '/reset-password') {
		return {
			view: 'resetPassword',
			resetToken: searchParams.get('token') ?? '',
		};
	}

	return {
		view: 'app',
		resetToken: '',
	};
}


function getStoredVolume() {
	const rawVolume = localStorage.getItem('bq-volume');
	if (rawVolume === null) return 70;
	const parsedVolume = Number(rawVolume);
	if (!Number.isFinite(parsedVolume)) return 70;
	return Math.min(100, Math.max(0, parsedVolume));
}


function isTypingTarget(target) {
	if (!(target instanceof HTMLElement)) return false;
	const tagName = target.tagName;
	return target.isContentEditable || tagName === 'INPUT' || tagName === 'TEXTAREA' || tagName === 'SELECT' || tagName === 'BUTTON';
}


function getErrorMessage(error, fallback) {
	if (!error) return fallback;
	if (typeof error === 'string') return error;
	if (Array.isArray(error?.payload?.detail)) {
		const [firstIssue] = error.payload.detail;
		if (firstIssue?.msg) return firstIssue.msg;
	}
	if (typeof error?.payload?.detail === 'string') return error.payload.detail;
	if (typeof error?.payload?.message === 'string') return error.payload.message;
	return error.message || fallback;
}


function buildPlaylistMap(playlists, tracks) {
	const tracksById = new Map(tracks.map((track) => [track.id, track]));
	return playlists.map((playlist) => ({
		...playlist,
		id: String(playlist.id),
		tracks: (playlist.trackIds || []).map((trackId) => tracksById.get(trackId)).filter(Boolean),
	}));
}


function withAlbumTracks(albums, tracks) {
	return albums.map((album) => ({
		...album,
		tracks: tracks.filter((track) => track.albumId === album.id),
	}));
}


function makeRecentItems(historyEntries, tracks, playlists, albums) {
	const tracksById = new Map(tracks.map((track) => [track.id, track]));
	const recentTracks = historyEntries
		.map((entry) => tracksById.get(entry.trackId))
		.filter(Boolean)
		.slice(0, 4)
		.map((track) => ({ type: 'track', data: track }));

	const extraItems = [];
	if (recentTracks.length === 0 && tracks[0]) extraItems.push({ type: 'track', data: tracks[0] });
	if (playlists[0]) extraItems.push({ type: 'playlist', data: playlists[0] });
	if (albums[0]) extraItems.push({ type: 'album', data: albums[0] });
	if (recentTracks.length === 0 && tracks[1]) extraItems.push({ type: 'track', data: tracks[1] });

	return [...recentTracks, ...extraItems].slice(0, 6);
}


function mapActivity(historyEntries, tracks) {
	const tracksById = new Map(tracks.map((track) => [track.id, track]));
	return historyEntries
		.map((entry) => tracksById.get(entry.trackId))
		.filter(Boolean)
		.slice(0, 5)
		.map((track, index) => ({
			label: track.title,
			sub: track.artist,
			gradient: track.gradient,
			coverUrl: track.coverUrl,
			time: index === 0 ? 'Только что' : `${index + 1}ч назад`,
		}));
}


function mergeSearchResults(searchResults, playlists, query) {
	const normalizedQuery = query.toLowerCase();
	const playlistResults = playlists
		.filter((playlist) => playlist.name.toLowerCase().includes(normalizedQuery) || (playlist.description ?? '').toLowerCase().includes(normalizedQuery));
	return {
		...searchResults,
		playlists: playlistResults,
	};
}


function syncScrollPositions(sourceRoot, targetRoot) {
	if (!sourceRoot || !targetRoot) return;
	const selectors = ['.content-area', '.playlist-list', '.queue-list'];
	selectors.forEach((selector) => {
		const sourceNodes = sourceRoot.querySelectorAll(selector);
		const targetNodes = targetRoot.querySelectorAll(selector);
		const length = Math.min(sourceNodes.length, targetNodes.length);

		for (let index = 0; index < length; index += 1) {
			targetNodes[index].scrollTop = sourceNodes[index].scrollTop;
			targetNodes[index].scrollLeft = sourceNodes[index].scrollLeft;
		}
	});
}


export default function App() {
	const audioRef = useRef(null);
	const appShellRef = useRef(null);
	const historyTrackRef = useRef(null);
	const loadedTrackIdRef = useRef(null);
	const toastCounter = useRef(0);
	const themeDebugEnabledRef = useRef(false);
	const themeSnapshotRef = useRef(null);
	const pendingAuthActionRef = useRef(null);
	const tracksRef = useRef([]);
	const playlistsRef = useRef([]);
	const likedTracksRef = useRef(new Set());
	const followedArtistsRef = useRef(new Set());
	const sessionUnavailableRef = useRef(false);

	const [appRoute, setAppRoute] = useState(() => getAppRoute());
	const [theme, setTheme] = useState(() => localStorage.getItem('bq-theme') ?? 'dark');
	const [navStack, setNavStack] = useState([{ view: 'home' }]);
	const [searchQuery, setSearchQuery] = useState('');
	const [showCreatePlaylist, setShowCreatePlaylist] = useState(false);
	const [editingPlaylist, setEditingPlaylist] = useState(null);
	const [addingTracksToPlaylist, setAddingTracksToPlaylist] = useState(null);
	const [showQueue, setShowQueue] = useState(false);
	const [toasts, setToasts] = useState([]);
	const [authScreen, setAuthScreen] = useState(null);
	const [authPending, setAuthPending] = useState(false);
	const [authError, setAuthError] = useState('');

	const [authToken, setAuthToken] = useState('');
	const [profile, setProfile] = useState(null);
	const [allTracks, setAllTracks] = useState([]);
	const [albums, setAlbums] = useState([]);
	const [artists, setArtists] = useState([]);
	const [genres, setGenres] = useState([]);
	const [homeData, setHomeData] = useState({ topTracks: [], featuredAlbums: [], genres: [], trendingArtists: [] });
	const [playlists, setPlaylists] = useState([]);
	const [historyEntries, setHistoryEntries] = useState([]);
	const [followedArtists, setFollowedArtists] = useState(new Set());
	const [likedTracks, setLikedTracks] = useState(new Set());
	const [artistApplication, setArtistApplication] = useState(null);
	const [artistProfile, setArtistProfile] = useState(null);
	const [searchResults, setSearchResults] = useState({ tracks: [], albums: [], artists: [] });
	const [recommendations, setRecommendations] = useState([]);
	const [waveState, setWaveState] = useState({ activeMode: '', tracks: [], modelInfo: null, isLoading: false });
	const [isBootstrapping, setIsBootstrapping] = useState(true);
	const [bootstrapError, setBootstrapError] = useState('');

	const [queue, setQueue] = useState([]);
	const [queueIndex, setQueueIndex] = useState(0);
	const [currentTrack, setCurrentTrack] = useState(null);
	const [isPlaying, setIsPlaying] = useState(false);
	const [progress, setProgress] = useState(0);
	const [volume, setVolume] = useState(() => getStoredVolume());
	const [isShuffle, setIsShuffle] = useState(false);
	const [repeatMode, setRepeatMode] = useState('off');

	const isAuthenticated = Boolean(authToken && profile);
	const currentNav = navStack[navStack.length - 1];
	const canGoBack = navStack.length > 1;
	const mainView = navStack[0]?.view ?? 'home';

	useEffect(() => {
		tracksRef.current = allTracks;
	}, [allTracks]);

	useEffect(() => {
		playlistsRef.current = playlists;
	}, [playlists]);

	useEffect(() => {
		likedTracksRef.current = likedTracks;
	}, [likedTracks]);

	useEffect(() => {
		followedArtistsRef.current = followedArtists;
	}, [followedArtists]);

	useEffect(() => {
		const handlePopState = () => setAppRoute(getAppRoute());
		window.addEventListener('popstate', handlePopState);
		return () => window.removeEventListener('popstate', handlePopState);
	}, []);

	useLayoutEffect(() => {
		const root = document.documentElement;
		themeDebugEnabledRef.current = localStorage.getItem('bq-theme-debug') === '1';
		root.setAttribute('data-theme', theme);
		root.setAttribute('data-theme-debug', themeDebugEnabledRef.current ? '1' : '0');
		localStorage.setItem('bq-theme', theme);
	}, [theme]);

	useEffect(() => {
		localStorage.setItem('bq-volume', String(volume));
	}, [volume]);

	useEffect(() => () => {
		if (themeSnapshotRef.current) {
			themeSnapshotRef.current.remove();
			themeSnapshotRef.current = null;
		}
	}, []);

	const showToast = useCallback((message, type = 'success') => {
		const id = ++toastCounter.current;
		setToasts((prev) => [...prev, { id, message, type }]);
		setTimeout(() => setToasts((prev) => prev.filter((toast) => toast.id !== id)), 3000);
	}, []);

	const clearPrivateData = useCallback(() => {
		setAuthToken('');
		setProfile(null);
		setPlaylists([]);
		setHistoryEntries([]);
		setFollowedArtists(new Set());
		setLikedTracks(new Set());
		setArtistApplication(null);
		setArtistProfile(null);
		setRecommendations([]);
		setWaveState({ activeMode: '', tracks: [], modelInfo: null, isLoading: false });
		setShowCreatePlaylist(false);
		setEditingPlaylist(null);
		setAddingTracksToPlaylist(null);
	}, []);

	const closeAuthModal = useCallback(() => {
		pendingAuthActionRef.current = null;
		setAuthScreen(null);
		setAuthError('');
	}, []);

	const navigateToPath = useCallback((path, nextScreen = null) => {
		if (path === '/') {
			setIsBootstrapping(true);
		}
		window.history.pushState({}, '', path);
		setAppRoute(getAppRoute());
		setAuthError('');
		if (nextScreen) {
			setAuthScreen(nextScreen);
		}
	}, []);

	const openAuthModal = useCallback((screen = 'login', pendingAction = null, message = '') => {
		pendingAuthActionRef.current = pendingAction;
		setAuthError('');
		setAuthScreen(screen);
		if (message) {
			showToast(message, 'info');
		}
	}, [showToast]);

	const hydrateAndSetPlaylists = useCallback((playlistPayload, trackPayload) => {
		setPlaylists(buildPlaylistMap(playlistPayload, trackPayload));
	}, []);

	const loadPublicData = useCallback(async () => {
		const [home, catalogTracks, albumList, artistList, genreList] = await Promise.all([
			api.musicHome(),
			api.tracks('limit=500&sort=title'),
			api.albums('limit=50'),
			api.artists('limit=30'),
			api.genres(),
		]);

		const hydratedAlbums = withAlbumTracks(albumList, catalogTracks);
		const hydratedHomeAlbums = withAlbumTracks(home.featuredAlbums, catalogTracks);

		setHomeData({ ...home, featuredAlbums: hydratedHomeAlbums });
		setAllTracks(catalogTracks);
		setAlbums(hydratedAlbums);
		setArtists(artistList);
		setGenres(genreList);
		setQueue(catalogTracks.slice(0, 15));
		setCurrentTrack((prev) => {
			if (!catalogTracks.length) return null;
			if (!prev) return catalogTracks[0];
			return catalogTracks.find((track) => track.id === prev.id) ?? catalogTracks[0];
		});

		return { tracks: catalogTracks };
	}, []);

	const loadPrivateData = useCallback(async (token, options = {}) => {
		const privateTracks = options.tracks ?? tracksRef.current;
		const me = options.user ?? await api.me(token);
		const [likes, history, playlistList, follows, application, artistPortalProfile] = await Promise.all([
			api.likes(token),
			api.history(token),
			api.playlists(token),
			api.follows(token),
			api.artistApplication(token),
			api.artistProfile(token).catch((error) => {
				if (error?.status === 404) return null;
				throw error;
			}),
		]);

		setProfile(me);
		setLikedTracks(new Set(likes.ids));
		setHistoryEntries(history);
		hydrateAndSetPlaylists(playlistList, privateTracks);
		setFollowedArtists(new Set(follows.ids));
		setArtistApplication(application);
		setArtistProfile(artistPortalProfile);

		const recommendationResponse = await api.recommendations(token, me.id);
		setRecommendations(recommendationResponse.recommendations ?? []);
		return me;
	}, [hydrateAndSetPlaylists]);

	const restoreSession = useCallback(async (tracksOverride = tracksRef.current) => {
		if (!hasCsrfToken()) {
			sessionUnavailableRef.current = true;
			return null;
		}
		try {
			const authResponse = await api.refresh();
			sessionUnavailableRef.current = false;
			setAuthToken(authResponse.accessToken);
			setProfile(authResponse.user);
			await loadPrivateData(authResponse.accessToken, { user: authResponse.user, tracks: tracksOverride });
			return authResponse.accessToken;
		} catch (error) {
			if (error?.status === 401 || error?.status === 403) {
				sessionUnavailableRef.current = true;
				clearCsrfToken();
			}
			throw error;
		}
	}, [loadPrivateData]);

	const runPendingAuthAction = useCallback(async (token) => {
		const pendingAction = pendingAuthActionRef.current;
		pendingAuthActionRef.current = null;
		if (!pendingAction) return;
		try {
			await pendingAction(token);
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось завершить действие после входа'), 'info');
		}
	}, [showToast]);

	const completeAuth = useCallback(async (authResponse, successMessage) => {
		sessionUnavailableRef.current = false;
		setAuthToken(authResponse.accessToken);
		setProfile(authResponse.user);
		await loadPrivateData(authResponse.accessToken, { user: authResponse.user });
		setAuthScreen(null);
		setAuthError('');
		if (successMessage) {
			showToast(successMessage);
		}
		await runPendingAuthAction(authResponse.accessToken);
	}, [loadPrivateData, runPendingAuthAction, showToast]);

	const executeAuthed = useCallback(async (task, options = {}) => {
		const { screen = 'login', message = 'Войдите, чтобы продолжить' } = options;
		let token = authToken;

		if (!token) {
			if (sessionUnavailableRef.current || !hasCsrfToken()) {
				sessionUnavailableRef.current = true;
				openAuthModal(screen, task, message);
				return null;
			}
			try {
				token = await restoreSession();
			} catch {
				openAuthModal(screen, task, message);
				return null;
			}
		}

		try {
			return await task(token);
		} catch (error) {
			if (error?.status === 401) {
				try {
					token = await restoreSession();
					return await task(token);
				} catch {
					clearPrivateData();
					openAuthModal('login', task, message);
					return null;
				}
			}
			throw error;
		}
	}, [authToken, clearPrivateData, openAuthModal, restoreSession]);

	const refreshArtistPortal = useCallback(async (token = authToken) => {
		if (!token) return null;
		const [application, portalProfile] = await Promise.all([
			api.artistApplication(token),
			api.artistProfile(token).catch((error) => {
				if (error?.status === 404) return null;
				throw error;
			}),
		]);
		setArtistApplication(application);
		setArtistProfile(portalProfile);
		return { application, portalProfile };
	}, [authToken]);

	const submitArtistApplication = useCallback(async (artistName) => executeAuthed(async (token) => {
		const application = await api.createArtistApplication(token, { artistName });
		setArtistApplication(application);
		setArtistProfile(null);
		showToast('Заявка артиста отправлена на проверку');
		return application;
	}), [executeAuthed, showToast]);

	const uploadArtistTrack = useCallback(async (formData) => executeAuthed(async (token) => {
		const track = await api.uploadArtistTrack(token, formData);
		showToast('Трек опубликован в каталоге');
		await loadPublicData();
		await refreshArtistPortal(token);
		return track;
	}), [executeAuthed, loadPublicData, refreshArtistPortal, showToast]);

	const uploadArtistAlbum = useCallback(async (formData) => executeAuthed(async (token) => {
		const tracks = await api.uploadArtistAlbum(token, formData);
		showToast('Альбом опубликован в каталоге');
		await loadPublicData();
		await refreshArtistPortal(token);
		return tracks;
	}), [executeAuthed, loadPublicData, refreshArtistPortal, showToast]);

	const bootstrap = useCallback(async () => {
		if (appRoute.view === 'resetPassword') {
			setIsBootstrapping(false);
			setBootstrapError('');
			return;
		}

		setIsBootstrapping(true);
		setBootstrapError('');
		try {
			const publicData = await loadPublicData();
			if (hasCsrfToken()) {
				try {
					await restoreSession(publicData.tracks);
				} catch {
					sessionUnavailableRef.current = true;
					clearPrivateData();
				}
			} else {
				sessionUnavailableRef.current = true;
				clearPrivateData();
			}
		} catch (error) {
			clearPrivateData();
			setBootstrapError(getErrorMessage(error, 'API недоступен или неверно настроен'));
		} finally {
			setIsBootstrapping(false);
		}
	}, [appRoute.view, clearPrivateData, loadPublicData, restoreSession]);

	useEffect(() => {
		bootstrap();
	}, [bootstrap]);

	useEffect(() => {
		if (!searchQuery.trim()) {
			setSearchResults({ tracks: [], albums: [], artists: [] });
			return;
		}

		const controller = new AbortController();
		const timeout = setTimeout(async () => {
			try {
				const result = await api.search(searchQuery.trim(), { signal: controller.signal });
				setSearchResults(result);
			} catch (error) {
				if (error?.name === 'AbortError') return;
				showToast('Поиск временно недоступен', 'info');
			}
		}, 250);

		return () => {
			clearTimeout(timeout);
			controller.abort();
		};
	}, [searchQuery, showToast]);

	useLayoutEffect(() => {
		if (!audioRef.current) return;
		audioRef.current.volume = volume / 100;
	}, [volume]);

	useEffect(() => {
		const audio = audioRef.current;
		if (!audio || !currentTrack?.audioUrl) return;
		if (loadedTrackIdRef.current !== currentTrack.id) {
			audio.src = currentTrack.audioUrl;
			audio.load();
			loadedTrackIdRef.current = currentTrack.id;
		}
		if (isPlaying) {
			audio.play().catch(() => setIsPlaying(false));
		} else {
			audio.pause();
		}
	}, [currentTrack, isPlaying]);

	useEffect(() => {
		const audio = audioRef.current;
		if (!audio) return undefined;

		const handleTimeUpdate = () => setProgress(audio.currentTime || 0);
		const handleLoadedMetadata = () => setProgress(audio.currentTime || 0);
		const handleEnded = () => {
			if (repeatMode === 'one') {
				audio.currentTime = 0;
				audio.play().catch(() => setIsPlaying(false));
				return;
			}
			playNext();
		};

		audio.addEventListener('timeupdate', handleTimeUpdate);
		audio.addEventListener('loadedmetadata', handleLoadedMetadata);
		audio.addEventListener('ended', handleEnded);

		return () => {
			audio.removeEventListener('timeupdate', handleTimeUpdate);
			audio.removeEventListener('loadedmetadata', handleLoadedMetadata);
			audio.removeEventListener('ended', handleEnded);
		};
	});

	useEffect(() => {
		if (!authToken || !currentTrack || !isPlaying || historyTrackRef.current === currentTrack.id) return;
		historyTrackRef.current = currentTrack.id;
		api.addHistory(authToken, currentTrack.id).catch(() => {});
	}, [authToken, currentTrack, isPlaying]);

	const handleLogin = useCallback(async (payload) => {
		setAuthPending(true);
		setAuthError('');
		try {
			const response = await api.login(payload);
			await completeAuth(response, 'Вы вошли в аккаунт');
			return response;
		} catch (error) {
			const message = getErrorMessage(error, 'Не удалось войти');
			setAuthError(message);
			throw error;
		} finally {
			setAuthPending(false);
		}
	}, [completeAuth]);

	const handleRegister = useCallback(async (payload) => {
		setAuthPending(true);
		setAuthError('');
		try {
			const response = await api.register(payload);
			await completeAuth(response, 'Аккаунт создан');
			return response;
		} catch (error) {
			const message = getErrorMessage(error, 'Не удалось создать аккаунт');
			setAuthError(message);
			throw error;
		} finally {
			setAuthPending(false);
		}
	}, [completeAuth]);

	const handleRequestReset = useCallback(async (payload) => {
		setAuthPending(true);
		setAuthError('');
		try {
			return await api.passwordResetRequest(payload);
		} catch (error) {
			const message = getErrorMessage(error, 'Не удалось запросить сброс пароля');
			setAuthError(message);
			throw error;
		} finally {
			setAuthPending(false);
		}
	}, []);

	const handleConfirmReset = useCallback(async (payload) => {
		setAuthPending(true);
		setAuthError('');
		try {
			const response = await api.passwordResetConfirm(payload);
			showToast(response.message || 'Пароль изменён. Теперь войдите с новым паролем.');
			return response;
		} catch (error) {
			const isTokenError = error?.status === 400;
			const message = isTokenError
				? 'Ссылка для сброса недействительна или уже истекла. Запросите новую.'
				: getErrorMessage(error, 'Не удалось сменить пароль');
			setAuthError(message);
			throw error;
		} finally {
			setAuthPending(false);
		}
	}, [showToast]);

	const handleDevLogin = useCallback(async () => {
		setAuthPending(true);
		setAuthError('');
		try {
			const response = await api.devLogin();
			await completeAuth(response, 'Выполнен быстрый dev-вход');
			return response;
		} catch (error) {
			const message = getErrorMessage(error, 'Dev-вход недоступен');
			setAuthError(message);
			throw error;
		} finally {
			setAuthPending(false);
		}
	}, [completeAuth]);

	const handleLogout = useCallback(async () => {
		try {
			await api.logout();
		} catch {
			// Локальный logout должен сработать даже если refresh-cookie уже истекла.
		}
		sessionUnavailableRef.current = true;
		pendingAuthActionRef.current = null;
		clearPrivateData();
		setAuthScreen(null);
		setAuthError('');
		setNavStack([{ view: 'home' }]);
		showToast('Вы вышли из аккаунта', 'info');
	}, [clearPrivateData, showToast]);

	const toggleTheme = useCallback((event) => {
		if (themeSnapshotRef.current) return;
		const nextTheme = theme === 'dark' ? 'light' : 'dark';
		const debugEnabled = localStorage.getItem('bq-theme-debug') === '1';
		const root = document.documentElement;
		const triggerRect = event?.currentTarget?.getBoundingClientRect?.();
		const x = triggerRect ? triggerRect.left + triggerRect.width / 2 : window.innerWidth - 56;
		const y = triggerRect ? triggerRect.top + triggerRect.height / 2 : 56;
		const radius = Math.hypot(
			Math.max(x, window.innerWidth - x),
			Math.max(y, window.innerHeight - y),
		);

		if (debugEnabled) {
			window.__bqThemeDebug = {
				stage: 'click',
				currentTheme: theme,
				nextTheme,
				x,
				y,
				radius,
				hasAPI: typeof document.startViewTransition === 'function',
				reducedMotion: window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches ?? false,
			};
		}

		const shell = appShellRef.current;
		if (shell) {
			root.classList.add('theme-switching');
			const snapshot = shell.cloneNode(true);
			snapshot.classList.add('theme-snapshot-overlay');
			snapshot.setAttribute('aria-hidden', 'true');
			snapshot.style.setProperty('--theme-switch-x', `${x}px`);
			snapshot.style.setProperty('--theme-switch-y', `${y}px`);
			snapshot.style.setProperty('--theme-switch-radius', `${radius}px`);
			document.body.appendChild(snapshot);
			syncScrollPositions(shell, snapshot);
			snapshot.getBoundingClientRect();
			themeSnapshotRef.current = snapshot;

			snapshot.addEventListener('animationend', () => {
				if (themeSnapshotRef.current === snapshot) {
					themeSnapshotRef.current = null;
				}
				root.classList.remove('theme-switching');
				snapshot.remove();

				if (debugEnabled) {
					window.__bqThemeDebug = { ...window.__bqThemeDebug, stage: 'snapshot-finished' };
				}
			}, { once: true });

			if (debugEnabled) {
				window.__bqThemeDebug = { ...window.__bqThemeDebug, stage: 'snapshot-mounted' };
			}

			requestAnimationFrame(() => {
				setTheme(nextTheme);
				snapshot.classList.add('ready');

				if (debugEnabled) {
					window.__bqThemeDebug = { ...window.__bqThemeDebug, stage: 'snapshot-start' };
				}
			});
			return;
		}

		setTheme(nextTheme);
	}, [theme]);

	const switchMainView = (view) => {
		setNavStack([{ view }]);
		setSearchQuery('');
	};

	const navigate = useCallback((view, data = null) => setNavStack((prev) => [...prev, { view, data }]), []);
	const goBack = () => setNavStack((prev) => (prev.length > 1 ? prev.slice(0, -1) : prev));

	const handleSearch = (query) => {
		setSearchQuery(query);
		if (query && currentNav.view !== 'search') setNavStack([{ view: 'search' }]);
	};

	const openProfile = useCallback(async () => {
		try {
			await executeAuthed(async () => {
				navigate('profile');
			}, { message: 'Войдите, чтобы открыть профиль' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось открыть профиль'), 'info');
		}
	}, [executeAuthed, navigate, showToast]);

	const requestCreatePlaylist = useCallback(async () => {
		try {
			await executeAuthed(async () => {
				setShowCreatePlaylist(true);
			}, { message: 'Войдите, чтобы создавать плейлисты' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось открыть создание плейлиста'), 'info');
		}
	}, [executeAuthed, showToast]);

	const activePlaylist = currentNav.view === 'playlist'
		? playlists.find((playlist) => String(playlist.id) === String(currentNav.data?.id)) ?? currentNav.data
		: null;

	const createPlaylist = async (name, description, gradientIdx) => {
		try {
			await executeAuthed(async (token) => {
				const created = await api.createPlaylist(token, { name, description, gradient: gradientIdx });
				const hydrated = buildPlaylistMap([...playlistsRef.current, created], tracksRef.current);
				setPlaylists(hydrated);
				showToast(`Плейлист «${name}» создан`);
				setShowCreatePlaylist(false);
				navigate('playlist', hydrated.find((playlist) => String(playlist.id) === String(created.id)));
			}, { message: 'Войдите, чтобы создавать плейлисты' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось создать плейлист'), 'info');
		}
	};

	const updatePlaylist = async (playlistId, updates) => {
		try {
			await executeAuthed(async (token) => {
				const updated = await api.updatePlaylist(token, playlistId, updates);
				const next = playlistsRef.current.map((playlist) => (
					String(playlist.id) === String(playlistId)
						? { ...playlist, ...buildPlaylistMap([updated], tracksRef.current)[0] }
						: playlist
				));
				setPlaylists(next);
				setNavStack((prev) => prev.map((item) => (
					item.view === 'playlist' && String(item.data?.id) === String(playlistId)
						? { ...item, data: next.find((playlist) => String(playlist.id) === String(playlistId)) }
						: item
				)));
				showToast('Плейлист обновлён');
				setEditingPlaylist(null);
			}, { message: 'Войдите, чтобы редактировать плейлисты' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось обновить плейлист'), 'info');
		}
	};

	const addTrackToPlaylist = async (playlistId, track) => {
		try {
			await executeAuthed(async (token) => {
				const updated = await api.addTrackToPlaylist(token, playlistId, track.id);
				const next = playlistsRef.current.map((playlist) => (
					String(playlist.id) === String(playlistId) ? buildPlaylistMap([updated], tracksRef.current)[0] : playlist
				));
				setPlaylists(next);
				showToast(`Трек «${track.title}» добавлен`);
			}, { message: 'Войдите, чтобы изменять плейлисты' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось добавить трек'), 'info');
		}
	};

	const removeTrackFromPlaylist = async (playlistId, trackId) => {
		try {
			await executeAuthed(async (token) => {
				const updated = await api.removeTrackFromPlaylist(token, playlistId, trackId);
				const next = playlistsRef.current.map((playlist) => (
					String(playlist.id) === String(playlistId) ? buildPlaylistMap([updated], tracksRef.current)[0] : playlist
				));
				setPlaylists(next);
			}, { message: 'Войдите, чтобы изменять плейлисты' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось удалить трек'), 'info');
		}
	};

	const toggleFollowArtist = useCallback(async (artistId) => {
		try {
			await executeAuthed(async (token) => {
				const isFollowed = followedArtistsRef.current.has(artistId);
				const response = isFollowed ? await api.unfollowArtist(token, artistId) : await api.followArtist(token, artistId);
				setFollowedArtists(new Set(response.ids));
				showToast(isFollowed ? 'Подписка отменена' : 'Вы подписались на исполнителя', isFollowed ? 'info' : 'success');
			}, { message: 'Войдите, чтобы подписываться на артистов' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось обновить подписку'), 'info');
		}
	}, [executeAuthed, showToast]);

	const toggleLike = useCallback(async (trackId) => {
		if (!trackId) return;
		try {
			await executeAuthed(async (token) => {
				const isLiked = likedTracksRef.current.has(trackId);
				const response = isLiked ? await api.removeLike(token, trackId) : await api.addLike(token, trackId);
				setLikedTracks(new Set(response.ids));
				showToast(isLiked ? 'Убрано из избранного' : 'Добавлено в избранное', isLiked ? 'info' : 'success');
			}, { message: 'Войдите, чтобы сохранять любимые треки' });
		} catch (error) {
			showToast(getErrorMessage(error, 'Не удалось обновить избранное'), 'info');
		}
	}, [executeAuthed, showToast]);

	const playTrack = (track, newQueue = null) => {
		if (!track) return;
		if (newQueue) {
			setQueue(newQueue);
			setQueueIndex(Math.max(0, newQueue.findIndex((item) => item.id === track.id)));
		} else if (queue.length === 0) {
			setQueue(allTracks);
			setQueueIndex(Math.max(0, allTracks.findIndex((item) => item.id === track.id)));
		}

		if (currentTrack?.id === track.id) {
			setIsPlaying((value) => !value);
			return;
		}

		setCurrentTrack(track);
		setProgress(0);
		setIsPlaying(true);
	};

	const startWave = useCallback(async (mode) => {
		setWaveState((prev) => ({ ...prev, activeMode: mode, isLoading: true }));
		try {
			const waveSeed = Date.now();
			const wave = await executeAuthed(async (token) => {
				const user = profile ?? await api.me(token);
				return api.wave(token, user.id, mode, 30, waveSeed);
			}, { message: 'Войдите, чтобы запустить персональную Волну' });
			if (!wave) {
				setWaveState((prev) => ({ ...prev, isLoading: false }));
				return;
			}
			const waveTracks = wave.tracks ?? [];
			setWaveState({
				activeMode: wave.mode,
				tracks: waveTracks,
				modelInfo: wave.modelInfo ?? null,
				isLoading: false,
			});
			if (!waveTracks.length) {
				showToast('В каталоге пока недостаточно треков для Волны', 'info');
				return;
			}
			setQueue(waveTracks);
			setQueueIndex(0);
			setCurrentTrack(waveTracks[0]);
			setProgress(0);
			setIsPlaying(true);
			showToast(`Волна «${wave.modelInfo?.modeLabel ?? 'BeatQuest'}» запущена`);
		} catch (error) {
			setWaveState((prev) => ({ ...prev, isLoading: false }));
			showToast(getErrorMessage(error, 'Не удалось запустить Волну'), 'info');
		}
	}, [executeAuthed, profile, showToast]);

	const playPrev = useCallback(() => {
		if (!queue.length) return;
		const audio = audioRef.current;
		if ((audio?.currentTime || progress) > 3) {
			if (audio) audio.currentTime = 0;
			setProgress(0);
			return;
		}
		const idx = isShuffle
			? Math.floor(Math.random() * queue.length)
			: (queueIndex - 1 + queue.length) % queue.length;
		setQueueIndex(idx);
		setCurrentTrack(queue[idx]);
		setProgress(0);
		setIsPlaying(true);
	}, [isShuffle, progress, queue, queueIndex]);

	const playNext = useCallback(() => {
		if (!queue.length) return;
		if (repeatMode === 'off' && !isShuffle && queueIndex >= queue.length - 1) {
			setIsPlaying(false);
			return;
		}
		const idx = isShuffle
			? Math.floor(Math.random() * queue.length)
			: (queueIndex + 1) % queue.length;
		setQueueIndex(idx);
		setCurrentTrack(queue[idx]);
		setProgress(0);
		setIsPlaying(true);
	}, [isShuffle, queue, queueIndex, repeatMode]);

	const togglePlayback = useCallback(() => {
		if (!currentTrack) return;
		setIsPlaying((value) => !value);
	}, [currentTrack]);

	useEffect(() => {
		const handleKeyDown = (event) => {
			if (event.code !== 'Space') return;
			if (event.repeat) return;
			if (isTypingTarget(event.target)) return;

			event.preventDefault();
			togglePlayback();
		};

		window.addEventListener('keydown', handleKeyDown);
		return () => window.removeEventListener('keydown', handleKeyDown);
	}, [togglePlayback]);

	const toggleRepeat = () => setRepeatMode((mode) => (mode === 'off' ? 'all' : mode === 'all' ? 'one' : 'off'));

	const onProgressChange = (value) => {
		const nextProgress = typeof value === 'function' ? value(progress) : value;
		setProgress(nextProgress);
		if (audioRef.current) {
			audioRef.current.currentTime = nextProgress;
		}
	};

	const sharedProps = {
		currentTrack,
		isPlaying,
		onPlay: playTrack,
		likedTracks,
		onToggleLike: toggleLike,
		onNavigate: navigate,
		isAuthenticated,
	};

	const recentItems = makeRecentItems(historyEntries, allTracks, playlists, albums);
	const profileActivity = mapActivity(historyEntries, allTracks);
	const enrichedSearchResults = mergeSearchResults(searchResults, playlists, searchQuery || '');

	const renderAppShell = (renderTheme) => (
		<div className="app-shell" data-theme={renderTheme} ref={renderTheme === theme ? appShellRef : null}>
			<div className="app-layout">
				<Sidebar
					activeView={mainView}
					onViewChange={switchMainView}
					playlists={playlists}
					onOpenPlaylist={(playlist) => navigate('playlist', playlist)}
					onCreatePlaylist={requestCreatePlaylist}
					currentTrack={currentTrack}
				/>

				<div className={`main-area${showQueue ? ' queue-open' : ''}`}>
					<Header
						theme={renderTheme}
						onToggleTheme={toggleTheme}
						activeView={currentNav.view}
						navData={currentNav.data}
						onSearch={handleSearch}
						searchQuery={searchQuery}
						canGoBack={canGoBack}
						onGoBack={goBack}
						onOpenProfile={openProfile}
						onOpenAuth={() => openAuthModal('login')}
						isAuthenticated={isAuthenticated}
						profile={profile}
					/>

					<main className="content-area">
						{currentNav.view === 'home' && (
							<HomeView
								{...sharedProps}
								topTracks={recommendations.length ? recommendations.slice(0, 8) : homeData.topTracks}
								featuredAlbums={homeData.featuredAlbums}
								genres={homeData.genres.length ? homeData.genres : genres}
								recentlyPlayed={recentItems}
							/>
						)}

						{currentNav.view === 'wave' && (
							<WaveView
								{...sharedProps}
								waveState={waveState}
								onStartWave={startWave}
							/>
						)}

						{currentNav.view === 'search' && (
							<SearchView
								{...sharedProps}
								query={searchQuery}
								genres={genres}
								artists={artists}
								playlists={playlists}
								searchResults={enrichedSearchResults}
							/>
						)}

						{currentNav.view === 'library' && (
							<LibraryView
								{...sharedProps}
								playlists={playlists}
								onOpenPlaylist={(playlist) => navigate('playlist', playlist)}
								onCreatePlaylist={requestCreatePlaylist}
								albums={albums}
								artists={artists}
								allTracks={allTracks}
							/>
						)}

						{currentNav.view === 'profile' && isAuthenticated && (
							<ProfileView
								{...sharedProps}
								playlists={playlists}
								followedArtists={followedArtists}
								onToggleFollow={toggleFollowArtist}
								onLogout={handleLogout}
								profile={profile}
								allTracks={allTracks}
								allArtists={artists}
								recentActivity={profileActivity}
								artistApplication={artistApplication}
								artistProfile={artistProfile}
								onSubmitArtistApplication={submitArtistApplication}
								onUploadArtistTrack={uploadArtistTrack}
								onUploadArtistAlbum={uploadArtistAlbum}
							/>
						)}

						{currentNav.view === 'profile' && !isAuthenticated && (
							<div className="empty-state">
								<p>Войдите, чтобы увидеть профиль и библиотеку активности</p>
								<button className="detail-play-btn" onClick={() => openAuthModal('login')}>
									Открыть вход
								</button>
							</div>
						)}

						{currentNav.view === 'playlist' && (
							<PlaylistDetailView
								{...sharedProps}
								playlist={activePlaylist}
								onRemoveTrack={removeTrackFromPlaylist}
								onEditPlaylist={(playlist) => setEditingPlaylist(playlist)}
								onAddTracks={(playlist) => setAddingTracksToPlaylist(playlist)}
								allTracks={allTracks}
							/>
						)}

						{currentNav.view === 'album' && (
							<AlbumDetailView
								{...sharedProps}
								album={currentNav.data}
								allTracks={allTracks}
								allArtists={artists}
							/>
						)}

						{currentNav.view === 'artist' && (
							<ArtistDetailView
								{...sharedProps}
								artist={currentNav.data}
								followedArtists={followedArtists}
								onToggleFollow={toggleFollowArtist}
								allTracks={allTracks}
								allAlbums={albums}
							/>
						)}

						{currentNav.view === 'allTracks' && (
							<AllTracksView
								{...sharedProps}
								filter={currentNav.data}
								allTracks={allTracks}
							/>
						)}
					</main>
				</div>

				<QueuePanel
					open={showQueue}
					queue={queue}
					currentTrack={currentTrack}
					onClose={() => setShowQueue(false)}
					onPlay={playTrack}
				/>

				<Player
					track={currentTrack}
					isPlaying={isPlaying}
					onTogglePlay={togglePlayback}
					onPrev={playPrev}
					onNext={playNext}
					volume={volume}
					onVolumeChange={setVolume}
					progress={progress}
					onProgressChange={onProgressChange}
					isShuffle={isShuffle}
					onToggleShuffle={() => setIsShuffle((value) => !value)}
					repeatMode={repeatMode}
					onToggleRepeat={toggleRepeat}
					isLiked={likedTracks.has(currentTrack?.id)}
					onToggleLike={() => toggleLike(currentTrack?.id)}
					onToggleQueue={() => setShowQueue((value) => !value)}
					queueOpen={showQueue}
				/>

				{showCreatePlaylist && (
					<CreatePlaylistModal
						onClose={() => setShowCreatePlaylist(false)}
						onCreate={createPlaylist}
					/>
				)}

				{editingPlaylist && (
					<EditPlaylistModal
						playlist={editingPlaylist}
						onClose={() => setEditingPlaylist(null)}
						onSave={(updates) => updatePlaylist(editingPlaylist.id, updates)}
					/>
				)}

				{addingTracksToPlaylist && (
					<AddTracksPanel
						playlist={playlists.find((playlist) => String(playlist.id) === String(addingTracksToPlaylist.id)) ?? addingTracksToPlaylist}
						onClose={() => setAddingTracksToPlaylist(null)}
						onAdd={(track) => addTrackToPlaylist(addingTracksToPlaylist.id, track)}
						allTracks={allTracks}
					/>
				)}

				{authScreen && (
					<AuthModal
						screen={authScreen}
						onClose={closeAuthModal}
						onScreenChange={setAuthScreen}
						onLogin={handleLogin}
						onRegister={handleRegister}
						onRequestReset={handleRequestReset}
						onDevLogin={handleDevLogin}
						busy={authPending}
						error={authError}
						debugEnabled={AUTH_DEBUG_ENABLED}
					/>
				)}

				<div className="toast-container">
					{toasts.map((toast) => <Toast key={toast.id} message={toast.message} type={toast.type} />)}
				</div>
			</div>
		</div>
	);

	if (isBootstrapping) {
		return <div className="empty-state"><p>Загружаем BeatQuest...</p></div>;
	}

	if (bootstrapError) {
		return (
			<div className="empty-state">
				<p>{bootstrapError}</p>
				<button className="detail-play-btn" onClick={bootstrap}>Повторить</button>
			</div>
		);
	}

	if (appRoute.view === 'resetPassword') {
		return (
			<ResetPasswordPage
				initialToken={appRoute.resetToken}
				onConfirmReset={handleConfirmReset}
				onGoHome={(nextScreen = null) => navigateToPath('/', nextScreen)}
				busy={authPending}
				error={authError}
			/>
		);
	}

	return (
		<>
			<audio
				ref={(node) => {
					audioRef.current = node;
					if (node) {
						node.volume = volume / 100;
					}
				}}
				preload="metadata"
			/>
			{renderAppShell(theme)}
		</>
	);
}
