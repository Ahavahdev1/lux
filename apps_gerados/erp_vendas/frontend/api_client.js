export class MeaApiClient {
    constructor() {
        this.token = "";
    }
    async login(username, password) {
        const res = await fetch("/api/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password }),
        });
        if (!res.ok)
            throw new Error("Credenciais invalidas");
        const data = await res.json();
        this.token = data.token;
        return data;
    }
    headers() {
        return {
            "Content-Type": "application/json",
            "Authorization": this.token ? `Bearer ${this.token}` : "",
        };
    }
    async listTable(table) {
        const res = await fetch(`/api/${table}`, { headers: this.headers() });
        if (!res.ok)
            throw new Error(`Erro ao listar ${table}`);
        return res.json();
    }
    async createRow(table, payload) {
        const res = await fetch(`/api/${table}`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionRow(table, id, next) {
        const res = await fetch(`/api/${table}/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteRow(table, id) {
        const res = await fetch(`/api/${table}/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
    async listCliente() {
        const res = await fetch("/api/clientes", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar clientes");
        return res.json();
    }
    async createCliente(payload) {
        const res = await fetch("/api/clientes", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionCliente(id, next) {
        const res = await fetch(`/api/clientes/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteCliente(id) {
        const res = await fetch(`/api/clientes/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
    async listProduto() {
        const res = await fetch("/api/produtos", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar produtos");
        return res.json();
    }
    async createProduto(payload) {
        const res = await fetch("/api/produtos", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionProduto(id, next) {
        const res = await fetch(`/api/produtos/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteProduto(id) {
        const res = await fetch(`/api/produtos/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
    async listPedido() {
        const res = await fetch("/api/pedidos", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar pedidos");
        return res.json();
    }
    async createPedido(payload) {
        const res = await fetch("/api/pedidos", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionPedido(id, next) {
        const res = await fetch(`/api/pedidos/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deletePedido(id) {
        const res = await fetch(`/api/pedidos/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
    async listItemPedido() {
        const res = await fetch("/api/itens_pedido", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar itens_pedido");
        return res.json();
    }
    async createItemPedido(payload) {
        const res = await fetch("/api/itens_pedido", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionItemPedido(id, next) {
        const res = await fetch(`/api/itens_pedido/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteItemPedido(id) {
        const res = await fetch(`/api/itens_pedido/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
}
