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
    async listFornecedor() {
        const res = await fetch("/api/fornecedors", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar fornecedors");
        return res.json();
    }
    async createFornecedor(payload) {
        const res = await fetch("/api/fornecedors", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionFornecedor(id, next) {
        const res = await fetch(`/api/fornecedors/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteFornecedor(id) {
        const res = await fetch(`/api/fornecedors/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
    async listNotaFiscal() {
        const res = await fetch("/api/notafiscals", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar notafiscals");
        return res.json();
    }
    async createNotaFiscal(payload) {
        const res = await fetch("/api/notafiscals", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionNotaFiscal(id, next) {
        const res = await fetch(`/api/notafiscals/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteNotaFiscal(id) {
        const res = await fetch(`/api/notafiscals/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
    async listConciliacao() {
        const res = await fetch("/api/conciliacaos", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar conciliacaos");
        return res.json();
    }
    async createConciliacao(payload) {
        const res = await fetch("/api/conciliacaos", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionConciliacao(id, next) {
        const res = await fetch(`/api/conciliacaos/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteConciliacao(id) {
        const res = await fetch(`/api/conciliacaos/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
}
