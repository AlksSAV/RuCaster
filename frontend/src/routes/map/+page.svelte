<script lang="ts">
	import Card from '$lib/components/Card.svelte';
	import MapView from '$lib/components/MapView.svelte';
	import type { Position, StatusResponse } from '$lib/types';

	let status = $state<StatusResponse | null>(null);
	let positions = $state<Position[]>([]);
	let lastUpdated = $state('');

	async function loadData() {
		try {
			const [stRes, posRes] = await Promise.all([
				fetch('/status', { credentials: 'include' }),
				fetch('/positions', { credentials: 'include' })
			]);
			if (stRes.ok) status = (await stRes.json()) as StatusResponse;
			if (posRes.ok) positions = (await posRes.json()) as Position[];
			lastUpdated = new Date().toLocaleTimeString('ru-RU');
		} catch {
			/* сервер недоступен */
		}
	}

	$effect(() => {
		loadData();
		const timer = setInterval(loadData, 10000);
		return () => clearInterval(timer);
	});
</script>

<svelte:head>
	<title>Map — RuCaster</title>
</svelte:head>

<h2>Map</h2>
<p class="hint">
	Базовые станции (синие) и роверы с позицией (зелёные). Клик по маркеру — детали. Обновление каждые 10 с.
</p>

<MapView sources={status?.sources ?? []} {positions} height="600px" />

<Card>
	<div class="legend">
		<div class="legend-item"><span class="lm rover"></span> Роверы с позицией: {positions.length}</div>
		<div class="legend-item">
			<span class="lm source"></span> Базы с координатами:
			{(status?.sources ?? []).filter((s) => s.latitude != null && s.longitude != null).length}
		</div>
		<div class="legend-updated">Обновлено: {lastUpdated || '—'}</div>
	</div>
</Card>

<style>
	h2 {
		font-size: 15px;
		margin: 0 0 4px;
	}
	.hint {
		font-size: 12.5px;
		color: var(--muted);
		margin: 0 0 12px;
	}
	.legend {
		font-size: 12.5px;
		line-height: 1.6;
	}
	.legend-item {
		display: flex;
		align-items: center;
		gap: 8px;
	}
	.lm {
		display: inline-block;
		width: 10px;
		height: 10px;
		border-radius: 50%;
		border: 1.5px solid #fff;
		box-shadow: 0 0 2px rgba(0, 0, 0, 0.4);
	}
	.lm.rover {
		background: #0ca30c;
	}
	.lm.source {
		background: #2a78d6;
	}
	.legend-updated {
		margin-top: 4px;
		font-size: 10.5px;
		color: var(--muted);
	}
</style>
