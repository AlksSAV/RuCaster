<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		label: string;
		value: string | number;
		/** Цвет значения: good — зелёный, bad — красный. */
		tone?: 'default' | 'good' | 'bad';
		/** Небольшая подпись в строке с заголовком (например, индикатор live). */
		badge?: Snippet;
	}

	let { label, value, tone = 'default', badge }: Props = $props();
</script>

<div class="card">
	<div class="label">
		{label}
		{#if badge}<span class="badge">{@render badge()}</span>{/if}
	</div>
	<div class="value" class:good={tone === 'good'} class:bad={tone === 'bad'}>{value}</div>
</div>

<style>
	.card {
		background: var(--surface);
		border: 1px solid var(--hairline);
		border-radius: 12px;
		padding: 16px 18px;
	}
	.label {
		font-size: 12px;
		color: var(--ink-2);
	}
	.badge {
		margin-left: 6px;
		font-size: 10.5px;
		font-weight: 600;
		color: var(--good);
	}
	.value {
		font-size: 28px;
		font-weight: 600;
		margin-top: 2px;
	}
	.good {
		color: var(--good);
	}
	.bad {
		color: var(--critical);
	}
</style>
