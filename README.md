# GeoSection

Aplicativo desktop para elaboração de seções geológicas.

## Recursos implementados no código
- Importação de curvas de nível e linhas de seção em Shapefile e de MDE em GeoTIFF, com amostragem do terreno ao longo da seção.
- Seleção de seção por atributo e geração de perfil pelas interseções com curvas de nível.
- Desenho, identificação, coloração e edição de vértices de polígonos de depósitos.
- Cálculo de área planar da seção pelo método de Shoelace, com exibição em unidade² e hectares.
- Importação de medidas estruturais por CSV e projeção no perfil como mergulho aparente, considerando o azimute da seção e a direção de mergulho.\n- Desenho e edição de elementos lineares diretamente no perfil: contatos, falhas e eixos de dobra, com rótulos; exclusão individual de feições.
- Salvamento e abertura de projetos com depósitos e medidas estruturais.
- Exportação da seção em PNG, JPEG e PDF; exportação de vértices e elementos da seção em JSON/CSV.\n- Composição inicial de prancha PDF com os perfis topográficos de todas as seções do shapefile.\n- Controle de exagero vertical e ferramenta de medição de distância horizontal, diferença de cota e distância no plano da seção.\n- Verificação de CRS projetado e conversão de unidade horizontal para metros no cálculo da área da seção.

## Formato do CSV estrutural
O arquivo deve conter cabeçalho e colunas equivalentes a:
- `X`: coordenada Este.
- `Y`: coordenada Norte.
- `DIP`: mergulho verdadeiro em graus (0 a 90).
- `DIP_DIRECTION`: azimute da direção de mergulho, de 0 a 360°.

São aceitos nomes alternativos em português/inglês reconhecidos pelo importador, como `este`, `norte`, `mergulho` e `direcao_mergulho`. As coordenadas devem estar no mesmo CRS das curvas de nível. O programa solicita uma tolerância espacial para associar os pontos à linha da seção. Pontos fora da tolerância ou sem cota interpolável são ignorados. A projeção usa a orientação da linha e calcula o mergulho aparente a partir da direção de mergulho; não substitui a validação geológica da medida e da convenção de azimute.

Exemplo:
```csv
X,Y,DIP,DIP_DIRECTION
650000,7935000,35,125
650025,7935010,48,210
```

## Limitações e próximas etapas
- A área calculada é a área da seção vertical (distância horizontal × elevação), não a área em planta nem o volume do depósito. O CRS deve usar unidade métrica para os rótulos m²/ha serem válidos.
- Sem MDE, o perfil é uma interpolação linear entre cotas cruzadas pela seção. Com MDE GeoTIFF, o programa amostra o raster ao longo da linha com intervalo definido pelo usuário. O tratamento de rasters com múltiplas bandas, diferentes métodos de reamostragem e bordas/nodata ainda exige validação.
- A importação estrutural assume que X/Y do CSV estão no CRS das curvas de nível e que DIP_DIRECTION é azimute da direção de mergulho.
- Ainda serão incorporados: composição cartográfica completa das pranchas (com geologia, legenda, quadro de áreas, escala gráfica e layout configurável); edição e classificação avançada de unidades litológicas; exportação CAD/GIS georreferenciada; interpolação de superfície mais robusta; e ferramentas de edição com seleção de todos os objetos.
- O código e o instalador precisam passar por testes com diferentes CRS e dados reais antes de serem considerados prontos para uso técnico final.

## Desenvolvimento
Python 3.11 ou superior:
```bash
pip install -r requirements.txt
python main.py
```

## Instalador Windows
O GitHub Actions gera instalador Inno Setup e pacote portátil a cada push na branch `main`. Os artefatos ficam em **Actions → Build GeoSection for Windows → Artifacts**.
