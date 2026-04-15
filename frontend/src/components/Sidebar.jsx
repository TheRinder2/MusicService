import { HomeIcon, SearchIcon, LibraryIcon, HeartIcon, PlusIcon, NoteIcon } from './Icons';
import AlbumArt from './AlbumArt';
import { playlists } from '../data/mockData';

const navItems = [
  { id: 'home',    label: 'Главная',    Icon: HomeIcon    },
  { id: 'search',  label: 'Поиск',      Icon: SearchIcon  },
  { id: 'library', label: 'Медиатека',  Icon: LibraryIcon },
];

export default function Sidebar({ activeView, onViewChange, currentTrack }) {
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

      {/* Разделитель */}
      <div className="sidebar-divider" />

      {/* Секция Плейлистов */}
      <div className="sidebar-section">
        <div className="sidebar-section-header">
          <span>Плейлисты</span>
          <button className="icon-btn" title="Создать плейлист">
            <PlusIcon size={18} />
          </button>
        </div>

        <div className="playlist-list">
          {/* Специальный пункт «Любимые треки» */}
          <button className="playlist-item liked-songs">
            <div className="liked-songs-icon">
              <HeartIcon filled size={14} style={{ color: '#fff' }} />
            </div>
            <div className="playlist-info">
              <span className="playlist-name">Любимые треки</span>
              <span className="playlist-meta">156 треков</span>
            </div>
          </button>

          {/* Пользовательские плейлисты */}
          {playlists.filter(p => p.id !== 'liked').map(pl => (
            <button key={pl.id} className="playlist-item">
              <AlbumArt gradientIndex={pl.gradient} size="xs" />
              <div className="playlist-info">
                <span className="playlist-name">{pl.name}</span>
                <span className="playlist-meta">{pl.trackCount} треков</span>
              </div>
            </button>
          ))}
        </div>
      </div>
    </aside>
  );
}
