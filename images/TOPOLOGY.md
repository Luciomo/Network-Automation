Coloque aqui a imagem da topologia com o nome `topology.png`.

Exemplo (PowerShell):

```powershell
# supondo que a imagem esteja na sua pasta de downloads
Move-Item "$env:USERPROFILE\Downloads\sua_imagem.png" -Destination "$(Split-Path -Parent $PSScriptRoot)\images\topology.png"
```

Após adicionar `images/topology.png`, o README exibirá a imagem automaticamente no GitHub/visualizador de Markdown.