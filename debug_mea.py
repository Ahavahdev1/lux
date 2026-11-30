# -*- coding: utf-8 -*-
import json
import urllib.request

payload = json.dumps({"query": "como usar math para calcular hipotenusa e seno"}).encode("utf-8")
req = urllib.request.Request("http://localhost:8002/api/mea", data=payload, headers={"Content-Type": "application/json"})

with urllib.request.urlopen(req) as resp:
    data = json.loads(resp.read().decode("utf-8"))

print("STATUS RETORNADO:", data.get("status"))
print("MOMENTUM:", data.get("momentum"))
print("MODEL:", data.get("model"))
print("CHAVES NO JSON:", list(data.keys()))
print("=" * 60)
print("PRIMEIRAS 300 LETRAS DO ANSWER:")
print(data.get("answer", "")[:300])
print("=" * 60)