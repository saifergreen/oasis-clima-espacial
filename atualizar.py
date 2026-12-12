# OASIS - os dados de agora para o mundo OASIS Observatory, no VRChat (README.md). Roda de meia em meia hora no GitHub
# Actions e grava a pasta "site", que vira a página do repositório:
#
#   kp.txt       o índice Kp (o formato antigo, que a versão do mundo de 10/12/2026 lê): "<Kp x 100> <hora>".
#   agora.txt    o texto que o mundo lê: o Kp, a hora de cada imagem, a trajetória da ISS, as órbitas dos cometas, o
#                vento solar, o raio X do Sol (e as explosões), as escalas da NOAA, os ciclones tropicais de agora, o
#                tamanho do gelo do mar e o asteroide que passa mais perto da Terra nos próximos dias (com a trajetória).
#   nuvens.jpg   as nuvens do mundo inteiro (2048 x 1024, mapa-múndi), do infravermelho dos satélites geoestacionários
#                (a versão do mundo até 12/12/2026 lê ela).
#   nuvens_finas.jpg  as mesmas nuvens com uns 7 km por pixel, de 64° N a 64° S: 2048 x 2048, em três faixas de 120° de
#                longitude (mais 2° de cada lado), uma em cada canal (vermelho de -182° a -58°, verde de -62° a 62° e
#                azul de 58° a 182°). O VRChat não baixa imagens maiores que 2048. JPEG de qualidade 95 sem juntar os
#                pixels das cores (4:4:4): cada canal erra uns 2 números em 255 (o PNG teria o dobro do tamanho).
#   eventos.png  2048 x 1024, mapa-múndi: no vermelho a aurora (OVATION), no verde as queimadas (FIRMS) e no azul os
#                relâmpagos (GLM, mais os estimados pelas nuvens fora da vista do GLM).
#   sol.jpg      o Sol de agora em luz visível (SDO/HMI), 1024 x 1024 (era 512 até 12/12/2026), com o disco encostando
#                nas bordas.
#   gelo.png     2048 x 1024, mapa-múndi: no vermelho quanto do pixel está branco (neve ou gelo), no verde quanto dele
#                tem dado (o hemisfério norte inteiro, do IMS, e do sul até uns 39° S, do Sea Ice Index, que só vale
#                no mar: na terra do sul, os números são os do mar mais perto).
#
# Os mapas-múndi têm a longitude -180° na esquerda e o norte em cima, como os do mundo. As horas são em segundos desde
# 1/1/1970 (UTC). Cada parte que falhar (fonte fora do ar) fica com a versão anterior, baixada da própria página.

import csv
import datetime
import gzip
import io
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import netCDF4
import numpy as np
from PIL import Image

PAGINA = "https://saifergreen.github.io/oasis-clima-espacial/"
SITE = "site"
LARGURA, ALTURA = 2048, 1024
AGORA = datetime.datetime.now(datetime.timezone.utc)
UNIX = AGORA.timestamp()
NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

# Onde o mundo põe a imagem: o centro de cada pixel (graus).
LON = -180.0 + (np.arange(LARGURA) + 0.5) * 360.0 / LARGURA
LAT = 90.0 - (np.arange(ALTURA) + 0.5) * 180.0 / ALTURA

# nuvens_finas.jpg: a latitude de cima e a de baixo e as três faixas de longitude.
FINAS_LADO = 2048
FINAS_LAT = 64.0
FINAS_FAIXA, FINAS_MARGEM = 120.0, 2.0
FINAS_LAT_LINHAS = FINAS_LAT - (np.arange(FINAS_LADO) + 0.5) * 2.0 * FINAS_LAT / FINAS_LADO
FINAS_LON = np.stack([-180.0 + FINAS_FAIXA * k - FINAS_MARGEM
                      + (np.arange(FINAS_LADO) + 0.5) * (FINAS_FAIXA + 2.0 * FINAS_MARGEM) / FINAS_LADO
                      for k in range(3)])

# Para calibrar o mundo: o pixel do canto de cima, na esquerda (no polo norte), de eventos.png e de gelo.png vale 128 nos
# três canais. O mundo lê ele para saber se a imagem chegou como cor (com a curva do sRGB) ou como número.
CALIBRAGEM = 128


def baixar(url, timeout=180):
    with urllib.request.urlopen(url, timeout=timeout) as resposta:
        return resposta.read()


def listar_s3(balde, prefixo):
    url = "https://%s.s3.amazonaws.com/?list-type=2&prefix=%s" % (balde, urllib.parse.quote(prefixo))
    raiz = ET.fromstring(baixar(url))
    return [c.find("s3:Key", NS).text for c in raiz.findall("s3:Contents", NS)]


def anterior(nome):
    """O arquivo que está na página agora (para uma parte que falhou continuar com o que tinha)."""
    try:
        return baixar(PAGINA + nome, 60)
    except Exception as erro:
        print("  sem a versão anterior de", nome, erro)
        return None


def unix_de(texto, formato):
    return datetime.datetime.strptime(texto, formato).replace(tzinfo=datetime.timezone.utc).timestamp()


# ----- Kp -----

def kp():
    dados = json.loads(baixar("https://services.swpc.noaa.gov/json/planetary_k_index_1m.json"))
    hora = lambda d: unix_de(d["time_tag"], "%Y-%m-%dT%H:%M:%S")
    ultima = max(hora(d) for d in dados)
    valores = [float(d["estimated_kp"]) for d in dados if hora(d) > ultima - 1800.0]   # média dos últimos 30 minutos
    valor = sum(valores) / len(valores)
    if not 0.0 <= valor <= 9.0:
        raise ValueError("Kp fora de 0 a 9: %r" % valor)
    print("  Kp %.2f (média de %d minutos)" % (valor, len(valores)))
    return round(valor * 100), int(ultima)


# ----- Nuvens (GMGSI: o mosaico dos satélites geoestacionários da NOAA, em infravermelho) -----

def nuvens():
    """Devolve a imagem das nuvens (0 a 1), a temperatura do topo delas (K, NaN fora da vista dos satélites), a hora e
    as nuvens finas (FINAS_LADO x FINAS_LADO x 3, de 0 a 1)."""
    chave = None
    for horas in range(0, 4):
        h = AGORA - datetime.timedelta(hours=horas)
        lista = sorted(listar_s3("noaa-gmgsi-pds", h.strftime("GMGSI_LW/%Y/%m/%d/%H/")))
        if lista:
            chave = lista[-1]
            break
    if chave is None:
        raise RuntimeError("nenhum mosaico GMGSI nas últimas 4 horas")
    ds = netCDF4.Dataset("gmgsi", memory=baixar("https://noaa-gmgsi-pds.s3.amazonaws.com/" + chave))
    dado = np.ma.filled(np.ma.asarray(ds.variables["data"][0]).astype(np.float32), np.nan)
    lat = np.ma.filled(np.ma.asarray(ds.variables["lat"][:]).astype(np.float32), np.nan)
    lon = np.ma.filled(np.ma.asarray(ds.variables["lon"][:]).astype(np.float32), np.nan)
    hora = float(ds.variables["time"][0])
    ds.close()
    print("  %s: %s, valores %.1f a %.1f; lat %.2f a %.2f (varia %.4f nas colunas), lon %.2f a %.2f (varia %.4f nas linhas)"
          % (chave.split("/")[-1], dado.shape, np.nanmin(dado), np.nanmax(dado), np.nanmin(lat), np.nanmax(lat),
             np.nanmax(np.nanstd(lat, axis=1)), np.nanmin(lon), np.nanmax(lon), np.nanmax(np.nanstd(lon, axis=0))))

    # A grade é retangular: a latitude muda só com a linha e a longitude só com a coluna.
    lat_linhas = np.nanmedian(lat, axis=1)
    lon_colunas = np.nanmedian(lon, axis=0)
    if lat_linhas[0] > lat_linhas[-1]:
        lat_linhas = lat_linhas[::-1]
        dado = dado[::-1]
    ordem = np.argsort(lon_colunas)
    lon_colunas = lon_colunas[ordem]
    dado = dado[:, ordem]
    # Para cada pixel da saída, o vizinho mais perto na grade (as linhas fora da grade ficam sem dado).
    linha = np.searchsorted(lat_linhas, LAT).clip(1, len(lat_linhas) - 1)
    linha -= (LAT - lat_linhas[linha - 1] < lat_linhas[linha] - LAT)
    coluna = np.searchsorted(lon_colunas, LON).clip(1, len(lon_colunas) - 1)
    coluna -= (LON - lon_colunas[coluna - 1] < lon_colunas[coluna] - LON)
    contagem = dado[linha][:, coluna]
    fora = (LAT < lat_linhas[0] - 0.1) | (LAT > lat_linhas[-1] + 0.1)
    contagem[fora, :] = np.nan
    temperatura = kelvin(contagem)
    print("  temperatura: %.0f a %.0f K; percentis 5, 50 e 95: %s" % (
        np.nanmin(temperatura), np.nanmax(temperatura), np.round(np.nanpercentile(temperatura, [5, 50, 95]))))

    # Nuvem pela temperatura do topo, comparada com a do chão sem nuvem naquela latitude (mais quente nos trópicos).
    # As nuvens altas (frias) ficam brancas e grossas; as baixas, que quase têm a temperatura do chão, ficam fracas.
    chao = np.minimum(np.nanpercentile(temperatura, 85, axis=1), 301.0)   # o mar mais quente tem uns 30 °C
    chao = np.where(np.isnan(chao), 260.0, chao)
    chao = np.convolve(np.pad(chao, 20, mode="edge"), np.ones(41) / 41.0, mode="same")[20:-20]
    frio = chao[:, None] - temperatura
    cobertura = como_nuvem(frio)
    # Fora da vista dos satélites (perto dos polos, e onde faltar um satélite) entram as nuvens desenhadas do mundo
    # (nuvens_desenhadas.jpg, as mesmas da versão sem internet), misturadas devagar na beirada. Depois de uns 58° de
    # latitude os satélites veem a Terra muito de lado (o infravermelho fica frio demais e parece nuvem): ali as
    # desenhadas entram aos poucos, e a partir de 70° ficam sozinhas.
    valido = ~np.isnan(cobertura)
    peso = np.clip((media_caixa(valido.astype(np.float32), 40) - 0.5) * 2.0, 0.0, 1.0) * valido
    peso *= np.clip((70.0 - np.abs(LAT)) / 12.0, 0.0, 1.0)[:, None]
    desenhadas = np.asarray(Image.open("nuvens_desenhadas.jpg").convert("L"), np.float32) / 255.0
    cobertura = np.nan_to_num(cobertura, nan=0.0) * peso + desenhadas * (1.0 - peso)
    print("  nuvens: chão de %.0f K (trópicos) a %.0f K (alto das latitudes); %.0f%% do mapa com dado"
          % (chao[ALTURA // 2], chao[ALTURA // 10], 100.0 * np.mean(valido)))

    # As nuvens finas: a temperatura na grade do GMGSI (uns 8 km), lida entre os pixels (bilinear) em vez do vizinho
    # mais perto, que deixava a imagem salpicada; o chão, o peso e as desenhadas vêm do mapa de 2048 x 1024.
    lat_mapa, lon_mapa = LAT[::-1], LON
    lat = FINAS_LAT_LINHAS
    lon = FINAS_LON.reshape(-1)
    fina = como_nuvem(np.interp(lat, lat_mapa, chao[::-1])[:, None]
                      - entre_pixels(kelvin(dado), lat_linhas, lon_colunas, lat, lon))
    # Com uns 8 km por pixel, o ruído do infravermelho e os pedacinhos de nuvem baixa viram um véu fraco e salpicado no
    # mar limpo: abaixo de uns 10% de nuvem, ela apaga aos poucos.
    x = np.clip((fina - 0.03) / 0.12, 0.0, 1.0)
    fina = fina * x * x * (3.0 - 2.0 * x)
    peso_fino = entre_pixels(peso[::-1], lat_mapa, lon_mapa, lat, lon)
    fina = np.nan_to_num(fina, nan=0.0) * peso_fino + entre_pixels(desenhadas[::-1], lat_mapa, lon_mapa, lat, lon) * (1.0 - peso_fino)
    fina = fina.reshape(FINAS_LADO, 3, FINAS_LADO).transpose(0, 2, 1)
    return cobertura, temperatura, hora, fina


def kelvin(contagem):
    """Os números vão de 0 a 255 na escala de 8 bits da NOAA para o infravermelho (o "modo A" do GOES): quanto maior,
    mais frio; 176 = 242 K, com 1 K por número de 163 K (255) a 242 K e 0,5 K por número de 242 K a 330 K (0)."""
    return np.where(contagem >= 176.0, 418.0 - contagem, (660.0 - contagem) / 2.0)


def como_nuvem(frio):
    """Quanto de nuvem pela diferença (K) entre o chão e o topo."""
    return np.clip((frio - 6.0) / 45.0, 0.0, 1.0) ** 0.8


def entre_pixels(dado, lat_linhas, lon_colunas, lat, lon):
    """O dado de uma grade (latitude crescente nas linhas, longitude crescente nas colunas, dando a volta) nas
    latitudes lat e nas longitudes lon, lido entre os pixels (bilinear). Fora das latitudes da grade, repete a beirada."""
    lon_volta = np.concatenate([lon_colunas[-1:] - 360.0, lon_colunas, lon_colunas[:1] + 360.0])
    d = np.concatenate([dado[:, -1:], dado, dado[:, :1]], axis=1).astype(np.float32)
    x = np.interp((np.asarray(lon) + 180.0) % 360.0 - 180.0, lon_volta, np.arange(len(lon_volta)))
    y = np.interp(lat, lat_linhas, np.arange(len(lat_linhas)))
    x0 = np.floor(x).astype(int).clip(0, len(lon_volta) - 2)
    y0 = np.floor(y).astype(int).clip(0, len(lat_linhas) - 2)
    fx = (x - x0).astype(np.float32)
    fy = (y - y0).astype(np.float32)[:, None]
    linha = lambda y: d[y][:, x0] * (1.0 - fx) + d[y][:, x0 + 1] * fx
    return linha(y0) * (1.0 - fy) + linha(y0 + 1) * fy


def media_caixa(a, raio):
    """Média num quadrado de (2 raio + 1) pixels de lado (a longitude dá a volta; nas pontas de cima e de baixo, repete
    a beirada)."""
    n = 2 * raio + 1
    b = np.concatenate([a[:, -raio:], a, a[:, :raio]], axis=1)
    s = np.cumsum(np.pad(b, ((0, 0), (1, 0))), axis=1)
    b = (s[:, n:] - s[:, :-n]) / n
    b = np.pad(b, ((raio, raio), (0, 0)), mode="edge")
    s = np.cumsum(np.pad(b, ((1, 0), (0, 0))), axis=0)
    return (s[n:] - s[:-n]) / n


def gravar_nuvens(cobertura, fina):
    Image.fromarray((np.clip(cobertura, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "L").save(
        os.path.join(SITE, "nuvens.jpg"), quality=88, optimize=True)
    Image.fromarray((np.clip(fina, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "RGB").save(
        os.path.join(SITE, "nuvens_finas.jpg"), quality=95, subsampling=0, optimize=True)


# ----- Aurora (OVATION, da NOAA) -----

POLO_LAT, POLO_LON = 80.79, -72.76   # o polo geomagnético norte do World Magnetic Model 2025 (NOAA NCEI)


def aurora():
    dados = json.loads(baixar("https://services.swpc.noaa.gov/json/ovation_aurora_latest.json"))
    c = np.array(dados["coordinates"], dtype=np.float32)
    grade = np.zeros((181, 360), np.float32)   # [latitude + 90, longitude 0 a 359]
    grade[np.round(c[:, 1]).astype(int) + 90, np.round(c[:, 0]).astype(int) % 360] = c[:, 2]
    # Para a grade do mundo, ligando os pontos (a longitude dá a volta).
    lon = np.mod(LON, 360.0)
    i0 = np.floor(lon).astype(int) % 360
    i1 = (i0 + 1) % 360
    fx = (lon - np.floor(lon))[None, :]
    lat = LAT + 90.0
    j0 = np.floor(lat).astype(int).clip(0, 180)
    j1 = (j0 + 1).clip(0, 180)
    fy = (lat - np.floor(lat))[:, None]
    a = grade[j0][:, i0] * (1 - fx) + grade[j0][:, i1] * fx
    b = grade[j1][:, i0] * (1 - fx) + grade[j1][:, i1] * fx
    valor = a * (1 - fy) + b * fy
    # O OVATION às vezes traz valores fracos longe de qualquer aurora possível (no equador e numa faixa em volta de
    # 45° S no Pacífico): só vale a partir de uns 45° de latitude magnética (o polo do WMM2025, o mesmo do mundo).
    plat, plon = math.radians(POLO_LAT), math.radians(POLO_LON)
    la, lo = np.radians(LAT)[:, None], np.radians(LON)[None, :]
    magnetica = np.degrees(np.arcsin(np.sin(la) * math.sin(plat) + np.cos(la) * math.cos(plat) * np.cos(lo - plon)))
    valor *= np.clip((np.abs(magnetica) - 42.0) / 8.0, 0.0, 1.0)
    hora = unix_de(dados["Observation Time"], "%Y-%m-%dT%H:%M:%SZ")
    print("  OVATION de %s (previsão para %s): até %.0f" % (dados["Observation Time"], dados["Forecast Time"], valor.max()))
    return valor, hora   # 0 a 100 (a chance de ver aurora, que a NOAA diz ser proporcional ao brilho)


# ----- Queimadas (FIRMS, da NASA: VIIRS dos satélites NOAA-20 e NOAA-21, últimas 24 horas) -----

FIRMS = ("https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_24h.csv",
         "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_Global_24h.csv")


def queimadas():
    """A força do fogo (MW, a FRP somada) em cada pixel do mapa."""
    soma = np.zeros((ALTURA, LARGURA), np.float64)
    lidos = 0
    for url in FIRMS:
        try:
            texto = baixar(url).decode("utf-8", "replace")
        except Exception as erro:
            print("  falhou", url.split("/")[-1], erro)
            continue
        satelite = 0
        for r in csv.DictReader(io.StringIO(texto)):
            if r.get("confidence", "") in ("l", "low"):
                continue
            try:
                lat, lon, frp = float(r["latitude"]), float(r["longitude"]), float(r["frp"])
            except (KeyError, ValueError):
                continue
            j = min(int((90.0 - lat) / 180.0 * ALTURA), ALTURA - 1)
            i = min(int((lon + 180.0) / 360.0 * LARGURA), LARGURA - 1)
            soma[j, i] += max(frp, 0.0)
            satelite += 1
        lidos += 1
        print("  %s: %d focos" % (url.split("/")[-1], satelite))
    if lidos == 0:
        raise RuntimeError("nenhum arquivo do FIRMS")
    return soma / lidos   # média dos satélites lidos (cada um passa duas vezes por dia)


# ----- Relâmpagos (GLM dos satélites GOES-19 e GOES-18, da NOAA) -----

SATELITES_GLM = (("noaa-goes19", "G19"), ("noaa-goes18", "G18"))
MINUTOS_GLM = 30


def relampagos(temperatura):
    """Relâmpagos por segundo em cada pixel: os vistos pelo GLM nos últimos 30 minutos e, fora da vista dele, os
    estimados pelas nuvens de tempestade (topos bem frios), na mesma proporção que o GLM mostra dentro da vista dele.
    Onde os dois satélites enxergam, vale o maior dos dois (o mesmo relâmpago aparece nos dois)."""
    taxa = np.zeros((ALTURA, LARGURA), np.float64)
    vista = np.zeros((ALTURA, LARGURA), bool)
    inicio = AGORA - datetime.timedelta(minutes=MINUTOS_GLM)
    for balde, sigla in SATELITES_GLM:
        chaves = []
        for horas in (1, 0):
            h = AGORA - datetime.timedelta(hours=horas)
            chaves += listar_s3(balde, h.strftime("GLM-L2-LCFA/%Y/%j/%H/"))
        chaves = [k for k in chaves if datetime.datetime.strptime(k.split("_s")[1][:13], "%Y%j%H%M%S").replace(
            tzinfo=datetime.timezone.utc) >= inicio]
        conta = np.zeros((ALTURA, LARGURA), np.float64)
        lidos = 0
        centro = None
        for k in chaves:
            try:
                ds = netCDF4.Dataset("glm", memory=baixar("https://%s.s3.amazonaws.com/%s" % (balde, k)))
            except Exception as erro:
                print("  falhou", k, erro)
                continue
            if centro is None:
                centro = float(ds.variables["nominal_satellite_subpoint_lon"][...])
            lat = np.asarray(ds.variables["flash_lat"][:], np.float64)
            lon = np.asarray(ds.variables["flash_lon"][:], np.float64)
            boa = np.asarray(ds.variables["flash_quality_flag"][:]) == 0
            ds.close()
            lat, lon = lat[boa], lon[boa]
            j = np.clip(((90.0 - lat) / 180.0 * ALTURA).astype(int), 0, ALTURA - 1)
            i = np.clip(((lon + 180.0) / 360.0 * LARGURA).astype(int), 0, LARGURA - 1)
            np.add.at(conta, (j, i), 1.0)
            lidos += 1
        if lidos == 0 or centro is None:
            print("  %s: nada nos últimos %d minutos" % (sigla, MINUTOS_GLM))
            continue
        taxa = np.maximum(taxa, conta / (lidos * 20.0))   # cada arquivo tem 20 segundos
        # A vista do GLM: até uns 52° do ponto embaixo do satélite (a borda do campo dele).
        la, lo = np.radians(LAT)[:, None], np.radians(LON - centro)[None, :]
        vista |= np.cos(la) * np.cos(lo) > math.cos(math.radians(52.0))
        print("  %s (%.1f°): %d arquivos, %.1f relâmpagos por segundo" % (sigla, centro, lidos, conta.sum() / (lidos * 20.0)))
    if not vista.any():
        raise RuntimeError("nenhum arquivo do GLM")
    # Espalha um pouco (o GLM vê em pixels de uns 8 km; a nuvem acesa é maior que o ponto do relâmpago).
    taxa = borrar(taxa, 1)

    if temperatura is not None:
        # Fora da vista: pelas nuvens de tempestade (topo mais frio que uns 225 K). Só até 55° de latitude: mais perto
        # dos polos, o chão gelado do inverno fica tão frio quanto o topo delas.
        tempestade = np.clip((225.0 - np.nan_to_num(temperatura, nan=300.0)) / 25.0, 0.0, 1.0) ** 2
        tempestade[np.abs(LAT) > 55.0, :] = 0.0
        dentro = vista & ~np.isnan(temperatura)
        peso = tempestade[dentro].sum()
        if peso > 0:
            fator = taxa[dentro].sum() / peso
            estimada = borrar(tempestade * fator, 1)
            taxa = np.where(vista, taxa, estimada)
            print("  fora da vista do GLM: %.1f relâmpagos por segundo estimados" % estimada[~vista].sum())
    print("  total: %.1f relâmpagos por segundo (no mundo real são uns 45)" % taxa.sum())
    return taxa


def borrar(a, raio):
    """Média dos vizinhos (a longitude dá a volta)."""
    soma = np.zeros_like(a)
    n = 0
    for dj in range(-raio, raio + 1):
        linhas = np.roll(a, dj, axis=0)
        for di in range(-raio, raio + 1):
            soma += np.roll(linhas, di, axis=1)
            n += 1
    return soma / n


def canal(valor):
    return (np.clip(valor, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def gravar_eventos(r, g, b):
    rgb = np.stack([r, g, b], axis=2)
    rgb[0, 0, :] = CALIBRAGEM
    Image.fromarray(rgb, "RGB").save(os.path.join(SITE, "eventos.png"), optimize=True)


# ----- Sol (SDO/HMI, da NASA: o intensitygrama, a foto em luz visível, com as manchas) -----

def sol():
    # A foto de 2048, reduzida para 1024: o disco ocupa uns 91% dela, e a de 1024 teria que ser aumentada um pouco.
    imagem = Image.open(io.BytesIO(baixar("https://sdo.gsfc.nasa.gov/assets/img/latest/latest_2048_HMII.jpg"))).convert("L")
    a = np.asarray(imagem, np.float32)
    # O disco: os pixels claros. O centro e o raio saem da área e do centro de massa deles.
    claro = a > 0.25 * np.percentile(a, 99)
    claro[int(a.shape[0] * 0.92):, :] = False    # embaixo fica o texto com a data
    n = claro.sum()
    yy, xx = np.nonzero(claro)
    cy, cx = yy.mean(), xx.mean()
    raio = math.sqrt(n / math.pi)
    lado = 1024   # o telescópio do mundo mostra o Sol com uns 860 pixels (era 512 até 12/12/2026)
    # Recorta o quadrado do disco (com 1% de folga) e reduz.
    m = raio * 1.01
    recorte = imagem.crop((int(round(cx - m)), int(round(cy - m)), int(round(cx + m)), int(round(cy + m))))
    recorte = recorte.resize((lado, lado), Image.LANCZOS)
    b = np.asarray(recorte, np.float32)
    y, x = np.mgrid[0:lado, 0:lado]
    r = np.hypot(x + 0.5 - lado / 2, y + 0.5 - lado / 2) / (lado / 2)
    b[r > 1.0 / 1.01 + 0.002] = 0.0
    # Em cores (RGB), mesmo sendo cinza: o VRChat carrega uma imagem cinza como uma textura de um canal só, diferente
    # do Unity, e a versão do mundo que lia as três cores mostrava o Sol verde e azul.
    Image.fromarray(b.clip(0, 255).astype(np.uint8), "L").convert("RGB").save(os.path.join(SITE, "sol.jpg"), quality=90,
                                                                               optimize=True)
    print("  Sol: disco com %.0f pixels de raio, centro em (%.0f, %.0f)" % (raio, cx, cy))
    return UNIX


# ----- ISS (a trajetória oficial, do controle da missão em Houston) -----

HORAS_ISS = 12


def iss():
    texto = baixar("https://nasa-public-data.s3.amazonaws.com/iss-coords/current/ISS_OEM/ISS.OEM_J2K_EPH.txt").decode()
    pontos = []
    for linha in texto.splitlines():
        p = linha.split()
        if len(p) == 7 and p[0][:4].isdigit() and "T" in p[0]:
            pontos.append((unix_de(p[0][:19], "%Y-%m-%dT%H:%M:%S"), p[1:]))
    pontos.sort()
    # Do ponto antes de agora até HORAS_ISS horas depois.
    inicio = max(i for i, (t, _) in enumerate(pontos) if t <= UNIX) if pontos[0][0] <= UNIX else 0
    pontos = [p for p in pontos[inicio:] if p[0] <= UNIX + HORAS_ISS * 3600.0 + 300.0]
    passo = pontos[1][0] - pontos[0][0]
    # Às vezes a NASA emenda dois trechos e o passo muda (em 11/12/2026, 60 s numa emenda): fica só o trecho até ela.
    for i in range(1, len(pontos)):
        if abs(pontos[i][0] - pontos[i - 1][0] - passo) > 0.5:
            pontos = pontos[:i]
            break
    if len(pontos) < 2 or pontos[-1][0] < UNIX + 3600.0:
        raise ValueError("a trajetória da ISS tem menos de uma hora com o passo igual")
    linhas = ["iss %d %d %d" % (pontos[0][0], passo, len(pontos))]
    for _, v in pontos:
        linhas.append("%.3f %.3f %.3f %.6f %.6f %.6f" % tuple(float(x) for x in v))
    print("  ISS: %d pontos de %d em %d s, de %s" % (len(pontos), passo, passo,
          datetime.datetime.fromtimestamp(pontos[0][0], datetime.timezone.utc).isoformat()))
    return linhas


# ----- Cometas (as órbitas do banco de dados de pequenos corpos do JPL, da NASA) -----

MAGNITUDE_COMETAS = 15.0     # os que ficam mais brilhantes que isso nos próximos 30 dias (no telescópio)
MAXIMO_COMETAS = 12
DIA_J2000 = 2451545.0
OBLIQUIDADE = math.radians(23.4392911)


def posicao_terra(jd):
    """A Terra em volta do Sol (UA, eclíptica J2000), pelos elementos de Standish, como no mundo (Ceu.cs)."""
    t = (jd - DIA_J2000) / 36525.0
    a = 1.00000261 + 0.00000562 * t
    e = 0.01671123 - 0.00004392 * t
    lon = math.radians(100.46457166 + 35999.37244981 * t)
    peri = math.radians(102.93768193 + 0.32327364 * t)
    m = math.remainder(lon - peri, 2 * math.pi)
    ex = m + e * math.sin(m)
    for _ in range(10):
        ex -= (ex - e * math.sin(ex) - m) / (1 - e * math.cos(ex))
    x, y = a * (math.cos(ex) - e), a * math.sqrt(1 - e * e) * math.sin(ex)
    return (math.cos(peri) * x - math.sin(peri) * y, math.sin(peri) * x + math.cos(peri) * y, 0.0)


def posicao_cometa(el, jd):
    """Posição em volta do Sol (UA, eclíptica J2000) pela órbita (dois corpos, variável universal)."""
    e, q, inc, no, w, tp = el
    k = 0.01720209895   # constante de Gauss
    dt = jd - tp
    if abs(1 - e) < 1e-7:
        e = 1.0 - 1e-7 if e < 1 else 1.0 + 1e-7
    if e < 1.0:
        a = q / (1 - e)
        m = k * dt / a ** 1.5
        m = math.remainder(m, 2 * math.pi)
        ex = m if e < 0.8 else math.pi * (1 if m >= 0 else -1)
        for _ in range(60):
            ex -= (ex - e * math.sin(ex) - m) / (1 - e * math.cos(ex))
        x, y = a * (math.cos(ex) - e), a * math.sqrt(1 - e * e) * math.sin(ex)
    else:
        a = q / (e - 1)
        m = k * dt / a ** 1.5
        h = math.asinh(m / e) if abs(m) > 0 else 0.0
        for _ in range(80):
            h -= (e * math.sinh(h) - h - m) / (e * math.cosh(h) - 1)
        x, y = a * (e - math.cosh(h)), a * math.sqrt(e * e - 1) * math.sinh(h)
    cw, sw, cn, sn = math.cos(w), math.sin(w), math.cos(no), math.sin(no)
    ci, si = math.cos(inc), math.sin(inc)
    return ((cw * cn - sw * sn * ci) * x + (-sw * cn - cw * sn * ci) * y,
            (cw * sn + sw * cn * ci) * x + (-sw * sn + cw * cn * ci) * y,
            sw * si * x + cw * si * y)


def magnitude_cometa(el, m1, k1, jd):
    c = posicao_cometa(el, jd)
    t = posicao_terra(jd)
    r = math.sqrt(sum(v * v for v in c))
    delta = math.sqrt(sum((a - b) ** 2 for a, b in zip(c, t)))
    return m1 + 5.0 * math.log10(delta) + k1 * math.log10(r)


def cometas():
    q = urllib.parse.urlencode({"fields": "full_name,e,q,i,om,w,tp,epoch,M1,K1", "sb-kind": "c", "full-prec": "true",
                                "sb-cdata": json.dumps({"AND": ["q|LT|6", "M1|DF", "K1|DF"]})})
    dados = json.loads(baixar("https://ssd-api.jpl.nasa.gov/sbdb_query.api?" + q))
    jd = UNIX / 86400.0 + 2440587.5
    lista = []
    todos = []
    velhos = 0
    for nome, e, qq, i, om, w, tp, epoca, m1, k1 in dados["data"]:
        try:
            el = (float(e), float(qq), math.radians(float(i)), math.radians(float(om)), math.radians(float(w)), float(tp))
            m1, k1, epoca = float(m1), float(k1), float(epoca)
        except (TypeError, ValueError):
            continue
        if abs(epoca - jd) > 800:   # órbita velha: o cometa pode ter mudado de órbita perto de Júpiter
            velhos += 1
            continue
        agora = magnitude_cometa(el, m1, k1, jd)
        melhor = min(magnitude_cometa(el, m1, k1, jd + d) for d in range(0, 31, 3))
        todos.append((agora, " ".join(nome.split())))
        if melhor < MAGNITUDE_COMETAS:
            lista.append((agora, " ".join(nome.split()), e, qq, i, om, w, tp, m1, k1))
    todos.sort()
    print("  %d cometas do JPL, %d com a órbita velha; os mais brilhantes agora: %s" % (
        len(dados["data"]), velhos, ", ".join("%s %.1f" % (n, m) for m, n in todos[:6])))
    lista.sort()
    lista = lista[:MAXIMO_COMETAS]
    for c in lista:
        print("  cometa %-40s magnitude agora %.1f" % (c[1], c[0]))
    if not lista:
        print("  nenhum cometa mais brilhante que %.0f nos próximos 30 dias" % MAGNITUDE_COMETAS)
    return ["cometa %s;%s;%s;%s;%s;%s;%s;%s;%s" % c[1:] for c in lista]


# ----- Clima espacial (NOAA SWPC): o vento solar, o raio X do Sol e as escalas da NOAA -----

MINUTOS_VENTO = 15
FLUXO_CLASSE = {"A": 1e-8, "B": 1e-7, "C": 1e-6, "M": 1e-5, "X": 1e-4}   # W/m² da classe 1.0 de cada letra


def vento_solar():
    """O vento solar medido pelo satélite que a NOAA usa agora no ponto L1 (a 1,5 milhão de km da Terra, na direção do
    Sol), na média dos últimos 15 minutos: a velocidade (km/s), a densidade (prótons por cm³) e o campo magnético que
    ele traz (o total e o Bz, para o norte ou para o sul, em nT)."""
    def media(url, chaves):
        dados = [d for d in json.loads(baixar(url)) if d.get("active") and all(d.get(k) is not None for k in chaves)]
        if not dados:
            raise RuntimeError("nenhum dado do satélite ativo em " + url.split("/")[-1])
        hora = lambda d: unix_de(d["time_tag"][:19], "%Y-%m-%dT%H:%M:%S")
        ultima = max(hora(d) for d in dados)
        perto = [d for d in dados if hora(d) > ultima - MINUTOS_VENTO * 60.0]
        return ultima, [sum(float(d[k]) for d in perto) / len(perto) for k in chaves], perto[0]["source"]

    hora, (velocidade, densidade), fonte = media("https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json",
                                                 ("proton_speed", "proton_density"))
    hora_campo, (total, bz), _ = media("https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json", ("bt", "bz_gsm"))
    if not (150.0 < velocidade < 3000.0 and 0.0 <= densidade < 500.0 and 0.0 <= total < 500.0):
        raise ValueError("vento solar fora do normal: %r km/s, %r por cm³, %r nT" % (velocidade, densidade, total))
    print("  vento (%s): %.0f km/s, %.2f prótons por cm³; campo %.1f nT, Bz %.1f nT" % (fonte, velocidade, densidade,
                                                                                        total, bz))
    return "vento %d %.0f %.2f %.1f %.1f" % (min(hora, hora_campo), velocidade, densidade, total, bz)


def fluxo(classe):
    try:
        return FLUXO_CLASSE[classe[0]] * float(classe[1:])
    except (KeyError, ValueError, IndexError, TypeError):
        return 0.0


def raio_x():
    """O raio X do Sol (GOES, de 0,1 a 0,8 nm): a classe de agora (A, B, C, M ou X), a última explosão e a maior das
    últimas 24 horas (com a hora do pico e se ainda está acontecendo)."""
    agora = json.loads(baixar("https://services.swpc.noaa.gov/json/goes/primary/xray-flares-latest.json"))
    semana = json.loads(baixar("https://services.swpc.noaa.gov/json/goes/primary/xray-flares-7-day.json"))
    if not agora or not agora[0].get("current_class"):
        raise RuntimeError("sem o raio X de agora")
    hora = lambda texto: unix_de(texto[:19], "%Y-%m-%dT%H:%M:%S")
    explosoes = {}
    for d in semana + agora:   # a explosão das duas listas fica com a versão da última (a de agora)
        if d.get("begin_time") and d.get("max_time") and d.get("max_class"):
            explosoes[d["begin_time"]] = d
    lista = sorted(explosoes.values(), key=lambda d: hora(d["begin_time"]))
    dia = [d for d in lista if hora(d["max_time"]) > UNIX - 86400.0]
    ultima = lista[-1] if lista else None
    maior = max(dia, key=lambda d: fluxo(d["max_class"])) if dia else None
    linha = "raiox %d %s" % (hora(agora[0]["time_tag"]), agora[0]["current_class"])
    for d in (ultima, maior):
        linha += " %d %s %d" % (hora(d["max_time"]), d["max_class"], 0 if d.get("end_time") else 1) if d else " 0 - 0"
    print("  raio X agora %s; a última explosão %s (pico %s); a maior em 24 h %s" % (
        agora[0]["current_class"], ultima and ultima["max_class"], ultima and ultima["max_time"],
        maior and maior["max_class"]))
    return linha


def escalas():
    """As escalas da NOAA de agora (R: apagão de rádio, pelas explosões; S: tempestade de radiação; G: tempestade
    geomagnética; de 0 a 5) e a chance (%) de explosões M (R1 e R2) e X (R3 ou mais) hoje."""
    d = json.loads(baixar("https://services.swpc.noaa.gov/products/noaa-scales.json"))
    agora, hoje = d["0"], d["1"]
    hora = unix_de(agora["DateStamp"] + " " + agora["TimeStamp"], "%Y-%m-%d %H:%M:%S")
    nivel = lambda x: int(x["Scale"] or 0)
    chance = lambda x: int(x or 0)
    linha = "escalas %d %d %d %d %d %d" % (hora, nivel(agora["R"]), nivel(agora["S"]), nivel(agora["G"]),
                                           chance(hoje["R"]["MinorProb"]), chance(hoje["R"]["MajorProb"]))
    print("  " + linha)
    return linha


# ----- Ciclones tropicais (o "TC vitals" do NCEP, da NOAA: os avisos do NHC, do CPHC e do JTWC) -----

MAXIMO_CICLONES = 8
NUMEROS = ("ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE THIRTEEN FOURTEEN FIFTEEN SIXTEEN "
           "SEVENTEEN EIGHTEEN NINETEEN TWENTY THIRTY FORTY FIFTY").split()


def ciclones():
    """Os ciclones tropicais de agora no mundo inteiro, pelo arquivo TC vitals que o modelo GFS da NOAA usa (de 6 em 6
    horas): os avisos do NHC e do CPHC (Atlântico e Pacífico leste e central) e do JTWC (os outros oceanos). Cada linha
    tem a hora do aviso, o código (número e oceano), o lugar, o vento máximo (m/s, médio de 1 minuto), a pressão no
    centro (hPa) e o nome ("-" se ainda não tem). As áreas em observação (números 90 a 99) ficam de fora."""
    ciclo = AGORA.replace(hour=AGORA.hour // 6 * 6, minute=0, second=0, microsecond=0)
    for _ in range(5):
        url = ciclo.strftime("https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs/prod/gfs.%Y%m%d/%H/atmos/"
                             "gfs.t%Hz.syndata.tcvitals.tm00")
        try:
            texto = baixar(url, 60).decode("ascii", "replace")
        except urllib.error.HTTPError:   # o ciclo ainda não saiu (a NOAA responde 403)
            texto = None
        if texto is not None and not texto.lstrip().startswith("<"):
            break
        ciclo -= datetime.timedelta(hours=6)
    else:
        raise RuntimeError("nenhum TC vitals nos últimos 5 ciclos do GFS")
    lista = []
    codigos = set()
    for l in texto.splitlines():
        if len(l) < 73:
            continue
        codigo = l[5:8]
        try:
            numero = int(codigo[:2])
            hora = unix_de(l[19:27] + l[28:32], "%Y%m%d%H%M")
            lat = int(l[33:36]) / 10.0 * (-1.0 if l[36] == "S" else 1.0)
            lon = int(l[38:42]) / 10.0 * (-1.0 if l[42] == "W" else 1.0)
            pressao = int(l[52:56])
            vento = int(l[67:69])
        except ValueError:
            continue
        if numero >= 90 or vento <= 0 or codigo in codigos:
            continue
        codigos.add(codigo)
        nome = l[9:18].strip()
        sem_nome = not nome or nome in ("INVEST", "NONAME", "UNNAMED") or re.fullmatch("(?:%s|-)+" % "|".join(NUMEROS), nome)
        lista.append((vento, "ciclone %d %s %.1f %.1f %d %d %s" % (hora, codigo, lat, lon, vento, pressao,
                                                                    "-" if sem_nome else nome.title())))
    lista.sort(key=lambda c: -c[0])
    linhas = [c[1] for c in lista[:MAXIMO_CICLONES]]
    print("  %s: %d ciclones" % (url.split("/")[-1] + " de " + ciclo.strftime("%d/%m %H:%M UTC"), len(linhas)))
    for linha in linhas:
        print("  " + linha)
    return linhas


# ----- Neve e gelo do mar (IMS, do U.S. National Ice Center, e Sea Ice Index, da NSIDC) -----

NSIDC = "https://noaadata.apps.nsidc.org/NOAA/"
AMOSTRAS = 3                     # cada pixel de gelo.png é a média de 3 x 3 pontos
WGS84 = (6378137.0, 0.0818191908426)
HUGHES = (6378273.0, math.sqrt(1.0 - (6356889.449 / 6378273.0) ** 2))   # o elipsoide da grade do Sea Ice Index
MESES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def estereografica(lat, lon, padrao, meridiano, elipsoide):
    """Projeção estereográfica polar no elipsoide (Snyder, 1987, equações 21-33 a 21-38): x e y em metros. "padrao" é
    a latitude em que a escala é a certa (negativa no polo sul) e "meridiano", o que fica para baixo (no norte)."""
    a, e = elipsoide
    s = 1.0 if padrao > 0 else -1.0
    f = np.radians(lat) * s
    fc = math.radians(padrao) * s

    def t(p):
        return np.tan(np.pi / 4 - p / 2) / ((1 - e * np.sin(p)) / (1 + e * np.sin(p))) ** (e / 2)

    mc = math.cos(fc) / math.sqrt(1 - e * e * math.sin(fc) ** 2)
    rho = a * mc * t(f) / t(fc)
    dl = np.radians(lon - meridiano) * s
    return rho * np.sin(dl) * s, -rho * np.cos(dl) * s


def pontos_do_mapa(linhas):
    """A latitude e a longitude dos 3 x 3 pontos de cada pixel das linhas "linhas" de gelo.png."""
    k = (np.arange(AMOSTRAS) + 0.5) / AMOSTRAS
    lat = 90.0 - (np.repeat(linhas, AMOSTRAS) + np.tile(k, len(linhas))) * 180.0 / ALTURA
    lon = -180.0 + (np.repeat(np.arange(LARGURA), AMOSTRAS) + np.tile(k, LARGURA)) * 360.0 / LARGURA
    return np.meshgrid(lon, lat)


def media_pixels(a, n_linhas):
    return a.reshape(n_linhas, AMOSTRAS, LARGURA, AMOSTRAS).mean(axis=(1, 3))


def arquivos(url, padrao):
    return sorted(set(re.findall(padrao, baixar(url, 120).decode("utf-8", "replace"))))


def ultimo_ims():
    """O IMS de 4 km mais novo: neve, gelo do mar e dos lagos no hemisfério norte (sai uma vez por dia)."""
    for ano in (AGORA.year, AGORA.year - 1):
        nomes = arquivos(NSIDC + "G02156/4km/%d/" % ano, r"ims(\d{7})_00UTC_4km_v1\.3\.asc\.gz")
        if nomes:
            return nomes[-1]
    raise ValueError("nenhum arquivo do IMS")


def ultimo_sea_ice():
    """O Sea Ice Index (a concentração do gelo do mar) mais novo do polo sul, de 25 km (sai um por dia)."""
    for meses_atras in (0, 1):
        mes = (AGORA.replace(day=1) - datetime.timedelta(days=28 * meses_atras)).replace(day=1)
        pasta = "%d/%02d_%s/" % (mes.year, mes.month, MESES[mes.month - 1])
        nomes = arquivos(NSIDC + "G02135/south/daily/geotiff/" + pasta, r"S_(\d{8})_concentration_v4\.0\.tif")
        if nomes:
            return nomes[-1], pasta
    raise ValueError("nenhum arquivo do Sea Ice Index")


def ler_ims(codigo):
    """A grade do IMS (6144 x 6144, a linha 0 em cima): 0 fora do hemisfério, 1 água, 2 terra, 3 gelo, 4 neve."""
    url = NSIDC + "G02156/4km/%s/ims%s_00UTC_4km_v1.3.asc.gz" % (codigo[:4], codigo)
    linhas = [l.strip() for l in gzip.decompress(baixar(url)).split(b"\n")]
    linhas = [l for l in linhas if len(l) == 6144 and l.isdigit()]
    if len(linhas) != 6144:
        raise ValueError("o IMS veio com %d linhas" % len(linhas))
    return (np.frombuffer(b"".join(linhas), np.uint8) - 48).reshape(6144, 6144)[::-1]   # o arquivo começa embaixo


def ler_sea_ice(nome, pasta):
    """A concentração do gelo do mar do polo sul (332 x 316, de 0 a 1), com a costa e a terra preenchidas pelo mar mais
    perto (a grade de 25 km chama de costa uma faixa que, nos mapas do mundo, ainda é mar; na terra, o mundo não usa)."""
    dado = baixar(NSIDC + "G02135/south/daily/geotiff/%sS_%s_concentration_v4.0.tif" % (pasta, nome))
    v = np.asarray(Image.open(io.BytesIO(dado)), np.uint16)
    mar = v <= 1000                       # acima de 1000: 2530 costa, 2540 terra (e outros números, sem dado)
    gelo = np.where(mar, v / 1000.0, 0.0)
    for _ in range(40):                   # cada volta avança uma célula para dentro da terra
        if mar.all():
            break
        soma = np.zeros_like(gelo)
        n = np.zeros_like(gelo)
        for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            vizinho = np.roll(np.roll(mar, dj, 0), di, 1)
            soma += np.where(vizinho, np.roll(np.roll(gelo, dj, 0), di, 1), 0.0)
            n += vizinho
        novos = ~mar & (n > 0)
        gelo[novos] = soma[novos] / n[novos]
        mar = mar | novos
    return gelo


def extensao(polo):
    """A extensão do gelo do mar (milhões de km²) do último dia do Sea Ice Index e a média de 1981 a 2010 nesse dia
    do ano."""
    url = NSIDC + "G02135/%s/daily/data/%s_seaice_extent_" % ("north" if polo == "N" else "south", polo)
    ultima = None
    for linha in baixar(url + "daily_v4.0.csv").decode().splitlines():
        p = [x.strip() for x in linha.split(",")]
        if len(p) >= 4 and p[0].isdigit():
            ultima = p
    data = datetime.date(int(ultima[0]), int(ultima[1]), int(ultima[2]))
    media = None
    for linha in baixar(url + "climatology_1981-2010_v4.0.csv").decode().splitlines():
        p = [x.strip() for x in linha.split(",")]
        if len(p) >= 2 and p[0].isdigit() and int(p[0]) == min(data.timetuple().tm_yday, 365):
            media = float(p[1])
    return data, float(ultima[3]), media


def gelo(antes):
    """gelo.png e a linha "gelo". Os dois mudam uma vez por dia: com os mesmos arquivos de antes, fica o que tinha."""
    codigo_ims = ultimo_ims()
    nome_sul, pasta_sul = ultimo_sea_ice()
    anterior_linha = linhas_anteriores(antes, ("gelo",))
    if anterior_linha:
        p = anterior_linha[0].split()
        if p[2] == codigo_ims and p[3] == nome_sul and guardar("gelo.png"):
            print("  o mesmo IMS (%s) e o mesmo Sea Ice Index (%s) de antes" % (codigo_ims, nome_sul))
            return anterior_linha[0]

    branco = np.zeros((ALTURA, LARGURA), np.float32)
    tem = np.zeros((ALTURA, LARGURA), np.float32)
    # O norte, do IMS (estereográfica polar de 4 km, verdadeira a 60° N, com o meridiano 80° O para baixo).
    ims = ler_ims(codigo_ims)
    for comeco in range(0, ALTURA // 2, 64):
        linhas = np.arange(comeco, min(comeco + 64, ALTURA // 2))
        lon, lat = pontos_do_mapa(linhas)
        x, y = estereografica(lat, lon, 60.0, -80.0, WGS84)
        c = np.clip(((x + 12288000.0) / 4000.0).astype(np.int32), 0, 6143)
        r = np.clip(((12288000.0 - y) / 4000.0).astype(np.int32), 0, 6143)
        classe = ims[r, c]
        tem[linhas] = media_pixels((classe > 0).astype(np.float32), len(linhas))
        branco[linhas] = media_pixels((classe >= 3).astype(np.float32), len(linhas))
    # O sul, do Sea Ice Index (estereográfica polar de 25 km, verdadeira a 70° S, a grade da NSIDC), entre os centros
    # das células. O mundo só usa no mar: a neve da terra, no sul, continua a dos mapas de cada mês.
    sul = ler_sea_ice(nome_sul, pasta_sul)
    altura_sul, largura_sul = sul.shape
    comeco_sul = int(ALTURA * 0.7)   # de 36° S para baixo (a grade vai até uns 39° S)
    for comeco in range(comeco_sul, ALTURA, 64):
        linhas = np.arange(comeco, min(comeco + 64, ALTURA))
        lon, lat = pontos_do_mapa(linhas)
        x, y = estereografica(lat, lon, -70.0, 0.0, HUGHES)
        c = (x + 3950000.0) / 25000.0 - 0.5
        r = (4350000.0 - y) / 25000.0 - 0.5
        dentro = (c >= 0) & (c <= largura_sul - 1) & (r >= 0) & (r <= altura_sul - 1)
        c0 = np.clip(np.floor(c).astype(np.int32), 0, largura_sul - 2)
        r0 = np.clip(np.floor(r).astype(np.int32), 0, altura_sul - 2)
        fc = np.clip(c - c0, 0.0, 1.0)
        fr = np.clip(r - r0, 0.0, 1.0)
        valor = ((sul[r0, c0] * (1 - fc) + sul[r0, c0 + 1] * fc) * (1 - fr)
                 + (sul[r0 + 1, c0] * (1 - fc) + sul[r0 + 1, c0 + 1] * fc) * fr)
        tem[linhas] = media_pixels(dentro.astype(np.float32), len(linhas))
        branco[linhas] = media_pixels(np.where(dentro, valor, 0.0).astype(np.float32), len(linhas))
    rgb = np.stack([canal(branco), canal(tem), np.zeros((ALTURA, LARGURA), np.uint8)], axis=2)
    rgb[0, 0, :] = CALIBRAGEM
    Image.fromarray(rgb, "RGB").save(os.path.join(SITE, "gelo.png"), optimize=True)

    dia_norte, norte, media_norte = extensao("N")
    dia_sul, sul_km, media_sul = extensao("S")
    hora_extensao = unix_de(min(dia_norte, dia_sul).isoformat() + " 12", "%Y-%m-%d %H")
    print("  IMS %s, Sea Ice Index %s; gelo do mar em %s: norte %.2f (média %.2f), sul %.2f (média %.2f) milhões de km²"
          % (codigo_ims, nome_sul, min(dia_norte, dia_sul), norte, media_norte, sul_km, media_sul))
    return "gelo %d %s %s %d %.3f %.3f %.3f %.3f" % (UNIX, codigo_ims, nome_sul, hora_extensao, norte, media_norte,
                                                    sul_km, media_sul)


# ----- Asteroides (o que passa mais perto da Terra nos próximos dias, do JPL, da NASA) -----

DISTANCIA_LUA_KM = 384400.0
UA_KM = 149597870.7
TT_MENOS_UTC = 69.184          # segundos: as horas do JPL são TDB (37 segundos intercalados mais 32,184)
HORAS_ASTEROIDE = 13
PASSO_ASTEROIDE = 1800


def nome_asteroide(completo):
    """ "(2026 XT4)" vira "2026 XT4"; "433 Eros (A898 PA)" vira "433 Eros"."""
    n = " ".join(completo.split())
    if n.startswith("(") and n.endswith(")"):
        return n[1:-1]
    return re.sub(r"\s*\([^)]*\)$", "", n)


def jd_tdb(unix):
    return (unix + TT_MENOS_UTC) / 86400.0 + 2440587.5


def asteroide():
    """O asteroide que passa mais perto da Terra (até 10 distâncias da Lua) entre 12 horas atrás e 7 dias para a frente,
    da lista de aproximações do JPL (CNEOS), e a trajetória dele em volta do centro da Terra nas próximas 13 horas
    (posição e velocidade de meia em meia hora, do Horizons; equatorial J2000, km e km/s)."""
    q = urllib.parse.urlencode({"date-min": (AGORA - datetime.timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%S"),
                                "date-max": (AGORA + datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S"),
                                "dist-max": "10LD", "fullname": "true", "diameter": "true"})
    dados = json.loads(baixar("https://ssd-api.jpl.nasa.gov/cad.api?" + q))
    if not int(dados.get("count", 0)):
        print("  nenhum asteroide a menos de 10 distâncias da Lua")
        return []
    lista = [dict(zip(dados["fields"], r)) for r in dados["data"]]
    perto = min(lista, key=lambda a: float(a["dist"]))
    nome = nome_asteroide(perto["fullname"])
    hora = unix_de(perto["cd"], "%Y-%b-%d %H:%M") - TT_MENOS_UTC
    km = float(perto["dist"]) * UA_KM
    velocidade = float(perto["v_rel"])
    h = float(perto["h"])
    if perto.get("diameter"):
        menor = maior = float(perto["diameter"]) * 1000.0
    else:
        # Pelo brilho (H), com a refletividade de 25% (os claros, menores) a 5% (os escuros, maiores).
        menor, maior = (1329000.0 / math.sqrt(p) * 10.0 ** (-h / 5.0) for p in (0.25, 0.05))
    print("  %s passa a %.2f distâncias da Lua em %s UTC, a %.1f km/s, com %.0f a %.0f m (de %d asteroides)" % (
        nome, km / DISTANCIA_LUA_KM, datetime.datetime.fromtimestamp(hora, datetime.timezone.utc).strftime("%d/%m %H:%M"),
        velocidade, menor, maior, len(lista)))

    estados = []
    inicio = math.floor(UNIX / PASSO_ASTEROIDE) * PASSO_ASTEROIDE
    try:
        des = perto["des"]
        q = urllib.parse.urlencode({"format": "json", "COMMAND": "'%s'" % (des + ";" if des.isdigit() else "DES=%s;" % des),
                                    "EPHEM_TYPE": "VECTORS", "CENTER": "'500@399'", "REF_PLANE": "'FRAME'",
                                    "START_TIME": "'JD %.8f'" % jd_tdb(inicio),
                                    "STOP_TIME": "'JD %.8f'" % jd_tdb(inicio + HORAS_ASTEROIDE * 3600),
                                    "STEP_SIZE": "'%d m'" % (PASSO_ASTEROIDE // 60), "OUT_UNITS": "'KM-S'",
                                    "VEC_TABLE": "'2'", "CSV_FORMAT": "'YES'", "OBJ_DATA": "'NO'"})
        texto = json.loads(baixar("https://ssd.jpl.nasa.gov/api/horizons.api?" + q))["result"]
        tabela = texto[texto.index("$$SOE") + 5:texto.index("$$EOE")]
        for linha in tabela.strip().splitlines():
            p = [x.strip() for x in linha.split(",")]
            estados.append("%.3f %.3f %.3f %.6f %.6f %.6f" % tuple(float(x) for x in p[2:8]))
        print("  trajetória do Horizons: %d pontos de %d em %d s" % (len(estados), PASSO_ASTEROIDE, PASSO_ASTEROIDE))
    except Exception as erro:
        print("  sem a trajetória do Horizons:", repr(erro))
        estados = []
    return ["asteroide %d %.0f %.2f %.2f %.0f %.0f %d %d %d %s" % (hora, km, velocidade, h, menor, maior, inicio,
                                                                    PASSO_ASTEROIDE, len(estados), nome)] + estados


# ----- Tudo junto -----

def parte(nome, funcao, *args):
    print(nome)
    try:
        return funcao(*args)
    except Exception as erro:
        print("  FALHOU:", repr(erro))
        return None


def linhas_anteriores(texto, prefixos):
    if texto is None:
        return []
    linhas = texto.decode("utf-8", "replace").splitlines()
    saida = []
    i = 0
    while i < len(linhas):
        l = linhas[i]
        p = l.split(" ")
        # As trajetórias: a linha da ISS e a do asteroide dizem quantos pontos vêm embaixo delas.
        n = int(p[3]) if p[0] == "iss" else int(p[9]) if p[0] == "asteroide" else 0
        if p[0] in prefixos:
            saida += linhas[i:i + n + 1]
        i += n + 1
    return saida


def main():
    os.makedirs(SITE, exist_ok=True)
    antes = anterior("agora.txt")
    horas = {}
    for linha in (antes.decode().splitlines() if antes else []):
        p = linha.split()
        if len(p) == 2 and p[0] in ("nuvens", "eventos", "sol"):
            horas[p[0]] = int(p[1])

    k = parte("Kp", kp)
    if k is None and antes:
        for linha in antes.decode().splitlines():
            if linha.startswith("kp "):
                k = tuple(int(x) for x in linha.split()[1:3])
    if k is not None:
        with open(os.path.join(SITE, "kp.txt"), "w") as f:
            f.write("%d %d\n" % k)

    resultado = parte("Nuvens", nuvens)
    temperatura = None
    if resultado is not None:
        cobertura, temperatura, hora_nuvens, fina = resultado
        horas["nuvens"] = int(hora_nuvens)
        gravar_nuvens(cobertura, fina)
    else:
        guardar("nuvens.jpg")
        guardar("nuvens_finas.jpg")

    # eventos.png: cada canal com a sua fonte. O que falhar continua o da imagem anterior; as queimadas (o FIRMS junta
    # as passagens dos satélites, duas por dia) são baixadas de 3 em 3 horas.
    eventos_antes = anterior("eventos.png")
    antes_rgb = np.asarray(Image.open(io.BytesIO(eventos_antes)).convert("RGB")) if eventos_antes else None
    if antes_rgb is not None and antes_rgb.shape != (ALTURA, LARGURA, 3):
        antes_rgb = None
    zeros = np.zeros((ALTURA, LARGURA), np.uint8)
    novos = 0
    resultado = parte("Aurora", aurora)
    if resultado is not None:
        r = canal(np.clip(resultado[0] / 100.0, 0.0, 1.0) ** 0.5)   # a raiz guarda bem os valores fracos
        novos += 1
    else:
        r = antes_rgb[..., 0] if antes_rgb is not None else zeros
    frp = parte("Queimadas", queimadas) if AGORA.hour % 3 == 0 and AGORA.minute < 30 or antes_rgb is None else None
    if frp is not None:
        g = canal(np.log10(1.0 + frp) / 3.0)                         # até 1000 MW por pixel
        novos += 1
    else:
        g = antes_rgb[..., 1] if antes_rgb is not None else zeros
    taxa = parte("Relâmpagos", relampagos, temperatura)
    if taxa is not None:
        b = canal(np.sqrt(taxa / 0.5))                               # até 0,5 por segundo por pixel
        novos += 1
    else:
        b = antes_rgb[..., 2] if antes_rgb is not None else zeros
    if novos:
        gravar_eventos(r, g, b)
        horas["eventos"] = int(UNIX)
    else:
        guardar("eventos.png")

    hora_sol = parte("Sol", sol)
    if hora_sol is not None:
        horas["sol"] = int(hora_sol)
    else:
        guardar("sol.jpg")

    linhas_iss = parte("ISS", iss) or linhas_anteriores(antes, ("iss",))
    linhas_cometas = parte("Cometas", cometas) if AGORA.hour % 6 == 0 and AGORA.minute < 30 or not antes else None
    if linhas_cometas is None:
        linhas_cometas = linhas_anteriores(antes, ("cometa",))

    # O clima espacial e os ciclones: o que falhar fica com as linhas anteriores.
    linhas_clima = []
    for nome, prefixo, funcao in (("Vento solar", "vento", vento_solar), ("Raio X", "raiox", raio_x),
                                  ("Escalas da NOAA", "escalas", escalas)):
        linha = parte(nome, funcao)
        linhas_clima += [linha] if linha else linhas_anteriores(antes, (prefixo,))
    linhas_ciclones = parte("Ciclones", ciclones)
    if linhas_ciclones is None:
        linhas_ciclones = linhas_anteriores(antes, ("ciclone",))
    # O asteroide: de 3 em 3 horas (a trajetória cobre 13 horas), ou de meia em meia enquanto não tem nenhum.
    linhas_asteroide = linhas_anteriores(antes, ("asteroide",))
    if AGORA.hour % 3 == 0 and AGORA.minute < 30 or not linhas_asteroide:
        novas = parte("Asteroide", asteroide)
        if novas is not None:
            linhas_asteroide = novas
    linha_gelo = parte("Neve e gelo do mar", gelo, antes)
    if linha_gelo is None:
        linhas_gelo = linhas_anteriores(antes, ("gelo",))
        if not guardar("gelo.png"):
            linhas_gelo = []
    else:
        linhas_gelo = [linha_gelo]

    with open(os.path.join(SITE, "agora.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("oasis 1 %d\n" % UNIX)
        if k is not None:
            f.write("kp %d %d\n" % k)
        for nome in ("nuvens", "eventos", "sol"):
            if nome in horas:
                f.write("%s %d\n" % (nome, horas[nome]))
        for linha in linhas_iss + linhas_cometas + linhas_clima + linhas_ciclones + linhas_gelo + linhas_asteroide:
            f.write(linha + "\n")
        f.write("fim\n")
    for nome in sorted(os.listdir(SITE)):
        print("%-12s %8d bytes" % (nome, os.path.getsize(os.path.join(SITE, nome))))


def guardar(nome):
    dado = anterior(nome)
    if dado is None:
        return False
    with open(os.path.join(SITE, nome), "wb") as f:
        f.write(dado)
    print("  continua a versão anterior de", nome)
    return True


if __name__ == "__main__":
    main()
