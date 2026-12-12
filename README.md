# OASIS - dados de agora

Copia, de meia em meia hora, os dados de agora da Terra e do céu para uma página, para o mundo OASIS Observatory, no
VRChat (o VRChat só baixa textos e imagens de alguns sites, e o github.io é um deles). O script é o `atualizar.py`; ele
roda no GitHub Actions e publica a pasta `site` no GitHub Pages.

Every half hour, copies current Earth and sky data (clouds, aurora, lightning, fires, the Sun, the ISS, comets, the Kp
index, the solar wind, solar X-rays and flares, the NOAA space weather scales, the active tropical cyclones, today's
snow and sea ice and the closest asteroid flyby) to a page, for the OASIS Observatory world in VRChat.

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
  - `gelo hora ims sea_ice hora_extensao norte media_norte sul media_sul`: a hora de `gelo.png`, os dias dos arquivos
    usados (o IMS, `AAAADDD`, e o Sea Ice Index, `AAAAMMDD`), o dia da extensão do gelo do mar e a extensão (milhões de
    km²) no norte e no sul, com a média de 1981 a 2010 nesse dia do ano.
  - `asteroide hora_maximo km km/s H metros_min metros_max inicio passo n nome`: o asteroide que passa mais perto da
    Terra (até 10 distâncias da Lua) entre 12 horas atrás e 7 dias para a frente: a hora em que ele chega mais perto, a
    distância do centro da Terra nessa hora, a velocidade em relação à Terra, a magnitude absoluta (H) e o tamanho (o
    medido ou, pelo H, de refletividade 25% a 5%). Embaixo vêm `n` linhas com a trajetória em volta do centro da Terra (posição e velocidade
    em km e km/s, J2000, de `passo` em `passo` segundos a partir de `inicio`, nas próximas 13 horas). Sem asteroide
    perto, a linha não aparece.
- `nuvens.jpg`: as nuvens (2048 x 1024, mapa-múndi com a longitude -180° na esquerda), pela temperatura do topo delas
  no infravermelho. Perto dos polos, onde os satélites geoestacionários não veem, entram nuvens desenhadas. É a imagem
  que a versão do mundo até 12/12/2026 lê.
- `nuvens_finas.jpg`: as mesmas nuvens com uns 7 km por pixel (a grade do GMGSI lida entre os pixels), de 64° N a
  64° S, em 2048 x 2048 (o VRChat não baixa imagens maiores): três faixas de 120° de longitude, mais 2° de cada lado,
  uma em cada canal (vermelho de -182° a -58°, verde de -62° a 62° e azul de 58° a 182°), com o norte em cima. JPEG de
  qualidade 95, sem juntar os pixels das cores (4:4:4).
- `eventos.png`: 2048 x 1024, mapa-múndi. Vermelho: aurora (a raiz da chance, 0 a 100%). Verde: queimadas das últimas
  24 horas (log10(1 + MW) / 3). Azul: relâmpagos (raiz de relâmpagos por segundo / 0,5). O pixel do canto de cima na
  esquerda vale 128 nos três canais (para conferir a leitura).
- `sol.jpg`: o Sol de agora em luz visível, 1024 x 1024 (até 12/12/2026, 512 x 512).
- `gelo.png`: 2048 x 1024, mapa-múndi, uma vez por dia. Vermelho: quanto do pixel está coberto de neve ou de gelo (no
  sul, a concentração do gelo do mar). Verde: quanto do pixel tem dado (o hemisfério norte inteiro e, no sul, até uns
  39° S). No sul só vale o mar: na terra, os números são os do mar mais perto (a neve do hemisfério sul fica de fora).
  O pixel do canto de cima na esquerda vale 128.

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
- Cometas e asteroides: NASA/JPL Solar System Dynamics (https://ssd.jpl.nasa.gov): o Small-Body Database, a lista de
  aproximações da Terra (CNEOS, https://cneos.jpl.nasa.gov) e o Horizons.
- Neve e gelo: U.S. National Ice Center. (2008). IMS Daily Northern Hemisphere Snow and Ice Analysis at 1 km, 4 km, and
  24 km Resolutions. (G02156, Version 1). Boulder, Colorado USA. National Snow and Ice Data Center.
  https://doi.org/10.7265/N52R3PMC.
- Gelo do mar: Fetterer, F., Knowles, K., Meier, W. N., Savoie, M., Windnagel, A. K. & Stafford, T. (2025). Sea Ice
  Index. (G02135, Version 4). Boulder, Colorado USA. National Snow and Ice Data Center.
  https://doi.org/10.7265/a98x-0f50.
- Vento solar, raio X, explosões e escalas: NOAA Space Weather Prediction Center (`rtsw_wind_1m.json`,
  `rtsw_mag_1m.json`, `xray-flares-latest.json`, `xray-flares-7-day.json` e `noaa-scales.json`). Domínio público.
- Ciclones tropicais: NOAA NCEP, o arquivo TC vitals do modelo GFS (https://nomads.ncep.noaa.gov), que junta os avisos
  do National Hurricane Center, do Central Pacific Hurricane Center e do Joint Typhoon Warning Center (JTWC). Os
  dados da NOAA são de domínio público (https://www.weather.gov/disclaimer).

Este repositório não tem ligação com a NOAA, a NASA, o JPL, o JTWC, o U.S. National Ice Center ou a NSIDC, e eles não
apoiam o mundo.
