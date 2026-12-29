// Gerado automaticamente do mesmo Blueprint IR (multi-entidade) que o backend (Zero-LLM).
export interface Cliente {
  id?: number;
  nome: string;
  email: string;
  owner?: string;
}

export interface Produto {
  id?: number;
  nome: string;
  preco: number;
  estoque: number;
  owner?: string;
}

export interface Pedido {
  id?: number;
  cliente_id: number;
  total: number;
  desconto: number;
  total_liquido: number;
  status: string;
  owner?: string;
}

export interface ItemPedido {
  id?: number;
  pedido_id: number;
  produto_id: number;
  qtd: number;
  preco_unit: number;
  subtotal: number;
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

  async listCliente(): Promise<Cliente[]> {
    const res = await fetch("/api/clientes", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar clientes");
    return res.json();
  }
  async createCliente(payload: Partial<Cliente>): Promise<Cliente> {
    const res = await fetch("/api/clientes", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionCliente(id: number, next: string): Promise<Cliente> {
    const res = await fetch(`/api/clientes/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteCliente(id: number): Promise<void> {
    const res = await fetch(`/api/clientes/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }

  async listProduto(): Promise<Produto[]> {
    const res = await fetch("/api/produtos", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar produtos");
    return res.json();
  }
  async createProduto(payload: Partial<Produto>): Promise<Produto> {
    const res = await fetch("/api/produtos", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionProduto(id: number, next: string): Promise<Produto> {
    const res = await fetch(`/api/produtos/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteProduto(id: number): Promise<void> {
    const res = await fetch(`/api/produtos/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }

  async listPedido(): Promise<Pedido[]> {
    const res = await fetch("/api/pedidos", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar pedidos");
    return res.json();
  }
  async createPedido(payload: Partial<Pedido>): Promise<Pedido> {
    const res = await fetch("/api/pedidos", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionPedido(id: number, next: string): Promise<Pedido> {
    const res = await fetch(`/api/pedidos/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deletePedido(id: number): Promise<void> {
    const res = await fetch(`/api/pedidos/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }

  async listItemPedido(): Promise<ItemPedido[]> {
    const res = await fetch("/api/itens_pedido", { headers: this.headers() });
    if (!res.ok) throw new Error("Erro ao listar itens_pedido");
    return res.json();
  }
  async createItemPedido(payload: Partial<ItemPedido>): Promise<ItemPedido> {
    const res = await fetch("/api/itens_pedido", {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async transitionItemPedido(id: number, next: string): Promise<ItemPedido> {
    const res = await fetch(`/api/itens_pedido/${id}/transition`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({ next }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
  async deleteItemPedido(id: number): Promise<void> {
    const res = await fetch(`/api/itens_pedido/${id}`, {
      method: "DELETE",
      headers: this.headers(),
    });
    if (!res.ok) throw new Error(await res.text());
  }
}
