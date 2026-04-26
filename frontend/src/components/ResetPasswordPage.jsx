import { useEffect, useState } from 'react';


// This page handles direct email links so reset-password works even without opening the auth modal first.
export default function ResetPasswordPage({
	initialToken = '',
	onConfirmReset,
	onGoHome,
	busy = false,
	error = '',
}) {
	const [password, setPassword] = useState('');
	const [confirmPassword, setConfirmPassword] = useState('');
	const [notice, setNotice] = useState('');
	const [localError, setLocalError] = useState('');

	useEffect(() => {
		setLocalError('');
		setNotice('');
	}, [initialToken]);

	const handleSubmit = async (event) => {
		event.preventDefault();
		setNotice('');
		setLocalError('');

		if (!initialToken.trim()) {
			setLocalError('Ссылка для сброса пароля неполная или повреждена. Запросите новую ссылку.');
			return;
		}

		if (!password) {
			setLocalError('Введите новый пароль.');
			return;
		}

		if (password !== confirmPassword) {
			setLocalError('Пароли не совпадают.');
			return;
		}

		try {
			await onConfirmReset({
				token: initialToken.trim(),
				password,
			});
			setPassword('');
			setConfirmPassword('');
			setNotice('Пароль обновлён. Открываем вход...');
			onGoHome('login');
		} catch {
			// Текст ошибки уже приходит сверху из App.
		}
	};

	if (!initialToken.trim()) {
		return (
			<div className="reset-page">
				<div className="reset-page-card">
					<div className="reset-page-copy">
						<span className="reset-page-kicker">BeatQuest Account</span>
						<h1 className="reset-page-title">Ссылка недоступна</h1>
						<p className="reset-page-subtitle">
							Похоже, ссылка для сброса пароля неполная или уже не подходит. Запросите новую и попробуйте ещё раз.
						</p>
					</div>
					<div className="reset-page-actions reset-page-actions-start">
						<button type="button" className="modal-btn-secondary" onClick={() => onGoHome()}>
							На главную
						</button>
						<button type="button" className="modal-btn-secondary" onClick={() => onGoHome('resetRequest')}>
							Запросить новую ссылку
						</button>
						<button type="button" className="modal-btn-primary" onClick={() => onGoHome('login')}>
							Открыть вход
						</button>
					</div>
				</div>
			</div>
		);
	}

	return (
		<div className="reset-page">
			<div className="reset-page-card">
				<div className="reset-page-copy">
					<span className="reset-page-kicker">BeatQuest Account</span>
					<h1 className="reset-page-title">Смена пароля</h1>
					<p className="reset-page-subtitle">
						Откройте письмо, убедитесь что ссылка свежая, и задайте новый пароль для аккаунта.
					</p>
				</div>

				<form className="reset-page-form" onSubmit={handleSubmit}>
					<div className="modal-field">
						<label className="modal-label">Новый пароль</label>
						<input
							className="modal-input"
							type="password"
							value={password}
							onChange={(event) => setPassword(event.target.value)}
							placeholder="Минимум 8 символов"
							autoComplete="new-password"
							autoFocus
						/>
					</div>
					<div className="modal-field">
						<label className="modal-label">Повторите пароль</label>
						<input
							className="modal-input"
							type="password"
							value={confirmPassword}
							onChange={(event) => setConfirmPassword(event.target.value)}
							placeholder="Повторите новый пароль"
							autoComplete="new-password"
						/>
					</div>

					{localError ? <div className="auth-error reset-page-error">{localError}</div> : null}
					{!localError && error ? <div className="auth-error reset-page-error">{error}</div> : null}
					{notice ? <div className="auth-notice">{notice}</div> : null}

					<div className="reset-page-actions">
						<button type="button" className="modal-btn-secondary" onClick={() => onGoHome()}>
							На главную
						</button>
						<button
							type="button"
							className="modal-btn-secondary"
							onClick={() => onGoHome('resetRequest')}
						>
							Запросить новую ссылку
						</button>
						<button type="submit" className="modal-btn-primary" disabled={busy || !password || !confirmPassword}>
							{busy ? 'Обновляем...' : 'Сменить пароль'}
						</button>
					</div>
				</form>
			</div>
		</div>
	);
}
