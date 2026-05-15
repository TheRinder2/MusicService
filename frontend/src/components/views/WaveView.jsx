import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { PlayIcon, SparkleIcon } from '../Icons';

const WAVE_MODES = [
	{
		id: 'calm',
		label: 'Спокойная',
		copy: 'Мягкий поток без резких переходов',
		visual: 'calm',
		stats: 'soft / low energy',
	},
	{
		id: 'energetic',
		label: 'Бодрая',
		copy: 'Больше движения и популярных треков',
		visual: 'energetic',
		stats: 'bright / high pulse',
	},
	{
		id: 'focus',
		label: 'Фокус',
		copy: 'Ровная очередь для работы и учебы',
		visual: 'focus',
		stats: 'steady / balanced',
	},
	{
		id: 'discovery',
		label: 'Открытия',
		copy: 'Новые артисты рядом с вашим вкусом',
		visual: 'discovery',
		stats: 'wide / new artists',
	},
	{
		id: 'familiar',
		label: 'Знакомое рядом',
		copy: 'Ближе к лайкам и подпискам',
		visual: 'familiar',
		stats: 'close / favorites',
	},
];

function WaveArt({ mode }) {
	return (
		<div className={`wave-mode-art ${mode.visual}`} aria-hidden="true">
			<div className="wave-lines">
				<span />
				<span />
				<span />
			</div>
			<div className="wave-bars">
				<span />
				<span />
				<span />
				<span />
				<span />
				<span />
			</div>
			<div className="wave-art-label">{mode.label}</div>
		</div>
	);
}

function ModeCard({ mode, isActive, isLoading, waveTracks, onStartWave }) {
	const trackCountLabel = isActive && waveTracks.length ? `${waveTracks.length} треков в очереди` : mode.stats;
	return (
		<button
			className={`wave-mode-card ${mode.visual} ${isActive ? 'active' : ''}`}
			type="button"
			disabled={isLoading}
			onClick={() => onStartWave?.(mode.id)}
		>
			<WaveArt mode={mode} />
			<div className="wave-mode-card-copy">
				<span>{mode.label}</span>
				<small>{mode.copy}</small>
			</div>
			<div className="wave-mode-card-footer">
				<span>{trackCountLabel}</span>
				<PlayIcon size={16} />
			</div>
		</button>
	);
}

function QueuePreview({ waveTracks, currentTrack, isPlaying, onPlay, likedTracks, onToggleLike, onNavigate }) {
	if (!waveTracks.length) {
		return (
			<div className="wave-empty-preview">
				<div className="wave-empty-stack">
					<AlbumArt gradientIndex={2} size={64} />
					<AlbumArt gradientIndex={5} size={64} />
					<AlbumArt gradientIndex={8} size={64} />
				</div>
				<p>После запуска здесь появится очередь Волны. Первый трек сразу отправится в плеер.</p>
			</div>
		);
	}

	return (
		<div className="wave-track-preview">
			<div className="track-table-header compact">
				<span>#</span><span>Название</span><span>Альбом</span><span>Прослушиваний</span><span style={{ textAlign: 'right' }}>Длина</span>
			</div>
			<div className="track-table">
				{waveTracks.slice(0, 8).map((track, index) => (
					<TrackRow
						key={track.id}
						track={track}
						index={index}
						isPlaying={isPlaying && currentTrack?.id === track.id}
						onPlay={() => onPlay(track, waveTracks)}
						isLiked={likedTracks.has(track.id)}
						onToggleLike={onToggleLike}
						onNavigate={onNavigate}
					/>
				))}
			</div>
		</div>
	);
}

export default function WaveView({
	currentTrack,
	isPlaying,
	onPlay,
	likedTracks,
	onToggleLike,
	onNavigate,
	isAuthenticated,
	waveState,
	onStartWave,
}) {
	const activeMode = waveState?.activeMode || '';
	const isLoading = Boolean(waveState?.isLoading);
	const modelInfo = waveState?.modelInfo;
	const waveTracks = waveState?.tracks ?? [];
	const activeModeLabel = modelInfo?.modeLabel ?? WAVE_MODES.find((mode) => mode.id === activeMode)?.label ?? 'Знакомое рядом';
	const heroCopy = isAuthenticated
		? (modelInfo?.modeDescription ?? 'Выберите настроение, и BeatQuest соберет персональную очередь из вашего каталога.')
		: 'Войдите, чтобы Волна использовала лайки, историю, подписки и плейлисты.';

	return (
		<div className="wave-view">
			<section className="wave-hero">
				<div className="wave-hero-copy">
					<div className="wave-hero-mark"><SparkleIcon size={18} /> BeatQuest Wave</div>
					<h1>Волна под настроение</h1>
					<p>{heroCopy}</p>
					<div className="wave-hero-actions">
						<button
							className="wave-primary-btn"
							type="button"
							disabled={isLoading}
							onClick={() => onStartWave?.(activeMode || 'familiar')}
						>
							<PlayIcon size={18} />
							{isLoading ? 'Собираем очередь...' : `Запустить: ${activeModeLabel}`}
						</button>
						{modelInfo ? (
							<span className="wave-model-chip">
								{modelInfo.signalCount} сигналов · {modelInfo.clusterCount} кластеров · {modelInfo.catalogSize} треков
							</span>
						) : null}
					</div>
				</div>
				<div className="wave-hero-visual" aria-hidden="true">
					<div className="wave-disc">
						<div className="wave-disc-core" />
					</div>
					<div className="wave-visual-lines">
						<span />
						<span />
						<span />
						<span />
					</div>
				</div>
			</section>

			<section className="wave-mode-section">
				<div className="section-header">
					<h3 className="section-title">Выберите режим</h3>
				</div>
				<div className="wave-mode-grid">
					{WAVE_MODES.map((mode) => (
						<ModeCard
							key={mode.id}
							mode={mode}
							isActive={activeMode === mode.id}
							isLoading={isLoading}
							waveTracks={waveTracks}
							onStartWave={onStartWave}
						/>
					))}
				</div>
			</section>

			<section className="wave-queue-section">
				<div className="section-header">
					<div>
						<h3 className="section-title">Очередь Волны</h3>
						{modelInfo ? <p className="wave-reason">{modelInfo.modeDescription}</p> : null}
					</div>
				</div>
				<QueuePreview
					waveTracks={waveTracks}
					currentTrack={currentTrack}
					isPlaying={isPlaying}
					onPlay={onPlay}
					likedTracks={likedTracks}
					onToggleLike={onToggleLike}
					onNavigate={onNavigate}
				/>
			</section>
		</div>
	);
}
