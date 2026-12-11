# OASIS - dados de agora

Copia, de meia em meia hora, os dados de agora da Terra e do céu para uma página, para o mundo OASIS Observatory, no
VRChat (o VRChat só baixa textos e imagens de alguns sites, e o github.io é um deles). O script é o `atualizar.py`; ele
roda no GitHub Actions e publica a pasta `site` no GitHub Pages.

Every half hour, copies current Earth and sky data (clouds, aurora, lightning, fires, the Sun, the ISS, comets and the
Kp index) to a page, for the OASIS Observatory world in VRChat.

## Arquivos (https://saifergreen.github.io/oasis-clima-espacial/)

- `kp.txt`: o índice Kp vezes 100 e a hora do valor (o formato antigo). Exemplo: `267 1796944800`.
- `agora.txt`: o Kp, a hora de cada imagem, a trajetória da ISS (posição e velocidade em km e km/s, J2000, de 4 em 4
  minutos, nas próximas 12 horas) e as órbitas dos cometas mais brilhantes (`cometa nome;e;q;i;nó;periélio;tp;M1;K1`).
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

Este repositório não tem ligação com a NOAA, a NASA ou o JPL, e eles não apoiam o mundo.
