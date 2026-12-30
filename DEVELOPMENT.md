# Candy Home no VS Code

[English](#development-in-vs-code) · [Guia de instalação](README.pt-PT.md)

## Preparar

Abre a pasta **Candy-Home** que contém `hacs.json`, `.vscode` e `custom_components`. No Windows, utiliza o VS Code com WSL para executar o Home Assistant Core num ambiente Linux. O ambiente de desenvolvimento é separado da instalação de casa.

Com [uv](https://docs.astral.sh/uv/) disponível, executa estes comandos no terminal da pasta do projeto.

```sh
uv venv --python 3.14
uv pip install --python .venv/bin/python -r requirements-dev.txt
uv pip check --python .venv/bin/python
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m pytest -q
```

Seleciona o interpretador `.venv/bin/python` no VS Code. Podes repetir as verificações com **Tarefas → Executar tarefa → Candy Home · Verificar tudo**. Os testes usam uma pasta temporária, respostas simuladas e um servidor HTTP de teste no próprio computador. Não precisas das credenciais de casa.

## Antes de publicar

1. Confirma a compatibilidade das máquinas em testes reais e revê os nomes e as versões em `manifest.json` e `hacs.json`.
2. Para trabalhar a partir do ZIP, abre **Controlo de Código Fonte → Inicializar Repositório** se a pasta ainda não tiver Git. Confirma que só o projeto está incluído. A pasta `custom_components` deve ficar na raiz.
3. Os endereços do manifesto pressupõem o repositório `nelsonamen/Candy-Home`. Se o destino mudar, atualiza os endereços e o responsável. A instalação por repositório personalizado requer publicação pública. O ZIP permite testar antes dessa decisão.
4. Para uma publicação futura, revê as alterações, faz o commit e usa **Publicar no GitHub**. Confirma a visibilidade e a licença que pretendes antes de publicar. Mantém as credenciais e cópias de segurança fora do Git.
5. Revê os resultados das verificações no GitHub. Cria uma versão com a mesma etiqueta do manifesto, por exemplo `0.1.0`, e notas em português e inglês de `CHANGELOG.md`. O gestor instala a pasta da integração diretamente. O ZIP de desenvolvimento contém o projeto completo.

## Development in VS Code

Open the folder containing `hacs.json`. On Windows use WSL for the Linux test environment. Install [uv](https://docs.astral.sh/uv/) and run the shell commands above. Select `.venv/bin/python` in VS Code. Run the default test task **Candy Home · Verificar tudo**. Tests use an isolated Home Assistant Core configuration, simulated replies and a loopback HTTP server. No appliance credentials are needed.

| File under `custom_components/candy_home` | Purpose |
| --- | --- |
| `config_flow.py` | Local setup, account discovery, reconfiguration and authentication |
| `sources.py` | Read-only Simply-Fi and hOn clients, data validation |
| `session.py` | Transfer a newly authenticated session to setup with a one-minute expiry |
| `cycle.py` | State transitions, progress, checkpoints and retry intervals |
| `coordinator.py` | One polling schedule per appliance shared by both sensors |
| `sensor.py` | Home Assistant entity values, icons and attributes |

Before publishing, check a full physical cycle on each appliance. Confirm the repository owner, visibility, licensing and URLs. The draft manifest assumes `nelsonamen/Candy-Home`. Keep `custom_components` in the repository root. Review the GitHub checks and tag releases with the manifest version. Include both languages in the release notes. The project ZIP is for development. The Marketplace and HACS install the integration directory from a public repository.

[Home Assistant custom integration guide](https://contributors.home-assistant.io/marketplace/guides/integrations/) · [HACS integration layout](https://www.hacs.xyz/docs/publish/integration/)
