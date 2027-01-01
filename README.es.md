# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector encuentra repositorios públicos de GitHub y artículos de investigación relacionados con tus ideas. Usa un tablero Kanban local para seguir commits, versiones, cambios en los registros de Crossref y tus decisiones de investigación.

[Watch the 45-second video](https://vuiora.github.io/idea-auto-collector/) · [Try the Kanban demo](https://vuiora.github.io/idea-auto-collector/demo/) · [User guide](idea_collector/static/usage.html) · [Manual setup](#configuración-manual) · [Screenshots](#capturas-de-pantalla)

## Descripción general

Abre el proyecto que quieras seguir y pega el prompt en inglés en un asistente de programación GPT con acceso a los archivos locales y al terminal.

## Funciones principales

- Buscar proyectos públicos en GitHub y artículos de investigación en Crossref.
- Gestionar ideas, proyectos y artículos en un tablero Kanban local.
- Seguir commits, versiones, metadatos y cambios en las citas.
- Ranking local opcional con RepoSim4Py y comparaciones opcionales con OpenRouter u OpenAI.

El panel se abre en inglés. El selector del encabezado ofrece nueve idiomas y guarda la elección en el navegador.

## Configuración manual

Se necesita Python 3.10 o posterior. La aplicación base no tiene dependencias de ejecución de terceros.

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

## Capturas de pantalla

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## Pruebas

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## Comunidad y licencia

This project is licensed under [Apache-2.0](LICENSE).
