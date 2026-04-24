import { useEffect, useState } from 'react';
import { CloseIcon, SparkleIcon } from './Icons';


function getScreenTitle(screen) {
	switch (screen) {
		case 'register': return 'Создать аккаунт';
		case 'resetRequest': return 'Сброс пароля';
		case 'resetConfirm': return 'Новый пароль';
		default: return 'Войти в BeatQuest';
	}
}


function extractToken(resetUrl) {
	if (!resetUrl || !resetUrl.includes('token=')) {
		return '';
	}
	return resetUrl.split('token=', 1)[1] ? resetUrl.split('token=')[1] : '';
}


export default function AuthModal({
	screen,
	onClose,
	onScreenChange,
	onLogin,
	onRegister,
	onRequestReset,
	onConfirmReset,
	onDevLogin,
	busy = false,
	error = '',
	debugEnabled = false,
}) {
	const [loginEmail, setLoginEmail] = useState('demo@beatquest.local');
	const [loginPassword, setLoginPassword] = useState('demo12345');
	const [registerForm, setRegisterForm] = useState({
		displayName: '',
		username: '',
		email: '',
		password: '',
	});
	const [resetEmail, setResetEmail] = useState('demo@beatquest.local');
	const [resetToken, setResetToken] = useState('');
	const [resetPassword, setResetPassword] = useState('');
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
				email: loginEmail.trim(),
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
			if (response.debugResetUrl) {
				const token = extractToken(response.debugResetUrl);
				setResetToken(token);
			}
		} catch {
			// Родитель уже положил текст ошибки в authError.
		}
	};

	const handleResetConfirm = async (event) => {
		event.preventDefault();
		try {
			await onConfirmReset({
				token: resetToken.trim(),
				password: resetPassword,
			});
			setResetPassword('');
			setNotice('Пароль обновлён. Теперь войдите с новым паролем.');
			onScreenChange('login');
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
				<label className="modal-label">Email</label>
				<input
					className="modal-input"
					type="email"
					value={loginEmail}
					onChange={(event) => setLoginEmail(event.target.value)}
					placeholder="listener@beatquest.local"
					autoComplete="email"
					autoFocus
				/>
			</div>
			<div className="modal-field">
				<label className="modal-label">Пароль</label>
				<input
					className="modal-input"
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
				<button type="submit" className="modal-btn-primary" disabled={busy || !loginEmail.trim() || !loginPassword}>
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
				Введите email аккаунта. В debug-режиме backend вернёт test-only ссылку для локального сброса пароля.
			</p>
			<div className="modal-field">
				<label className="modal-label">Email</label>
				<input
					className="modal-input"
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
					<span className="auth-debug-label">Debug reset URL</span>
					<code className="auth-debug-value">{debugResetUrl}</code>
					<button
						type="button"
						className="auth-link-btn"
						onClick={() => onScreenChange('resetConfirm')}
					>
						Перейти к вводу нового пароля
					</button>
				</div>
			)}
			<div className="auth-links">
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('login')}>
					Вернуться ко входу
				</button>
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('resetConfirm')}>
					У меня уже есть reset token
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

	const renderResetConfirm = () => (
		<form onSubmit={handleResetConfirm} className="modal-body">
			<div className="modal-field">
				<label className="modal-label">Reset token</label>
				<input
					className="modal-input"
					type="text"
					value={resetToken}
					onChange={(event) => setResetToken(event.target.value)}
					placeholder="Вставьте token из debug URL"
					autoComplete="one-time-code"
					autoFocus
				/>
			</div>
			<div className="modal-field">
				<label className="modal-label">Новый пароль</label>
				<input
					className="modal-input"
					type="password"
					value={resetPassword}
					onChange={(event) => setResetPassword(event.target.value)}
					placeholder="Минимум 8 символов"
					autoComplete="new-password"
				/>
			</div>
			{notice && <div className="auth-notice">{notice}</div>}
			<div className="auth-links">
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('resetRequest')}>
					Назад к запросу ссылки
				</button>
				<button type="button" className="auth-link-btn" onClick={() => onScreenChange('login')}>
					Вернуться ко входу
				</button>
			</div>
			<div className="modal-actions auth-actions">
				<button type="button" className="modal-btn-secondary" onClick={() => onScreenChange('login')}>
					Отмена
				</button>
				<button type="submit" className="modal-btn-primary" disabled={busy || !resetToken.trim() || !resetPassword}>
					{busy ? 'Обновляем...' : 'Сменить пароль'}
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
				{screen === 'resetConfirm' && renderResetConfirm()}
				{screen === 'login' && renderLogin()}
			</div>
		</div>
	);
}
