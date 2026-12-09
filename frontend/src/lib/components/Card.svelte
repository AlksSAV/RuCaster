<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		/** Заголовок карточки (опционален). */
		title?: string;
		/** Без внутренних отступов — для таблиц и встраиваемых виджетов. */
		flush?: boolean;
		children: Snippet;
	}

	let { title = '', flush = false, children }: Props = $props();
</script>

<div class="card" class:flush>
	{#if title}
		<h3>{title}</h3>
	{/if}
	{@render children()}
</div>

<style>
	.card {
		background: var(--surface);
		border: 1px solid var(--hairline);
		border-radius: 12px;
		padding: 16px 18px;
	}
	.card.flush {
		padding: 0;
		overflow: hidden;
	}
	h3 {
		margin: 0 0 12px;
		font-size: 13px;
		font-weight: 650;
		color: var(--ink-2);
	}
</style>
