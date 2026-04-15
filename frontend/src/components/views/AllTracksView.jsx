import { useState, useMemo } from 'react';
import TrackRow from '../TrackRow';
import { tracks as allTracks } from '../../data/mockData';

const SORT_OPTIONS = [
  { id: 'default',  label: 'По умолчанию' },
  { id: 'title',    label: 'По названию'  },
  { id: 'artist',   label: 'По артисту'   },
  { id: 'plays',    label: 'Популярные'   },
  { id: 'duration', label: 'По длине'     },
];

export default function AllTracksView({ currentTrack, isPlaying, onPlay, likedTracks, onToggleLike, filter }) {
  const [sort, setSort]    = useState('default');
  const [genre, setGenre]  = useState(filter?.genre ?? 'all');
  const [search, setSearch] = useState('');

  const genres = ['all', ...new Set(allTracks.map(t => t.genre))];

  const visibleTracks = useMemo(() => {
    let result = [...allTracks];
    if (genre !== 'all') result = result.filter(t => t.genre === genre);
    if (search) result = result.filter(t =>
      t.title.toLowerCase().includes(search.toLowerCase()) ||
      t.artist.toLowerCase().includes(search.toLowerCase())
    );
    switch (sort) {
      case 'title':    result.sort((a, b) => a.title.localeCompare(b.title)); break;
      case 'artist':   result.sort((a, b) => a.artist.localeCompare(b.artist)); break;
      case 'plays':    result.sort((a, b) => parseFloat(b.plays) - parseFloat(a.plays)); break;
      case 'duration': result.sort((a, b) => (b.durationSec ?? 0) - (a.durationSec ?? 0)); break;
      default: break;
    }
    return result;
  }, [sort, genre, search]);

  return (
    <div className="all-tracks-view">
      {/* ── Фильтры ── */}
      <div className="all-tracks-filters">
        {/* Поиск */}
        <input
          className="all-tracks-search"
          type="text"
          placeholder="Поиск в треках..."
          value={search}
          onChange={e => setSearch(e.target.value)}
        />

        {/* Жанры */}
        <div className="filter-chips" style={{ marginTop: 0 }}>
          {genres.map(g => (
            <button
              key={g}
              className={`filter-chip ${genre === g ? 'active' : ''}`}
              onClick={() => setGenre(g)}
            >
              {g === 'all' ? 'Все жанры' : g}
            </button>
          ))}
        </div>

        {/* Сортировка */}
        <select
          className="sort-select"
          value={sort}
          onChange={e => setSort(e.target.value)}
        >
          {SORT_OPTIONS.map(o => (
            <option key={o.id} value={o.id}>{o.label}</option>
          ))}
        </select>
      </div>

      {/* ── Счётчик ── */}
      <p className="all-tracks-count">{visibleTracks.length} треков</p>

      {/* ── Таблица ── */}
      {visibleTracks.length === 0 ? (
        <div className="empty-state"><p>Ничего не найдено</p></div>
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
            {visibleTracks.map((track, i) => (
              <TrackRow
                key={track.id}
                track={track}
                index={i}
                isActive={currentTrack?.id === track.id}
                isPlaying={isPlaying}
                onPlay={(t) => onPlay(t, visibleTracks)}
                isLiked={likedTracks.has(track.id)}
                onToggleLike={onToggleLike}
              />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
