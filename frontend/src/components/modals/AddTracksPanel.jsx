import { useState, useMemo } from 'react';
import AlbumArt from '../AlbumArt';
import { CloseIcon, PlusIcon, CheckIcon, SearchIcon } from '../Icons';
import { tracks as allTracks } from '../../data/mockData';

export default function AddTracksPanel({ playlist, onClose, onAdd }) {
  const [search, setSearch] = useState('');
  // Множество id треков, уже добавленных в этой сессии (для анимации)
  const [justAdded, setJustAdded] = useState(new Set());

  // Множество id уже существующих треков в плейлисте
  const existingIds = useMemo(
    () => new Set((playlist.tracks ?? []).map(t => t.id)),
    [playlist.tracks]
  );

  const filtered = useMemo(() => {
    if (!search.trim()) return allTracks;
    const q = search.toLowerCase();
    return allTracks.filter(t =>
      t.title.toLowerCase().includes(q) ||
      t.artist.toLowerCase().includes(q) ||
      t.genre.toLowerCase().includes(q)
    );
  }, [search]);

  const handleAdd = (track) => {
    if (existingIds.has(track.id) || justAdded.has(track.id)) return;
    onAdd(track);
    setJustAdded(prev => new Set(prev).add(track.id));
  };

  const isInPlaylist = (id) => existingIds.has(id) || justAdded.has(id);

  return (
    <>
      {/* Полупрозрачный оверлей */}
      <div className="queue-overlay" onClick={onClose} />

      {/* Панель */}
      <aside className="add-tracks-panel open">
        {/* Шапка */}
        <div className="queue-header">
          <div>
            <h3 className="queue-title">Добавить треки</h3>
            <p className="add-tracks-subtitle">в «{playlist.name}»</p>
          </div>
          <button className="icon-btn" onClick={onClose} title="Закрыть">
            <CloseIcon size={20} />
          </button>
        </div>

        {/* Поиск */}
        <div className="add-tracks-search-wrap">
          <SearchIcon size={16} style={{ color: 'var(--text-muted)', flexShrink: 0 }} />
          <input
            className="add-tracks-search"
            type="text"
            placeholder="Найти трек..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            autoFocus
          />
          {search && (
            <button className="search-clear" onClick={() => setSearch('')}>×</button>
          )}
        </div>

        {/* Счётчик */}
        <div className="add-tracks-count">
          {filtered.length} треков · {justAdded.size} добавлено
        </div>

        {/* Список треков */}
        <div className="add-tracks-list">
          {filtered.length === 0 ? (
            <div className="empty-state" style={{ padding: '40px 20px' }}>
              <SearchIcon size={36} style={{ color: 'var(--text-muted)', marginBottom: 12 }} />
              <p>Ничего не найдено</p>
            </div>
          ) : (
            filtered.map(track => {
              const inList = isInPlaylist(track.id);
              const wasJustAdded = justAdded.has(track.id);
              return (
                <div
                  key={track.id}
                  className={`add-track-item ${inList ? 'in-playlist' : ''}`}
                >
                  <AlbumArt gradientIndex={track.gradient} size="xs" />
                  <div className="add-track-info">
                    <span className="add-track-title">{track.title}</span>
                    <span className="add-track-meta">{track.artist} · {track.genre}</span>
                  </div>
                  <span className="add-track-duration">{track.duration}</span>
                  <button
                    className={`add-track-btn ${inList ? 'added' : ''}`}
                    onClick={() => handleAdd(track)}
                    disabled={inList}
                    title={inList ? 'Уже в плейлисте' : 'Добавить'}
                  >
                    {inList
                      ? <CheckIcon size={15} />
                      : <PlusIcon  size={15} />
                    }
                  </button>
                </div>
              );
            })
          )}
        </div>
      </aside>
    </>
  );
}
