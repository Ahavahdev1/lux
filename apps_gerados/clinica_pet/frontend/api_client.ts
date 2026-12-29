// Gerado automaticamente do mesmo Blueprint IR (multi-entidade) que o backend (Zero-LLM).
export interface Consulta {
  id?: number;
  tutor: string;
  pet: string;
  valor: number;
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

  async listTable<T = Record<string, unknown>>(table: string): Promise<T[]> {
    const res = await fetch(`/api/${table}`, { headers: this.headers() });
    if (!res.ok) throw new Error(`Erro ao listar ${table}`);
    return res.json();
  }
  async createRow<T = Record<string, unknown>>(table: string, payload: Record<string, unknown>): Promise<T> {
    const res = await fetch(`/api/${table}`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionRow<T = Record<string, unknown>>(table: string, id: number, next: string): Promise<T> {
    const res = await fetch(`/api/${table}/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteRow(table: string, id: number): Promise<void> {
    const res = await fetch(`/api/${table}/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }

  async listConsulta(): Promise<Consulta[]> {
    const res = await fetch("/api/consultas", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar consultas");
    return res.json();
  }
  async createConsulta(payload: Partial<Consulta>): Promise<Consulta> {
    const res = await fetch("/api/consultas", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionConsulta(id: number, next: string): Promise<Consulta> {
    const res = await fetch(`/api/consultas/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteConsulta(id: number): Promise<void> {
    const res = await fetch(`/api/consultas/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }
}
