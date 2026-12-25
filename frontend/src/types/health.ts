export type DatabaseHealth = {
  configured: boolean;
  connected: boolean;
  detail: string;
};

export type IntegrationHealth = {
  configured: boolean;
};

export type HealthResponse = {
  status: string;
  app: string;
  environment: string;
  database: DatabaseHealth;
  tms: IntegrationHealth;
  llm: IntegrationHealth;
};
