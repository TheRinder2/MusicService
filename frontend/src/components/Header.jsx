import { useState } from 'react';
import { SearchIcon, SunIcon, MoonIcon, PersonIcon, SettingsIcon } from './Icons';

export default function Header({ theme, onToggleTheme, activeView, onViewChange, onSearch }) {
  const [query, setQuery] = useState('');

  const handleSearch = (e) => {
    const val = e.target.value;
    setQuery(val);
    onSearch?.(val);
    if (val && activeView !== 'search') onViewChange('search');
  };

  return (
    <header className="app-header">
      {/* Заголовок текущего раздела */}
      <div className="header-left">
        <h2 className="view-title">
          {activeView === 'home'    && 'Главная'}
          {activeView === 'search'  && 'Поиск'}
          {activeView === 'library' && 'Медиатека'}
        </h2>
      </div>

      {/* Поисковая строка — всегда видна в header для удобства */}
      <div className="header-search">
        <SearchIcon size={18} style={{ color: 'var(--text-muted)', flexShrink: 0 }} />
        <input
          className="search-input"
          type="text"
          placeholder="Треки, артисты, альбомы..."
          value={query}
          onChange={handleSearch}
        />
      </div>

      {/* Правая часть: переключатель темы + профиль */}
      <div className="header-right">
        {/* Переключатель тёмная/светлая тема */}
        <button
          className="theme-toggle"
          onClick={onToggleTheme}
          title={theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
        >
          <div className="theme-toggle-track">
            <div className="theme-toggle-thumb">
              {theme === 'dark'
                ? <MoonIcon size={12} style={{ color: 'var(--accent)' }} />
                : <SunIcon  size={12} style={{ color: 'var(--accent)' }} />
              }
            </div>
          </div>
          <span className="theme-label">
            {theme === 'dark' ? 'Тёмная' : 'Светлая'}
          </span>
        </button>

        {/* Аватар пользователя */}
        <div className="user-avatar" title="Профиль">
          <PersonIcon size={18} style={{ color: 'var(--bg-base)' }} />
        </div>
      </div>
    </header>
  );
}
