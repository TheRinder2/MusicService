import { useState } from 'react';
import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { PlayIcon, PauseIcon, ShuffleIcon, DotsIcon, ClockIcon, TrashIcon, EditIcon } from '../Icons';
import { tracks as allTracks } from '../../data/mockData';

export default function PlaylistDetailView({
  playlist, currentTrack, isPlaying, onPlay, likedTracks, onToggleLike, onRemoveTrack,
}) {
  const [showSuggest, setShowSuggest] = useState(false);

  if (!playlist) return <div className="empty-state"><p>Плейлист не найден</p></div>;

  const playlistTracks = playlist.tracks ?? [];
  const totalDuration  = playlistTracks.reduce((acc, t) => acc + (t.durationSec ?? 0), 0);
  const totalMin       = Math.floor(totalDuration / 60);

  const isPlaylistPlaying = isPlaying && playlistTracks.some(t => t.id === currentTrack?.id);

  const playAll = () => {
    if (playlistTracks.length === 0) return;
    onPlay(playlistTracks[0], playlistTracks);
  };

  // Рекомендованные треки для добавления (которых нет в плейлисте)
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
            <button
              className="detail-action-btn"
              onClick={() => { if (playlistTracks.length > 0) onPlay(playlistTracks[Math.floor(Math.random() * playlistTracks.length)], playlistTracks); }}
              title="Перемешать"
              disabled={playlistTracks.length === 0}
            >
              <ShuffleIcon size={18} />
            </button>
            <button className="detail-action-btn" title="Редактировать">
              <EditIcon size={18} />
            </button>
            <button className="detail-action-btn" title="Ещё">
              <DotsIcon size={18} />
            </button>
          </div>
        </div>
      </div>

      {/* ── Список треков ── */}
      {playlistTracks.length === 0 ? (
        <div className="empty-playlist">
          <p className="empty-playlist-title">Плейлист пуст</p>
          <p className="empty-playlist-sub">Добавьте треки из поиска или библиотеки</p>
          <button className="detail-play-btn" style={{ marginTop: 20 }} onClick={() => setShowSuggest(true)}>
            <PlayIcon size={18} /> Найти треки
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
                {/* Кнопка удаления из плейлиста */}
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
        </>
      )}

      {/* ── Рекомендуемые треки для добавления ── */}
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
    </div>
  );
}
