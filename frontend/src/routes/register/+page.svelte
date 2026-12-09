<script lang="ts">
	import Card from '$lib/components/Card.svelte';
	import Field from '$lib/components/Field.svelte';
	import Button from '$lib/components/Button.svelte';

	let username = $state('');
	let email = $state('');
	let password = $state('');
	let message = $state('');
	let error = $state('');

	async function submit() {
		error = '';
		message = '';
		const res = await fetch('/api/auth/register', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			credentials: 'include',
			body: JSON.stringify({ username, email, password })
		});
		if (res.ok) {
			message = 'Registration submitted, waiting for admin approval';
		} else {
			const data = (await res.json().catch(() => ({}))) as { error?: string };
			error = data.error ?? 'registration failed';
		}
	}
</script>

<div class="box">
	<Card title="Register">
		<form
			class="form"
			onsubmit={(e) => {
				e.preventDefault();
				submit();
			}}
		>
			<Field label="Username" bind:value={username} autocomplete="username" />
			<Field label="Email" type="email" bind:value={email} autocomplete="email" />
			<Field label="Password" type="password" bind:value={password} autocomplete="new-password" />
			{#if error}<div class="error">{error}</div>{/if}
			{#if message}<div class="ok">{message}</div>{/if}
			<Button type="submit" full>Register</Button>
		</form>
		<p class="hint">Already registered? <a href="/login">Sign in</a></p>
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
	.ok {
		font-size: 12px;
		color: var(--good);
	}
	.hint {
		font-size: 12px;
		color: var(--muted);
		text-align: center;
		margin: 14px 0 0;
	}
</style>
