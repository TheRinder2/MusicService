import { HomeIcon, SearchIcon, LibraryIcon, HeartIcon, PlusIcon, NoteIcon } from './Icons';
import AlbumArt from './AlbumArt';

const navItems = [
  { id: 'home',    label: 'Главная',   Icon: HomeIcon    },
  { id: 'search',  label: 'Поиск',     Icon: SearchIcon  },
  { id: 'library', label: 'Медиатека', Icon: LibraryIcon },
];

export default function Sidebar({ activeView, onViewChange, playlists = [], onOpenPlaylist, onCreatePlaylist, currentTrack }) {
  return (
    <aside className="sidebar">
      {/* Логотип */}
      <div className="sidebar-logo">
        <div className="logo-icon">
          <NoteIcon size={18} style={{ color: 'var(--bg-base)' }} />
        </div>
        <span className="logo-text">BeatQuest</span>
      </div>

      {/* Основная навигация */}
      <nav className="sidebar-nav">
        {navItems.map(({ id, label, Icon }) => (
          <button
            key={id}
            className={`nav-item ${activeView === id ? 'active' : ''}`}
            onClick={() => onViewChange(id)}
          >
            <Icon size={22} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="sidebar-divider" />

      {/* Плейлисты */}
      <div className="sidebar-section">
        <div className="sidebar-section-header">
          <span>Плейлисты</span>
          <button className="icon-btn" onClick={onCreatePlaylist} title="Создать плейлист">
            <PlusIcon size={18} />
          </button>
        </div>

        <div className="playlist-list">
          {/* «Любимые треки» — специальная запись */}
          <button className="playlist-item liked-songs" onClick={() => onViewChange('library')}>
            <div className="liked-songs-icon">
              <HeartIcon filled size={14} style={{ color: '#fff' }} />
            </div>
            <div className="playlist-info">
              <span className="playlist-name">Любимые треки</span>
              <span className="playlist-meta">Плейлист</span>
            </div>
          </button>

          {/* Пользовательские плейлисты — кликабельные */}
          {playlists.filter(p => p.id !== 'liked').map(pl => (
            <button
              key={pl.id}
              className="playlist-item"
              onClick={() => onOpenPlaylist(pl)}
              title={pl.name}
            >
              <AlbumArt gradientIndex={pl.gradient} size="xs" />
              <div className="playlist-info">
                <span className="playlist-name">{pl.name}</span>
                <span className="playlist-meta">{pl.tracks?.length ?? pl.trackCount} треков</span>
              </div>
            </button>
          ))}

          {/* Кнопка создания в конце списка */}
          <button className="playlist-item create-item" onClick={onCreatePlaylist}>
            <div className="create-playlist-icon">
              <PlusIcon size={16} style={{ color: 'var(--text-muted)' }} />
            </div>
            <div className="playlist-info">
              <span className="playlist-name" style={{ color: 'var(--text-muted)' }}>Новый плейлист</span>
            </div>
          </button>
        </div>
      </div>

      {/* Текущий трек — мини-превью внизу сайдбара */}
      {currentTrack && (
        <div className="sidebar-now-playing">
          <AlbumArt gradientIndex={currentTrack.gradient} size="xs" />
          <div className="playlist-info" style={{ flex: 1, minWidth: 0 }}>
            <span className="playlist-name" style={{ fontSize: 12 }}>{currentTrack.title}</span>
            <span className="playlist-meta">{currentTrack.artist}</span>
          </div>
          <div className="now-playing-dot" />
        </div>
      )}
    </aside>
  );
}
