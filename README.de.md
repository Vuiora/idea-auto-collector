# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector findet öffentliche GitHub-Repositories und Forschungspublikationen zu deinen Ideen. Mit einem lokalen Kanban-Board kannst du Commits, Releases, Änderungen an Crossref-Datensätzen und deine eigenen Rechercheentscheidungen verfolgen.

[Watch the 45-second video](https://vuiora.github.io/idea-auto-collector/) · [Try the Kanban demo](https://vuiora.github.io/idea-auto-collector/demo/) · [User guide](idea_collector/static/usage.html) · [Manual setup](#manuelle-einrichtung) · [Screenshots](#screenshots)

## Überblick

Öffne das zu verfolgende Projekt und füge den englischen Prompt in einen GPT-Coding-Assistenten mit Zugriff auf lokale Dateien und das Terminal ein.

## Hauptfunktionen

- Öffentliche GitHub-Projekte und Forschungspublikationen über Crossref suchen.
- Ideen, Projekte und Publikationen in einem lokalen Kanban-Board verwalten.
- Commits, Releases, Publikationsmetadaten und Zitationsänderungen verfolgen.
- Optionales lokales Ranking mit RepoSim4Py und optionale Modellvergleiche mit OpenRouter oder OpenAI.

Das Dashboard startet standardmäßig auf Englisch. Über den Sprachwähler im Kopf kannst du aus neun Sprachen wählen; die Auswahl wird im Browser gespeichert.

## Manuelle Einrichtung

Python 3.10 oder höher ist erforderlich. Die Basisanwendung hat keine Laufzeitabhängigkeiten von Drittanbietern.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

## Befehle

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
```

## Screenshots

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## Tests

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## Community und Lizenz

This project is licensed under [Apache-2.0](LICENSE).
