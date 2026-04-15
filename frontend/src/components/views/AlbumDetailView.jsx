import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { PlayIcon, PauseIcon, ShuffleIcon, DotsIcon, ClockIcon } from '../Icons';
import { tracks as allTracks, artists } from '../../data/mockData';

export default function AlbumDetailView({ album, currentTrack, isPlaying, onPlay, likedTracks, onToggleLike, onNavigate }) {
  if (!album) return <div className="empty-state"><p>Альбом не найден</p></div>;

  // Треки этого альбома
  const albumTracks = allTracks.filter(t => t.album === album.title);
  const totalSec    = albumTracks.reduce((acc, t) => acc + (t.durationSec ?? 0), 0);
  const totalMin    = Math.floor(totalSec / 60);

  const isAlbumPlaying = isPlaying && albumTracks.some(t => t.id === currentTrack?.id);

  const playAll = () => albumTracks.length > 0 && onPlay(albumTracks[0], albumTracks);

  // Артист этого альбома
  const artistData = artists.find(a => a.name === album.artist);

  return (
    <div className="detail-view">
      {/* ── Hero ── */}
      <div className="detail-hero">
        <div className="detail-hero-art">
          <AlbumArt gradientIndex={album.gradient} size={200} style={{ borderRadius: 16 }} />
        </div>
        <div className="detail-hero-info">
          <span className="detail-type-badge">Альбом · {album.year}</span>
          <h1 className="detail-title">{album.title}</h1>
          <div className="detail-artist-row">
            {artistData && (
              <AlbumArt gradientIndex={artistData.gradient} size={28} rounded style={{ marginRight: 8 }} />
            )}
            <span
              className="detail-artist-link"
              onClick={() => artistData && onNavigate('artist', artistData)}
            >
              {album.artist}
            </span>
          </div>
          <div className="detail-meta">
            <span className="detail-meta-item">
              <ClockIcon size={14} /> {totalMin} мин
            </span>
            <span className="detail-meta-sep">·</span>
            <span className="detail-meta-item">{albumTracks.length} треков</span>
          </div>
          <div className="detail-actions">
            <button className="detail-play-btn" onClick={playAll} disabled={albumTracks.length === 0}>
              {isAlbumPlaying ? <><PauseIcon size={20} /> Пауза</> : <><PlayIcon size={20} /> Слушать</>}
            </button>
            <button
              className="detail-action-btn"
              onClick={() => albumTracks.length > 0 && onPlay(albumTracks[Math.floor(Math.random() * albumTracks.length)], albumTracks)}
              title="Перемешать"
            >
              <ShuffleIcon size={18} />
            </button>
            <button className="detail-action-btn" title="Ещё">
              <DotsIcon size={18} />
            </button>
          </div>
        </div>
      </div>

      {/* ── Треки ── */}
      {albumTracks.length === 0 ? (
        <div className="empty-state"><p>Треки не найдены</p></div>
      ) : (
        <>
          <div className="track-table-header">
            <span>#</span>
            <span>Название</span>
            <span>Альбом</span>
            <span>Прослушиваний</span>
            <span style={{ textAlign: 'right' }}>Длина</span>
          </div>
          <div className="track-table">
            {albumTracks.map((track, i) => (
              <TrackRow
                key={track.id}
                track={track}
                index={i}
                isActive={currentTrack?.id === track.id}
                isPlaying={isPlaying}
                onPlay={(t) => onPlay(t, albumTracks)}
                isLiked={likedTracks.has(track.id)}
                onToggleLike={onToggleLike}
              />
            ))}
          </div>
        </>
      )}

      {/* ── Об артисте ── */}
      {artistData && (
        <section className="home-section" style={{ marginTop: 40 }}>
          <h3 className="section-title">Об артисте</h3>
          <div
            className="artist-about-card"
            onClick={() => onNavigate('artist', artistData)}
          >
            <AlbumArt gradientIndex={artistData.gradient} size={80} rounded />
            <div className="artist-about-info">
              <span className="artist-about-name">{artistData.name}</span>
              <span className="artist-about-followers">{artistData.followers} слушателей</span>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
