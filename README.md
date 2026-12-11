# OASIS - dados de agora

Copia, de meia em meia hora, os dados de agora da Terra e do céu para uma página, para o mundo OASIS Observatory, no
VRChat (o VRChat só baixa textos e imagens de alguns sites, e o github.io é um deles). O script é o `atualizar.py`; ele
roda no GitHub Actions e publica a pasta `site` no GitHub Pages.

Every half hour, copies current Earth and sky data (clouds, aurora, lightning, fires, the Sun, the ISS, comets, the Kp
index, the solar wind, solar X-rays and flares, the NOAA space weather scales and the active tropical cyclones) to a
page, for the OASIS Observatory world in VRChat.

## Arquivos (https://saifergreen.github.io/oasis-clima-espacial/)

- `kp.txt`: o índice Kp vezes 100 e a hora do valor (o formato antigo). Exemplo: `267 1796944800`.
- `agora.txt`: o Kp, a hora de cada imagem, a trajetória da ISS (posição e velocidade em km e km/s, J2000, de 4 em 4
  minutos, nas próximas 12 horas), as órbitas dos cometas mais brilhantes (`cometa nome;e;q;i;nó;periélio;tp;M1;K1`)
  e estas linhas:
  - `vento hora km/s prótons/cm³ campo_nT bz_nT`: o vento solar (média dos últimos 15 minutos).
  - `raiox hora classe_agora hora_ultima classe_ultima em_curso hora_maior classe_maior em_curso`: o raio X do Sol
    agora, a última explosão e a maior das últimas 24 horas (as horas são as dos picos; `em_curso` é 1 se ainda não
    acabou; `0 - 0` quando não tem).
  - `escalas hora R S G chance_M chance_X`: as escalas da NOAA de agora (0 a 5) e a chance (%) de explosões M e X hoje.
  - `ciclone hora código lat lon vento_m/s pressão_hPa nome`: um ciclone tropical ativo (o vento máximo médio de 1
    minuto; o nome é `-` se ele ainda não tem nome). Do mais forte para o mais fraco, até 8.
- `nuvens.jpg`: as nuvens (2048 x 1024, mapa-múndi com a longitude -180° na esquerda), pela temperatura do topo delas
  no infravermelho. Perto dos polos, onde os satélites geoestacionários não veem, entram nuvens desenhadas.
- `eventos.png`: 2048 x 1024, mapa-múndi. Vermelho: aurora (a raiz da chance, 0 a 100%). Verde: queimadas das últimas
  24 horas (log10(1 + MW) / 3). Azul: relâmpagos (raiz de relâmpagos por segundo / 0,5). O pixel do canto de cima na
  esquerda vale 128 nos três canais (para conferir a leitura).
- `sol.jpg`: o Sol de agora em luz visível, 512 x 512.

As horas são em segundos desde 1/1/1970 (UTC).

## Origem e créditos

- Kp e aurora: NOAA Space Weather Prediction Center (`planetary_k_index_1m.json` e o modelo OVATION,
  `ovation_aurora_latest.json`). Domínio público.
- Nuvens: NOAA Global Mosaic of Geostationary Satellite Imagery (GMGSI), lido de hora em hora desde 11/12/2026 de
  https://registry.opendata.aws/noaa-gmgsi (NOAA Open Data Dissemination).
- Relâmpagos: NOAA GOES-R Geostationary Lightning Mapper (GLM), dos satélites GOES-19 e GOES-18, de
  https://registry.opendata.aws/noaa-goes. Fora da vista do GLM (Europa, África, Ásia e Oceania) os relâmpagos são
  estimados pelas nuvens de tempestade da imagem do GMGSI.
- Queimadas: NASA FIRMS. We acknowledge the use of data from the NASA Fire Information for Resource Management System
  (FIRMS) (https://earthdata.nasa.gov/firms), part of the NASA Earth Science Data and Information System (ESDIS).
- Sol: Courtesy of NASA/SDO and the AIA, EVE, and HMI science teams.
- ISS: a trajetória pública da NASA (Johnson Space Center), https://nasa-public-data.s3.amazonaws.com/iss-coords/.
- Cometas: NASA/JPL Solar System Dynamics, Small-Body Database (https://ssd.jpl.nasa.gov).
- Vento solar, raio X, explosões e escalas: NOAA Space Weather Prediction Center (`rtsw_wind_1m.json`,
  `rtsw_mag_1m.json`, `xray-flares-latest.json`, `xray-flares-7-day.json` e `noaa-scales.json`). Domínio público.
- Ciclones tropicais: NOAA NCEP, o arquivo TC vitals do modelo GFS (https://nomads.ncep.noaa.gov), que junta os avisos
  do National Hurricane Center, do Central Pacific Hurricane Center e do Joint Typhoon Warning Center (JTWC). Os
  dados da NOAA são de domínio público (https://www.weather.gov/disclaimer).

Este repositório não tem ligação com a NOAA, a NASA, o JPL ou o JTWC, e eles não apoiam o mundo.
