# Copia o índice Kp de agora (o estimado, minuto a minuto) da NOAA para site/kp.txt, no formato que o mundo lê:
# "<Kp vezes 100> <hora do valor, em segundos desde 1/1/1970 UTC>".
import datetime
import json
import os
import urllib.request

ORIGEM = "https://services.swpc.noaa.gov/json/planetary_k_index_1m.json"

with urllib.request.urlopen(ORIGEM, timeout=60) as resposta:
    dados = json.load(resposta)
ultimo = max(dados, key=lambda d: d["time_tag"])
kp = float(ultimo["estimated_kp"])
if not 0.0 <= kp <= 9.0:
    raise SystemExit("Kp fora de 0 a 9: %r" % kp)
hora = datetime.datetime.strptime(ultimo["time_tag"], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
os.makedirs("site", exist_ok=True)
with open("site/kp.txt", "w") as arquivo:
    arquivo.write("%d %d\n" % (round(kp * 100), int(hora.timestamp())))
print("Kp %.2f em %s" % (kp, hora.isoformat()))
