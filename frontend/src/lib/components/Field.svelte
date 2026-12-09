<script lang="ts">
	import type { HTMLInputAttributes } from 'svelte/elements';

	interface Props {
		label: string;
		value?: string;
		type?: 'text' | 'password' | 'email';
		placeholder?: string;
		autocomplete?: HTMLInputAttributes['autocomplete'];
		id?: string;
		required?: boolean;
	}

	let {
		label,
		value = $bindable(''),
		type = 'text',
		placeholder = '',
		autocomplete = '',
		id,
		required = false
	}: Props = $props();
</script>

<label class="field" for={id}>
	<span>{label}</span>
	<input
		{id}
		{type}
		bind:value
		{placeholder}
		{autocomplete}
		{required}
	/>
</label>

<style>
	.field {
		display: block;
		font-size: 12px;
		color: var(--ink-2);
	}
	.field span {
		display: block;
		margin-bottom: 4px;
	}
	input {
		display: block;
		width: 100%;
		padding: 8px 10px;
		border: 1px solid var(--hairline);
		border-radius: 8px;
		font-size: 13px;
		box-sizing: border-box;
		background: var(--surface);
		color: var(--ink);
	}
</style>
