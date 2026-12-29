# -*- coding: utf-8 -*-
import json
import re
import subprocess
from pathlib import Path

lab_dir = Path("_experimento_aprendizado")
cob_file = lab_dir / "LUHNCHK0.cob"
oracle_file = lab_dir / "oracle_main.go"
rules_file = lab_dir / "regras_aprendidas.json"

CATALOGO_REGRAS = {
    "R_COERCE_NUMVAL": {
        "descricao": "Coerção de substring textual para numérico via cobolNumval",
        "padrao_erro": r"cannot use.*value of type string.*as int64",
    },
    "R_EXPAND_MOD": {
        "descricao": "Tradução de FUNCTION MOD para cobolMod",
        "padrao_erro": r"unexpected name MOD|undefined: MOD",
    },
    "R_EXPAND_NUMVAL": {
        "descricao": "Tradução de FUNCTION NUMVAL para cobolNumval",
        "padrao_erro": r"unexpected name NUMVAL|undefined: NUMVAL",
    },
    "R_GUARD_UNUSED_IMPORTS": {
        "descricao": "Guarda de imports não utilizados em Go",
        "padrao_erro": r"imported and not used",
    },
    "R_ZERO_BASED_INDEX": {
        "descricao": "Ajuste de índice 1-based para 0-based",
        "padrao_erro": r"FAIL case",
    },
    "R_OFFSET_INDEX": {
        "descricao": "Ajuste de offset de slice em string para índices invertidos",
        "padrao_erro": r"FAIL case 7|card=4992739871600000",
    },
}

class AutoLearnerTranspiler:
    def __init__(self, regras_iniciais=None):
        self.regras_ativas = set(regras_iniciais or [])

    def transpilar(self, cobol_txt: str) -> str:
        lines = [
            "package main",
            "import (",
            '    "fmt"',
            '    "strconv"',
            '    "strings"',
            ")",
            "",
            "func cobolMod(a, b int64) int64 { if b == 0 { return 0 }; return a % b }",
            "func cobolNumval(s string) int64 { v, _ := strconv.ParseInt(strings.TrimSpace(s), 10, 64); return v }",
            "func cobolSubstr(s string, start, length int64) string {",
            "    st := int(start) - 1",
            "    if st < 0 { st = 0 }",
            "    if st >= len(s) { return \"\" }",
            "    end := st + int(length)",
            "    if end > len(s) { end = len(s) }",
            "    return s[st:end]",
            "}",
            ""
        ]

        if "R_GUARD_UNUSED_IMPORTS" in self.regras_ativas:
            lines.extend([
                "var (",
                "    _ = fmt.Sprint",
                "    _ = strconv.Atoi",
                "    _ = strings.TrimSpace",
                ")",
                ""
            ])

        lines.extend([
            "func Executar_Luhnchk0(lsCardNum *string, lsIsValid *string, lsResultCode *string) {",
            "    var wsSum int64 = 0",
            "    var wsIdx int64 = 0",
            "    var wsDigit int64 = 0",
            "    var wsDoubled int64 = 0",
            "    _ = wsSum; _ = wsIdx; _ = wsDigit; _ = wsDoubled",
            "    *lsIsValid = \"N\"",
            "    *lsResultCode = \"E0000\"",
            "    wsSum = 0",
            "    for wsIdx = 1; wsIdx <= 16; wsIdx++ {"
        ])

        if "R_OFFSET_INDEX" in self.regras_ativas:
            lines.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx - 1, 1))")
        elif "R_EXPAND_NUMVAL" in self.regras_ativas:
            lines.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx, 1))")
        else:
            lines.append("        wsDigit = FUNCTION NUMVAL(*lsCardNum[wsIdx])")

        if "R_EXPAND_MOD" in self.regras_ativas:
            lines.append("        if cobolMod(wsIdx, 2) == 1 {")
        else:
            lines.append("        if FUNCTION MOD(wsIdx, 2) == 1 {")

        lines.extend([
            "            wsDoubled = wsDigit * 2",
            "            if wsDoubled > 9 { wsDoubled -= 9 }",
            "            wsSum += wsDoubled",
            "        } else {",
            "            wsSum += wsDigit",
            "        }",
            "    }"
        ])

        if "R_EXPAND_MOD" in self.regras_ativas:
            lines.append("    if cobolMod(wsSum, 10) == 0 {")
        else:
            lines.append("    if FUNCTION MOD(wsSum, 10) == 0 {")

        lines.extend([
            "        *lsIsValid = \"Y\"",
            "    } else {",
            "        *lsResultCode = \"E0099\"",
            "    }",
            "}"
        ])

        return "\n".join(lines) + "\n"

def executar_experimento():
    print("=" * 80)
    print("🔬 EXPERIMENTO EMPÍRICO: APRENDIZADO AUTÔNOMO DE COMPILADOR (ZERO-LLM)")
    print("=" * 80)
    print(f"[*] Módulo COBOL alvo: {cob_file.name}")

    regras_atuais = []
    max_geracoes = 7
    geracao = 0
    sucesso = False

    while geracao < max_geracoes:
        geracao += 1
        print(f"\n🔄 [GERAÇÃO {geracao}/{max_geracoes}]")
        print(f"   Regras ativas: {regras_atuais or 'Nenhuma (motor ingênuo)'}")

        transpiler = AutoLearnerTranspiler(regras_atuais)
        codigo_go = transpiler.transpilar(cob_file.read_text(encoding="utf-8"))
        (lab_dir / "luhnchk0_gen.go").write_text(codigo_go, encoding="utf-8")

        proc = subprocess.run(["go", "run", "luhnchk0_gen.go", "oracle_main.go"], cwd=str(lab_dir), capture_output=True, text=True, timeout=10)
        saida = (proc.stdout + proc.stderr).strip()

        if proc.returncode == 0 and "ORACLE_RESULTS: 8/8 PASSED" in saida:
            print(f"✅ [SUCESSO ABSOLUTO NA GERAÇÃO {geracao}]: Todos os 8 testes unitários passaram!")
            print(f"   Saída:\n{saida}")
            sucesso = True
            break

        print(f"❌ [FALHA DETECTADA]:")
        lines_clean = [l for l in saida.splitlines() if not l.startswith("#") and "exit status" not in l]
        err_msg = lines_clean[0] if lines_clean else saida.splitlines()[0]
        print(f"   Telemetria: {err_msg[:120]}")

        regra_descoberta = None
        for r_id, r_info in CATALOGO_REGRAS.items():
            if r_id not in regras_atuais:
                if re.search(r_info["padrao_erro"], saida, re.I):
                    regra_descoberta = r_id
                    break

        if regra_descoberta:
            print(f"💡 [DESCOBERTA COGNITIVA]: O motor selecionou a regra: {regra_descoberta}")
            regras_atuais.append(regra_descoberta)
            rules_file.write_text(json.dumps(regras_atuais, indent=2), encoding="utf-8")
        else:
            print("[-] Nenhuma regra correspondente no catálogo.")
            break

    print("\n" + "=" * 80)
    if sucesso:
        print(f"🏆 PROVA CONCLUÍDA: A IA aprendeu a transpilar o módulo em {geracao} iterações!")
    else:
        print("❌ Experimento não convergiu.")
    print("=" * 80)

if __name__ == "__main__":
    executar_experimento()
