<script lang="ts">
	import Table from './Table.svelte';
	import StatusBadge from './StatusBadge.svelte';
	import Button from './Button.svelte';
	import { fmtBytes } from '$lib/format';
	import type { SourceView } from '$lib/types';

	interface Props {
		sources: SourceView[];
		/** Удаление доступно только для своих источников. */
		onDelete?: (mountpoint: string) => void;
	}

	let { sources, onDelete }: Props = $props();
</script>

<Table
	head={['Mountpoint', 'Status', 'Clients', 'Received', 'Owner', 'Antenna', '']}
	empty={sources.length === 0}
	emptyText="No sources"
>
	{#each sources as s (s.id)}
		<tr>
			<td><strong>{s.mountpoint}</strong></td>
			<td>
				<StatusBadge
					label={s.alive ? 'online' : 'offline'}
					tone={s.alive ? 'good' : 'neutral'}
				/>
			</td>
			<td>{s.clients}</td>
			<td>{fmtBytes(s.bytes_received)}</td>
			<!-- API отдаёт owner как UUID пользователя — показываем префикс, полный id в title -->
			<td title={s.owner}>{s.owner.slice(0, 8)}</td>
			<td>{s.antenna ?? '—'}</td>
			<td>
				{#if onDelete && s.editable}
					<Button variant="danger" size="sm" onclick={() => onDelete?.(s.mountpoint)}>
						Delete
					</Button>
				{/if}
			</td>
		</tr>
	{/each}
</Table>
