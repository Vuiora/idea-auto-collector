# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector находит общедоступные репозитории GitHub и научные публикации, связанные с вашими идеями. Локальная канбан-доска помогает отслеживать коммиты, релизы, изменения записей Crossref и собственные исследовательские решения.

[Watch the 45-second video](https://vuiora.github.io/idea-auto-collector/) · [Try the Kanban demo](https://vuiora.github.io/idea-auto-collector/demo/) · [User guide](idea_collector/static/usage.html) · [Manual setup](#ручная-настройка) · [Screenshots](#скриншоты)

## Обзор

Откройте нужный проект и вставьте английский промпт в GPT-помощник для программирования с доступом к локальным файлам и терминалу.

## Основные возможности

- Поиск общедоступных проектов GitHub и научных публикаций Crossref.
- Управление идеями, проектами и публикациями на локальной канбан-доске.
- Отслеживание коммитов, релизов, метаданных и изменений цитирования.
- Необязательное локальное ранжирование RepoSim4Py и сравнение через OpenRouter или OpenAI.

Панель открывается на английском языке. Переключатель в заголовке предлагает девять языков и сохраняет выбор в браузере.

## Ручная настройка

Требуется Python 3.10 или новее. Базовое приложение не имеет сторонних зависимостей времени выполнения.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

## Команды

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
```

## Скриншоты

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## Тесты

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## Сообщество и лицензия

This project is licensed under [Apache-2.0](LICENSE).
