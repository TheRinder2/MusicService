import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { PlayIcon, ChevronRightIcon, SparkleIcon } from '../Icons';

const WAVE_MODES = [
	{ id: 'calm', label: 'Спокойная', copy: 'Мягкий поток без резких переходов' },
	{ id: 'energetic', label: 'Бодрая', copy: 'Больше движения и популярных треков' },
	{ id: 'focus', label: 'Фокус', copy: 'Ровная очередь для работы и учебы' },
	{ id: 'discovery', label: 'Открытия', copy: 'Новые артисты рядом с вашим вкусом' },
	{ id: 'familiar', label: 'Знакомое рядом', copy: 'Ближе к лайкам и подпискам' },
];

function getGreeting() {
	const h = new Date().getHours();
	if (h < 6) return 'Доброй ночи';
	if (h < 12) return 'Доброе утро';
	if (h < 18) return 'Добрый день';
	return 'Добрый вечер';
}

function RecentCard({ item, onPlay, onNavigate }) {
	const { type, data } = item;
	const label = type === 'track' ? data.artist : type === 'album' ? data.artist : 'Плейлист';
	const title = type === 'album' ? data.title : data.name ?? data.title;

	const handleClick = () => {
		if (type === 'track') onPlay(data);
		else if (type === 'album') onNavigate('album', data);
		else if (type === 'playlist') onNavigate('playlist', data);
	};

	return (
		<div className="recent-card" onDoubleClick={handleClick} onClick={type !== 'track' ? handleClick : undefined}
			style={{ cursor: 'pointer' }}>
			<AlbumArt gradientIndex={data.gradient} size="lg" imageUrl={data.coverUrl} />
			<div className="recent-card-info">
				<span className="recent-card-title">{title}</span>
				<span className="recent-card-sub">{label}</span>
			</div>
		</div>
	);
}

function QuickCard({ item, onPlay, onNavigate }) {
	const { type, data } = item;
	const title = type === 'album' ? data.title : data.name ?? data.title;

	const handleClick = () => {
		if (type === 'track') onPlay(data);
		else if (type === 'album') onNavigate('album', data);
		else if (type === 'playlist') onNavigate('playlist', data);
	};

	return (
		<div className="quick-card" onClick={handleClick}>
			<AlbumArt gradientIndex={data.gradient} size={52} style={{ borderRadius: 8 }} imageUrl={data.coverUrl} />
			<span className="quick-card-title">{title}</span>
		</div>
	);
}

function GenreCard({ genre, onNavigate }) {
	const colors = ['#FF6B6B', '#667EEA', '#0BC5EA', '#FC5C7D', '#F7971E', '#2C3E50', '#DA22FF', '#56CCF2'];
	return (
		<div
			className="genre-card"
			style={{ background: `linear-gradient(135deg, ${colors[genre.gradient % 8]} 0%, rgba(0,0,0,0.5) 100%)` }}
			onClick={() => onNavigate('allTracks', { genre: genre.name, label: genre.name })}
		>
			<span className="genre-card-name">{genre.name}</span>
			<AlbumArt gradientIndex={genre.gradient} size={60} style={{
				position: 'absolute', bottom: -8, right: -8,
				transform: 'rotate(15deg)', opacity: 0.7,
			}} />
		</div>
	);
}

function AlbumCard({ album, onPlay, onNavigate }) {
	const albumTracks = album.tracks ?? [];
	return (
		<div className="album-card" onClick={() => onNavigate('album', album)} style={{ cursor: 'pointer' }}>
			<div className="album-card-art">
				<AlbumArt gradientIndex={album.gradient} size="2xl" imageUrl={album.coverUrl} />
				<button
					className="album-play-btn"
					onClick={e => { e.stopPropagation(); albumTracks[0] && onPlay(albumTracks[0], albumTracks); }}
				>
					<PlayIcon size={22} style={{ color: '#fff' }} />
				</button>
			</div>
			<span className="album-card-title">{album.title}</span>
			<span className="album-card-artist">{album.artist} · {album.year}</span>
		</div>
	);
}

function WavePanel({ isAuthenticated, waveState, onStartWave }) {
	const activeMode = waveState?.activeMode || '';
	const isLoading = Boolean(waveState?.isLoading);
	const modelInfo = waveState?.modelInfo;
	const waveTracks = waveState?.tracks ?? [];
	const subtitle = isAuthenticated
		? (modelInfo?.modeDescription ?? 'Выберите настроение, и BeatQuest соберет персональную очередь.')
		: 'Войдите, чтобы запустить персональную волну по лайкам, истории и подпискам.';

	return (
		<section className="home-section wave-section">
			<div className="wave-panel">
				<div className="wave-copy">
					<span className="wave-kicker"><SparkleIcon size={16} /> Персональная Волна</span>
					<h3 className="section-title">Слушать без выбора треков</h3>
					<p>{subtitle}</p>
					{modelInfo ? (
						<span className="wave-model-chip">
							{modelInfo.algorithm} · {modelInfo.signalCount} сигналов · {modelInfo.clusterCount} кластеров
						</span>
					) : null}
				</div>
				<div className="wave-mode-grid">
					{WAVE_MODES.map((mode) => {
						const isActive = activeMode === mode.id;
						return (
							<button
								key={mode.id}
								className={`wave-mode-btn ${isActive ? 'active' : ''}`}
								type="button"
								disabled={isLoading}
								onClick={() => onStartWave?.(mode.id)}
							>
								<span>{mode.label}</span>
								<small>{isActive && waveTracks.length ? `${waveTracks.length} треков в очереди` : mode.copy}</small>
							</button>
						);
					})}
				</div>
				<button
					className="wave-start-btn"
					type="button"
					disabled={isLoading}
					onClick={() => onStartWave?.(activeMode || 'familiar')}
				>
					<PlayIcon size={18} style={{ color: 'var(--bg-base)' }} />
					{isLoading ? 'Собираем волну...' : activeMode ? 'Перезапустить волну' : 'Запустить волну'}
				</button>
			</div>
		</section>
	);
}

export default function HomeView({
	currentTrack,
	isPlaying,
	onPlay,
	likedTracks,
	onToggleLike,
	onNavigate,
	isAuthenticated,
	topTracks = [],
	featuredAlbums = [],
	genres = [],
	recentlyPlayed = [],
	waveState,
	onStartWave,
}) {

	return (
		<div className="home-view">
			<section className="hero-section">
				<h1 className="greeting">{getGreeting()}</h1>
				<p className="greeting-sub">
					{isAuthenticated ? 'Ваша персональная подборка готова' : 'Слушайте каталог свободно, а лайки и плейлисты откроются после входа'}
				</p>
			</section>

			<WavePanel
				isAuthenticated={isAuthenticated}
				waveState={waveState}
				onStartWave={onStartWave}
			/>

			{/* Быстрый доступ */}
			<section className="home-section">
				<h3 className="section-title">Быстрый доступ</h3>
				<div className="quick-grid">
					{recentlyPlayed.slice(0, 6).map((item, i) => (
						<QuickCard key={i} item={item} onPlay={onPlay} onNavigate={onNavigate} />
					))}
				</div>
			</section>

			{/* Недавно прослушанное */}
			<section className="home-section">
				<div className="section-header">
					<h3 className="section-title">Недавно прослушанное</h3>
					<button className="see-all-btn" onClick={() => onNavigate('allTracks', { label: 'Все треки' })}>
						Все <ChevronRightIcon size={16} />
					</button>
				</div>
				<div className="cards-scroll">
					{recentlyPlayed.map((item, i) => (
						<RecentCard key={i} item={item} onPlay={onPlay} onNavigate={onNavigate} />
					))}
				</div>
			</section>

			{/* Популярные треки */}
			<section className="home-section">
				<div className="section-header">
					<h3 className="section-title">Популярные треки</h3>
					<button className="see-all-btn" onClick={() => onNavigate('allTracks', { label: 'Все треки' })}>
						Все <ChevronRightIcon size={16} />
					</button>
				</div>
				<div className="track-table-header">
					<span>#</span><span>Название</span><span>Альбом</span>
					<span>Прослушиваний</span><span style={{ textAlign: 'right' }}>Длина</span>
				</div>
				<div className="track-table">
					{topTracks.map((track, i) => (
						<TrackRow
							key={track.id} track={track} index={i}
							isActive={currentTrack?.id === track.id}
							isPlaying={isPlaying}
							onPlay={(t) => onPlay(t, topTracks)}
							isLiked={likedTracks.has(track.id)}
							onToggleLike={onToggleLike}
						/>
					))}
				</div>
			</section>

			{/* Альбомы */}
			<section className="home-section">
				<div className="section-header">
					<h3 className="section-title">Новые альбомы</h3>
					<button className="see-all-btn" onClick={() => onNavigate('allTracks', { label: 'Все треки' })}>
						Все <ChevronRightIcon size={16} />
					</button>
				</div>
				<div className="cards-scroll">
					{featuredAlbums.map(album => (
						<AlbumCard key={album.id} album={album} onPlay={onPlay} onNavigate={onNavigate} />
					))}
				</div>
			</section>

			{/* Жанры */}
			<section className="home-section">
				<h3 className="section-title">Обзор по жанрам</h3>
				<div className="genres-grid">
					{genres.map(genre => (
						<GenreCard key={genre.id} genre={genre} onNavigate={onNavigate} />
					))}
				</div>
			</section>
		</div>
	);
}
