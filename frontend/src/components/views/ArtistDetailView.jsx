import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { PlayIcon, PauseIcon, SparkleIcon, CheckIcon } from '../Icons';
import { tracks as allTracks, albums as allAlbums } from '../../data/mockData';

export default function ArtistDetailView({
  artist, currentTrack, isPlaying, onPlay, likedTracks, onToggleLike, onNavigate,
  followedArtists, onToggleFollow,
}) {
  if (!artist) return <div className="empty-state"><p>Артист не найден</p></div>;

  const artistTracks = allTracks.filter(t => t.artist === artist.name);
  const artistAlbums = allAlbums.filter(a => a.artist === artist.name);
  const isArtistPlaying = isPlaying && artistTracks.some(t => t.id === currentTrack?.id);
  const isFollowed = followedArtists?.has(artist.id);

  const playAll = () => artistTracks.length > 0 && onPlay(artistTracks[0], artistTracks);

  return (
    <div className="detail-view">
      {/* ── Hero-баннер ── */}
      <div className="artist-hero">
        <div className="artist-hero-bg">
          <AlbumArt
            gradientIndex={artist.gradient}
            size={180}
            rounded
            style={{ boxShadow: '0 20px 60px rgba(0,0,0,0.5)' }}
          />
        </div>
        <div className="artist-hero-info">
          <div className="artist-verified">
            <SparkleIcon size={16} style={{ color: 'var(--accent)' }} />
            <span>Проверенный артист</span>
          </div>
          <h1 className="artist-hero-name">{artist.name}</h1>
          <p className="artist-hero-followers">
            {artist.followers} ежемесячных слушателей
            {isFollowed && (
              <span className="artist-followed-badge">
                <CheckIcon size={13} /> Вы подписаны
              </span>
            )}
          </p>
          <div className="detail-actions">
            <button
              className="detail-play-btn"
              onClick={playAll}
              disabled={artistTracks.length === 0}
            >
              {isArtistPlaying
                ? <><PauseIcon size={20} /> Пауза</>
                : <><PlayIcon  size={20} /> Слушать</>
              }
            </button>

            {/* Кнопка подписки — работает */}
            <button
              className={`detail-follow-btn ${isFollowed ? 'following' : ''}`}
              onClick={() => onToggleFollow?.(artist.id)}
            >
              {isFollowed ? 'Вы подписаны' : 'Подписаться'}
            </button>
          </div>
        </div>
      </div>

      {/* ── Популярные треки ── */}
      {artistTracks.length > 0 && (
        <section className="home-section">
          <h3 className="section-title">Популярные треки</h3>
          <div className="track-table-header">
            <span>#</span>
            <span>Название</span>
            <span>Альбом</span>
            <span>Прослушиваний</span>
            <span style={{ textAlign: 'right' }}>Длина</span>
          </div>
          <div className="track-table">
            {artistTracks.slice(0, 10).map((track, i) => (
              <TrackRow
                key={track.id}
                track={track}
                index={i}
                isActive={currentTrack?.id === track.id}
                isPlaying={isPlaying}
                onPlay={(t) => onPlay(t, artistTracks)}
                isLiked={likedTracks.has(track.id)}
                onToggleLike={onToggleLike}
              />
            ))}
          </div>
        </section>
      )}

      {/* ── Дискография ── */}
      {artistAlbums.length > 0 && (
        <section className="home-section">
          <h3 className="section-title">Дискография</h3>
          <div className="cards-scroll">
            {artistAlbums.map(album => (
              <div
                key={album.id}
                className="album-card"
                onClick={() => onNavigate('album', album)}
                style={{ cursor: 'pointer' }}
              >
                <div className="album-card-art">
                  <AlbumArt gradientIndex={album.gradient} size="2xl" />
                </div>
                <span className="album-card-title">{album.title}</span>
                <span className="album-card-artist">{album.year} · Альбом</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* ── О артисте ── */}
      <section className="home-section">
        <h3 className="section-title">Об артисте</h3>
        <div className="artist-bio-card">
          <AlbumArt
            gradientIndex={artist.gradient}
            size={120}
            rounded
            style={{ flexShrink: 0, boxShadow: '0 8px 32px rgba(0,0,0,0.3)' }}
          />
          <div className="artist-bio-text">
            <p className="artist-bio-desc">
              {artist.name} — один из самых самобытных исполнителей в жанре{' '}
              {artistTracks[0]?.genre ?? 'Electronic'}.
              Собрал аудиторию {artist.followers} ежемесячных слушателей благодаря уникальному звуку
              и неповторимой атмосфере треков.
            </p>
            <div className="artist-bio-stats">
              <div className="artist-bio-stat">
                <span className="artist-bio-stat-val">{artist.followers}</span>
                <span className="artist-bio-stat-lab">Слушателей</span>
              </div>
              <div className="artist-bio-stat">
                <span className="artist-bio-stat-val">{artistTracks.length}</span>
                <span className="artist-bio-stat-lab">Треков</span>
              </div>
              <div className="artist-bio-stat">
                <span className="artist-bio-stat-val">{artistAlbums.length}</span>
                <span className="artist-bio-stat-lab">Альбомов</span>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
