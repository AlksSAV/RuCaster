<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		/** Заголовки колонок. */
		head: string[];
		/** Показывать вместо строк сообщение об отсутствии данных. */
		empty?: boolean;
		emptyText?: string;
		/** Содержимое <tbody>: строки <tr>. */
		children: Snippet;
	}

	let { head, empty = false, emptyText = 'No data', children }: Props = $props();
</script>

<div class="table-wrap">
	<table>
		<thead>
			<tr>
				{#each head as h (h)}
					<th>{h}</th>
				{/each}
			</tr>
		</thead>
		<tbody>
			{#if empty}
				<tr>
					<td class="empty" colspan={head.length}>{emptyText}</td>
				</tr>
			{:else}
				{@render children()}
			{/if}
		</tbody>
	</table>
</div>

<style>
	.table-wrap {
		overflow-x: auto;
	}
	table {
		width: 100%;
		border-collapse: collapse;
		font-size: 13px;
	}
	th {
		text-align: left;
		font-size: 11.5px;
		font-weight: 600;
		color: var(--muted);
		padding: 10px 12px 6px;
		border-bottom: 1px solid var(--grid);
		white-space: nowrap;
	}
	td {
		padding: 6px 12px;
		border-bottom: 1px solid var(--hairline);
		vertical-align: middle;
	}
	tr:last-child td {
		border-bottom: none;
	}
	.empty {
		color: var(--muted);
		padding: 14px 12px;
	}
</style>
