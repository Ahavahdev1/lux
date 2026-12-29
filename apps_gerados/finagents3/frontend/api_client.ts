// Gerado automaticamente do mesmo Blueprint IR (multi-entidade) que o backend (Zero-LLM).
export interface Fornecedor {
  id?: number;
  nome: string;
  cnpj: string;
  owner?: string;
}

export interface NotaFiscal {
  id?: number;
  fornecedor_id: number;
  numero: string;
  cfop: string;
  valor: number;
  status: string;
  owner?: string;
}

export interface Conciliacao {
  id?: number;
  nota_id: number;
  valor_pago: number;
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

  async listFornecedor(): Promise<Fornecedor[]> {
    const res = await fetch("/api/fornecedors", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar fornecedors");
    return res.json();
  }
  async createFornecedor(payload: Partial<Fornecedor>): Promise<Fornecedor> {
    const res = await fetch("/api/fornecedors", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionFornecedor(id: number, next: string): Promise<Fornecedor> {
    const res = await fetch(`/api/fornecedors/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteFornecedor(id: number): Promise<void> {
    const res = await fetch(`/api/fornecedors/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }

  async listNotaFiscal(): Promise<NotaFiscal[]> {
    const res = await fetch("/api/notafiscals", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar notafiscals");
    return res.json();
  }
  async createNotaFiscal(payload: Partial<NotaFiscal>): Promise<NotaFiscal> {
    const res = await fetch("/api/notafiscals", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionNotaFiscal(id: number, next: string): Promise<NotaFiscal> {
    const res = await fetch(`/api/notafiscals/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteNotaFiscal(id: number): Promise<void> {
    const res = await fetch(`/api/notafiscals/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }

  async listConciliacao(): Promise<Conciliacao[]> {
    const res = await fetch("/api/conciliacaos", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar conciliacaos");
    return res.json();
  }
  async createConciliacao(payload: Partial<Conciliacao>): Promise<Conciliacao> {
    const res = await fetch("/api/conciliacaos", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionConciliacao(id: number, next: string): Promise<Conciliacao> {
    const res = await fetch(`/api/conciliacaos/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteConciliacao(id: number): Promise<void> {
    const res = await fetch(`/api/conciliacaos/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }
}
