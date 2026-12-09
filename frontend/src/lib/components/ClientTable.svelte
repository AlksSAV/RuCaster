<script lang="ts">
	import Table from './Table.svelte';
	import StatusBadge from './StatusBadge.svelte';
	import { fmtAge, fmtDuration, orDash } from '$lib/format';
	import type { ClientRow } from '$lib/types';

	interface Props {
		clients: ClientRow[];
	}

	let { clients }: Props = $props();

	function fixTone(fix: number | null | undefined): 'good' | 'warn' | 'neutral' {
		if (fix == null) return 'neutral';
		if (fix >= 4) return 'good'; // RTK fixed / float
		if (fix > 0) return 'warn';
		return 'neutral';
	}
</script>

<Table
	head={['Mountpoint', 'IP', 'Fix', 'Sats', 'Connected', 'GGA age']}
	empty={clients.length === 0}
	emptyText="No connected clients"
>
	{#each clients as c (`${c.mountpoint}:${c.ip}`)}
		<tr>
			<td><strong>{c.mountpoint}</strong></td>
			<td>{c.ip}</td>
			<td>
				<StatusBadge label={orDash(c.fix_quality)} tone={fixTone(c.fix_quality)} />
			</td>
			<td>{orDash(c.num_sats)}</td>
			<td>{fmtDuration(c.connected_s)}</td>
			<td>{fmtAge(c.age_seconds)}</td>
		</tr>
	{/each}
</Table>
