import { useState } from 'react';
import AlbumArt from './AlbumArt';
import { PlayIcon, PauseIcon, HeartIcon, DotsIcon } from './Icons';

/**
 * TrackRow — строка трека в списке.
 * Показывает номер/play-иконку, обложку, название, артиста, альбом, жанр, популярность, длительность.
 */
export default function TrackRow({ track, index, isPlaying, isActive, onPlay, isLiked, onToggleLike }) {
	const [hovered, setHovered] = useState(false);

	return (
		<div
			className={`track-row ${isActive ? 'active' : ''}`}
			onMouseEnter={() => setHovered(true)}
			onMouseLeave={() => setHovered(false)}
			onDoubleClick={() => onPlay(track)}
		>
			{/* Номер / play-иконка */}
			<div className="track-index">
				{hovered || isActive ? (
					<button className="track-play-btn" onClick={() => onPlay(track)} aria-label={isActive && isPlaying ? `Поставить на паузу ${track.title}` : `Воспроизвести ${track.title}`}>
						{isActive && isPlaying ? <PauseIcon size={16} /> : <PlayIcon size={16} />}
					</button>
				) : (
					<span className={isActive ? 'accent-text' : ''}>{index + 1}</span>
				)}
			</div>

			{/* Обложка + название + артист */}
			<div className="track-info">
				<AlbumArt gradientIndex={track.gradient} size="sm" playing={isActive && isPlaying} imageUrl={track.coverUrl} />
				<div className="track-text">
					<span className={`track-title ${isActive ? 'accent-text' : ''}`}>{track.title}</span>
					<span className="track-artist">{track.artist}</span>
				</div>
			</div>

			{/* Альбом */}
			<span className="track-album">{track.album}</span>

			{/* Прослушивания */}
			<span className="track-plays">{track.plays}</span>

			{/* Действия + длительность */}
			<div className="track-actions">
				<button
					className={`icon-btn ${isLiked ? 'liked' : ''}`}
					onClick={() => onToggleLike(track.id)}
					title={isLiked ? 'Убрать из любимых' : 'Добавить в любимые'}
					aria-label={isLiked ? `Убрать ${track.title} из любимых` : `Добавить ${track.title} в любимые`}
				>
					<HeartIcon filled={isLiked} size={16} />
				</button>
				<span className="track-duration">{track.duration}</span>
				<button className="icon-btn" aria-label={`Дополнительные действия для ${track.title}`}>
					<DotsIcon size={16} />
				</button>
			</div>
		</div>
	);
}
