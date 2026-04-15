import { useState } from 'react';
import AlbumArt from '../AlbumArt';
import { PlayIcon, HeartIcon, PlusIcon } from '../Icons';
import { playlists, albums, artists, tracks } from '../../data/mockData';

const tabs = [
  { id: 'playlists', label: 'Плейлисты' },
  { id: 'albums',    label: 'Альбомы'   },
  { id: 'artists',   label: 'Артисты'   },
  { id: 'liked',     label: 'Любимые'   },
];

function PlaylistRow({ pl }) {
  return (
    <div className="library-row">
      <AlbumArt gradientIndex={pl.gradient} size="md" />
      <div className="library-row-info">
        <span className="library-row-title">{pl.name}</span>
        <span className="library-row-meta">Плейлист · {pl.trackCount} треков</span>
      </div>
      <button className="icon-btn library-play">
        <PlayIcon size={18} />
      </button>
    </div>
  );
}

function AlbumRow({ album }) {
  return (
    <div className="library-row">
      <AlbumArt gradientIndex={album.gradient} size="md" />
      <div className="library-row-info">
        <span className="library-row-title">{album.title}</span>
        <span className="library-row-meta">Альбом · {album.artist} · {album.year}</span>
      </div>
      <button className="icon-btn library-play">
        <PlayIcon size={18} />
      </button>
    </div>
  );
}

function ArtistRow({ artist }) {
  return (
    <div className="library-row">
      <AlbumArt gradientIndex={artist.gradient} size="md" rounded />
      <div className="library-row-info">
        <span className="library-row-title">{artist.name}</span>
        <span className="library-row-meta">Артист · {artist.followers} слушателей</span>
      </div>
    </div>
  );
}

export default function LibraryView({ likedTracks, onPlay, currentTrack, isPlaying }) {
  const [activeTab, setActiveTab] = useState('playlists');

  const likedTracksList = tracks.filter(t => likedTracks.has(t.id));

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
            {tab.id === 'liked' && (
              <span className="tab-badge">{likedTracksList.length}</span>
            )}
          </button>
        ))}

        {/* Кнопка создания нового плейлиста */}
        <button className="create-playlist-btn">
          <PlusIcon size={16} />
          Новый плейлист
        </button>
      </div>

      {/* Контент */}
      <div className="library-content">
        {activeTab === 'playlists' && (
          <div className="library-list">
            {playlists.map(pl => <PlaylistRow key={pl.id} pl={pl} />)}
          </div>
        )}

        {activeTab === 'albums' && (
          <div className="library-list">
            {albums.map(al => <AlbumRow key={al.id} album={al} />)}
          </div>
        )}

        {activeTab === 'artists' && (
          <div className="library-list">
            {artists.map(ar => <ArtistRow key={ar.id} artist={ar} />)}
          </div>
        )}

        {activeTab === 'liked' && (
          <div className="library-list">
            {likedTracksList.length === 0 ? (
              <div className="empty-state">
                <HeartIcon size={48} style={{ color: 'var(--text-muted)', marginBottom: 16 }} />
                <p>Вы ещё не добавили любимые треки</p>
                <p style={{ fontSize: 14, color: 'var(--text-muted)', marginTop: 8 }}>
                  Нажмите ♥ рядом с любым треком
                </p>
              </div>
            ) : (
              likedTracksList.map(track => (
                <div key={track.id} className="library-row">
                  <AlbumArt gradientIndex={track.gradient} size="md" playing={currentTrack?.id === track.id && isPlaying} />
                  <div className="library-row-info">
                    <span className={`library-row-title ${currentTrack?.id === track.id ? 'accent-text' : ''}`}>
                      {track.title}
                    </span>
                    <span className="library-row-meta">{track.artist} · {track.album}</span>
                  </div>
                  <span className="library-row-duration">{track.duration}</span>
                  <button className="icon-btn library-play" onClick={() => onPlay(track)}>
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
