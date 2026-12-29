# -*- coding: utf-8 -*-
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_frontend_doc import carregar_frontend_doc, extrair_snippet_frontend

DOCS_INICIAIS = {
    "typescript_basico.md": """# TypeScript Interfaces e Funcoes Tipadas
Em TypeScript, interfaces definem o contrato estatico de objetos e garantem seguranca em tempo de compilacao com tsc.

```ts
interface Produto {
  nome: string;
  preco: number;
}

const calcularTotal = (itens: Produto[]): number =>
  itens.reduce((acc, item) => acc + item.preco, 0);

console.log("Total TS:", calcularTotal([{ nome: "MEA", preco: 100 }, { nome: "QUBO", preco: 50 }]));
```
""",
    "tsx_componentes.md": """# Componentes TSX sem Dependencia Externa
Um componente TSX funcional recebe props tipadas e retorna markup JSX transformado por uma fabrica h().

```tsx
const h = (tag: string, _p: any, ...c: any[]) => `<${tag}>${c.join("")}</${tag}>`;
/** @jsx h */
interface BotaoProps {
  texto: string;
}
const BotaoMEA = ({ texto }: BotaoProps) => <button className="btn">{texto}</button>;
console.log(BotaoMEA({ texto: "Executar AEI" }));
```
""",
    "html_css_moderno.md": """# HTML5 Semantico com CSS Flexbox e Script Inline
Estrutura HTML5 valida combinando estilizacao CSS responsiva e manipulacao em JavaScript.

```html
<!DOCTYPE html>
<html>
<head>
  <style>
    .container { display: flex; gap: 12px; padding: 16px; }
    .card { border: 1px solid #333; border-radius: 8px; }
  </style>
</head>
<body>
  <main class="container"><div class="card">Painel MEA</div></main>
  <script>
    const itens = ["Python", "TS", "Go"];
    console.log("Ativos:", itens.join(", "));
  </script>
</body>
</html>
```
""",
    "javascript_es2024.md": """# JavaScript Moderno Fetch e Manipulacao de Arrays
Funcoes puras em JavaScript usando map, filter e reduce para transformar listas de dados JSON.

```js
const registros = [
  { id: 1, ativo: true, valor: 120 },
  { id: 2, ativo: false, valor: 80 },
  { id: 3, ativo: true, valor: 230 },
];
const totalAtivos = registros.filter(r => r.ativo).reduce((s, r) => s + r.valor, 0);
console.log("Total JS:", totalAtivos);
```
""",
}


def main():
    fe_dir = Path("meu_cofre_mea/frontendDoc")
    fe_dir.mkdir(parents=True, exist_ok=True)
    for nome, conteudo in DOCS_INICIAIS.items():
        arq = fe_dir / nome
        if not arq.exists():
            arq.write_text(conteudo, encoding="utf-8")

    ia = HybridEdgeAI()
    n_arqs, n_blocos, ms = carregar_frontend_doc(ia, fe_dir)
    print(f"[+] FrontendDoc indexado: {n_arqs} arquivos | {n_blocos} blocos em {ms} ms")

    for q in [
        "como funciona interface em typescript",
        "exemplo de codigo typescript interface produto",
        "exemplo de componente tsx botao",
        "exemplo html flexbox script",
    ]:
        resp = ia.responder(q)
        hits = ia.qrag.recall(q, top_k=5)
        print(f"\nQ: {q}")
        print(f"  Sintese ({resp['score_qrag']}%): {resp['sintese'][:140]}")
        for h in hits[:2]:
            cod, lang = extrair_snippet_frontend(h["content"], h["key"])
            print(f"  Hit [{h['quantum_resonance']:.1f}%] {h['key']} -> lang={lang!r} | code_len={len(cod)}")


if __name__ == "__main__":
    main()