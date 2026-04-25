import { useEffect, useState } from 'react';


// This page handles direct email links so reset-password works even without opening the auth modal first.
export default function ResetPasswordPage({
	initialToken = '',
	onConfirmReset,
	onGoHome,
	busy = false,
	error = '',
}) {
	const [token, setToken] = useState(initialToken);
	const [password, setPassword] = useState('');
	const [notice, setNotice] = useState('');

	useEffect(() => {
		setToken(initialToken);
	}, [initialToken]);

	const handleSubmit = async (event) => {
		event.preventDefault();
		setNotice('');
		try {
			const response = await onConfirmReset({
				token: token.trim(),
				password,
			});
			setPassword('');
			setNotice(response.message || 'Пароль обновлён. Теперь можно войти с новым паролем.');
		} catch {
			// Текст ошибки уже приходит сверху из App.
		}
	};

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
						<label className="modal-label">Reset token</label>
						<input
							className="modal-input"
							type="text"
							value={token}
							onChange={(event) => setToken(event.target.value)}
							placeholder="Token из письма или debug URL"
							autoComplete="one-time-code"
							autoFocus={!initialToken}
						/>
					</div>
					<div className="modal-field">
						<label className="modal-label">Новый пароль</label>
						<input
							className="modal-input"
							type="password"
							value={password}
							onChange={(event) => setPassword(event.target.value)}
							placeholder="Минимум 8 символов"
							autoComplete="new-password"
							autoFocus={Boolean(initialToken)}
						/>
					</div>

					{error ? <div className="auth-error reset-page-error">{error}</div> : null}
					{notice ? <div className="auth-notice">{notice}</div> : null}

					<div className="reset-page-actions">
						<button type="button" className="modal-btn-secondary" onClick={() => onGoHome()}>
							На главную
						</button>
						<button
							type="button"
							className="modal-btn-secondary"
							onClick={() => onGoHome('login')}
						>
							Открыть вход
						</button>
						<button type="submit" className="modal-btn-primary" disabled={busy || !token.trim() || !password}>
							{busy ? 'Обновляем...' : 'Сменить пароль'}
						</button>
					</div>
				</form>
			</div>
		</div>
	);
}
