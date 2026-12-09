<script lang="ts">
	import KpiCard from '$lib/components/KpiCard.svelte';
	import ClientTable from '$lib/components/ClientTable.svelte';
	import Card from '$lib/components/Card.svelte';
	import { onWs, wsConnected } from '$lib/api/ws';
	import { fmtRate } from '$lib/format';
	import type { ClientRow, Position, StatusResponse } from '$lib/types';

	let error = $state(false);
	let status = $state<StatusResponse | null>(null);
	let clients = $state<ClientRow[]>([]);
	let positions = $state<Position[]>([]);
	let rate = $state<number | null>(null);

	// Для расчёта скорости: предыдущий суммарный счётчик байт и время замера.
	let prevBytes: number | null = null;
	let prevAt = 0;

	function updateRate(totalBytes: number) {
		const now = performance.now();
		if (prevBytes != null && now > prevAt) {
			const delta = totalBytes - prevBytes;
			const dt = (now - prevAt) / 1000;
			// Отрицательная дельта — источник переподключился, счётчик сброшен.
			if (delta >= 0 && dt > 0) rate = delta / dt;
		}
		prevBytes = totalBytes;
		prevAt = now;
	}

	async function load() {
		if (typeof document !== 'undefined' && document.hidden) return;
		try {
			const [stRes, clRes, posRes] = await Promise.all([
				fetch('/status', { credentials: 'include' }),
				fetch('/clients', { credentials: 'include' }),
				fetch('/positions', { credentials: 'include' })
			]);
			if (!stRes.ok) throw new Error('status not ok');
			status = (await stRes.json()) as StatusResponse;
			if (clRes.ok) clients = (await clRes.json()) as ClientRow[];
			if (posRes.ok) positions = (await posRes.json()) as Position[];
			updateRate((status.sources ?? []).reduce((sum, s) => sum + s.bytes_received, 0));
			error = false;
		} catch {
			error = true;
		}
	}

	// T-006: мгновенный refresh по push-событиям; polling остаётся fallback
	$effect(() => {
		return onWs((msg) => {
			if (
				msg.type === 'source_connected' ||
				msg.type === 'source_disconnected' ||
				msg.type === 'client_connected' ||
				msg.type === 'client_disconnected'
			) {
				load();
			}
		});
	});

	$effect(() => {
		load();
		const timer = setInterval(load, 5000);
		return () => clearInterval(timer);
	});
</script>

<section class="kpi-row">
	<KpiCard
		label="Status"
		value={error ? 'NO LINK' : status?.running ? 'ONLINE' : 'OFFLINE'}
		tone={error ? 'bad' : status?.running ? 'good' : 'default'}
	>
		{#snippet badge()}
			{#if $wsConnected}<span class="live" title="WebSocket connected">● live</span>{/if}
		{/snippet}
	</KpiCard>
	<KpiCard label="Sources" value={status?.sources?.length ?? 0} />
	<KpiCard label="Clients" value={status?.total_clients ?? 0} />
	<KpiCard label="Rovers with position" value={positions.length} />
	<KpiCard label="Inbound rate" value={fmtRate(rate)} />
</section>

<Card title="Connected clients" flush>
	<ClientTable {clients} />
</Card>

<style>
	.kpi-row {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
		gap: 14px;
		margin-bottom: 14px;
	}
	.live {
		color: var(--good);
	}
</style>
