<script lang="ts">
	import Card from '$lib/components/Card.svelte';
	import Field from '$lib/components/Field.svelte';
	import Button from '$lib/components/Button.svelte';

	let login = $state('');
	let password = $state('');
	let error = $state('');
	let loading = $state(false);

	async function submit() {
		error = '';
		loading = true;
		try {
			const res = await fetch('/api/auth/login', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				credentials: 'include',
				body: JSON.stringify({ username: login, password })
			});
			if (res.ok) {
				window.location.href = '/dashboard';
			} else {
				const data = (await res.json().catch(() => ({}))) as { error?: string };
				error = data.error ?? 'login failed';
			}
		} catch {
			error = 'server unavailable';
		} finally {
			loading = false;
		}
	}
</script>

<div class="box">
	<Card title="Sign in">
		<form
			class="form"
			onsubmit={(e) => {
				e.preventDefault();
				submit();
			}}
		>
			<Field label="Username or email" bind:value={login} autocomplete="username" />
			<Field
				label="Password"
				type="password"
				bind:value={password}
				autocomplete="current-password"
			/>
			{#if error}<div class="error">{error}</div>{/if}
			<Button type="submit" full disabled={loading}>Login</Button>
		</form>
		<p class="hint">No account? <a href="/register">Register</a></p>
	</Card>
</div>

<style>
	.box {
		max-width: 360px;
		margin: 60px auto;
	}
	.form {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.error {
		font-size: 12px;
		color: var(--critical);
	}
	.hint {
		font-size: 12px;
		color: var(--muted);
		text-align: center;
		margin: 14px 0 0;
	}
</style>
