# GeoSection

Aplicativo desktop para elaboração de seções geológicas.

## Recursos implementados nesta etapa
- Importação de curvas de nível e linhas de seção em Shapefile.
- Seleção de seção por atributo.
- Geração de perfil a partir das interseções com curvas de nível.
- Desenho de polígonos de depósitos diretamente no perfil.
- Identificação do depósito, informação de litologia/material e escolha de cor.
- Edição interativa dos vértices dos polígonos.
- Cálculo da área planar da seção pelo método de Shoelace, em unidades quadradas do CRS, com conversão para hectares quando o CRS estiver em metros.
- Tabela de áreas dos depósitos.
- Salvamento e abertura de projeto GeoSection, incluindo os polígonos desenhados.
- Exportação da composição atual em PNG, JPEG e PDF.

## Limitações conhecidas / próximas etapas
- A área calculada é a área da seção vertical (distância horizontal × elevação), não a área em planta nem o volume do depósito.
- O perfil usa as interseções encontradas nas curvas; interpolação contínua e tratamento avançado de curvas coincidentes ainda precisam de validação.
- O projeto guarda os caminhos dos shapefiles originais; os dados precisam continuar acessíveis nesses caminhos.
- Ainda serão incorporados: composição de pranchas com múltiplas seções, importação e projeção de dados estruturais (rumo, direção de mergulho e mergulho aparente), contatos, falhas, dobras, unidades litológicas, legendas configuráveis, ferramentas de medição e exportações vetoriais.
- A versão deve ser validada com diferentes CRS, geometrias e conjuntos reais antes de ser considerada pronta para uso técnico final.

## Desenvolvimento
Python 3.11 ou superior. Instale as dependências com:

```bash
pip install -r requirements.txt
python main.py
```

## Instalador Windows
O workflow do GitHub Actions gera um instalador Inno Setup e uma versão portátil a cada push na branch `main`. Os artefatos ficam em **Actions → Build GeoSection for Windows → Artifacts**.
