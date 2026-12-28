# GeoSection

Aplicativo desktop para geração inicial de perfis topográficos e apoio à elaboração de seções geológicas.

## Funcionalidades desta versão inicial
- Importação de curvas de nível em Shapefile.
- Importação de linhas de seção em Shapefile.
- Seleção de seção por atributo de identificação quando disponível.
- Interseção das linhas de seção com curvas de nível e geração do perfil topográfico.
- Exportação do perfil em PNG, JPG ou PDF.
- Salvamento de um arquivo de projeto com os caminhos dos dados utilizados.

## Requisitos para desenvolvimento
Python 3.11 ou superior. Instale as dependências com:

```bash
pip install -r requirements.txt
python main.py
```

## Executável para Windows
O GitHub Actions executa a compilação para Windows a cada envio para a branch `main`. O pacote `GeoSection-Windows.zip` fica disponível na seção **Actions > Build GeoSection for Windows > Artifacts**.

## Observações
Esta é a base funcional inicial. Ferramentas de desenho/edição de polígonos de minério, cálculo de áreas, composição de pranchas e projeção de contatos estruturais serão incorporadas nas próximas etapas. O arquivo de projeto atual registra os caminhos dos shapefiles; mantenha os dados nos mesmos locais ao reabrir o projeto.
