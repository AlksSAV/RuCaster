<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		variant?: 'primary' | 'danger' | 'ghost';
		size?: 'sm' | 'md';
		type?: 'button' | 'submit';
		full?: boolean;
		disabled?: boolean;
		title?: string;
		onclick?: (event: MouseEvent) => void;
		children: Snippet;
	}

	let {
		variant = 'primary',
		size = 'md',
		type = 'button',
		full = false,
		disabled = false,
		title = '',
		onclick,
		children
	}: Props = $props();
</script>

<button class="btn {variant} {size}" class:full {type} {disabled} {title} {onclick}>
	{@render children()}
</button>

<style>
	.btn {
		padding: 7px 14px;
		border: 1px solid transparent;
		border-radius: 8px;
		background: var(--accent);
		color: var(--accent-ink);
		cursor: pointer;
		font-size: 13px;
		font-weight: 600;
	}
	.btn.sm {
		padding: 4px 10px;
		font-size: 12px;
		border-radius: 7px;
	}
	.btn.danger {
		background: var(--critical);
	}
	.btn.ghost {
		background: transparent;
		color: var(--accent);
		border-color: var(--hairline);
	}
	.btn.full {
		width: 100%;
		padding: 9px;
		font-size: 14px;
	}
	.btn:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}
</style>
