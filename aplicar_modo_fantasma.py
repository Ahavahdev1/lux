# -*- coding: utf-8 -*-
"""
Script de Injeção Cirúrgica: Sistema Fantasma (Ignore / Unignore Visual e Dinâmico)
"""
import os
import re

def aplicar_patch():
    vault_js_path = "static/js/vault.js"
    
    if not os.path.exists(vault_js_path):
        print(f"[ERRO] Arquivo {vault_js_path} não encontrado. Certifique-se de rodar na raiz do projeto.")
        return

    with open(vault_js_path, "r", encoding="utf-8") as f:
        content = f.read()

    print("[INFO] Analisando static/js/vault.js...")

    # 1. Injetar o tracker global de arquivos ignorados caso não exista
    init_code = """
async function initIgnoredFilesTracker() {
    try {
        const res = await fetch('/api/config');
        const data = await res.json();
        if (data.config && data.config.ignore_patterns) {
            window.ignoredFilesList = data.config.ignore_patterns;
        }
    } catch (e) {
        window.ignoredFilesList = [];
    }
}
initIgnoredFilesTracker();
"""
    if "initIgnoredFilesTracker" not in content:
        content += "\n" + init_code
        print("[OK] Tracker de arquivos ignorados adicionado.")
    else:
        print("[SKIP] Tracker de arquivos ignorados já estava presente.")

    # 2. Injetar a função toggleIgnoreFile caso não exista
    toggle_logic = """
async function toggleIgnoreFile(ev, path, isIgnored) {
    ev.stopPropagation();
    const endpoint = isIgnored ? '/api/unignore_file' : '/api/ignore_file';
    const msg = isIgnored ? 'Deseja reindexar e trazer de volta o arquivo "' + path + '"?' : 'Deseja desindexar e deixar fantasma o arquivo "' + path + '"?';
    if (!confirm(msg)) return;
    
    try {
        const res = await fetch(endpoint, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ path: path })
        });
        const data = await res.json();
        if (data.status === 'SUCCESS') {
            if (typeof loadConfigAndNotes === 'function') {
                loadConfigAndNotes();
            } else if (typeof loadNotes === 'function') {
                loadNotes();
            }
            location.reload();
        } else {
            alert('Erro ao alterar estado do arquivo.');
        }
    } catch (err) {
        console.error(err);
        alert('Erro de conexão com o servidor.');
    }
}
"""
    if "toggleIgnoreFile" not in content:
        content += "\n" + toggle_logic
        print("[OK] Função toggleIgnoreFile adicionada.")
    else:
        print("[SKIP] Função toggleIgnoreFile já estava presente.")

    # 3. Atualizar a função fileItemHtml com suporte ao visual fantasma (grayscale + opacidade + ícone ♻️)
    new_file_item_html = """function fileItemHtml(p) {
  const ext = p.split('.').pop().toUpperCase();
  const fn = p.split('/').pop();
  const dotIdx = fn.lastIndexOf('.');
  const name = dotIdx > 0 ? fn.substring(0, dotIdx) : fn;
  const activeClass = (p === curPath) ? ' active' : '';
  
  const isIgnored = (window.ignoredFilesList && window.ignoredFilesList.includes(p));
  const ghostClass = isIgnored ? ' opacity-40 grayscale' : '';
  const iconSymbol = isIgnored ? '♻️' : '🚫';
  const titleText = isIgnored ? 'Reindexar / Trazer de volta do estado fantasma' : 'Ignorar / Deixar fantasma';

  return `
    <div class="file-item flex items-center justify-between${activeClass}${ghostClass} rounded cursor-pointer transition-all" 
         onclick="openNote('${p}')" 
         title="${p}"
         onmouseenter="this.querySelector('.ignore-btn').style.opacity='1'"
         onmouseleave="this.querySelector('.ignore-btn').style.opacity='0'">
      <div class="flex items-center space-x-2 truncate flex-1">
        <span class="ext-tag">${ext}</span>
        <span class="truncate">${name}</span>
      </div>
      <button onclick="toggleIgnoreFile(event, '${p}', ${isIgnored})" 
              title="${titleText}" 
              class="ignore-btn text-zinc-500 hover:text-sky-400 px-1 text-xs transition-opacity duration-150 bg-transparent border-0 shadow-none outline-none focus:outline-none" 
              style="opacity: 0; background: transparent; border: none;">
        ${iconSymbol}
      </button>
    </div>`;
}"""

    pattern = r"function fileItemHtml\([\s\S]*?\n\}"
    if re.search(pattern, content):
        content = re.sub(pattern, new_file_item_html, content)
        print("[OK] Função fileItemHtml atualizada com sucesso para o Modo Fantasma.")
    else:
        print("[AVISO] Padrão fileItemHtml não encontrado exatamente por regex. Verifique manualmente.")

    # Salvar alterações em static/js/vault.js
    with open(vault_js_path, "w", encoding="utf-8") as f:
        f.write(content)

    print("\n[SUCESSO] O arquivo static/js/vault.js foi atualizado com sucesso!")
    print("[+] Dê um Ctrl + F5 no seu navegador para ver o Modo Fantasma funcionando perfeitamente.")

if __name__ == "__main__":
    aplicar_patch()