export interface CustomAgent {
  id: string;
  user_id: string;
  name: string;
  role: string;
  description: string;
  capabilities: Record<string, unknown>[];
  allowed_tools: string[];
  input_contract: Record<string, unknown>;
  output_contract: Record<string, unknown>;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface CustomAgentCreate {
  name: string;
  role: string;
  description: string;
  capabilities?: Record<string, unknown>[];
  allowed_tools?: string[];
  input_contract?: Record<string, unknown>;
  output_contract?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
}

export type CustomAgentUpdate = Partial<CustomAgentCreate>;
