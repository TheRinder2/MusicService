import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { PlayIcon, PauseIcon, ShuffleIcon, DotsIcon, ClockIcon, TrashIcon, EditIcon, PlusIcon } from '../Icons';
import { tracks as allTracks } from '../../data/mockData';

export default function PlaylistDetailView({
  playlist, currentTrack, isPlaying, onPlay, likedTracks, onToggleLike,
  onRemoveTrack, onEditPlaylist, onAddTracks,
}) {
  if (!playlist) return <div className="empty-state"><p>Плейлист не найден</p></div>;

  const playlistTracks = playlist.tracks ?? [];
  const totalDuration  = playlistTracks.reduce((acc, t) => acc + (t.durationSec ?? 0), 0);
  const totalMin       = Math.floor(totalDuration / 60);
  const isPlaylistPlaying = isPlaying && playlistTracks.some(t => t.id === currentTrack?.id);

  const playAll = () => {
    if (playlistTracks.length === 0) return;
    onPlay(playlistTracks[0], playlistTracks);
  };

  const shufflePlay = () => {
    if (playlistTracks.length === 0) return;
    const randomIdx = Math.floor(Math.random() * playlistTracks.length);
    onPlay(playlistTracks[randomIdx], playlistTracks);
  };

  // Треки которых нет в плейлисте — предложения
  const suggestions = allTracks
    .filter(t => !playlistTracks.find(pt => pt.id === t.id))
    .slice(0, 5);

  return (
    <div className="detail-view">
      {/* ── Hero ── */}
      <div className="detail-hero">
        <div className="detail-hero-art">
          <AlbumArt gradientIndex={playlist.gradient} size={200} style={{ borderRadius: 16 }} />
        </div>
        <div className="detail-hero-info">
          <span className="detail-type-badge">Плейлист</span>
          <h1 className="detail-title">{playlist.name}</h1>
          {playlist.description && (
            <p className="detail-description">{playlist.description}</p>
          )}
          <div className="detail-meta">
            <span className="detail-meta-item">
              <ClockIcon size={14} />
              {totalMin > 0 ? `${totalMin} мин` : '—'}
            </span>
            <span className="detail-meta-sep">·</span>
            <span className="detail-meta-item">{playlistTracks.length} треков</span>
          </div>

          {/* Кнопки действий */}
          <div className="detail-actions">
            <button
              className="detail-play-btn"
              onClick={playAll}
              disabled={playlistTracks.length === 0}
            >
              {isPlaylistPlaying
                ? <><PauseIcon size={20} /> Пауза</>
                : <><PlayIcon  size={20} /> Слушать</>
              }
            </button>

            {/* Перемешать */}
            <button
              className="detail-action-btn"
              onClick={shufflePlay}
              title="Перемешать"
              disabled={playlistTracks.length === 0}
            >
              <ShuffleIcon size={18} />
            </button>

            {/* Добавить треки */}
            <button
              className="detail-action-btn"
              onClick={() => onAddTracks(playlist)}
              title="Добавить треки"
            >
              <PlusIcon size={18} />
            </button>

            {/* Редактировать название/обложку */}
            <button
              className="detail-action-btn"
              onClick={() => onEditPlaylist(playlist)}
              title="Редактировать плейлист"
            >
              <EditIcon size={18} />
            </button>

            <button className="detail-action-btn" title="Ещё">
              <DotsIcon size={18} />
            </button>
          </div>
        </div>
      </div>

      {/* ── Список треков / Пустое состояние ── */}
      {playlistTracks.length === 0 ? (
        <div className="empty-playlist">
          <p className="empty-playlist-title">Плейлист пуст</p>
          <p className="empty-playlist-sub">Найдите треки и добавьте в свой плейлист</p>
          <button
            className="detail-play-btn"
            style={{ marginTop: 24 }}
            onClick={() => onAddTracks(playlist)}
          >
            <PlusIcon size={18} /> Добавить треки
          </button>
        </div>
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
            {playlistTracks.map((track, i) => (
              <div key={track.id} className="track-row-wrapper">
                <TrackRow
                  track={track}
                  index={i}
                  isActive={currentTrack?.id === track.id}
                  isPlaying={isPlaying}
                  onPlay={(t) => onPlay(t, playlistTracks)}
                  isLiked={likedTracks.has(track.id)}
                  onToggleLike={onToggleLike}
                />
                <button
                  className="remove-from-playlist"
                  onClick={() => onRemoveTrack(playlist.id, track.id)}
                  title="Удалить из плейлиста"
                >
                  <TrashIcon size={14} />
                </button>
              </div>
            ))}
          </div>

          {/* Кнопка добавить ещё */}
          <button
            className="add-more-tracks-btn"
            onClick={() => onAddTracks(playlist)}
          >
            <PlusIcon size={16} />
            Добавить треки
          </button>
        </>
      )}

      {/* ── Рекомендованные треки ── */}
      {suggestions.length > 0 && (
        <section className="home-section" style={{ marginTop: 40 }}>
          <h3 className="section-title">Рекомендуем добавить</h3>
          <div className="suggest-list">
            {suggestions.map(track => (
              <div key={track.id} className="suggest-item">
                <AlbumArt gradientIndex={track.gradient} size="sm" />
                <div className="suggest-info">
                  <span className="suggest-title">{track.title}</span>
                  <span className="suggest-artist">{track.artist} · {track.genre}</span>
                </div>
                <span className="suggest-duration">{track.duration}</span>
                <button
                  className="suggest-add-btn"
                  onClick={() => onPlay(track)}
                  title="Воспроизвести"
                >
                  <PlayIcon size={14} />
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
