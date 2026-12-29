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
    async listContrato() {
        const res = await fetch("/api/contratos", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar contratos");
        return res.json();
    }
    async createContrato(payload) {
        const res = await fetch("/api/contratos", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionContrato(id, next) {
        const res = await fetch(`/api/contratos/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteContrato(id) {
        const res = await fetch(`/api/contratos/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
}
