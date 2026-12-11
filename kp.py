# Copia o índice Kp de agora da NOAA para site/kp.txt, no formato que o mundo lê:
# "<Kp vezes 100> <hora do valor, em segundos desde 1/1/1970 UTC>".
# O Kp é a média do Kp estimado minuto a minuto nos últimos 30 minutos (o último minuto ainda é provisório e muda).
import datetime
import json
import os
import urllib.request

ORIGEM = "https://services.swpc.noaa.gov/json/planetary_k_index_1m.json"
MINUTOS = 30


def hora(texto):
    return datetime.datetime.strptime(texto, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)


with urllib.request.urlopen(ORIGEM, timeout=60) as resposta:
    dados = json.load(resposta)
ultima = max(hora(d["time_tag"]) for d in dados)
inicio = ultima - datetime.timedelta(minutes=MINUTOS)
valores = [float(d["estimated_kp"]) for d in dados if hora(d["time_tag"]) > inicio]
kp = sum(valores) / len(valores)
if not 0.0 <= kp <= 9.0:
    raise SystemExit("Kp fora de 0 a 9: %r" % kp)
os.makedirs("site", exist_ok=True)
with open("site/kp.txt", "w") as arquivo:
    arquivo.write("%d %d\n" % (round(kp * 100), int(ultima.timestamp())))
print("Kp %.2f (média de %d minutos) até %s" % (kp, len(valores), ultima.isoformat()))
