import { useState } from 'react';
import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { SearchIcon } from '../Icons';
import { tracks, albums, artists, genres, playlists } from '../../data/mockData';

const allItems = [
  ...tracks.map(t => ({ ...t, _type: 'track',    _label: t.genre    })),
  ...albums.map(a => ({ ...a, _type: 'album',    _label: a.artist   })),
  ...artists.map(a => ({ ...a, _type: 'artist',  _label: 'Артист'   })),
  ...playlists.map(p => ({ ...p, _type: 'playlist', _label: 'Плейлист' })),
];

function ResultCard({ item, onPlay, onNavigate, currentTrack, isPlaying }) {
  const isTrack  = item._type === 'track';
  const title    = isTrack ? item.title : item.name ?? item.title;
  const isActive = isTrack && currentTrack?.id === item.id;

  const handleClick = () => {
    if (item._type === 'track')    onPlay(item);
    else if (item._type === 'album')    onNavigate('album', item);
    else if (item._type === 'artist')   onNavigate('artist', item);
    else if (item._type === 'playlist') onNavigate('playlist', item);
  };

  return (
    <div
      className={`result-card ${isActive ? 'active' : ''}`}
      onDoubleClick={() => isTrack && onPlay(item)}
      onClick={!isTrack ? handleClick : undefined}
      style={{ cursor: 'pointer' }}
    >
      <AlbumArt
        gradientIndex={item.gradient}
        size="md"
        rounded={item._type === 'artist'}
        playing={isActive && isPlaying}
      />
      <div className="result-card-info">
        <span className={`result-card-title ${isActive ? 'accent-text' : ''}`}>{title}</span>
        <div className="result-card-meta">
          <span className="type-badge">
            {item._type === 'track' ? 'Трек' : item._type === 'album' ? 'Альбом' : item._type === 'artist' ? 'Артист' : 'Плейлист'}
          </span>
          <span>{item._label}</span>
        </div>
      </div>
    </div>
  );
}

export default function SearchView({ query, currentTrack, isPlaying, onPlay, likedTracks, onToggleLike, onNavigate }) {
  const [activeFilter, setActiveFilter] = useState('all');

  const filters = [
    { id: 'all',      label: 'Всё'       },
    { id: 'track',    label: 'Треки'     },
    { id: 'album',    label: 'Альбомы'   },
    { id: 'artist',   label: 'Артисты'   },
    { id: 'playlist', label: 'Плейлисты' },
  ];

  const results = query
    ? allItems.filter(item => {
        const title  = (item.title ?? item.name ?? '').toLowerCase();
        const artist = (item.artist ?? '').toLowerCase();
        const q = query.toLowerCase();
        return (title.includes(q) || artist.includes(q)) &&
               (activeFilter === 'all' || item._type === activeFilter);
      })
    : [];

  const trackResults = results.filter(r => r._type === 'track');
  const otherResults = results.filter(r => r._type !== 'track');

  return (
    <div className="search-view">
      {!query ? (
        <>
          {/* Жанры */}
          <section className="home-section">
            <h3 className="section-title">Обзор по жанрам</h3>
            <div className="genres-grid">
              {genres.map(g => {
                const colors = ['#FF6B6B','#667EEA','#0BC5EA','#FC5C7D','#F7971E','#2C3E50','#DA22FF','#56CCF2'];
                return (
                  <div
                    key={g.id}
                    className="genre-card-search"
                    style={{ background: `linear-gradient(135deg, ${colors[g.gradient % 8]} 0%, rgba(0,0,0,0.5) 100%)` }}
                    onClick={() => onNavigate('allTracks', { genre: g.name, label: g.name })}
                  >
                    <AlbumArt gradientIndex={g.gradient} size={50} style={{
                      position: 'absolute', right: -8, bottom: -8,
                      transform: 'rotate(12deg)', opacity: 0.7,
                    }} />
                    <span className="genre-card-name">{g.name}</span>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Артисты */}
          <section className="home-section">
            <h3 className="section-title">Популярные исполнители</h3>
            <div className="cards-scroll">
              {artists.map(a => (
                <div
                  key={a.id}
                  className="artist-card"
                  onClick={() => onNavigate('artist', a)}
                  style={{ cursor: 'pointer' }}
                >
                  <AlbumArt gradientIndex={a.gradient} size="xl" rounded />
                  <span className="album-card-title">{a.name}</span>
                  <span className="album-card-artist">{a.followers} слушателей</span>
                </div>
              ))}
            </div>
          </section>
        </>
      ) : (
        <>
          <div className="search-results-header">
            <h3 className="section-title">
              Результаты для «<em style={{ fontStyle: 'normal', color: 'var(--accent)' }}>{query}</em>»
            </h3>
            <div className="filter-chips">
              {filters.map(f => (
                <button
                  key={f.id}
                  className={`filter-chip ${activeFilter === f.id ? 'active' : ''}`}
                  onClick={() => setActiveFilter(f.id)}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          {results.length === 0 ? (
            <div className="empty-state">
              <SearchIcon size={48} style={{ color: 'var(--text-muted)', marginBottom: 16 }} />
              <p>Ничего не найдено по запросу «{query}»</p>
            </div>
          ) : (
            <>
              {trackResults.length > 0 && (activeFilter === 'all' || activeFilter === 'track') && (
                <section className="home-section">
                  <h4 className="section-subtitle">Треки</h4>
                  <div className="track-table-header">
                    <span>#</span><span>Название</span><span>Альбом</span>
                    <span>Прослушиваний</span><span style={{ textAlign: 'right' }}>Длина</span>
                  </div>
                  <div className="track-table">
                    {trackResults.map((track, i) => (
                      <TrackRow
                        key={track.id} track={track} index={i}
                        isActive={currentTrack?.id === track.id}
                        isPlaying={isPlaying}
                        onPlay={(t) => onPlay(t, trackResults)}
                        isLiked={likedTracks.has(track.id)}
                        onToggleLike={onToggleLike}
                      />
                    ))}
                  </div>
                </section>
              )}

              {otherResults.length > 0 && (
                <section className="home-section">
                  <h4 className="section-subtitle">Альбомы, артисты, плейлисты</h4>
                  <div className="results-grid">
                    {otherResults.map((item, i) => (
                      <ResultCard
                        key={i} item={item}
                        onPlay={onPlay} onNavigate={onNavigate}
                        currentTrack={currentTrack} isPlaying={isPlaying}
                      />
                    ))}
                  </div>
                </section>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
