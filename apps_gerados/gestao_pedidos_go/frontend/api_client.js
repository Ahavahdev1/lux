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
}
