// Gerado automaticamente do mesmo Blueprint IR que o backend (Zero-LLM).
export interface Chamado {
  id?: number;
  titulo: string;
  prioridade: number;
  status: string;
  owner?: string;
}

export interface LoginResponse {
  token: string;
  user: string;
  role: string;
}

export class MeaApiClient {
  private token: string = "";

  async login(username: string, password: string): Promise<LoginResponse> {
    const res = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!res.ok) throw new Error("Credenciais invalidas");
    const data: LoginResponse = await res.json();
    this.token = data.token;
    return data;
  }

  private headers(): Record<string, string> {
    return {
      "Content-Type": "application/json",
      "Authorization": this.token ? `Bearer ${this.token}` : "",
    };
  }

  async listChamado(): Promise<Chamado[]> {
    const res = await fetch("/api/chamados", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar chamados");
    return res.json();
  }

  async createChamado(payload: Partial<Chamado>): Promise<Chamado> {
    const res = await fetch("/api/chamados", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }

  async transitionChamado(id: number, next: string): Promise<Chamado> {
    const res = await fetch(`/api/chamados/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }

  async deleteChamado(id: number): Promise<void> {
    const res = await fetch(`/api/chamados/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }
}
