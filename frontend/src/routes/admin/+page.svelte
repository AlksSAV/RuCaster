<script lang="ts">
	import Card from '$lib/components/Card.svelte';
	import Table from '$lib/components/Table.svelte';
	import Button from '$lib/components/Button.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';

	interface AdminUser {
		username: string;
		email: string;
		role: string;
		status: string;
		quotas: { sources: number; substitutions: number };
		can_record: boolean;
		created_at: string | null;
	}

	let users = $state<AdminUser[]>([]);
	let error = $state('');
	let message = $state('');
	// локальный черновик квот: username -> {sources, substitutions}
	let drafts = $state<Record<string, { sources: number; substitutions: number }>>({});

	function statusTone(status: string): 'good' | 'bad' | 'warn' | 'neutral' {
		if (status === 'active') return 'good';
		if (status === 'blocked') return 'bad';
		if (status === 'pending') return 'warn';
		return 'neutral';
	}

	async function load() {
		const res = await fetch('/api/users', { credentials: 'include' });
		if (res.status === 401 || res.status === 403) {
			// не авторизован или не админ — уходим на дашборд
			window.location.href = '/dashboard';
			return;
		}
		if (!res.ok) {
			error = 'failed to load users';
			return;
		}
		error = '';
		users = (await res.json()) as AdminUser[];
		drafts = Object.fromEntries(
			users.map((u) => [
				u.username,
				{
					sources: u.quotas?.sources ?? 0,
					substitutions: u.quotas?.substitutions ?? 0
				}
			])
		);
	}

	async function act(username: string, action: string) {
		const res = await fetch(`/api/users/${username}/${action}`, {
			method: 'POST',
			credentials: 'include'
		});
		if (!res.ok) message = `${action} failed: ${res.status}`;
		else message = '';
		await load();
	}

	async function saveQuota(username: string) {
		const d = drafts[username];
		const res = await fetch(`/api/users/${username}/quota`, {
			method: 'PATCH',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({
				quotas_sources: d.sources,
				quotas_substitutions: d.substitutions
			})
		});
		message = res.ok ? '' : `quota update failed: ${res.status}`;
		await load();
	}

	async function toggleRecord(username: string, value: boolean) {
		const res = await fetch(`/api/users/${username}/can-record`, {
			method: 'POST',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ can_record: value })
		});
		message = res.ok ? '' : `can-record update failed: ${res.status}`;
		await load();
	}

	async function remove(username: string) {
		if (!confirm(`Delete user ${username}?`)) return;
		const res = await fetch(`/api/users/${username}`, {
			method: 'DELETE',
			credentials: 'include'
		});
		if (res.status === 409) message = 'user has sources — delete them first';
		else if (!res.ok) message = `delete failed: ${res.status}`;
		else message = '';
		await load();
	}

	$effect(() => {
		load();
	});
</script>

<h2>Users</h2>

{#if error}
	<Card><span class="empty">{error}</span></Card>
{:else}
	{#if message}
		<div class="banner">{message}</div>
	{/if}
	<Card flush>
		<Table
			head={[
				'Username',
				'Email',
				'Role',
				'Status',
				'Quota: sources',
				'Quota: subst.',
				'Record',
				''
			]}
			empty={users.length === 0}
			emptyText="No users"
		>
			{#each users as u (u.username)}
				<tr>
					<td><strong>{u.username}</strong></td>
					<td>{u.email}</td>
					<td>{u.role}</td>
					<td><StatusBadge label={u.status} tone={statusTone(u.status)} /></td>
					<td>
						<input
							type="number"
							min="0"
							class="quota"
							bind:value={drafts[u.username].sources}
							disabled={u.role === 'admin'}
						/>
					</td>
					<td>
						<input
							type="number"
							min="0"
							class="quota"
							bind:value={drafts[u.username].substitutions}
							disabled={u.role === 'admin'}
						/>
					</td>
					<td>
						<input
							type="checkbox"
							checked={u.can_record}
							disabled={u.role === 'admin'}
							onchange={(e) => toggleRecord(u.username, (e.target as HTMLInputElement).checked)}
						/>
					</td>
					<td class="actions">
						{#if u.role !== 'admin'}
							<Button size="sm" onclick={() => saveQuota(u.username)}>Save</Button>
						{/if}
						{#if u.status === 'pending'}
							<Button size="sm" onclick={() => act(u.username, 'approve')}>Approve</Button>
							<Button size="sm" variant="danger" onclick={() => act(u.username, 'reject')}>
								Reject
							</Button>
						{:else if u.status === 'blocked'}
							<Button size="sm" onclick={() => act(u.username, 'unblock')}>Unblock</Button>
						{:else if u.role !== 'admin'}
							<Button size="sm" variant="danger" onclick={() => act(u.username, 'block')}>
								Block
							</Button>
						{/if}
						{#if u.role !== 'admin'}
							<Button size="sm" variant="danger" onclick={() => remove(u.username)}>
								Delete
							</Button>
						{/if}
					</td>
				</tr>
			{/each}
		</Table>
	</Card>
{/if}

<style>
	h2 {
		font-size: 15px;
		margin: 0 0 14px;
	}
	.banner {
		background: var(--critical-bg);
		color: var(--critical);
		font-size: 12.5px;
		padding: 8px 12px;
		border-radius: 8px;
		margin-bottom: 12px;
	}
	.quota {
		width: 64px;
		padding: 3px 6px;
		font-size: 12.5px;
		border: 1px solid var(--hairline);
		border-radius: 6px;
		background: var(--surface);
		color: inherit;
	}
	.actions {
		white-space: nowrap;
	}
	.actions :global(button + button) {
		margin-left: 6px;
	}
	.empty {
		color: var(--muted);
	}
</style>
