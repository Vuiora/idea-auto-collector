# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

O Idea Auto Collector encontra repositórios públicos do GitHub e artigos de pesquisa relacionados às suas ideias. Use um quadro Kanban local para acompanhar commits, lançamentos, alterações nos registros do Crossref e suas decisões de pesquisa.

[Watch the 45-second video](https://vuiora.github.io/idea-auto-collector/) · [Try the Kanban demo](https://vuiora.github.io/idea-auto-collector/demo/) · [User guide](idea_collector/static/usage.html) · [Manual setup](#configuração-manual) · [Screenshots](#capturas-de-tela)

## Visão geral

Abra o projeto que deseja acompanhar e cole o prompt em inglês em um assistente de programação GPT com acesso aos arquivos locais e ao terminal.

## Principais recursos

- Pesquisar projetos públicos no GitHub e artigos no Crossref.
- Gerenciar ideias, projetos e artigos em um quadro Kanban local.
- Acompanhar commits, lançamentos, metadados e citações.
- Classificação local opcional com RepoSim4Py e comparações opcionais com OpenRouter ou OpenAI.

O painel abre em inglês. O seletor no cabeçalho oferece nove idiomas e salva a escolha no navegador.

## Configuração manual

É necessário Python 3.10 ou superior. O aplicativo básico não possui dependências de runtime de terceiros.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

## Comandos

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
```

## Capturas de tela

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## Testes

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## Comunidade e licença

This project is licensed under [Apache-2.0](LICENSE).
