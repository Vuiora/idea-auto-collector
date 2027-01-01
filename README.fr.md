# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector trouve des dépôts GitHub publics et des articles de recherche liés à vos idées. Un tableau Kanban local permet de suivre les commits, les versions, les changements des notices Crossref et vos décisions de recherche.

[Watch the 45-second video](https://vuiora.github.io/idea-auto-collector/) · [Try the Kanban demo](https://vuiora.github.io/idea-auto-collector/demo/) · [User guide](idea_collector/static/usage.html) · [Manual setup](#installation-manuelle) · [Screenshots](#captures-d’écran)

## Vue d’ensemble

Ouvrez le projet à suivre et collez le prompt en anglais dans un assistant de programmation GPT ayant accès aux fichiers locaux et au terminal.

## Fonctionnalités principales

- Rechercher des projets publics sur GitHub et des articles sur Crossref.
- Gérer les idées, projets et articles dans un tableau Kanban local.
- Suivre les commits, versions, métadonnées et citations.
- Classement local RepoSim4Py et comparaisons OpenRouter/OpenAI en option.

Le tableau de bord s’ouvre en anglais. Le sélecteur d’en-tête propose neuf langues et mémorise votre choix dans le navigateur.

## Installation manuelle

Python 3.10 ou version ultérieure est requis. L’application de base n’a aucune dépendance d’exécution tierce.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

## Commandes

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
```

## Captures d’écran

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## Tests

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## Communauté et licence

This project is licensed under [Apache-2.0](LICENSE).
