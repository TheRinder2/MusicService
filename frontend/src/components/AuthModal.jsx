import { useEffect, useState } from 'react';
import { CloseIcon, SparkleIcon } from './Icons';


function getScreenTitle(screen) {
	switch (screen) {
		case 'register': return 'Создать аккаунт';
		case 'resetRequest': return 'Сброс пароля';
		default: return 'Войти в BeatQuest';
	}
}


export default function AuthModal({
	screen,
	onClose,
	onScreenChange,
	onLogin,
	onRegister,
	onRequestReset,
	onDevLogin,
	busy = false,
	error = '',
	debugEnabled = false,
}) {
	const [loginValue, setLoginValue] = useState('demo@beatquest.local');
	const [loginPassword, setLoginPassword] = useState('demo12345');
	const [registerForm, setRegisterForm] = useState({
		displayName: '',
		username: '',
		email: '',
		password: '',
	});
	const [resetEmail, setResetEmail] = useState('demo@beatquest.local');
	const [notice, setNotice] = useState('');
	const [debugResetUrl, setDebugResetUrl] = useState('');

	useEffect(() => {
		setNotice('');
		if (screen !== 'resetRequest') {
			setDebugResetUrl('');
		}
	}, [screen]);

	const handleLogin = async (event) => {
		event.preventDefault();
		setNotice('');
		try {
			await onLogin({
				login: loginValue.trim(),
				password: loginPassword,
			});
		} catch {
			// Родитель уже положил текст ошибки в authError.
		}
	};

	const handleRegister = async (event) => {
		event.preventDefault();
		setNotice('');
		try {
			await onRegister({
				displayName: registerForm.displayName.trim(),
				username: registerForm.username.trim(),
				email: registerForm.email.trim(),
				password: registerForm.password,
			});
		} catch {
			// Родитель уже положил текст ошибки в authError.
		}
	};

	const handleResetRequest = async (event) => {
		event.preventDefault();
		try {
			const response = await onRequestReset({ email: resetEmail.trim() });
			setNotice(response.message);
			setDebugResetUrl(response.debugResetUrl ?? '');
		} catch {
			// Родитель уже положил текст ошибки в authError.
		}
	};

	const renderLogin = () => (
		<form onSubmit={handleLogin} className="modal-body">
			<div className="auth-kicker">
				<SparkleIcon size={16} style={{ color: 'var(--accent)' }} />
				<span>Лайки, история, подписки и плейлисты доступны после входа</span>
			</div>
			<div className="modal-field">
				<label className="modal-label">Email или username</label>
				<input
					className="modal-input"
					name="login"
					type="text"
					value={loginValue}
					onChange={(event) => setLoginValue(event.target.value)}
					placeholder="listener@beatquest.local или listener"
					autoComplete="username"
					autoFocus
				/>
			</div>
			<div className="modal-field">
				<label className="modal-label">Пароль</label>
				<input
					className="modal-input"
					name="password"
					type="password"
					value={loginPassword}
					onChange={(event) => setLoginPassword(event.target.value)}
					placeholder="Минимум 8 символов"
					autoComplete="current-password"
				/>
			</div>
			{notice && <div className="auth-notice">{notice}</div>}
			<div className="auth-links">
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('register')}>
					Нет аккаунта? Зарегистрироваться
				</button>
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('resetRequest')}>
					Забыли пароль?
				</button>
			</div>
			<div className="modal-actions auth-actions">
				{debugEnabled && (
					<button
						type="button"
						className="modal-btn-secondary"
						onClick={async () => {
							try {
								await onDevLogin();
							} catch {
								// Родитель уже положил текст ошибки в authError.
							}
						}}
						disabled={busy}
					>
						Быстрый dev-вход
					</button>
				)}
				<button type="submit" className="modal-btn-primary" disabled={busy || !loginValue.trim() || !loginPassword}>
					{busy ? 'Входим...' : 'Войти'}
				</button>
			</div>
		</form>
	);

	const renderRegister = () => (
		<form onSubmit={handleRegister} className="modal-body">
			<div className="modal-field">
				<label className="modal-label">Отображаемое имя</label>
				<input
					className="modal-input"
					name="displayName"
					type="text"
					value={registerForm.displayName}
					onChange={(event) => setRegisterForm((prev) => ({ ...prev, displayName: event.target.value }))}
					placeholder="Как вас показывать в профиле"
					autoComplete="name"
					autoFocus
				/>
			</div>
			<div className="modal-field">
				<label className="modal-label">Username</label>
				<input
					className="modal-input"
					name="username"
					type="text"
					value={registerForm.username}
					onChange={(event) => setRegisterForm((prev) => ({ ...prev, username: event.target.value }))}
					placeholder="beatquest_user"
					autoComplete="username"
				/>
			</div>
			<div className="modal-field">
				<label className="modal-label">Email</label>
				<input
					className="modal-input"
					name="email"
					type="email"
					value={registerForm.email}
					onChange={(event) => setRegisterForm((prev) => ({ ...prev, email: event.target.value }))}
					placeholder="listener@beatquest.local"
					autoComplete="email"
				/>
			</div>
			<div className="modal-field">
				<label className="modal-label">Пароль</label>
				<input
					className="modal-input"
					name="password"
					type="password"
					value={registerForm.password}
					onChange={(event) => setRegisterForm((prev) => ({ ...prev, password: event.target.value }))}
					placeholder="Надёжный пароль"
					autoComplete="new-password"
				/>
			</div>
			<div className="auth-links">
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('login')}>
					Уже есть аккаунт? Войти
				</button>
			</div>
			<div className="modal-actions auth-actions">
				<button type="button" className="modal-btn-secondary" onClick={() => onScreenChange('login')}>
					Назад
				</button>
				<button
					type="submit"
					className="modal-btn-primary"
					disabled={busy || !registerForm.displayName.trim() || !registerForm.username.trim() || !registerForm.email.trim() || !registerForm.password}
				>
					{busy ? 'Создаём...' : 'Создать аккаунт'}
				</button>
			</div>
		</form>
	);

	const renderResetRequest = () => (
		<form onSubmit={handleResetRequest} className="modal-body">
			<p className="auth-copy">
				Введите email аккаунта. Мы отправим письмо со ссылкой на отдельную страницу смены пароля.
			</p>
			<div className="modal-field">
				<label className="modal-label">Email</label>
				<input
					className="modal-input"
					name="email"
					type="email"
					value={resetEmail}
					onChange={(event) => setResetEmail(event.target.value)}
					placeholder="listener@beatquest.local"
					autoComplete="email"
					autoFocus
				/>
			</div>
			{notice && <div className="auth-notice">{notice}</div>}
			{debugResetUrl && (
				<div className="auth-debug-card">
					<span className="auth-debug-label">Локальная разработка</span>
					<p className="auth-debug-copy">
						В dev-режиме можно сразу открыть форму сброса, не заходя в Mailpit.
					</p>
					<button
						type="button"
						className="auth-link-btn"
						onClick={() => window.location.assign(debugResetUrl)}
					>
						Открыть форму сброса
					</button>
				</div>
			)}
			<div className="auth-links">
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('login')}>
					Вернуться ко входу
				</button>
			</div>
			<div className="modal-actions auth-actions">
				<button type="button" className="modal-btn-secondary" onClick={() => onScreenChange('login')}>
					Назад
				</button>
				<button type="submit" className="modal-btn-primary" disabled={busy || !resetEmail.trim()}>
					{busy ? 'Отправляем...' : 'Получить ссылку'}
				</button>
			</div>
		</form>
	);

	return (
		<div className="modal-overlay">
			<div className="modal-dialog auth-dialog">
				<div className="modal-header">
					<div className="auth-title-wrap">
						<h2 className="modal-title">{getScreenTitle(screen)}</h2>
						{error ? <p className="auth-error">{error}</p> : null}
					</div>
					<button className="icon-btn" type="button" onClick={onClose} title="Закрыть">
						<CloseIcon size={20} />
					</button>
				</div>
				{screen === 'register' && renderRegister()}
				{screen === 'resetRequest' && renderResetRequest()}
				{screen === 'login' && renderLogin()}
			</div>
		</div>
	);
}
