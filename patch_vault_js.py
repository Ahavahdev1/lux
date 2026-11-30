# -*- coding: utf-8 -*-
import shutil
import time
from pathlib import Path

VAULT_JS = Path("static/js/vault.js")

if not VAULT_JS.exists():
    print("❌ static/js/vault.js não encontrado!")
    exit(1)

# 1. BACKUP AUTOMÁTICO
ts = time.strftime("%Y%m%d_%H%M%S")
bkp = VAULT_JS.with_suffix(f".js.bak_{ts}")
shutil.copy2(VAULT_JS, bkp)
print(f"✔ Backup criado com sucesso: {bkp.name}")

conteudo = VAULT_JS.read_text(encoding="utf-8-sig")

# 2. ADICIONA NO HELP
alvo_help = "'ai <pergunta>        Ollama local + Auditoria/VETO MEA',"
linha_help = "\n      'mea <pergunta>       Síntese quântica guemátrica MEA (Zero-LLM)',"

if "'mea <pergunta>" not in conteudo:
    if alvo_help in conteudo:
        conteudo = conteudo.replace(alvo_help, alvo_help + linha_help)
        print("✔ Comando 'mea' adicionado na lista do help.")
else:
    print("ℹ Comando 'mea' já presente no help.")

# 3. BLOCO DO COMANDO MEA (Alinhado exatamente com o padrão visual do seu ask)
bloco_mea = """
  if (low.startsWith('mea ')) {
    const q = cmdStr.trim().slice(4).trim();
    if (!q) return;
    _setTermStat('MEA GUEMATRIA...');
    const res = await fetch('/api/mea', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: q, session_id: 'quantum_shell' })
    });
    const data = await res.json();
    _setTermStat(`${data.ms}ms | G=${data.gematria}`, false);
    _appendTermEntry(cmdStr, `
      <div class="term-card ok">
        <div class="term-card-head">
          <span class="term-badge ok">SÍNTESE_GUEMÁTRICA_MEA</span>
          <span class="term-badge info">G=${data.gematria} | Mom=${data.momentum} | R=${data.root}</span>
          <span style="font-size:11px;color:#94a3b8">${data.ms}ms</span>
        </div>
        <div style="font-size:13.5px;color:#f8fafc;font-weight:500;padding:8px 2px;line-height:1.6">${_escHtml(data.answer)}</div>
        <div style="font-size:10.5px;color:#64748b">Vocabulário assimilado: ${data.vocab_size} termos</div>
      </div>
    `, `${data.ms}ms`);
    return;
  }
"""

# Inserir logo antes de 'try {\n    _setTermStat(\'EXEC...\');'
alvo_pos = "  try {\n    _setTermStat('EXEC...');"
alvo_pos_crlf = "  try {\r\n    _setTermStat('EXEC...');"

if "low.startsWith('mea ')" not in conteudo:
    if alvo_pos in conteudo:
        conteudo = conteudo.replace(alvo_pos, bloco_mea + "\n" + alvo_pos)
        print("✔ Bloco de execução do comando 'mea' plugado no Quantum Shell.")
    elif alvo_pos_crlf in conteudo:
        conteudo = conteudo.replace(alvo_pos_crlf, bloco_mea + "\r\n" + alvo_pos_crlf)
        print("✔ Bloco de execução do comando 'mea' plugado no Quantum Shell (CRLF).")
    else:
        print("❌ Não foi possível localizar o ponto de injeção antes do exec.")
        exit(1)
else:
    print("ℹ Bloco do comando 'mea' já estava inserido.")

VAULT_JS.write_text(conteudo, encoding="utf-8")
print("=" * 70)
print("🎉 PATCH DO VAULT.JS APLICADO COM SUCESSO E ZERO RISCOS!")
print("=" * 70)