# -*- coding: utf-8 -*-
import json
import urllib.request
from pathlib import Path

# 1. Verifica se o patch está no arquivo físico do disco
s = Path("mea/mea_synthesizer.py").read_text(encoding="utf-8")
patch_ok = 'if mod and hasattr(mod, "qrag"):' in s
print(f"PATCH APLICADO NO DISCO: {patch_ok}")

# 2. Testa o servidor vivo na porta 8002
try:
    req1 = urllib.request.Request(
        "http://127.0.0.1:8002/api/ask",
        data=json.dumps({"query": "quem é bruno?", "use_ollama": False}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    r1 = json.loads(urllib.request.urlopen(req1).read().decode())
    print(f"LIVE /api/ask [quem é bruno?] source: {r1.get('source')}")

    req2 = urllib.request.Request(
        "http://127.0.0.1:8002/api/ask",
        data=json.dumps({"query": "receita de bolo de chocolate", "use_ollama": False}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    r2 = json.loads(urllib.request.urlopen(req2).read().decode())
    print(f"LIVE /api/ask [bolo de chocolate] status: {r2.get('status')} | source: {r2.get('source')}")

except Exception as e:
    print(f"❌ Erro ao conectar no servidor (ele está rodando?): {e}")