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
    async listChamado() {
        const res = await fetch("/api/chamados", { headers: this.headers() });
        if (!res.ok)
            throw new Error("Erro ao listar chamados");
        return res.json();
    }
    async createChamado(payload) {
        const res = await fetch("/api/chamados", {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify(payload),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async transitionChamado(id, next) {
        const res = await fetch(`/api/chamados/${id}/transition`, {
            method: "POST",
            headers: this.headers(),
            body: JSON.stringify({ next }),
        });
        if (!res.ok)
            throw new Error(await res.text());
        return res.json();
    }
    async deleteChamado(id) {
        const res = await fetch(`/api/chamados/${id}`, {
            method: "DELETE",
            headers: this.headers(),
        });
        if (!res.ok)
            throw new Error(await res.text());
    }
}
