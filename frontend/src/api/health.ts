import { apiClient } from "./client";

export interface HealthStatus {
  status: "ok" | "degraded";
  service: string;
  environment: string;
  database: "connected" | "disconnected";
}

export async function fetchHealthStatus(): Promise<HealthStatus> {
  const response = await apiClient.get<HealthStatus>("/v1/health");
  return response.data;
}
