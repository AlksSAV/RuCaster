<script lang="ts">
	interface Props {
		label: string;
		tone?: 'good' | 'bad' | 'warn' | 'neutral';
	}

	let { label, tone = 'neutral' }: Props = $props();
</script>

<span class="badge {tone}">{label}</span>

<style>
	.badge {
		display: inline-block;
		padding: 2px 8px;
		border-radius: 999px;
		font-size: 11.5px;
		font-weight: 600;
		background: var(--grid);
		color: var(--ink-2);
	}
	.good {
		background: var(--good-bg);
		color: var(--good);
	}
	.bad {
		background: var(--critical-bg);
		color: var(--critical);
	}
	.warn {
		background: var(--warn-bg);
		color: var(--warn);
	}
</style>
