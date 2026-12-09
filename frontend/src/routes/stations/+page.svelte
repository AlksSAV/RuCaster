<script lang="ts">
	import Card from '$lib/components/Card.svelte';
	import Field from '$lib/components/Field.svelte';
	import Button from '$lib/components/Button.svelte';
	import SourceTable from '$lib/components/SourceTable.svelte';
	import type { SourceRow, SourceView, StatusResponse } from '$lib/types';

	let sources = $state<SourceView[]>([]);
	let newMp = $state('');
	let newPass = $state('');
	let message = $state('');

	async function load() {
		try {
			const [srcRes, stRes] = await Promise.all([
				fetch('/api/sources', { credentials: 'include' }),
				fetch('/status', { credentials: 'include' })
			]);
			if (!srcRes.ok) return;
			const rows = (await srcRes.json()) as SourceRow[];
			const live = stRes.ok ? ((await stRes.json()) as StatusResponse).sources : [];
			const byMp = new Map(live.map((s) => [s.mountpoint, s]));
			sources = rows.map((row) => {
				const st = byMp.get(row.mountpoint);
				return {
					id: row.id,
					mountpoint: row.mountpoint,
					owner: row.owner,
					editable: row.editable,
					alive: st?.alive ?? row.connected,
					clients: st?.clients ?? 0,
					bytes_received: st?.bytes_received ?? 0,
					antenna: st?.antenna ?? null
				};
			});
		} catch {
			/* сервер недоступен */
		}
	}

	async function addSource() {
		message = '';
		if (!newMp || !newPass) {
			message = 'mountpoint and password required';
			return;
		}
		const res = await fetch('/api/sources', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			credentials: 'include',
			body: JSON.stringify({ mountpoint: newMp, password: newPass })
		});
		if (res.ok) {
			newMp = '';
			newPass = '';
			await load();
		} else {
			const err = (await res.json().catch(() => ({}))) as { error?: string; detail?: string };
			message = err.error ?? err.detail ?? 'failed';
		}
	}

	async function remove(mp: string) {
		if (!confirm(`Delete ${mp}?`)) return;
		await fetch(`/api/sources/${mp}`, { method: 'DELETE', credentials: 'include' });
		await load();
	}

	$effect(() => {
		load();
		const timer = setInterval(load, 10000);
		return () => clearInterval(timer);
	});
</script>

<h2>Stations</h2>

<div class="stack">
	<Card>
		<form
			class="form"
			onsubmit={(e) => {
				e.preventDefault();
				addSource();
			}}
		>
			<div class="field">
				<Field label="Mountpoint" bind:value={newMp} placeholder="MYBASE" />
			</div>
			<div class="field">
				<Field
					label="Password"
					type="password"
					bind:value={newPass}
					placeholder="strong_password"
					autocomplete="new-password"
				/>
			</div>
			<Button type="submit">Add</Button>
			{#if message}<span class="msg">{message}</span>{/if}
		</form>
	</Card>

	<Card flush>
		<SourceTable {sources} onDelete={remove} />
	</Card>
</div>

<style>
	h2 {
		font-size: 15px;
		margin: 0 0 14px;
	}
	.form {
		display: flex;
		gap: 10px;
		align-items: flex-end;
		flex-wrap: wrap;
	}
	.field {
		min-width: 160px;
	}
	.msg {
		font-size: 12px;
		color: var(--critical);
		padding-bottom: 8px;
	}
</style>
