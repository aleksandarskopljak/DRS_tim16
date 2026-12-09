import api from './client';

export interface HealthResponse {
    status: string;
    service: string;
    database: string;
    redis: string;
}

export async function getHealth(): Promise<HealthResponse> {
    const response = await api.get<HealthResponse>(
        '/health/dependencies',
        {
            validateStatus: (status) =>
                status === 200 || status === 503,
        }
    );

    return response.data;
}