from pathlib import Path

p = Path("Chat_MEA_v9.py")
txt = p.read_text(encoding="utf-8")

if "mea_vault_cobol" not in txt:
    txt = txt.replace(
        "from mea_web_learner import (",
        "from mea_vault_cobol import CobolToGoMotorMEA, carregar_vault_cbs_cofre\nfrom mea_web_learner import (",
    )

    repair_and_migrate_methods = '''
    def _auto_reparar_go_mea(self, codigo_go: str, erro_go: str) -> tuple[str, list[str]]:
        """Motor de auto-reparo Go dentro da MEA v9 (registra regras no EpisodicQRAG)."""
        reparos_aplicados = []
        lines = codigo_go.splitlines()
        for err_line in erro_go.splitlines():
            m_ln = re.search(r":(\d+):\d+:\s*(.+)$", err_line)
            if not m_ln:
                continue
            ln_idx = int(m_ln.group(1)) - 1
            msg = m_ln.group(2).strip()
            if not (0 <= ln_idx < len(lines)):
                continue
            # 1) Literal octal invalido (08 / 09)
            if "octal literal" in msg:
                lines[ln_idx] = re.sub(r"\\b0+([1-9]\\d*)\\b", r"\\1", lines[ln_idx])
                reparos_aplicados.append("fix_octal_literal")
            # 2) Variavel nao usada / declarada
            elif "declared and not used" in msg:
                m_v = re.search(r"([A-Za-z0-9_]+) declared and not used", msg)
                if m_v:
                    lines[ln_idx] += f"; _ = {m_v.group(1)}"
                    reparos_aplicados.append(f"fix_unused_{m_v.group(1)}")
        if reparos_aplicados:
            self.ia.reforcar(1.5)
        return "\\n".join(lines), reparos_aplicados

    def executar_migracao_vault_cbs(self):
        t_total = time.perf_counter()
        base = Path("bankPoC/cobol-banking-system")
        cobs = sorted((base / "src").glob("*.cob"))
        if not cobs:
            print("[-] Pasta bankPoC/cobol-banking-system/src nao encontrada.")
            return
        motor = CobolToGoMotorMEA(base / "copybooks")
        out_dir = self.pasta_saida / "vault_cbs_go_v9"
        out_dir.mkdir(parents=True, exist_ok=True)

        print("=" * 90)
        print("🚀 MEA v9 — MIGRACAO AUTONOMA VAULT-CBS (COFRE Q-RAG + SANDBOX + AUTO-REPARO GO)")
        print("=" * 90)
        certificados = 0
        for cob in cobs:
            t0 = time.perf_counter()
            mod_name, go_code = motor.transpile_module(cob)
            ok, saida = self._executar_em_sandbox_dinamico(go_code, "go")
            reparos = []
            for _ in range(2):
                if ok:
                    break
                curado, reps = self._auto_reparar_go_mea(go_code, saida)
                if not reps or curado == go_code:
                    break
                reparos.extend(reps)
                go_code = curado
                ok, saida = self._executar_em_sandbox_dinamico(go_code, "go")

            dt = time.perf_counter() - t0
            loc = len(go_code.splitlines())
            todos = sum(1 for l in go_code.splitlines() if l.strip().startswith("// TODO"))
            if ok:
                certificados += 1
                (out_dir / f"{mod_name.lower()}.go").write_text(go_code, encoding="utf-8")
                self._consolidar_engrama(f"vault_cbs_go_{mod_name.lower()}", go_code, "MEA v9 Vault-CBS", linguagem="go")
                rep_tag = f" [AUTO-REPARO: {','.join(reparos)}]" if reparos else ""
                print(f"✅ [CERTIFICADO] {mod_name:<10} ({dt:.2f}s | {loc:4d} Go LOC | TODOs:{todos:2d}){rep_tag}")
            else:
                (out_dir / f"{mod_name.lower()}.draft.go").write_text(go_code, encoding="utf-8")
                errs = [l for l in saida.splitlines() if l.strip() and not l.startswith("#")]
                err1 = errs[0] if errs else saida.splitlines()[0]
                print(f"❌ [FALHOU]      {mod_name:<10} ({dt:.2f}s | {loc:4d} Go LOC | TODOs:{todos:2d}) | {err1}")

        print("=" * 90)
        print(f"🏁 MEA v9 VAULT-CBS: {certificados}/{len(cobs)} CERTIFICADOS em {time.perf_counter()-t_total:.2f}s | Pasta: {out_dir}")
        print("=" * 90)
'''

    txt = txt.replace(
        "    def _detectar_lang_alvo(self, prompt: str) -> str:",
        repair_and_migrate_methods + "\n    def _detectar_lang_alvo(self, prompt: str) -> str:",
    )

    # Carrega o cofre Vault-CBS no boot da MEA v9
    txt = txt.replace(
        '        ("WebDoc", carregar_webdoc, Path("meu_cofre_mea/webDoc")),\n    ]:',
        '        ("WebDoc", carregar_webdoc, Path("meu_cofre_mea/webDoc")),\n        ("VaultCBS", carregar_vault_cbs_cofre, Path("bankPoC/cobol-banking-system")),\n    ]:',
    )

    # Adiciona comando /migrar_banco e flag --migrar-banco
    txt = txt.replace(
        '    print(f"MEA v9 pronta em {(time.perf_counter() - t_boot)*1000:.0f} ms! Comandos extra: `/pesquisar <tema>`, `/web on|off`, `/ajuda`")',
        '    print(f"MEA v9 pronta em {(time.perf_counter() - t_boot)*1000:.0f} ms! Comandos extra: `/migrar_banco`, `/pesquisar <tema>`, `/web on|off`, `/ajuda`")\n    if "--migrar-banco" in sys.argv:\n        chat.executar_migracao_vault_cbs()\n        return',
    )
    txt = txt.replace(
        '        if pedido.lower().startswith("/pesquisar "):',
        '        if pedido.lower() == "/migrar_banco":\n            chat.executar_migracao_vault_cbs()\n            continue\n        if pedido.lower().startswith("/pesquisar "):',
    )

    p.write_text(txt, encoding="utf-8")
    print("[+] MEA v9 conectada ao Cofre Vault-CBS + Auto-Reparo Go!")
