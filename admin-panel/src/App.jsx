import { useEffect, useMemo, useRef, useState } from 'react';

const API_URL = (import.meta.env.VITE_ADMIN_API_URL || '/api/music').replace(/\/$/, '');
const STORAGE_KEY = 'beatquest-admin-token';
const TRACKS_PAGE_SIZE = 24;

const emptyUploadForm = {
	title: '',
	artistName: '',
	albumTitle: '',
	genreName: '',
	year: new Date().getFullYear(),
	gradient: 0,
	trackNumber: 1,
	audioFile: null,
	coverFile: null,
};

const emptyAlbumUploadForm = {
	artistName: '',
	albumTitle: '',
	genreName: '',
	year: new Date().getFullYear(),
	gradient: 0,
	albumCoverFile: null,
	audioFiles: [],
	trackCoverFiles: [],
};

function normalize(value) {
	return value.trim().toLowerCase();
}

function readErrorMessage(rawText) {
	if (!rawText) return '';
	try {
		const parsed = JSON.parse(rawText);
		return parsed.detail || rawText;
	} catch {
		return rawText;
	}
}

function matchByName(items, key, value) {
	const normalized = normalize(value);
	return items.find((item) => normalize(item[key]) === normalized) ?? null;
}

function buildTrackPayload(track) {
	return {
		title: track.title,
		artistName: track.artist,
		albumTitle: track.album,
		genreName: track.genre,
		year: track.year,
		gradient: track.gradient,
		trackNumber: track.trackNumber,
	};
}

function stripFileExtension(fileName) {
	return fileName.replace(/\.[^.]+$/, '');
}

function getFileStem(fileName) {
	return stripFileExtension(fileName).trim().toLowerCase();
}

function parseTrackDraft(file, index) {
	const baseName = stripFileExtension(file.name).trim();
	const match = baseName.match(/^(\d{1,3})\s*-\s*(.+)$/);
	const parsedTitle = match ? match[2].trim() : baseName;
	return {
		clientFileName: file.name,
		title: parsedTitle || baseName || `Track ${index + 1}`,
		trackNumber: match ? Number(match[1]) : index + 1,
		coverFileName: '',
	};
}

function buildAlbumTrackDrafts(audioFiles, trackCoverFiles, previousTracks = []) {
	const previousTrackMap = new Map(previousTracks.map((track) => [track.clientFileName, track]));
	const trackCoverMap = new Map(trackCoverFiles.map((file) => [getFileStem(file.name), file.name]));

	return audioFiles.map((file, index) => {
		const parsedTrack = parseTrackDraft(file, index);
		const previousTrack = previousTrackMap.get(file.name);
		return {
			clientFileName: file.name,
			title: previousTrack?.title ?? parsedTrack.title,
			trackNumber: previousTrack?.trackNumber ?? parsedTrack.trackNumber,
			coverFileName: trackCoverMap.get(getFileStem(file.name)) ?? '',
		};
	});
}

function buildTrackQuery(filters, page) {
	const params = new URLSearchParams({
		limit: String(TRACKS_PAGE_SIZE),
		offset: String(page * TRACKS_PAGE_SIZE),
	});

	if (filters.search.trim()) params.set('q', filters.search.trim());
	if (filters.artistId) params.set('artist_id', filters.artistId);
	if (filters.albumId) params.set('album_id', filters.albumId);
	if (filters.genre) params.set('genre', filters.genre);
	if (filters.year) params.set('year', filters.year);

	return params.toString();
}

function findArtistByName(artists, value) {
	return matchByName(artists, 'name', value);
}

function findAlbumByTitle(albums, value, artistId = null) {
	const normalized = normalize(value);
	return albums.find((album) => normalize(album.title) === normalized && (!artistId || album.artistId === artistId)) ?? null;
}

async function apiRequest(path, token, options = {}) {
	const isForm = options.body instanceof FormData;
	const response = await fetch(`${API_URL}${path}`, {
		...options,
		headers: {
			...(isForm ? {} : { 'Content-Type': 'application/json' }),
			'X-Admin-Token': token,
			...(options.headers || {}),
		},
	});

	if (!response.ok) {
		throw new Error(readErrorMessage(await response.text()) || `Request failed: ${response.status}`);
	}

	if (response.status === 204) {
		return null;
	}

	return response.json();
}

function StatCard({ label, value, accent }) {
	return (
		<div className="stat-card">
			<span className="stat-accent" style={{ background: accent }} />
			<span className="stat-label">{label}</span>
			<strong className="stat-value">{value}</strong>
		</div>
	);
}

function Field({ label, children, hint }) {
	return (
		<label className="field">
			<span className="field-label">{label}</span>
			{children}
			{hint ? <span className="field-hint">{hint}</span> : null}
		</label>
	);
}

function SearchableSelectField({
	label,
	value,
	onChange,
	placeholder,
	hint,
	options,
	required = false,
	allowCustom = true,
	emptyMessage = 'Ничего не найдено.',
}) {
	const [isOpen, setIsOpen] = useState(false);
	const closeTimeoutRef = useRef(null);

	const filteredOptions = useMemo(() => {
		const query = normalize(value);
		if (!query) return options.slice(0, 8);
		return options.filter((option) => (
			normalize(option.value).includes(query) || normalize(option.label || '').includes(query)
		)).slice(0, 8);
	}, [options, value]);

	useEffect(() => () => {
		if (closeTimeoutRef.current) {
			clearTimeout(closeTimeoutRef.current);
		}
	}, []);

	const handleBlur = () => {
		closeTimeoutRef.current = setTimeout(() => {
			setIsOpen(false);
			if (!allowCustom) {
				const exactMatch = options.find((option) => normalize(option.value) === normalize(value));
				if (!exactMatch) {
					onChange('');
				}
			}
		}, 120);
	};

	const handleFocus = () => {
		if (closeTimeoutRef.current) {
			clearTimeout(closeTimeoutRef.current);
		}
		setIsOpen(true);
	};

	const handleSelect = (nextValue) => {
		onChange(nextValue);
		setIsOpen(false);
	};

	return (
		<Field label={label} hint={hint}>
			<div className={`searchable-select ${isOpen ? 'open' : ''}`}>
				<input
					className="text-input searchable-input"
					value={value}
					onChange={(event) => {
						onChange(event.target.value);
						setIsOpen(true);
					}}
					onFocus={handleFocus}
					onBlur={handleBlur}
					placeholder={placeholder}
					required={required}
					autoComplete="off"
				/>
				{isOpen ? (
					<div className="searchable-menu">
						{filteredOptions.length ? filteredOptions.map((option) => (
							<button
								key={`${label}-${option.value}`}
								className="searchable-option"
								type="button"
								onMouseDown={(event) => {
									event.preventDefault();
									handleSelect(option.value);
								}}
							>
								<strong>{option.value}</strong>
								{option.label ? <span>{option.label}</span> : null}
							</button>
						)) : (
							<div className="searchable-empty">{emptyMessage}</div>
						)}
					</div>
				) : null}
			</div>
		</Field>
	);
}

function SelectionSummary({ artist, album, genre }) {
	return (
		<div className="selection-summary">
			<div className="helper-card">
				<span className="helper-label">Артист</span>
				{artist ? (
					<>
						<strong>{artist.name}</strong>
						<span>{artist.followersCount} подписчиков</span>
						<p>{artist.bio || 'Био пока не заполнено.'}</p>
					</>
				) : (
					<>
						<strong>Будет создан новый артист</strong>
						<p>Если имени ещё нет в каталоге, backend создаст сущность автоматически.</p>
					</>
				)}
			</div>
			<div className="helper-card">
				<span className="helper-label">Альбом</span>
				{album ? (
					<>
						<strong>{album.title}</strong>
						<span>{album.year} · {album.artistName}</span>
						<p>Год и градиент можно подтянуть из существующего альбома.</p>
					</>
				) : (
					<>
						<strong>Будет создан новый альбом</strong>
						<p>Это удобно для одиночного релиза или первой загрузки релиза в каталог.</p>
					</>
				)}
			</div>
			<div className="helper-card">
				<span className="helper-label">Жанр</span>
				{genre ? (
					<>
						<strong>{genre.name}</strong>
						<span>{genre.trackCount} треков в жанре</span>
						<p>Можно переиспользовать уже существующий жанр и его цветовую схему.</p>
					</>
				) : (
					<>
						<strong>Будет создан новый жанр</strong>
						<p>Подходит, если в каталоге появляется новая категория музыки.</p>
					</>
				)}
			</div>
		</div>
	);
}

function ModalShell({ title, kicker, onClose, children }) {
	return (
		<div className="modal-backdrop" onClick={onClose}>
			<div className="modal-card" onClick={(event) => event.stopPropagation()}>
				<div className="panel-heading compact">
					<div>
						<span className="panel-kicker">{kicker}</span>
						<h2>{title}</h2>
					</div>
					<button className="ghost-btn" type="button" onClick={onClose}>Закрыть</button>
				</div>
				{children}
			</div>
		</div>
	);
}

function TrackCard({ track, onEdit, onDelete }) {
	return (
		<article className="track-card">
			<div className="track-cover-wrap">
				{track.coverUrl ? (
					<img className="track-cover" src={track.coverUrl} alt="" />
				) : (
					<div className="track-cover fallback">{track.title.slice(0, 1)}</div>
				)}
			</div>
			<div className="track-copy">
				<div className="track-heading">
					<h3>{track.title}</h3>
					<span className="track-chip">{track.genre}</span>
				</div>
				<p>{track.artist} · {track.album} · {track.year}</p>
				<div className="track-meta">
					<span>{track.duration}</span>
					<span>{track.plays}</span>
					<span>#{track.trackNumber}</span>
				</div>
				{track.audioUrl ? (
					<audio className="audio-preview" controls preload="none" src={track.audioUrl} aria-label={`Превью трека ${track.title}`} />
				) : null}
			</div>
			<div className="track-actions">
				<button className="ghost-btn" type="button" onClick={() => onEdit(track)}>Редактировать</button>
				<button className="danger-btn" type="button" onClick={() => onDelete(track)}>Удалить</button>
			</div>
		</article>
	);
}

function DirectoryCard({
	title,
	subtitle,
	description,
	coverUrl,
	badges,
	onEdit,
	onDelete,
	deleteDisabled,
}) {
	return (
		<article className="directory-card">
			<div className="directory-main">
				{coverUrl ? (
					<img className="directory-cover" src={coverUrl} alt="" />
				) : (
					<div className="directory-cover fallback">{title.slice(0, 1)}</div>
				)}
				<div className="directory-copy">
					<strong>{title}</strong>
					{subtitle ? <span>{subtitle}</span> : null}
					{description ? <p>{description}</p> : null}
					<div className="badge-row">
						{badges.map((badge) => (
							<span key={`${title}-${badge}`} className="soft-chip">{badge}</span>
						))}
					</div>
				</div>
			</div>
			<div className="track-actions">
				<button className="ghost-btn" type="button" onClick={onEdit}>Редактировать</button>
				<button className="danger-btn" type="button" onClick={onDelete} disabled={deleteDisabled}>
					Удалить
				</button>
			</div>
		</article>
	);
}

function AlbumImportTrackRow({ track, onChange }) {
	return (
		<div className="album-track-row">
			<div className="album-track-meta">
				<strong>{track.clientFileName}</strong>
				<span>{track.coverFileName ? `Обложка: ${track.coverFileName}` : 'Обложка не найдена, будет album fallback.'}</span>
			</div>
			<input
				className="text-input"
				value={track.title}
				onChange={(event) => onChange('title', event.target.value)}
				placeholder="Название трека"
				required
			/>
			<input
				className="text-input"
				type="number"
				min="1"
				max="999"
				value={track.trackNumber}
				onChange={(event) => onChange('trackNumber', Number(event.target.value))}
				required
			/>
			<span className={`soft-chip ${track.coverFileName ? 'cover-chip-found' : 'cover-chip-fallback'}`}>
				{track.coverFileName ? 'Track cover' : 'Album fallback'}
			</span>
		</div>
	);
}

export default function App() {
	const [adminToken, setAdminToken] = useState(() => localStorage.getItem(STORAGE_KEY) ?? '');
	const [tokenDraft, setTokenDraft] = useState(() => localStorage.getItem(STORAGE_KEY) ?? '');
	const [tokenError, setTokenError] = useState('');
	const [isAuthenticating, setIsAuthenticating] = useState(false);

	const [overview, setOverview] = useState(null);
	const [tracksState, setTracksState] = useState({ items: [], total: 0, limit: TRACKS_PAGE_SIZE, offset: 0 });
	const [catalogOptions, setCatalogOptions] = useState({ genres: [], artists: [], albums: [] });
	const [artistApplications, setArtistApplications] = useState([]);
	const [applicationArtistLinks, setApplicationArtistLinks] = useState({});
	const [filterDrafts, setFilterDrafts] = useState({ search: '', artistName: '', albumTitle: '', genre: '', year: '' });
	const [page, setPage] = useState(0);
	const [isBootstrapping, setIsBootstrapping] = useState(false);
	const [isTrackListFetching, setIsTrackListFetching] = useState(false);
	const [isTrackListLoading, setIsTrackListLoading] = useState(false);
	const [pageError, setPageError] = useState('');
	const [successMessage, setSuccessMessage] = useState('');
	const trackLoadingTimerRef = useRef(null);

	const [uploadForm, setUploadForm] = useState(emptyUploadForm);
	const [isUploading, setIsUploading] = useState(false);
	const [albumUploadForm, setAlbumUploadForm] = useState(emptyAlbumUploadForm);
	const [albumUploadTracks, setAlbumUploadTracks] = useState([]);
	const [isUploadingAlbum, setIsUploadingAlbum] = useState(false);
	const [editingTrack, setEditingTrack] = useState(null);
	const [editForm, setEditForm] = useState(null);
	const [isSavingTrack, setIsSavingTrack] = useState(false);

	const [editingArtist, setEditingArtist] = useState(null);
	const [artistForm, setArtistForm] = useState(null);
	const [isSavingArtist, setIsSavingArtist] = useState(false);

	const [editingAlbum, setEditingAlbum] = useState(null);
	const [albumForm, setAlbumForm] = useState(null);
	const [isSavingAlbum, setIsSavingAlbum] = useState(false);

	const [editingGenre, setEditingGenre] = useState(null);
	const [genreForm, setGenreForm] = useState(null);
	const [isSavingGenre, setIsSavingGenre] = useState(false);
	const [reviewingApplicationId, setReviewingApplicationId] = useState(null);

	const recentTracks = overview?.recentTracks ?? [];
	const tracks = tracksState.items;
	const totalPages = Math.max(1, Math.ceil((tracksState.total || 0) / TRACKS_PAGE_SIZE));
	const currentPage = page + 1;

	const selectedFilterArtist = useMemo(
		() => findArtistByName(catalogOptions.artists, filterDrafts.artistName),
		[catalogOptions.artists, filterDrafts.artistName]
	);
	const selectedFilterArtistId = selectedFilterArtist?.id ?? null;
	const filteredAlbumOptions = useMemo(() => {
		const albums = selectedFilterArtistId
			? catalogOptions.albums.filter((album) => album.artistId === selectedFilterArtistId)
			: catalogOptions.albums;
		return albums;
	}, [catalogOptions.albums, selectedFilterArtistId]);
	const yearOptions = useMemo(
		() => [...new Set(catalogOptions.albums.map((album) => album.year))].sort((left, right) => right - left),
		[catalogOptions.albums]
	);
	const selectedFilterAlbum = useMemo(
		() => findAlbumByTitle(filteredAlbumOptions, filterDrafts.albumTitle, selectedFilterArtistId),
		[filteredAlbumOptions, filterDrafts.albumTitle, selectedFilterArtistId]
	);
	const selectedFilterGenre = useMemo(
		() => matchByName(catalogOptions.genres, 'name', filterDrafts.genre),
		[catalogOptions.genres, filterDrafts.genre]
	);
	const activeFilters = useMemo(() => ({
		search: filterDrafts.search,
		artistId: selectedFilterArtistId ? String(selectedFilterArtistId) : '',
		albumId: selectedFilterAlbum ? String(selectedFilterAlbum.id) : '',
		genre: selectedFilterGenre?.name ?? '',
		year: yearOptions.includes(Number(filterDrafts.year)) ? String(Number(filterDrafts.year)) : '',
	}), [filterDrafts.search, filterDrafts.year, selectedFilterArtistId, selectedFilterAlbum, selectedFilterGenre, yearOptions]);

	const catalogTitle = useMemo(() => {
		if (tracksState.total === 0) {
			return 'Каталог · ничего не найдено';
		}
		return filterDrafts.search.trim()
			? `Каталог · найдено ${tracksState.total}`
			: `Каталог · ${tracksState.total} треков`;
	}, [filterDrafts.search, tracksState.total]);

	const artistDatalistOptions = useMemo(
		() => catalogOptions.artists.map((artist) => ({ value: artist.name, label: `${artist.name} · ${artist.trackCount} треков` })),
		[catalogOptions.artists]
	);

	const genreDatalistOptions = useMemo(
		() => catalogOptions.genres.map((genre) => ({ value: genre.name, label: `${genre.name} · ${genre.trackCount} треков` })),
		[catalogOptions.genres]
	);
	const albumArtistSelectOptions = useMemo(
		() => catalogOptions.artists.map((artist) => ({ value: artist.name, label: `${artist.trackCount} треков · ${artist.albumCount} альбомов` })),
		[catalogOptions.artists]
	);
	const filterAlbumDatalistOptions = useMemo(
		() => filteredAlbumOptions.map((album) => ({ value: album.title, label: `${album.artistName} · ${album.year}` })),
		[filteredAlbumOptions]
	);
	const yearDatalistOptions = useMemo(
		() => yearOptions.map((year) => ({ value: String(year), label: `Релизы ${year}` })),
		[yearOptions]
	);

	const selectedUploadArtist = useMemo(
		() => matchByName(catalogOptions.artists, 'name', uploadForm.artistName),
		[catalogOptions.artists, uploadForm.artistName]
	);
	const selectedUploadAlbum = useMemo(
		() => catalogOptions.albums.find((album) => normalize(album.title) === normalize(uploadForm.albumTitle)
			&& (!selectedUploadArtist || album.artistId === selectedUploadArtist.id)) ?? null,
		[catalogOptions.albums, selectedUploadArtist, uploadForm.albumTitle]
	);
	const selectedUploadGenre = useMemo(
		() => matchByName(catalogOptions.genres, 'name', uploadForm.genreName),
		[catalogOptions.genres, uploadForm.genreName]
	);
	const selectedAlbumUploadArtist = useMemo(
		() => matchByName(catalogOptions.artists, 'name', albumUploadForm.artistName),
		[catalogOptions.artists, albumUploadForm.artistName]
	);
	const selectedAlbumUploadAlbum = useMemo(
		() => catalogOptions.albums.find((album) => normalize(album.title) === normalize(albumUploadForm.albumTitle)
			&& (!selectedAlbumUploadArtist || album.artistId === selectedAlbumUploadArtist.id)) ?? null,
		[catalogOptions.albums, selectedAlbumUploadArtist, albumUploadForm.albumTitle]
	);
	const selectedAlbumUploadGenre = useMemo(
		() => matchByName(catalogOptions.genres, 'name', albumUploadForm.genreName),
		[catalogOptions.genres, albumUploadForm.genreName]
	);

	const selectedEditArtist = useMemo(
		() => matchByName(catalogOptions.artists, 'name', editForm?.artistName ?? ''),
		[catalogOptions.artists, editForm?.artistName]
	);
	const selectedEditAlbum = useMemo(
		() => catalogOptions.albums.find((album) => normalize(album.title) === normalize(editForm?.albumTitle ?? '')
			&& (!selectedEditArtist || album.artistId === selectedEditArtist.id)) ?? null,
		[catalogOptions.albums, selectedEditArtist, editForm?.albumTitle]
	);
	const selectedEditGenre = useMemo(
		() => matchByName(catalogOptions.genres, 'name', editForm?.genreName ?? ''),
		[catalogOptions.genres, editForm?.genreName]
	);

	const uploadAlbumOptions = useMemo(() => {
		const albums = selectedUploadArtist
			? catalogOptions.albums.filter((album) => album.artistId === selectedUploadArtist.id)
			: catalogOptions.albums;
		return albums.map((album) => ({ value: album.title, label: `${album.artistName} · ${album.year}` }));
	}, [catalogOptions.albums, selectedUploadArtist]);
	const batchAlbumOptions = useMemo(() => {
		const albums = selectedAlbumUploadArtist
			? catalogOptions.albums.filter((album) => album.artistId === selectedAlbumUploadArtist.id)
			: catalogOptions.albums;
		return albums.map((album) => ({ value: album.title, label: `${album.artistName} · ${album.year}` }));
	}, [catalogOptions.albums, selectedAlbumUploadArtist]);

	const editAlbumOptions = useMemo(() => {
		const albums = selectedEditArtist
			? catalogOptions.albums.filter((album) => album.artistId === selectedEditArtist.id)
			: catalogOptions.albums;
		return albums.map((album) => ({ value: album.title, label: `${album.artistName} · ${album.year}` }));
	}, [catalogOptions.albums, selectedEditArtist]);

	const loadOverview = async (token) => {
		const data = await apiRequest('/admin/overview', token);
		setOverview(data);
	};

	const loadOptions = async (token) => {
		const data = await apiRequest('/admin/options', token);
		setCatalogOptions(data);
	};

	const loadArtistApplications = async (token) => {
		const data = await apiRequest('/admin/artist-applications?status=pending', token);
		setArtistApplications(data);
	};

	const loadTracks = async (token, activeFilters, activePage) => {
		setIsTrackListFetching(true);
		if (trackLoadingTimerRef.current) {
			clearTimeout(trackLoadingTimerRef.current);
		}
		trackLoadingTimerRef.current = setTimeout(() => {
			setIsTrackListLoading(true);
		}, 250);
		try {
			const query = buildTrackQuery(activeFilters, activePage);
			const data = await apiRequest(`/admin/tracks?${query}`, token);
			setTracksState(data);
		} finally {
			if (trackLoadingTimerRef.current) {
				clearTimeout(trackLoadingTimerRef.current);
				trackLoadingTimerRef.current = null;
			}
			setIsTrackListFetching(false);
			setIsTrackListLoading(false);
		}
	};

	const refreshAdminData = async (nextPage = page, nextFilters = activeFilters) => {
		await Promise.all([
			loadOverview(adminToken),
			loadOptions(adminToken),
			loadArtistApplications(adminToken),
			loadTracks(adminToken, nextFilters, nextPage),
		]);
	};

	useEffect(() => {
		if (!adminToken) return;

		setIsBootstrapping(true);
		setPageError('');

		Promise.all([loadOverview(adminToken), loadOptions(adminToken), loadArtistApplications(adminToken)])
			.catch((error) => {
				setPageError(error.message || 'Не удалось загрузить административные данные');
			})
			.finally(() => setIsBootstrapping(false));
	}, [adminToken]);

	useEffect(() => {
		if (!adminToken) return;

		const timeout = setTimeout(() => {
			loadTracks(adminToken, activeFilters, page).catch((error) => {
				setPageError(error.message || 'Не удалось загрузить каталог');
			});
		}, 250);

		return () => clearTimeout(timeout);
	}, [adminToken, activeFilters, page]);

	useEffect(() => {
		if (!successMessage) return undefined;
		const timeout = setTimeout(() => setSuccessMessage(''), 3200);
		return () => clearTimeout(timeout);
	}, [successMessage]);

	useEffect(() => () => {
		if (trackLoadingTimerRef.current) {
			clearTimeout(trackLoadingTimerRef.current);
		}
	}, []);

	const handleTokenSubmit = async (event) => {
		event.preventDefault();
		setTokenError('');
		setIsAuthenticating(true);
		try {
			await apiRequest('/admin/overview', tokenDraft);
			localStorage.setItem(STORAGE_KEY, tokenDraft);
			setAdminToken(tokenDraft);
		} catch {
			setTokenError('Токен не подошёл. Проверь `MUSIC_ADMIN_TOKEN` и попробуй ещё раз.');
		} finally {
			setIsAuthenticating(false);
		}
	};

	const handleLogout = () => {
		localStorage.removeItem(STORAGE_KEY);
		setAdminToken('');
		setTokenDraft('');
		setOverview(null);
		setTracksState({ items: [], total: 0, limit: TRACKS_PAGE_SIZE, offset: 0 });
		setCatalogOptions({ genres: [], artists: [], albums: [] });
		setArtistApplications([]);
		setApplicationArtistLinks({});
		setUploadForm(emptyUploadForm);
		setAlbumUploadForm(emptyAlbumUploadForm);
		setAlbumUploadTracks([]);
		setEditingTrack(null);
		setEditForm(null);
		setEditingArtist(null);
		setEditingAlbum(null);
		setEditingGenre(null);
	};

	const updateFilterDraft = (key, value) => {
		setPage(0);
		setFilterDrafts((prev) => {
			if (key === 'artistName') {
				return { ...prev, artistName: value, albumTitle: '' };
			}
			return { ...prev, [key]: value };
		});
	};

	const clearFilters = () => {
		setPage(0);
		setFilterDrafts({ search: '', artistName: '', albumTitle: '', genre: '', year: '' });
	};

	const handleReviewArtistApplication = async (application, action) => {
		setReviewingApplicationId(application.id);
		setPageError('');
		try {
			const selectedArtistId = applicationArtistLinks[application.id];
			const payload = { action };
			if (action === 'approve' && selectedArtistId) {
				payload.artistId = Number(selectedArtistId);
			}
			await apiRequest(`/admin/artist-applications/${application.id}`, adminToken, {
				method: 'PATCH',
				body: JSON.stringify(payload),
			});
			setSuccessMessage(action === 'approve' ? 'Заявка артиста подтверждена' : 'Заявка артиста отклонена');
			setArtistApplications((prev) => prev.filter((item) => item.id !== application.id));
			await Promise.all([loadOptions(adminToken), loadArtistApplications(adminToken)]);
		} catch (error) {
			setPageError(error.message || 'Не удалось обработать заявку артиста');
		} finally {
			setReviewingApplicationId(null);
		}
	};

	const setUploadValue = (key, value) => {
		setUploadForm((prev) => ({ ...prev, [key]: value }));
	};

	const setAlbumUploadValue = (key, value) => {
		setAlbumUploadForm((prev) => ({ ...prev, [key]: value }));
	};

	const setEditValue = (key, value) => {
		setEditForm((prev) => ({ ...prev, [key]: value }));
	};

	const handleUploadArtistChange = (value) => {
		setUploadForm((prev) => ({ ...prev, artistName: value, albumTitle: '' }));
	};

	const handleUploadAlbumChange = (value) => {
		const album = catalogOptions.albums.find((item) => normalize(item.title) === normalize(value)
			&& (!selectedUploadArtist || item.artistId === selectedUploadArtist.id));
		setUploadForm((prev) => ({
			...prev,
			albumTitle: value,
			year: album?.year ?? prev.year,
			gradient: album?.gradient ?? prev.gradient,
		}));
	};

	const handleUploadGenreChange = (value) => {
		const genre = matchByName(catalogOptions.genres, 'name', value);
		setUploadForm((prev) => ({
			...prev,
			genreName: value,
			gradient: genre?.gradient ?? prev.gradient,
		}));
	};

	const handleAlbumUploadArtistChange = (value) => {
		setAlbumUploadForm((prev) => ({ ...prev, artistName: value, albumTitle: '' }));
	};

	const handleAlbumUploadAlbumChange = (value) => {
		const album = catalogOptions.albums.find((item) => normalize(item.title) === normalize(value)
			&& (!selectedAlbumUploadArtist || item.artistId === selectedAlbumUploadArtist.id));
		setAlbumUploadForm((prev) => ({
			...prev,
			albumTitle: value,
			year: album?.year ?? prev.year,
			gradient: album?.gradient ?? prev.gradient,
		}));
	};

	const handleAlbumUploadGenreChange = (value) => {
		const genre = matchByName(catalogOptions.genres, 'name', value);
		setAlbumUploadForm((prev) => ({
			...prev,
			genreName: value,
			gradient: genre?.gradient ?? prev.gradient,
		}));
	};

	const handleAlbumUploadAudioFilesChange = (fileList) => {
		const nextAudioFiles = Array.from(fileList ?? []);
		setAlbumUploadForm((prev) => ({ ...prev, audioFiles: nextAudioFiles }));
		setAlbumUploadTracks((prevTracks) => buildAlbumTrackDrafts(nextAudioFiles, albumUploadForm.trackCoverFiles, prevTracks));
	};

	const handleAlbumUploadTrackCoverFilesChange = (fileList) => {
		const nextTrackCoverFiles = Array.from(fileList ?? []);
		setAlbumUploadForm((prev) => ({ ...prev, trackCoverFiles: nextTrackCoverFiles }));
		setAlbumUploadTracks((prevTracks) => buildAlbumTrackDrafts(albumUploadForm.audioFiles, nextTrackCoverFiles, prevTracks));
	};

	const handleAlbumTrackDraftChange = (index, key, value) => {
		setAlbumUploadTracks((prevTracks) => prevTracks.map((track, trackIndex) => (
			trackIndex === index ? { ...track, [key]: value } : track
		)));
	};

	const handleEditArtistChange = (value) => {
		setEditForm((prev) => ({ ...prev, artistName: value, albumTitle: '' }));
	};

	const handleEditAlbumChange = (value) => {
		const album = catalogOptions.albums.find((item) => normalize(item.title) === normalize(value)
			&& (!selectedEditArtist || item.artistId === selectedEditArtist.id));
		setEditForm((prev) => ({
			...prev,
			albumTitle: value,
			year: album?.year ?? prev.year,
			gradient: album?.gradient ?? prev.gradient,
		}));
	};

	const handleEditGenreChange = (value) => {
		const genre = matchByName(catalogOptions.genres, 'name', value);
		setEditForm((prev) => ({
			...prev,
			genreName: value,
			gradient: genre?.gradient ?? prev.gradient,
		}));
	};

	const handleUpload = async (event) => {
		event.preventDefault();
		if (!uploadForm.audioFile) return;

		setIsUploading(true);
		setPageError('');

		const formData = new FormData();
		formData.append('title', uploadForm.title.trim());
		formData.append('artist_name', uploadForm.artistName.trim());
		formData.append('album_title', uploadForm.albumTitle.trim());
		formData.append('genre_name', uploadForm.genreName.trim());
		formData.append('year', String(uploadForm.year));
		formData.append('gradient', String(uploadForm.gradient));
		formData.append('track_number', String(uploadForm.trackNumber));
		formData.append('audio_file', uploadForm.audioFile);
		if (uploadForm.coverFile) {
			formData.append('cover_file', uploadForm.coverFile);
		}

		try {
			await apiRequest('/admin/upload-track', adminToken, { method: 'POST', body: formData });
			setUploadForm(emptyUploadForm);
			setPage(0);
			await refreshAdminData(0);
			setSuccessMessage('Трек загружен и появился в каталоге.');
		} catch (error) {
			setPageError(error.message || 'Не удалось загрузить трек');
		} finally {
			setIsUploading(false);
		}
	};

	const handleAlbumUpload = async (event) => {
		event.preventDefault();
		if (!albumUploadForm.audioFiles.length || !albumUploadForm.albumCoverFile) return;

		setIsUploadingAlbum(true);
		setPageError('');

		const manifestTracks = albumUploadTracks.map((track) => ({
			clientFileName: track.clientFileName,
			title: track.title.trim(),
			trackNumber: Number(track.trackNumber),
		}));
		const matchedCoverStems = new Set(albumUploadTracks
			.filter((track) => track.coverFileName)
			.map((track) => getFileStem(track.clientFileName)));

		const formData = new FormData();
		formData.append('artist_name', albumUploadForm.artistName.trim());
		formData.append('album_title', albumUploadForm.albumTitle.trim());
		formData.append('genre_name', albumUploadForm.genreName.trim());
		formData.append('year', String(albumUploadForm.year));
		formData.append('gradient', String(albumUploadForm.gradient));
		formData.append('manifest', JSON.stringify({ tracks: manifestTracks }));
		formData.append('album_cover_file', albumUploadForm.albumCoverFile);
		albumUploadForm.audioFiles.forEach((file) => {
			formData.append('audio_files', file);
		});
		albumUploadForm.trackCoverFiles
			.filter((file) => matchedCoverStems.has(getFileStem(file.name)))
			.forEach((file) => {
				formData.append('track_cover_files', file);
			});

		try {
			await apiRequest('/admin/upload-album', adminToken, { method: 'POST', body: formData });
			setAlbumUploadForm(emptyAlbumUploadForm);
			setAlbumUploadTracks([]);
			setPage(0);
			await refreshAdminData(0);
			setSuccessMessage('Альбом загружен в каталог целиком.');
		} catch (error) {
			setPageError(error.message || 'Не удалось загрузить альбом');
		} finally {
			setIsUploadingAlbum(false);
		}
	};

	const handleEditStart = (track) => {
		setEditingTrack(track);
		setEditForm(buildTrackPayload(track));
	};

	const handleEditSave = async (event) => {
		event.preventDefault();
		if (!editingTrack || !editForm) return;

		setIsSavingTrack(true);
		setPageError('');

		try {
			await apiRequest(`/admin/tracks/${editingTrack.id}`, adminToken, {
				method: 'PATCH',
				body: JSON.stringify({
					...editForm,
					title: editForm.title.trim(),
					artistName: editForm.artistName.trim(),
					albumTitle: editForm.albumTitle.trim(),
					genreName: editForm.genreName.trim(),
				}),
			});
			setEditingTrack(null);
			setEditForm(null);
			await refreshAdminData();
			setSuccessMessage('Метаданные трека обновлены.');
		} catch (error) {
			setPageError(error.message || 'Не удалось обновить трек');
		} finally {
			setIsSavingTrack(false);
		}
	};

	const handleDeleteTrack = async (track) => {
		if (!window.confirm(`Удалить трек «${track.title}»? Если он был последним, пустые сущности тоже будут убраны.`)) return;

		setPageError('');

		try {
			await apiRequest(`/admin/tracks/${track.id}`, adminToken, { method: 'DELETE' });
			const nextPage = page > 0 && tracks.length === 1 ? page - 1 : page;
			setPage(nextPage);
			await refreshAdminData(nextPage);
			setSuccessMessage('Трек удалён из каталога.');
		} catch (error) {
			setPageError(error.message || 'Не удалось удалить трек');
		}
	};

	const handleArtistEditStart = (artist) => {
		setEditingArtist(artist);
		setArtistForm({
			name: artist.name,
			gradient: artist.gradient,
			followersCount: artist.followersCount,
			bio: artist.bio || '',
		});
	};

	const handleArtistSave = async (event) => {
		event.preventDefault();
		if (!editingArtist || !artistForm) return;

		setIsSavingArtist(true);
		setPageError('');
		try {
			await apiRequest(`/admin/artists/${editingArtist.id}`, adminToken, {
				method: 'PATCH',
				body: JSON.stringify({
					...artistForm,
					name: artistForm.name.trim(),
					bio: artistForm.bio.trim() || null,
				}),
			});
			setEditingArtist(null);
			setArtistForm(null);
			await refreshAdminData();
			setSuccessMessage('Карточка артиста обновлена.');
		} catch (error) {
			setPageError(error.message || 'Не удалось обновить артиста');
		} finally {
			setIsSavingArtist(false);
		}
	};

	const handleDeleteArtist = async (artist) => {
		if (!window.confirm(`Удалить артиста «${artist.name}»? Это сработает только если у него нет альбомов и треков.`)) return;
		setPageError('');
		try {
			await apiRequest(`/admin/artists/${artist.id}`, adminToken, { method: 'DELETE' });
			await refreshAdminData();
			setSuccessMessage('Пустой артист удалён из справочника.');
		} catch (error) {
			setPageError(error.message || 'Не удалось удалить артиста');
		}
	};

	const handleAlbumEditStart = (album) => {
		setEditingAlbum(album);
		setAlbumForm({
			title: album.title,
			artistId: String(album.artistId),
			artistName: album.artistName,
			year: album.year,
			gradient: album.gradient,
		});
	};

	const handleAlbumSave = async (event) => {
		event.preventDefault();
		if (!editingAlbum || !albumForm) return;

		setIsSavingAlbum(true);
		setPageError('');
		try {
			const selectedArtist = findArtistByName(catalogOptions.artists, albumForm.artistName);
			if (!selectedArtist) {
				throw new Error('Выбери артиста из существующего каталога.');
			}
			await apiRequest(`/admin/albums/${editingAlbum.id}`, adminToken, {
				method: 'PATCH',
				body: JSON.stringify({
					...albumForm,
					title: albumForm.title.trim(),
					artistId: selectedArtist.id,
				}),
			});
			setEditingAlbum(null);
			setAlbumForm(null);
			await refreshAdminData();
			setSuccessMessage('Альбом обновлён.');
		} catch (error) {
			setPageError(error.message || 'Не удалось обновить альбом');
		} finally {
			setIsSavingAlbum(false);
		}
	};

	const handleDeleteAlbum = async (album) => {
		if (!window.confirm(`Удалить альбом «${album.title}»? Это возможно только если в нём больше нет треков.`)) return;
		setPageError('');
		try {
			await apiRequest(`/admin/albums/${album.id}`, adminToken, { method: 'DELETE' });
			await refreshAdminData();
			setSuccessMessage('Пустой альбом удалён из справочника.');
		} catch (error) {
			setPageError(error.message || 'Не удалось удалить альбом');
		}
	};

	const handleGenreEditStart = (genre) => {
		setEditingGenre(genre);
		setGenreForm({
			name: genre.name,
			gradient: genre.gradient,
		});
	};

	const handleGenreSave = async (event) => {
		event.preventDefault();
		if (!editingGenre || !genreForm) return;

		setIsSavingGenre(true);
		setPageError('');
		try {
			await apiRequest(`/admin/genres/${editingGenre.id}`, adminToken, {
				method: 'PATCH',
				body: JSON.stringify({
					...genreForm,
					name: genreForm.name.trim(),
				}),
			});
			setEditingGenre(null);
			setGenreForm(null);
			await refreshAdminData();
			setSuccessMessage('Жанр обновлён.');
		} catch (error) {
			setPageError(error.message || 'Не удалось обновить жанр');
		} finally {
			setIsSavingGenre(false);
		}
	};

	const handleDeleteGenre = async (genre) => {
		if (!window.confirm(`Удалить жанр «${genre.name}»? Это возможно только если в нём больше нет треков.`)) return;
		setPageError('');
		try {
			await apiRequest(`/admin/genres/${genre.id}`, adminToken, { method: 'DELETE' });
			await refreshAdminData();
			setSuccessMessage('Пустой жанр удалён из справочника.');
		} catch (error) {
			setPageError(error.message || 'Не удалось удалить жанр');
		}
	};

	if (!adminToken) {
		return (
			<div className="login-shell">
				<div className="login-card">
					<span className="eyebrow">BeatQuest Admin</span>
					<h1>Админ-панель для управления музыкальным каталогом</h1>
					<p>
						Панель подключается к `music-service` через gateway, использует защищённые `/admin/*`
						endpoint'ы и даёт быстрый доступ к трекам, артистам, альбомам и жанрам.
					</p>
					<form className="token-form" onSubmit={handleTokenSubmit}>
						<Field label="Admin token" hint="По умолчанию значение берётся из `MUSIC_ADMIN_TOKEN` в `.env`.">
							<input
								className="text-input"
								type="password"
								value={tokenDraft}
								onChange={(event) => setTokenDraft(event.target.value)}
								placeholder="Введите admin token"
								autoComplete="current-password"
								autoFocus
							/>
						</Field>
						{tokenError ? <div className="inline-error">{tokenError}</div> : null}
						<button className="primary-btn wide" disabled={!tokenDraft || isAuthenticating}>
							{isAuthenticating ? 'Проверяем доступ...' : 'Войти в админ-панель'}
						</button>
					</form>
				</div>
			</div>
		);
	}

	return (
		<div className="admin-shell">
			<header className="admin-topbar">
				<div className="topbar-brand">
					<span className="eyebrow">BeatQuest Admin</span>
					<h1>Каталог музыки</h1>
				</div>
				<div className="topbar-actions">
					<a className="ghost-btn link-btn" href="/" target="_blank" rel="noreferrer">Открыть пользовательский frontend</a>
					<button className="ghost-btn" type="button" onClick={handleLogout}>Выйти</button>
				</div>
			</header>

			{pageError ? <div className="banner error">{pageError}</div> : null}
			{successMessage ? <div className="banner success">{successMessage}</div> : null}

			<section className="stats-grid">
				<StatCard label="Треков" value={overview?.trackCount ?? '—'} accent="linear-gradient(135deg, #ff7b54, #ffb86b)" />
				<StatCard label="Альбомов" value={overview?.albumCount ?? '—'} accent="linear-gradient(135deg, #ff6b6b, #feca57)" />
				<StatCard label="Артистов" value={overview?.artistCount ?? '—'} accent="linear-gradient(135deg, #1dd1a1, #48dbfb)" />
				<StatCard label="Жанров" value={overview?.genreCount ?? '—'} accent="linear-gradient(135deg, #54a0ff, #9c88ff)" />
			</section>

			<section className="panel artist-applications-panel">
				<div className="panel-heading compact">
					<div>
						<span className="panel-kicker">Права артистов</span>
						<h2>Заявки артистов</h2>
					</div>
					<span className="soft-chip">{artistApplications.length} на проверке</span>
				</div>
				<div className="artist-application-list">
					{artistApplications.length ? artistApplications.map((application) => (
						<article className="artist-application-card" key={application.id}>
							<div className="directory-copy">
								<strong>{application.artistName}</strong>
								<span>User #{application.userId} · {new Date(application.createdAt).toLocaleString('ru-RU')}</span>
								<p>После подтверждения пользователь сможет публиковать релизы от имени этого артиста.</p>
							</div>
							<div className="artist-application-actions">
								<select
									className="text-input"
									value={applicationArtistLinks[application.id] ?? ''}
									onChange={(event) => setApplicationArtistLinks((prev) => ({ ...prev, [application.id]: event.target.value }))}
								>
									<option value="">Создать артиста: {application.artistName}</option>
									{catalogOptions.artists.map((artist) => (
										<option key={artist.id} value={artist.id}>Связать с {artist.name}</option>
									))}
								</select>
								<div className="form-actions inline">
									<button
										className="primary-btn"
										type="button"
										disabled={reviewingApplicationId === application.id}
										onClick={() => handleReviewArtistApplication(application, 'approve')}
									>
										Подтвердить
									</button>
									<button
										className="danger-btn"
										type="button"
										disabled={reviewingApplicationId === application.id}
										onClick={() => handleReviewArtistApplication(application, 'reject')}
									>
										Отклонить
									</button>
								</div>
							</div>
						</article>
					)) : (
						<p className="muted-copy">Новых заявок пока нет.</p>
					)}
				</div>
			</section>

			<section className="upload-grid">
				<section className="panel upload-panel album-import-panel" id="album-import">
					<div className="panel-heading">
						<div>
							<span className="panel-kicker">Пакетный импорт</span>
							<h2>Загрузить альбом</h2>
						</div>
						<span className="panel-badge">Одна обложка альбома + личные обложки треков</span>
					</div>

					<form className="form-grid" onSubmit={handleAlbumUpload}>
						<SearchableSelectField
							label="Артист"
							value={albumUploadForm.artistName}
							onChange={handleAlbumUploadArtistChange}
							placeholder="Начни вводить имя артиста"
							hint="Можно переиспользовать артиста из каталога или создать нового."
							options={artistDatalistOptions}
							required
						/>
						<SearchableSelectField
							label="Альбом"
							value={albumUploadForm.albumTitle}
							onChange={handleAlbumUploadAlbumChange}
							placeholder={selectedAlbumUploadArtist ? `Альбомы ${selectedAlbumUploadArtist.name}` : 'Название альбома'}
							hint="Если альбом уже есть, год и градиент можно подтянуть автоматически."
							options={batchAlbumOptions}
							required
						/>
						<SearchableSelectField
							label="Жанр"
							value={albumUploadForm.genreName}
							onChange={handleAlbumUploadGenreChange}
							placeholder="Например, Electronic"
							hint="Цветовую схему можно подтянуть из выбранного жанра."
							options={genreDatalistOptions}
							required
						/>
						<Field label="Год альбома">
							<input className="text-input" type="number" min="1900" max="2100" value={albumUploadForm.year} onChange={(e) => setAlbumUploadValue('year', Number(e.target.value))} required />
						</Field>
						<Field label="Градиент">
							<input className="text-input" type="number" min="0" max="11" value={albumUploadForm.gradient} onChange={(e) => setAlbumUploadValue('gradient', Number(e.target.value))} required />
						</Field>
						<Field label="Обложка альбома" hint="Обязательна и станет fallback для треков без личной картинки.">
							<input className="file-input" type="file" accept="image/*" onChange={(e) => setAlbumUploadValue('albumCoverFile', e.target.files?.[0] ?? null)} required />
						</Field>
						<Field label="Аудиофайлы" hint="Можно выбрать сразу целый релиз; названия и номера подтянутся из имён файлов.">
							<input className="file-input" type="file" accept="audio/*" multiple onChange={(e) => handleAlbumUploadAudioFilesChange(e.target.files)} required />
						</Field>
						<Field label="Обложки треков" hint="Связываются с треками по одинаковому имени файла без расширения.">
							<input className="file-input" type="file" accept="image/*" multiple onChange={(e) => handleAlbumUploadTrackCoverFilesChange(e.target.files)} />
						</Field>

						<SelectionSummary artist={selectedAlbumUploadArtist} album={selectedAlbumUploadAlbum} genre={selectedAlbumUploadGenre} />

						<div className="album-track-list">
							<div className="album-track-list-header">
								<strong>Треки для импорта</strong>
								<span className="soft-chip">{albumUploadTracks.length || 0} файлов</span>
							</div>
							{albumUploadTracks.length ? albumUploadTracks.map((track, index) => (
								<AlbumImportTrackRow
									key={track.clientFileName}
									track={track}
									onChange={(key, value) => handleAlbumTrackDraftChange(index, key, value)}
								/>
							)) : <p className="muted-copy">Выбери аудиофайлы, и админка сразу соберёт список треков.</p>}
						</div>

						<button className="primary-btn wide" disabled={isUploadingAlbum || !albumUploadForm.audioFiles.length || !albumUploadForm.albumCoverFile}>
							{isUploadingAlbum ? 'Загружаем альбом...' : 'Импортировать альбом'}
						</button>
					</form>
				</section>

				<section className="panel upload-panel">
						<div className="panel-heading">
							<div>
								<span className="panel-kicker">Новая поставка</span>
								<h2>Загрузить трек</h2>
							</div>
							<span className="panel-badge">Подсказки по каталогу в реальном времени</span>
						</div>

						<form className="form-grid" onSubmit={handleUpload}>
							<Field label="Название трека" hint="Backend не даст создать дубликат у того же артиста.">
								<input className="text-input" value={uploadForm.title} onChange={(e) => setUploadValue('title', e.target.value)} required />
							</Field>
							<SearchableSelectField
								label="Артист"
								value={uploadForm.artistName}
								onChange={handleUploadArtistChange}
								placeholder="Начни вводить имя артиста"
								hint="Можно выбрать существующего артиста или создать нового."
								options={artistDatalistOptions}
								required
							/>
							<SearchableSelectField
								label="Альбом"
								value={uploadForm.albumTitle}
								onChange={handleUploadAlbumChange}
								placeholder={selectedUploadArtist ? `Альбомы ${selectedUploadArtist.name}` : 'Начни вводить название альбома'}
								hint="Список альбомов подстраивается под выбранного артиста."
								options={uploadAlbumOptions}
								required
							/>
							<SearchableSelectField
								label="Жанр"
								value={uploadForm.genreName}
								onChange={handleUploadGenreChange}
								placeholder="Например, Synthwave"
								hint="Можно выбрать из существующих жанров или создать новый."
								options={genreDatalistOptions}
								required
							/>
							<Field label="Год альбома">
								<input className="text-input" type="number" min="1900" max="2100" value={uploadForm.year} onChange={(e) => setUploadValue('year', Number(e.target.value))} required />
							</Field>
							<Field label="Градиент">
								<input className="text-input" type="number" min="0" max="11" value={uploadForm.gradient} onChange={(e) => setUploadValue('gradient', Number(e.target.value))} required />
							</Field>
							<Field label="Номер трека">
								<input className="text-input" type="number" min="1" max="999" value={uploadForm.trackNumber} onChange={(e) => setUploadValue('trackNumber', Number(e.target.value))} required />
							</Field>
							<Field label="Аудиофайл" hint="Длительность определяется на backend автоматически.">
								<input className="file-input" type="file" accept="audio/*" onChange={(e) => setUploadValue('audioFile', e.target.files?.[0] ?? null)} required />
							</Field>
							<Field label="Обложка">
								<input className="file-input" type="file" accept="image/*" onChange={(e) => setUploadValue('coverFile', e.target.files?.[0] ?? null)} />
							</Field>

							<SelectionSummary artist={selectedUploadArtist} album={selectedUploadAlbum} genre={selectedUploadGenre} />

							<button className="primary-btn wide" disabled={isUploading || !uploadForm.audioFile}>
								{isUploading ? 'Загружаем трек...' : 'Опубликовать в каталог'}
							</button>
						</form>
					</section>
			</section>

			<section className="panel side-panel recent-panel">
					<div className="panel-heading compact">
						<div>
							<span className="panel-kicker">Быстрый доступ</span>
							<h2>Последние добавления</h2>
						</div>
						{isBootstrapping ? <span className="soft-chip">Загружаем...</span> : null}
					</div>
					<div className="recent-list">
						{recentTracks.map((track) => (
							<button key={track.id} className="recent-item" type="button" onClick={() => handleEditStart(track)}>
								{track.coverUrl ? (
									<img src={track.coverUrl} alt="" />
								) : (
									<div className="track-cover fallback">{track.title.slice(0, 1)}</div>
								)}
								<div>
									<strong>{track.title}</strong>
									<span>{track.artist} · {track.album}</span>
								</div>
							</button>
						))}
						{!recentTracks.length && <p className="muted-copy">После загрузки свежие треки появятся здесь.</p>}
					</div>
				</section>

			<section className="panel catalog-panel">
				<div className="panel-heading">
					<div>
						<span className="panel-kicker">Контроль каталога</span>
						<h2>{catalogTitle}</h2>
					</div>
					<div className="toolbar-actions">
						<span className="soft-chip">Страница {currentPage} из {totalPages}</span>
						<span className="soft-chip">{tracks.length} на экране</span>
					</div>
				</div>

				<div className="filters-grid">
					<Field label="Поиск">
						<input
							className="search-input"
							placeholder="Трек, артист, альбом, жанр..."
							value={filterDrafts.search}
							onChange={(event) => updateFilterDraft('search', event.target.value)}
						/>
					</Field>
					<SearchableSelectField
						label="Артист"
						value={filterDrafts.artistName}
						onChange={(value) => updateFilterDraft('artistName', value)}
						placeholder="Начни вводить артиста"
						hint="Поиск по артистам из каталога."
						options={artistDatalistOptions}
						emptyMessage="Совпадающих артистов не найдено."
					/>
					<SearchableSelectField
						label="Альбом"
						value={filterDrafts.albumTitle}
						onChange={(value) => updateFilterDraft('albumTitle', value)}
						placeholder={selectedFilterArtist ? `Альбомы ${selectedFilterArtist.name}` : 'Начни вводить альбом'}
						hint="Если артист уже выбран, список альбомов сужается."
						options={filterAlbumDatalistOptions}
						emptyMessage="Совпадающих альбомов не найдено."
					/>
					<SearchableSelectField
						label="Жанр"
						value={filterDrafts.genre}
						onChange={(value) => updateFilterDraft('genre', value)}
						placeholder="Начни вводить жанр"
						hint="Поиск по названию жанра."
						options={genreDatalistOptions}
						emptyMessage="Совпадающих жанров не найдено."
					/>
					<SearchableSelectField
						label="Год"
						value={filterDrafts.year}
						onChange={(value) => updateFilterDraft('year', value)}
						placeholder="Например, 2026"
						hint="Поиск по годам релиза."
						options={yearDatalistOptions}
						emptyMessage="Совпадающих лет не найдено."
					/>
					<Field label="Действие" hint="Быстро очистить все выбранные фильтры.">
						<div className="filter-actions">
							<button className="ghost-btn filter-reset-btn" type="button" onClick={clearFilters}>Сбросить фильтры</button>
						</div>
					</Field>
				</div>

				<div className="catalog-list">
					{isTrackListLoading && !tracks.length ? <p className="muted-copy">Подгружаем каталог...</p> : null}
					{!tracks.length && !isTrackListLoading ? <p className="muted-copy">По текущему фильтру ничего не найдено.</p> : null}
					{tracks.map((track) => (
						<TrackCard key={track.id} track={track} onEdit={handleEditStart} onDelete={handleDeleteTrack} />
					))}
				</div>

				<div className="pagination-bar">
					<button className="ghost-btn" type="button" disabled={page === 0 || isTrackListFetching} onClick={() => setPage((prev) => Math.max(0, prev - 1))}>
						Назад
					</button>
					<span className="pagination-copy">
						{tracksState.total ? `Показаны ${tracksState.offset + 1}-${tracksState.offset + tracks.length} из ${tracksState.total}` : 'Нет результатов'}
					</span>
					<button
						className="ghost-btn"
						type="button"
						disabled={currentPage >= totalPages || isTrackListFetching}
						onClick={() => setPage((prev) => prev + 1)}
					>
						Вперёд
					</button>
				</div>
			</section>

			<section className="management-grid">
				<section className="panel management-panel">
					<div className="panel-heading compact">
						<div>
							<span className="panel-kicker">Справочник</span>
							<h2>Артисты</h2>
						</div>
						<span className="soft-chip">{catalogOptions.artists.length}</span>
					</div>
					<div className="directory-list">
						{catalogOptions.artists.map((artist) => (
							<DirectoryCard
								key={artist.id}
								title={artist.name}
								subtitle={`${artist.followersCount} подписчиков`}
								description={artist.bio || 'Био не заполнено.'}
								coverUrl={artist.coverUrl}
								badges={[`${artist.albumCount} альбомов`, `${artist.trackCount} треков`]}
								onEdit={() => handleArtistEditStart(artist)}
								onDelete={() => handleDeleteArtist(artist)}
								deleteDisabled={artist.albumCount > 0 || artist.trackCount > 0}
							/>
						))}
					</div>
				</section>

				<section className="panel management-panel">
					<div className="panel-heading compact">
						<div>
							<span className="panel-kicker">Справочник</span>
							<h2>Альбомы</h2>
						</div>
						<span className="soft-chip">{catalogOptions.albums.length}</span>
					</div>
					<div className="directory-list">
						{catalogOptions.albums.map((album) => (
							<DirectoryCard
								key={album.id}
								title={album.title}
								subtitle={`${album.artistName} · ${album.year}`}
								description={album.trackCount ? 'Можно менять название, год, артиста и визуальный стиль.' : 'Пустой альбом можно удалить прямо из панели.'}
								coverUrl={album.coverUrl}
								badges={[`${album.trackCount} треков`]}
								onEdit={() => handleAlbumEditStart(album)}
								onDelete={() => handleDeleteAlbum(album)}
								deleteDisabled={album.trackCount > 0}
							/>
						))}
					</div>
				</section>

				<section className="panel management-panel">
					<div className="panel-heading compact">
						<div>
							<span className="panel-kicker">Справочник</span>
							<h2>Жанры</h2>
						</div>
						<span className="soft-chip">{catalogOptions.genres.length}</span>
					</div>
					<div className="directory-list">
						{catalogOptions.genres.map((genre) => (
							<DirectoryCard
								key={genre.id}
								title={genre.name}
								subtitle={`Градиент ${genre.gradient}`}
								description={genre.trackCount ? 'Жанр уже используется в каталоге.' : 'Пустой жанр можно безопасно удалить.'}
								coverUrl={null}
								badges={[`${genre.trackCount} треков`]}
								onEdit={() => handleGenreEditStart(genre)}
								onDelete={() => handleDeleteGenre(genre)}
								deleteDisabled={genre.trackCount > 0}
							/>
						))}
					</div>
				</section>
			</section>

			{editingTrack && editForm ? (
				<ModalShell title={editingTrack.title} kicker="Редактирование трека" onClose={() => { setEditingTrack(null); setEditForm(null); }}>
					<form className="form-grid" onSubmit={handleEditSave}>
						<Field label="Название трека">
							<input className="text-input" value={editForm.title} onChange={(e) => setEditValue('title', e.target.value)} required />
						</Field>
						<SearchableSelectField
							label="Артист"
							value={editForm.artistName}
							onChange={handleEditArtistChange}
							placeholder="Выбери артиста"
							hint="Можно выбрать другого существующего артиста или создать нового."
							options={artistDatalistOptions}
							required
						/>
						<SearchableSelectField
							label="Альбом"
							value={editForm.albumTitle}
							onChange={handleEditAlbumChange}
							placeholder="Выбери альбом"
							hint="Список фильтруется по выбранному артисту."
							options={editAlbumOptions}
							required
						/>
						<SearchableSelectField
							label="Жанр"
							value={editForm.genreName}
							onChange={handleEditGenreChange}
							placeholder="Выбери жанр"
							hint="Можно выбрать существующий жанр или ввести новый."
							options={genreDatalistOptions}
							required
						/>
						<Field label="Год альбома">
							<input className="text-input" type="number" min="1900" max="2100" value={editForm.year} onChange={(e) => setEditValue('year', Number(e.target.value))} required />
						</Field>
						<Field label="Градиент">
							<input className="text-input" type="number" min="0" max="11" value={editForm.gradient} onChange={(e) => setEditValue('gradient', Number(e.target.value))} required />
						</Field>
						<Field label="Номер трека">
							<input className="text-input" type="number" min="1" max="999" value={editForm.trackNumber} onChange={(e) => setEditValue('trackNumber', Number(e.target.value))} required />
						</Field>

						<SelectionSummary artist={selectedEditArtist} album={selectedEditAlbum} genre={selectedEditGenre} />

						<div className="form-actions">
							<button className="ghost-btn" type="button" onClick={() => { setEditingTrack(null); setEditForm(null); }}>
								Отмена
							</button>
							<button className="primary-btn" disabled={isSavingTrack}>
								{isSavingTrack ? 'Сохраняем изменения...' : 'Сохранить изменения'}
							</button>
						</div>
					</form>
				</ModalShell>
			) : null}

			{editingArtist && artistForm ? (
				<ModalShell title={editingArtist.name} kicker="Редактирование артиста" onClose={() => { setEditingArtist(null); setArtistForm(null); }}>
					<form className="form-grid" onSubmit={handleArtistSave}>
						<Field label="Имя артиста">
							<input className="text-input" value={artistForm.name} onChange={(e) => setArtistForm((prev) => ({ ...prev, name: e.target.value }))} required />
						</Field>
						<Field label="Градиент">
							<input className="text-input" type="number" min="0" max="11" value={artistForm.gradient} onChange={(e) => setArtistForm((prev) => ({ ...prev, gradient: Number(e.target.value) }))} required />
						</Field>
						<Field label="Био" hint="Если оставить пустым, поле будет очищено.">
							<textarea className="text-area" rows="5" value={artistForm.bio} onChange={(e) => setArtistForm((prev) => ({ ...prev, bio: e.target.value }))} />
						</Field>
						<div className="form-actions">
							<button className="ghost-btn" type="button" onClick={() => { setEditingArtist(null); setArtistForm(null); }}>
								Отмена
							</button>
							<button className="primary-btn" disabled={isSavingArtist}>
								{isSavingArtist ? 'Сохраняем...' : 'Сохранить артиста'}
							</button>
						</div>
					</form>
				</ModalShell>
			) : null}

			{editingAlbum && albumForm ? (
				<ModalShell title={editingAlbum.title} kicker="Редактирование альбома" onClose={() => { setEditingAlbum(null); setAlbumForm(null); }}>
					<form className="form-grid" onSubmit={handleAlbumSave}>
						<Field label="Название альбома">
							<input className="text-input" value={albumForm.title} onChange={(e) => setAlbumForm((prev) => ({ ...prev, title: e.target.value }))} required />
						</Field>
						<SearchableSelectField
							label="Артист"
							value={albumForm.artistName}
							onChange={(value) => setAlbumForm((prev) => ({ ...prev, artistName: value }))}
							placeholder="Выбери артиста"
							hint="Для переноса альбома выбери артиста из существующего каталога."
							options={albumArtistSelectOptions}
							required
							allowCustom={false}
							emptyMessage="Такого артиста нет в каталоге."
						/>
						<Field label="Год">
							<input className="text-input" type="number" min="1900" max="2100" value={albumForm.year} onChange={(e) => setAlbumForm((prev) => ({ ...prev, year: Number(e.target.value) }))} required />
						</Field>
						<Field label="Градиент">
							<input className="text-input" type="number" min="0" max="11" value={albumForm.gradient} onChange={(e) => setAlbumForm((prev) => ({ ...prev, gradient: Number(e.target.value) }))} required />
						</Field>
						<div className="form-actions">
							<button className="ghost-btn" type="button" onClick={() => { setEditingAlbum(null); setAlbumForm(null); }}>
								Отмена
							</button>
							<button className="primary-btn" disabled={isSavingAlbum}>
								{isSavingAlbum ? 'Сохраняем...' : 'Сохранить альбом'}
							</button>
						</div>
					</form>
				</ModalShell>
			) : null}

			{editingGenre && genreForm ? (
				<ModalShell title={editingGenre.name} kicker="Редактирование жанра" onClose={() => { setEditingGenre(null); setGenreForm(null); }}>
					<form className="form-grid" onSubmit={handleGenreSave}>
						<Field label="Название жанра">
							<input className="text-input" value={genreForm.name} onChange={(e) => setGenreForm((prev) => ({ ...prev, name: e.target.value }))} required />
						</Field>
						<Field label="Градиент">
							<input className="text-input" type="number" min="0" max="11" value={genreForm.gradient} onChange={(e) => setGenreForm((prev) => ({ ...prev, gradient: Number(e.target.value) }))} required />
						</Field>
						<div className="form-actions">
							<button className="ghost-btn" type="button" onClick={() => { setEditingGenre(null); setGenreForm(null); }}>
								Отмена
							</button>
							<button className="primary-btn" disabled={isSavingGenre}>
								{isSavingGenre ? 'Сохраняем...' : 'Сохранить жанр'}
							</button>
						</div>
					</form>
				</ModalShell>
			) : null}
		</div>
	);
}
