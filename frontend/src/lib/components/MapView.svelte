<script lang="ts">
	import { onMount } from 'svelte';
	import 'leaflet/dist/leaflet.css';
	import type { Map as LeafletMap, LayerGroup } from 'leaflet';
	import { fmtAge, fmtBytes } from '$lib/format';
	import type { Position, StatusSource } from '$lib/types';

	interface Props {
		/** Базовые станции (синие маркеры). */
		sources?: StatusSource[];
		/** Роверы с позицией из GGA (зелёные маркеры). */
		positions?: Position[];
		center?: [number, number];
		zoom?: number;
		height?: string;
	}

	let {
		sources = [],
		positions = [],
		center = [55.75, 37.62],
		zoom = 4,
		height = '600px'
	}: Props = $props();

	let mapEl = $state<HTMLDivElement | undefined>();
	// Leaflet-объекты намеренно нереактивные; ready нужен, чтобы $effect
	// перерисовал маркеры после асинхронной инициализации карты.
	let ready = $state(false);

	let L: typeof import('leaflet') | null = null;
	let map: LeafletMap | null = null;
	let sourceGroup: LayerGroup | null = null;
	let roverGroup: LayerGroup | null = null;

	function esc(value: unknown): string {
		return String(value ?? '—').replace(
			/[&<>"']/g,
			(c) =>
				({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c] as string
		);
	}

	function draw(): void {
		if (!L || !sourceGroup || !roverGroup) return;
		roverGroup.clearLayers();
		sourceGroup.clearLayers();

		for (const p of positions) {
			if (p.latitude == null || p.longitude == null) continue;
			const marker = L.circleMarker([p.latitude, p.longitude], {
				radius: 8,
				fillColor: '#0ca30c',
				fillOpacity: 0.8,
				color: '#fff',
				weight: 2
			});
			marker.bindPopup(
				`<strong>${esc(p.mountpoint)}</strong><br>` +
					`IP: ${esc(p.ip)}<br>` +
					`Fix: ${esc(p.fix_quality)} · Спутники: ${esc(p.num_sats)}<br>` +
					`Высота: ${esc(p.altitude)} м · HDOP: ${esc(p.hdop)}<br>` +
					`Возраст: ${fmtAge(p.age_seconds)}`
			);
			roverGroup.addLayer(marker);
		}

		for (const s of sources) {
			if (s.latitude == null || s.longitude == null) continue;
			const marker = L.circleMarker([s.latitude, s.longitude], {
				radius: 10,
				fillColor: s.alive ? '#2a78d6' : '#898781',
				fillOpacity: 0.8,
				color: '#fff',
				weight: 2
			});
			marker.bindPopup(
				`<strong>${esc(s.mountpoint)}</strong><br>` +
					`Статус: ${s.alive ? 'online' : 'offline'}<br>` +
					`Антенна: ${esc(s.antenna)}<br>` +
					`Приёмник: ${esc(s.receiver)}<br>` +
					`Клиентов: ${s.clients} · Принято: ${fmtBytes(s.bytes_received)}`
			);
			sourceGroup.addLayer(marker);
		}
	}

	$effect(() => {
		// Читаем пропсы здесь, чтобы перерисовка случалась при их изменении.
		void sources;
		void positions;
		if (ready) draw();
	});

	onMount(() => {
		let destroyed = false;

		// Leaflet обращается к window — грузим только на клиенте
		void (async () => {
			const leaflet = await import('leaflet');
			L = leaflet.default;

			if (destroyed || !mapEl || !L) return;

			map = L.map(mapEl, { center, zoom });
			L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
				maxZoom: 19,
				attribution: '&copy; OpenStreetMap contributors'
			}).addTo(map);
			sourceGroup = L.layerGroup().addTo(map);
			roverGroup = L.layerGroup().addTo(map);

			ready = true;
		})();

		return () => {
			destroyed = true;
			ready = false;
			map?.remove();
			map = null;
			sourceGroup = null;
			roverGroup = null;
		};
	});
</script>

<div bind:this={mapEl} class="map" style:height></div>

<style>
	.map {
		width: 100%;
		border-radius: 12px;
		border: 1px solid var(--hairline);
		background: var(--surface);
	}
</style>
