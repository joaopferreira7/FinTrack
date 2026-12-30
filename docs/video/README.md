# Vídeo do FinTrack

28 segundos, 1920×1080, 30 quadros por segundo. O `index.html` é o vídeo inteiro: o HyperFrames abre essa página e grava quadro a quadro.

```bash
npm run dev      # prévia no navegador
npm run check    # confere textos, tempos e sobreposições
npm run render   # gera o MP4 em renders/
```

Defina `HYPERFRAMES_NO_TELEMETRY=1` para não enviar dados de uso.

- Os números são os do mês de demonstração (`scripts/seed_demo.py`). Uma moeda vale perto de R$ 100. "Outros" soma Transporte, Saúde e Educação.
- As telas são fotos do app rodando (`gravar.py`). O gasto é lançado pela interface e o aviso é o que o app gera.
- A trilha foi sintetizada por código, sem áudio de terceiros. `trilha.json` guarda os tempos e volumes de cada som.
- As fontes são Caprasimo e Figtree, com licença OFL em `assets/fonts/`.
- O arquivo final fica no portfólio (`img/projetos/fintrack/demo.mp4`), não aqui.

## Refazer

Na raiz do repositório:

```bash
python docs/video/gravar.py                                          # telas
blender -b --factory-startup --python docs/video/cenas.py -- PASTA   # quadros em 3D
python docs/video/montar.py PASTA                                    # os três clipes
```

O Blender 5.3 numa RTX 3060 leva perto de 4 s por quadro, em 269 quadros. Dá para parar e continuar.

Se mudar um tempo em `cenas.py`, mude também em `index.html` e em `trilha.json`.
