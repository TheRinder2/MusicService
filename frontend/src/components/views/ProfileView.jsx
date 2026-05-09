import { useCallback, useEffect, useRef, useState } from 'react';
import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { HeartIcon, NoteIcon, SparkleIcon, ClockIcon, GridIcon, ListIcon, CheckIcon } from '../Icons';
import { formatCountRu, pluralizeRu } from '../../utils/plural';

const STATS_DEF = [
	{ label: 'Треков прослушано', value: '1 248', icon: NoteIcon },
	{ label: 'Часов музыки', value: '312', icon: ClockIcon },
	{ label: 'Любимых треков', value: null, icon: HeartIcon },
	{ label: 'Плейлистов', value: null, icon: SparkleIcon },
];

const emptyArtistTrackForm = {
	title: '',
	albumTitle: '',
	genreName: '',
	year: new Date().getFullYear(),
	gradient: 0,
	trackNumber: 1,
	audioFile: null,
	coverFile: null,
};

const emptyArtistAlbumForm = {
	albumTitle: '',
	genreName: '',
	year: new Date().getFullYear(),
	gradient: 0,
	albumCoverFile: null,
	audioFiles: [],
	trackCoverFiles: [],
};

function stripFileExtension(fileName) {
	return fileName.replace(/\.[^.]+$/, '');
}

function parseArtistAlbumTracks(audioFiles) {
	return audioFiles.map((file, index) => {
		const baseName = stripFileExtension(file.name).trim();
		const match = baseName.match(/^(\d{1,3})\s*-\s*(.+)$/);
		return {
			clientFileName: file.name,
			title: match ? match[2].trim() : baseName,
			trackNumber: match ? Number(match[1]) : index + 1,
		};
	});
}

function ArtistField({ label, children, hint }) {
	return (
		<label className="artist-field">
			<span>{label}</span>
			{children}
			{hint ? <small>{hint}</small> : null}
		</label>
	);
}

export default function ProfileView({
	currentTrack, isPlaying, onPlay, likedTracks, onToggleLike,
	playlists, onNavigate, followedArtists, onToggleFollow,
	onLogout,
	profile,
	allTracks = [],
	allArtists = [],
	recentActivity = [],
	artistApplication,
	artistProfile,
	onSubmitArtistApplication,
	onUploadArtistTrack,
	onUploadArtistAlbum,
}) {
	const [viewMode, setViewMode] = useState('grid');
	const [artistNameDraft, setArtistNameDraft] = useState('');
	const [artistTrackForm, setArtistTrackForm] = useState(emptyArtistTrackForm);
	const [artistAlbumForm, setArtistAlbumForm] = useState(emptyArtistAlbumForm);
	const [artistAlbumTracks, setArtistAlbumTracks] = useState([]);
	const [artistPortalError, setArtistPortalError] = useState('');
	const [isArtistApplicationPending, setIsArtistApplicationPending] = useState(false);
	const [isArtistTrackUploading, setIsArtistTrackUploading] = useState(false);
	const [isArtistAlbumUploading, setIsArtistAlbumUploading] = useState(false);
	const [showArtistRequestModal, setShowArtistRequestModal] = useState(false);
	const artistTrackFormRef = useRef(null);
	const artistAlbumFormRef = useRef(null);
	const artistRequestButtonRef = useRef(null);
	const likedList = allTracks.filter(t => likedTracks.has(t.id));

	// Артисты, на которых подписан пользователь
	const followedList = allArtists.filter(a => followedArtists?.has(a.id));

	const closeArtistRequestModal = useCallback(() => {
		setShowArtistRequestModal(false);
		artistRequestButtonRef.current?.focus();
	}, []);

	useEffect(() => {
		if (!showArtistRequestModal) return undefined;
		const handleKeyDown = (event) => {
			if (event.key === 'Escape') {
				closeArtistRequestModal();
			}
		};
		window.addEventListener('keydown', handleKeyDown);
		return () => window.removeEventListener('keydown', handleKeyDown);
	}, [showArtistRequestModal, closeArtistRequestModal]);

	const stats = STATS_DEF.map(s => ({
		...s,
		value: s.value ?? (
			s.label === 'Любимых треков' ? String(likedList.length)
				: String(playlists.length)
		),
	}));

	const setArtistTrackValue = (key, value) => {
		setArtistTrackForm((prev) => ({ ...prev, [key]: value }));
	};

	const setArtistAlbumValue = (key, value) => {
		setArtistAlbumForm((prev) => ({ ...prev, [key]: value }));
	};

	const handleArtistApplicationSubmit = async (event) => {
		event.preventDefault();
		const artistName = artistNameDraft.trim();
		if (!artistName || !onSubmitArtistApplication) return;
		setArtistPortalError('');
		setIsArtistApplicationPending(true);
		try {
			await onSubmitArtistApplication(artistName);
			setArtistNameDraft('');
			setShowArtistRequestModal(false);
		} catch (error) {
			setArtistPortalError(error?.message || 'Не удалось отправить заявку');
		} finally {
			setIsArtistApplicationPending(false);
		}
	};

	const handleArtistTrackSubmit = async (event) => {
		event.preventDefault();
		if (!artistTrackForm.audioFile || !onUploadArtistTrack) return;
		setArtistPortalError('');
		setIsArtistTrackUploading(true);
		const formData = new FormData();
		formData.append('title', artistTrackForm.title.trim());
		formData.append('album_title', artistTrackForm.albumTitle.trim());
		formData.append('genre_name', artistTrackForm.genreName.trim());
		formData.append('year', String(artistTrackForm.year));
		formData.append('gradient', String(artistTrackForm.gradient));
		formData.append('track_number', String(artistTrackForm.trackNumber));
		formData.append('audio_file', artistTrackForm.audioFile);
		if (artistTrackForm.coverFile) {
			formData.append('cover_file', artistTrackForm.coverFile);
		}
		try {
			await onUploadArtistTrack(formData);
			setArtistTrackForm(emptyArtistTrackForm);
			artistTrackFormRef.current?.reset();
		} catch (error) {
			setArtistPortalError(error?.message || 'Не удалось загрузить трек');
		} finally {
			setIsArtistTrackUploading(false);
		}
	};

	const handleArtistAlbumAudioChange = (fileList) => {
		const files = Array.from(fileList || []);
		setArtistAlbumValue('audioFiles', files);
		setArtistAlbumTracks(parseArtistAlbumTracks(files));
	};

	const handleArtistAlbumSubmit = async (event) => {
		event.preventDefault();
		if (!artistAlbumForm.albumCoverFile || !artistAlbumForm.audioFiles.length || !onUploadArtistAlbum) return;
		setArtistPortalError('');
		setIsArtistAlbumUploading(true);
		const formData = new FormData();
		formData.append('album_title', artistAlbumForm.albumTitle.trim());
		formData.append('genre_name', artistAlbumForm.genreName.trim());
		formData.append('year', String(artistAlbumForm.year));
		formData.append('gradient', String(artistAlbumForm.gradient));
		formData.append('manifest', JSON.stringify({ tracks: artistAlbumTracks }));
		formData.append('album_cover_file', artistAlbumForm.albumCoverFile);
		artistAlbumForm.audioFiles.forEach((file) => formData.append('audio_files', file));
		artistAlbumForm.trackCoverFiles.forEach((file) => formData.append('track_cover_files', file));
		try {
			await onUploadArtistAlbum(formData);
			setArtistAlbumForm(emptyArtistAlbumForm);
			setArtistAlbumTracks([]);
			artistAlbumFormRef.current?.reset();
		} catch (error) {
			setArtistPortalError(error?.message || 'Не удалось загрузить альбом');
		} finally {
			setIsArtistAlbumUploading(false);
		}
	};

	const artistApplicationStatusLabel = artistApplication?.status === 'approved'
		? 'Статус: подтвержден'
		: artistApplication?.status === 'rejected'
			? 'Статус: отклонен'
			: 'Статус: заявка отправлена';

	return (
		<div className="profile-view">
			{/* ── Hero ── */}
			<div className="profile-hero">
				<div className="profile-avatar-wrap">
					<div className="profile-avatar">
						<span className="profile-avatar-letter">U</span>
					</div>
					<div className="profile-avatar-badge">
						<SparkleIcon size={14} />
					</div>
				</div>
				<div className="profile-hero-info">
					<span className="profile-badge">Слушатель</span>
					<h1 className="profile-name">{profile?.displayName ?? 'User'}</h1>
					<p className="profile-username">{profile?.handle ?? '@user'} · Присоединился в {profile?.joinedYear ?? 2024}</p>
					<div className="profile-hero-stats">
						<span><b>{likedList.length}</b> {pluralizeRu(likedList.length, 'любимый', 'любимых', 'любимых')}</span>
						<span className="profile-stat-sep">·</span>
						<span><b>{playlists.length}</b> {pluralizeRu(playlists.length, 'плейлист', 'плейлиста', 'плейлистов')}</span>
						<span className="profile-stat-sep">·</span>
						<span><b>{followedList.length}</b> {pluralizeRu(followedList.length, 'подписка', 'подписки', 'подписок')}</span>
						<span className="profile-stat-sep">·</span>
						<span><b>1 248</b> прослушиваний</span>
					</div>
					<div className="profile-hero-actions">
						<button className="auth-secondary-btn profile-logout-btn" onClick={onLogout}>
							Выйти из аккаунта
						</button>
					</div>
				</div>
			</div>

			{/* ── Статистика ── */}
			<section className="home-section">
				<h3 className="section-title">Статистика</h3>
				<div className="stats-grid">
					{stats.map(({ label, value, icon: Icon }) => (
						<div key={label} className="stat-card">
							<div className="stat-icon">
								<Icon size={20} style={{ color: 'var(--accent)' }} />
							</div>
							<span className="stat-value">{value}</span>
							<span className="stat-label">{label}</span>
						</div>
					))}
				</div>
			</section>

			<section className="home-section artist-portal-section">
				<div className="section-header">
					<h3 className="section-title">Для артистов</h3>
				</div>

				<div className="artist-portal-panel">
					<div className="artist-portal-copy">
						<strong>{artistProfile ? `Кабинет ${artistProfile.artist.name}` : 'Роль артиста'}</strong>
						<p>
							{artistProfile
								? 'Вы можете публиковать треки и альбомы от имени подтвержденного артиста.'
								: 'Подайте заявку, и после подтверждения администратором у вас появится кабинет загрузки музыки.'}
						</p>
						{artistPortalError ? <p className="artist-error">{artistPortalError}</p> : null}
					</div>

					{!artistProfile && !artistApplication ? (
						<div className="artist-portal-actions">
							<button ref={artistRequestButtonRef} className="detail-play-btn" type="button" onClick={() => { setArtistPortalError(''); setShowArtistRequestModal(true); }}>
								Стать артистом
							</button>
						</div>
					) : null}

					{artistApplication ? (
						<div className={`artist-status-card ${artistApplication.status}`}>
							<span className="artist-status-card-kicker">{artistApplicationStatusLabel}</span>
							<strong>{artistApplication.artistName}</strong>
							<p>
								{artistApplication.status === 'approved'
									? 'Права подтверждены. Загрузка музыки уже доступна ниже.'
									: artistApplication.status === 'rejected'
										? (artistApplication.adminNote || 'Заявка отклонена. Если нужно, можно подать новую позже.')
										: 'Запрос отправлен администратору. После проверки статус обновится здесь.'}
							</p>
						</div>
					) : null}

					{artistProfile ? (
						<div className="artist-upload-grid">
							<form className="artist-form" ref={artistTrackFormRef} onSubmit={handleArtistTrackSubmit}>
								<h4>Загрузить трек</h4>
								<ArtistField label="Название трека">
									<input className="artist-input" value={artistTrackForm.title} onChange={(event) => setArtistTrackValue('title', event.target.value)} required />
								</ArtistField>
								<ArtistField label="Альбом">
									<input className="artist-input" value={artistTrackForm.albumTitle} onChange={(event) => setArtistTrackValue('albumTitle', event.target.value)} required />
								</ArtistField>
								<ArtistField label="Жанр">
									<input className="artist-input" value={artistTrackForm.genreName} onChange={(event) => setArtistTrackValue('genreName', event.target.value)} required />
								</ArtistField>
								<div className="artist-form-row">
									<ArtistField label="Год">
										<input className="artist-input" type="number" min="1900" max="2100" value={artistTrackForm.year} onChange={(event) => setArtistTrackValue('year', Number(event.target.value))} required />
									</ArtistField>
									<ArtistField label="Градиент">
										<input className="artist-input" type="number" min="0" max="11" value={artistTrackForm.gradient} onChange={(event) => setArtistTrackValue('gradient', Number(event.target.value))} required />
									</ArtistField>
									<ArtistField label="№">
										<input className="artist-input" type="number" min="1" max="999" value={artistTrackForm.trackNumber} onChange={(event) => setArtistTrackValue('trackNumber', Number(event.target.value))} required />
									</ArtistField>
								</div>
								<ArtistField label="Аудиофайл">
									<input className="artist-file" type="file" accept="audio/*" onChange={(event) => setArtistTrackValue('audioFile', event.target.files?.[0] ?? null)} required />
								</ArtistField>
								<ArtistField label="Обложка">
									<input className="artist-file" type="file" accept="image/*" onChange={(event) => setArtistTrackValue('coverFile', event.target.files?.[0] ?? null)} />
								</ArtistField>
								<button className="detail-play-btn" disabled={isArtistTrackUploading || !artistTrackForm.audioFile}>
									{isArtistTrackUploading ? 'Публикуем...' : 'Опубликовать трек'}
								</button>
							</form>

							<form className="artist-form" ref={artistAlbumFormRef} onSubmit={handleArtistAlbumSubmit}>
								<h4>Загрузить альбом</h4>
								<ArtistField label="Название альбома">
									<input className="artist-input" value={artistAlbumForm.albumTitle} onChange={(event) => setArtistAlbumValue('albumTitle', event.target.value)} required />
								</ArtistField>
								<ArtistField label="Жанр">
									<input className="artist-input" value={artistAlbumForm.genreName} onChange={(event) => setArtistAlbumValue('genreName', event.target.value)} required />
								</ArtistField>
								<div className="artist-form-row">
									<ArtistField label="Год">
										<input className="artist-input" type="number" min="1900" max="2100" value={artistAlbumForm.year} onChange={(event) => setArtistAlbumValue('year', Number(event.target.value))} required />
									</ArtistField>
									<ArtistField label="Градиент">
										<input className="artist-input" type="number" min="0" max="11" value={artistAlbumForm.gradient} onChange={(event) => setArtistAlbumValue('gradient', Number(event.target.value))} required />
									</ArtistField>
								</div>
								<ArtistField label="Обложка альбома">
									<input className="artist-file" type="file" accept="image/*" onChange={(event) => setArtistAlbumValue('albumCoverFile', event.target.files?.[0] ?? null)} required />
								</ArtistField>
								<ArtistField label="Аудиофайлы">
									<input className="artist-file" type="file" accept="audio/*" multiple onChange={(event) => handleArtistAlbumAudioChange(event.target.files)} required />
								</ArtistField>
								<ArtistField label="Обложки треков" hint="Необязательно, сопоставляются по имени файла.">
									<input className="artist-file" type="file" accept="image/*" multiple onChange={(event) => setArtistAlbumValue('trackCoverFiles', Array.from(event.target.files || []))} />
								</ArtistField>
								{artistAlbumTracks.length ? (
									<div className="artist-track-drafts">
										{artistAlbumTracks.map((track) => (
											<span key={track.clientFileName}>{track.trackNumber}. {track.title}</span>
										))}
									</div>
								) : null}
								<button className="detail-play-btn" disabled={isArtistAlbumUploading || !artistAlbumForm.audioFiles.length || !artistAlbumForm.albumCoverFile}>
									{isArtistAlbumUploading ? 'Публикуем...' : 'Опубликовать альбом'}
								</button>
							</form>
						</div>
					) : null}
				</div>
			</section>

			{showArtistRequestModal ? (
				<div className="modal-backdrop" onClick={closeArtistRequestModal}>
					<div
						className="artist-request-modal"
						role="dialog"
						aria-modal="true"
						aria-labelledby="artist-request-title"
						onClick={(event) => event.stopPropagation()}
					>
						<div className="section-header">
							<h3 className="section-title" id="artist-request-title">Заявка на роль артиста</h3>
						</div>
						<div className="artist-portal-copy">
							<p>1. Укажите имя сольного артиста или группы.</p>
							<p>2. Администратор проверит заявку и подтвердит права.</p>
							<p>3. После подтверждения в профиле появится кабинет для загрузки релизов.</p>
						</div>
						<form className="artist-form compact" onSubmit={handleArtistApplicationSubmit}>
							<ArtistField label="Имя артиста или группы">
								<input
									className="artist-input"
									value={artistNameDraft}
									onChange={(event) => setArtistNameDraft(event.target.value)}
									placeholder="Например, Neon Harbor"
									required
									autoFocus
								/>
							</ArtistField>
							<div className="artist-modal-actions">
								<button className="auth-secondary-btn" type="button" onClick={closeArtistRequestModal}>
									Отмена
								</button>
								<button className="detail-play-btn" disabled={isArtistApplicationPending || !artistNameDraft.trim()}>
									{isArtistApplicationPending ? 'Отправляем...' : 'Отправить заявку'}
								</button>
							</div>
						</form>
					</div>
				</div>
			) : null}

			{/* ── Подписки на артистов ── */}
			<section className="home-section">
				<h3 className="section-title">Подписки</h3>
				{followedList.length === 0 ? (
					<div className="empty-state" style={{ padding: '32px 0' }}>
						<SparkleIcon size={40} style={{ color: 'var(--text-muted)', marginBottom: 12 }} />
						<p>Вы пока ни на кого не подписаны</p>
						<p style={{ fontSize: 13, color: 'var(--text-muted)', marginTop: 6 }}>
							Найдите артиста и нажмите «Подписаться»
						</p>
					</div>
				) : (
					<div className="cards-scroll">
						{followedList.map(artist => (
							<div
								key={artist.id}
								className="artist-card"
								style={{ cursor: 'pointer', position: 'relative' }}
							>
								<div
									onClick={() => onNavigate('artist', artist)}
									style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10, width: '100%' }}
								>
									<div style={{ position: 'relative' }}>
										<AlbumArt gradientIndex={artist.gradient} size="xl" rounded imageUrl={artist.coverUrl} />
										{/* Значок «подписан» */}
										<div className="followed-check-badge">
											<CheckIcon size={12} />
										</div>
									</div>
									<span className="album-card-title">{artist.name}</span>
									<span className="album-card-artist">{formatCountRu(artist.followers, 'слушатель', 'слушателя', 'слушателей')}</span>
								</div>
								{/* Кнопка отписки */}
								<button
									className="unfollow-btn"
									onClick={() => onToggleFollow?.(artist.id)}
									title="Отписаться"
								>
									Отписаться
								</button>
							</div>
						))}
					</div>
				)}
			</section>

			{/* ── Недавняя активность ── */}
			<section className="home-section">
				<h3 className="section-title">Недавняя активность</h3>
				<div className="activity-list">
					{recentActivity.map((item, i) => (
						<div key={i} className="activity-item">
							<AlbumArt gradientIndex={item.gradient} size="sm" imageUrl={item.coverUrl} />
							<div className="activity-info">
								<span className="activity-title">{item.label}</span>
								<span className="activity-sub">{item.sub}</span>
							</div>
							<span className="activity-time">{item.time}</span>
						</div>
					))}
				</div>
			</section>

			{/* ── Мои плейлисты ── */}
			<section className="home-section">
				<h3 className="section-title">Мои плейлисты</h3>
				<div className="cards-scroll">
					{playlists.map(pl => (
						<div
							key={pl.id}
							className="album-card"
							onClick={() => onNavigate('playlist', pl)}
							style={{ cursor: 'pointer' }}
						>
							<div className="album-card-art">
								<AlbumArt gradientIndex={pl.gradient} size="2xl" imageUrl={pl.coverUrl} />
							</div>
							<span className="album-card-title">{pl.name}</span>
							<span className="album-card-artist">{formatCountRu(pl.tracks?.length ?? pl.trackCount, 'трек', 'трека', 'треков')}</span>
						</div>
					))}
				</div>
			</section>

			{/* ── Любимые треки ── */}
			<section className="home-section">
				<div className="section-header">
					<h3 className="section-title">
						<HeartIcon filled size={20} style={{ color: 'var(--accent)', verticalAlign: 'middle', marginRight: 8 }} />
						Любимые треки
					</h3>
					<div className="view-toggle">
						<button
							className={`icon-btn ${viewMode === 'grid' ? 'active' : ''}`}
							onClick={() => setViewMode('grid')}
							title="Сетка"
						>
							<GridIcon size={18} />
						</button>
						<button
							className={`icon-btn ${viewMode === 'list' ? 'active' : ''}`}
							onClick={() => setViewMode('list')}
							title="Список"
						>
							<ListIcon size={18} />
						</button>
					</div>
				</div>

				{likedList.length === 0 ? (
					<div className="empty-state">
						<HeartIcon size={48} style={{ color: 'var(--text-muted)', marginBottom: 16 }} />
						<p>Нажмите ♥ рядом с любым треком</p>
					</div>
				) : viewMode === 'list' ? (
					<>
						<div className="track-table-header">
							<span>#</span><span>Название</span><span>Альбом</span>
							<span>Прослушиваний</span><span style={{ textAlign: 'right' }}>Длина</span>
						</div>
						<div className="track-table">
							{likedList.map((track, i) => (
								<TrackRow
									key={track.id}
									track={track}
									index={i}
									isActive={currentTrack?.id === track.id}
									isPlaying={isPlaying}
									onPlay={onPlay}
									isLiked
									onToggleLike={onToggleLike}
								/>
							))}
						</div>
					</>
				) : (
					<div className="liked-grid">
						{likedList.map(track => (
							<div
								key={track.id}
								className={`liked-card ${currentTrack?.id === track.id ? 'active' : ''}`}
								onDoubleClick={() => onPlay(track)}
							>
								<AlbumArt
									gradientIndex={track.gradient}
									size="lg"
									imageUrl={track.coverUrl}
									playing={currentTrack?.id === track.id && isPlaying}
								/>
								<div className="liked-card-info">
									<span className={`liked-card-title ${currentTrack?.id === track.id ? 'accent-text' : ''}`}>
										{track.title}
									</span>
									<span className="liked-card-artist">{track.artist}</span>
								</div>
								<button
									className="icon-btn liked"
									onClick={() => onToggleLike(track.id)}
									title="Убрать из любимых"
								>
									<HeartIcon filled size={16} />
								</button>
							</div>
						))}
					</div>
				)}
			</section>
		</div>
	);
}
