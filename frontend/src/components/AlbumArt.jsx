import { gradients } from '../data/mockData';
import { NoteIcon } from './Icons';

// Размеры в пикселях для разных вариантов использования
const sizes = {
	xs: 36,
	sm: 48,
	md: 64,
	lg: 120,
	xl: 180,
	'2xl': 240,
};

/**
 * AlbumArt — градиентная обложка альбома/плейлиста.
 *
 * Почему градиенты вместо картинок?
 * - Не нужен CDN и реальные ресурсы
 * - Выглядит профессионально и консистентно
 * - Каждый элемент получает уникальную цветовую идентичность
 *
 * @param {number} gradientIndex - индекс из массива gradients
 * @param {string} size - xs|sm|md|lg|xl|2xl или число в px
 * @param {boolean} rounded - скруглить до круга (для артистов)
 * @param {boolean} playing - анимация пульсации для активного трека
 */
export default function AlbumArt({ gradientIndex = 0, size = 'md', rounded = false, playing = false, style = {}, imageUrl = null }) {
	const px = typeof size === 'number' ? size : (sizes[size] ?? 64);
	const gradient = gradients[gradientIndex % gradients.length];
	const iconSize = Math.round(px * 0.35);
	const borderRadius = rounded ? '50%' : Math.max(4, Math.round(px * 0.08)) + 'px';

	return (
		<div
			style={{
				width: px,
				height: px,
				minWidth: px,
				background: gradient,
				borderRadius,
				display: 'flex',
				alignItems: 'center',
				justifyContent: 'center',
				position: 'relative',
				overflow: 'hidden',
				flexShrink: 0,
				// Лёгкая тень чтобы обложки "отрывались" от фона
				boxShadow: '0 4px 20px rgba(0,0,0,0.35)',
				animation: playing ? 'pulse-art 2s ease-in-out infinite' : 'none',
				...style,
			}}
		>
			{imageUrl && (
				<img
					src={imageUrl}
					alt=""
					style={{
						position: 'absolute',
						inset: 0,
						width: '100%',
						height: '100%',
						objectFit: 'cover',
					}}
				/>
			)}
			{/* Декоративные круги создают глубину и текстуру */}
			<div style={{
				position: 'absolute', top: '10%', right: '10%',
				width: px * 0.6, height: px * 0.6,
				borderRadius: '50%',
				background: 'rgba(255,255,255,0.08)',
			}} />
			<div style={{
				position: 'absolute', bottom: '-10%', left: '-10%',
				width: px * 0.7, height: px * 0.7,
				borderRadius: '50%',
				background: 'rgba(0,0,0,0.12)',
			}} />

			{/* Иконка музыкальной ноты */}
			<NoteIcon
				size={iconSize}
				style={{ color: 'rgba(255,255,255,0.75)', position: 'relative', zIndex: 1 }}
			/>
		</div>
	);
}
