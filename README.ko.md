# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector는 아이디어와 관련된 공개 GitHub 저장소와 연구 논문을 찾습니다. 로컬 칸반 보드에서 커밋, 릴리스, Crossref 레코드 변경 사항과 자체 연구 결정을 추적할 수 있습니다.

[45초 영상 보기](https://vuiora.github.io/idea-auto-collector/) · [칸반 데모](https://vuiora.github.io/idea-auto-collector/demo/) · [사용자 가이드](idea_collector/static/usage.html) · [수동 설정](#수동-설정) · [관련 논문 추적](#관련-논문-추적) · [스크린샷](#스크린샷)

## 주요 기능

- GitHub 공개 프로젝트와 Crossref 연구 논문 검색.
- 로컬 칸반 보드에서 아이디어, 프로젝트, 논문 관리.
- 커밋, 릴리스, 논문 메타데이터 및 인용 변화 추적.
- 선택 사항인 RepoSim4Py 로컬 순위 지정.
- 선택 사항인 OpenRouter 또는 OpenAI 모델 수집 및 기능 비교.
- 데스크톱 트레이, 네이티브 창 및 GitHub Actions 빌드 지원.

## GPT로 시작하기

추적할 프로젝트를 열고 로컬 파일과 터미널에 액세스할 수 있는 GPT 코딩 도우미에 영어 프롬프트를 붙여 넣으세요.

대시보드는 영어로 열립니다. 헤더의 언어 선택기에서 9개 언어 중 하나를 선택할 수 있으며 선택은 브라우저에 저장됩니다.

### 수동 설정

Python 3.10 이상이 필요합니다. 기본 애플리케이션에는 서드파티 런타임 의존성이 없습니다.

## 수동 설정

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

브라우저가 자동으로 열리지 않으면 [http://127.0.0.1:8766/](http://127.0.0.1:8766/)을 여세요.

## 명령

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
```

## 스크린샷

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## 테스트

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## 커뮤니티 및 라이선스

프로젝트는 [Apache-2.0](LICENSE) 라이선스를 사용합니다.
