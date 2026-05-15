import { SearchIcon, SunIcon, MoonIcon, PersonIcon, ChevronLeftIcon } from './Icons';


function getTitle(view, navData) {
	switch (view) {
		case 'home': return 'Главная';
		case 'wave': return 'Волна';
		case 'search': return 'Поиск';
		case 'library': return 'Медиатека';
		case 'profile': return 'Профиль';
		case 'playlist': return navData?.name ?? 'Плейлист';
		case 'album': return navData?.title ?? 'Альбом';
		case 'artist': return navData?.name ?? 'Артист';
		case 'allTracks': return navData?.label ?? 'Все треки';
		default: return 'BeatQuest';
	}
}


export default function Header({
	theme,
	onToggleTheme,
	activeView,
	navData,
	onSearch,
	canGoBack,
	onGoBack,
	onOpenProfile,
	onOpenAuth,
	isAuthenticated,
	profile,
	searchQuery = '',
}) {
	const handleSearch = (event) => {
		const value = event.target.value;
		onSearch?.(value);
	};

	return (
		<header className="app-header">
			<div className="header-left">
				{canGoBack && (
					<button className="back-btn" onClick={onGoBack} title="Назад">
						<ChevronLeftIcon size={20} />
					</button>
				)}
				<h2 className="view-title">{getTitle(activeView, navData)}</h2>
			</div>

			<div className="header-search">
				<SearchIcon size={18} style={{ color: 'var(--text-muted)', flexShrink: 0 }} />
				<input
					className="search-input"
					type="text"
					placeholder="Треки, артисты, альбомы..."
					value={searchQuery}
					onChange={handleSearch}
				/>
				{searchQuery && (
					<button
						className="search-clear"
						onClick={() => onSearch?.('')}
						title="Очистить"
						aria-label="Очистить поиск"
					>
						×
					</button>
				)}
			</div>

			<div className="header-right">
				<button
					className="theme-toggle"
					onClick={(event) => onToggleTheme?.(event)}
					title={theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
					aria-label={theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
				>
					<div className="theme-toggle-track">
						<div className="theme-toggle-thumb">
							{theme === 'dark'
								? <MoonIcon size={12} style={{ color: 'var(--accent)' }} />
								: <SunIcon size={12} style={{ color: 'var(--accent)' }} />
							}
						</div>
					</div>
					<span className="theme-label">
						{theme === 'dark' ? 'Тёмная' : 'Светлая'}
					</span>
				</button>

				{isAuthenticated ? (
					<button className="auth-chip" onClick={onOpenProfile} title="Открыть профиль" aria-label="Открыть профиль">
						<div className="user-avatar">
							<PersonIcon size={18} style={{ color: 'var(--bg-base)' }} />
						</div>
						<div className="auth-chip-copy">
							<span className="auth-chip-label">{profile?.displayName ?? 'Профиль'}</span>
							<span className="auth-chip-sub">{profile?.handle ?? '@listener'}</span>
						</div>
					</button>
				) : (
					<button className="auth-primary-btn" onClick={onOpenAuth} aria-label="Войти">
						<PersonIcon size={16} />
						Войти
					</button>
				)}
			</div>
		</header>
	);
}
