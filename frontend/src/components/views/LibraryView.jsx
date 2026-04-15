import { useState } from 'react';
import AlbumArt from '../AlbumArt';
import { PlayIcon, HeartIcon, PlusIcon } from '../Icons';
import { albums, artists, tracks } from '../../data/mockData';

const tabs = [
  { id: 'playlists', label: 'Плейлисты' },
  { id: 'albums',    label: 'Альбомы'   },
  { id: 'artists',   label: 'Артисты'   },
  { id: 'liked',     label: 'Любимые'   },
];

export default function LibraryView({
  likedTracks, onPlay, currentTrack, isPlaying,
  playlists, onOpenPlaylist, onCreatePlaylist, onNavigate,
}) {
  const [activeTab, setActiveTab] = useState('playlists');
  const likedList = tracks.filter(t => likedTracks.has(t.id));

  return (
    <div className="library-view">
      {/* Табы */}
      <div className="library-tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`library-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
            {tab.id === 'liked' && likedList.length > 0 && (
              <span className="tab-badge">{likedList.length}</span>
            )}
          </button>
        ))}
        <button className="create-playlist-btn" onClick={onCreatePlaylist}>
          <PlusIcon size={16} /> Новый плейлист
        </button>
      </div>

      {/* Контент */}
      <div className="library-content">

        {/* ── Плейлисты ── */}
        {activeTab === 'playlists' && (
          <div className="library-list">
            {/* Кнопка создания первой строкой */}
            <div
              className="library-row library-create-row"
              onClick={onCreatePlaylist}
              style={{ cursor: 'pointer' }}
            >
              <div className="library-create-icon">
                <PlusIcon size={24} style={{ color: 'var(--accent)' }} />
              </div>
              <div className="library-row-info">
                <span className="library-row-title" style={{ color: 'var(--accent)' }}>Создать плейлист</span>
                <span className="library-row-meta">Добавьте свою коллекцию</span>
              </div>
            </div>

            {playlists.map(pl => (
              <div
                key={pl.id}
                className="library-row"
                onClick={() => onOpenPlaylist(pl)}
                style={{ cursor: 'pointer' }}
              >
                <AlbumArt gradientIndex={pl.gradient} size="md" />
                <div className="library-row-info">
                  <span className="library-row-title">{pl.name}</span>
                  <span className="library-row-meta">Плейлист · {pl.tracks?.length ?? pl.trackCount} треков</span>
                </div>
                <button
                  className="icon-btn library-play"
                  onClick={e => {
                    e.stopPropagation();
                    if (pl.tracks?.length) onPlay(pl.tracks[0], pl.tracks);
                  }}
                  title="Воспроизвести"
                >
                  <PlayIcon size={18} />
                </button>
              </div>
            ))}
          </div>
        )}

        {/* ── Альбомы ── */}
        {activeTab === 'albums' && (
          <div className="library-list">
            {albums.map(al => (
              <div
                key={al.id}
                className="library-row"
                onClick={() => onNavigate('album', al)}
                style={{ cursor: 'pointer' }}
              >
                <AlbumArt gradientIndex={al.gradient} size="md" />
                <div className="library-row-info">
                  <span className="library-row-title">{al.title}</span>
                  <span className="library-row-meta">Альбом · {al.artist} · {al.year}</span>
                </div>
                <button className="icon-btn library-play" title="Воспроизвести"
                  onClick={e => {
                    e.stopPropagation();
                    const t = tracks.filter(t => t.album === al.title);
                    if (t.length) onPlay(t[0], t);
                  }}>
                  <PlayIcon size={18} />
                </button>
              </div>
            ))}
          </div>
        )}

        {/* ── Артисты ── */}
        {activeTab === 'artists' && (
          <div className="library-list">
            {artists.map(ar => (
              <div
                key={ar.id}
                className="library-row"
                onClick={() => onNavigate('artist', ar)}
                style={{ cursor: 'pointer' }}
              >
                <AlbumArt gradientIndex={ar.gradient} size="md" rounded />
                <div className="library-row-info">
                  <span className="library-row-title">{ar.name}</span>
                  <span className="library-row-meta">Артист · {ar.followers} слушателей</span>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* ── Любимые ── */}
        {activeTab === 'liked' && (
          <div className="library-list">
            {likedList.length === 0 ? (
              <div className="empty-state">
                <HeartIcon size={48} style={{ color: 'var(--text-muted)', marginBottom: 16 }} />
                <p>Нажмите ♥ рядом с любым треком</p>
              </div>
            ) : (
              likedList.map(track => (
                <div
                  key={track.id}
                  className="library-row"
                  onDoubleClick={() => onPlay(track, likedList)}
                >
                  <AlbumArt
                    gradientIndex={track.gradient}
                    size="md"
                    playing={currentTrack?.id === track.id && isPlaying}
                  />
                  <div className="library-row-info">
                    <span className={`library-row-title ${currentTrack?.id === track.id ? 'accent-text' : ''}`}>
                      {track.title}
                    </span>
                    <span className="library-row-meta">{track.artist} · {track.album}</span>
                  </div>
                  <span className="library-row-duration">{track.duration}</span>
                  <button
                    className="icon-btn library-play"
                    onClick={() => onPlay(track, likedList)}
                    title="Воспроизвести"
                  >
                    <PlayIcon size={18} />
                  </button>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
