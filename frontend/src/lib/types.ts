/** Общие типы ответов backend API, используемые страницами и компонентами. */

export interface StatusSource {
	mountpoint: string;
	alive: boolean;
	peer?: string | null;
	clients: number;
	bytes_received: number;
	latitude?: number | null;
	longitude?: number | null;
	height?: number | null;
	antenna?: string | null;
	receiver?: string | null;
	last_seen?: string | null;
}

export interface StatusResponse {
	status: string;
	host: string;
	port: number;
	running: boolean;
	sources: StatusSource[];
	clients: Record<string, number>;
	total_clients: number;
	active_connections: number;
	rejected_connections?: number;
	max_connections?: number;
	max_connections_per_ip?: number;
}

export interface SourceRow {
	id: string;
	mountpoint: string;
	connected: boolean;
	owner: string;
	mine: boolean;
	editable: boolean;
}

/** Источник для таблицы: данные /api/sources, дополненные живым статусом. */
export interface SourceView {
	id: string;
	mountpoint: string;
	owner: string;
	editable: boolean;
	alive: boolean;
	clients: number;
	bytes_received: number;
	antenna?: string | null;
}

export interface ClientRow {
	mountpoint: string;
	ip: string;
	user_agent?: string | null;
	connected_s: number;
	fix_quality?: number | null;
	num_sats?: number | null;
	latitude?: number | null;
	longitude?: number | null;
	age_seconds?: number | null;
}

export interface Position {
	mountpoint: string;
	ip: string;
	latitude: number | null;
	longitude: number | null;
	fix_quality: number | null;
	num_sats: number | null;
	altitude: number | null;
	hdop: number | null;
	age_seconds: number | null;
}
