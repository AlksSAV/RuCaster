/** Форматирование величин для UI (единый вид чисел на всех страницах). */

/** Байты в человекочитаемый вид: 1 234 → «1.2 KB». */
export function fmtBytes(n: number | null | undefined): string {
	if (n == null || Number.isNaN(n)) return '—';
	if (n < 1024) return `${n} B`;
	const units = ['KB', 'MB', 'GB', 'TB'];
	let value = n;
	let i = -1;
	do {
		value /= 1024;
		i++;
	} while (value >= 1024 && i < units.length - 1);
	return `${value.toFixed(1)} ${units[i]}`;
}

/** Скорость потока из байт в секунду. */
export function fmtRate(bytesPerSecond: number | null | undefined): string {
	if (bytesPerSecond == null || Number.isNaN(bytesPerSecond) || bytesPerSecond < 0) return '—';
	return `${fmtBytes(Math.round(bytesPerSecond))}/s`;
}

/** Возраст данных в секундах: 12.34 → «12.3 с». */
export function fmtAge(seconds: number | null | undefined): string {
	if (seconds == null || Number.isNaN(seconds)) return '—';
	return `${seconds.toFixed(1)} с`;
}

/** Длительность соединения в ЧЧ:ММ:СС. */
export function fmtDuration(seconds: number | null | undefined): string {
	if (seconds == null || Number.isNaN(seconds)) return '—';
	const total = Math.floor(seconds);
	const h = Math.floor(total / 3600);
	const m = Math.floor((total % 3600) / 60);
	const s = total % 60;
	const pad = (v: number) => String(v).padStart(2, '0');
	return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}

/** Значение или прочерк, если данных нет. */
export function orDash(value: unknown): string {
	return value === null || value === undefined || value === '' ? '—' : String(value);
}
