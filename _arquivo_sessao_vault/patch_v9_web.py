from pathlib import Path
p = Path("Chat_MEA_v9.py")
txt = p.read_text(encoding="utf-8")
if "buscar_ddg_instant" not in txt:
    txt = txt.replace(
        "    buscar_wikipedia,\n",
        "    buscar_ddg_instant,\n    buscar_wikipedia,\n",
    )
    txt = txt.replace(
        "        if not docs:\n            docs.extend(buscar_wikipedia(prompt))\n",
        "        if not docs:\n            docs.extend(buscar_wikipedia(prompt))\n        if not docs:\n            docs.extend(buscar_ddg_instant(prompt))\n",
    )
    p.write_text(txt, encoding="utf-8")
print("[+] Chat_MEA_v9.py conectado ao DuckDuckGo Instant + Wikipedia Extract!")
