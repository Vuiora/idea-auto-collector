/* Shared runtime translations for the dashboard and user guide. */
"use strict";
(function (global) {
  const supported = ["en", "zh", "ja", "ko", "de", "fr", "es", "pt", "ru"];
  const locales = {
    en: {native: "English", html: "en"},
    zh: {native: "中文", html: "zh-CN"},
    ja: {native: "日本語", html: "ja"},
    ko: {native: "한국어", html: "ko"},
    de: {native: "Deutsch", html: "de"},
    fr: {native: "Français", html: "fr"},
    es: {native: "Español", html: "es"},
    pt: {native: "Português", html: "pt-BR"},
    ru: {native: "Русский", html: "ru"}
  };

  // English is the stable key. Chinese remains in data-zh and is supplied
  // separately so old pages and API values stay compatible.
  const messages = {
    "Quick setup": {zh:"快速配置",ja:"クイック設定",ko:"빠른 설정",de:"Schnelleinrichtung",fr:"Configuration rapide",es:"Configuración rápida",pt:"Configuração rápida",ru:"Быстрая настройка"},
    "More tools": {zh:"更多工具",ja:"その他のツール",ko:"도구 더 보기",de:"Weitere Tools",fr:"Plus d’outils",es:"Más herramientas",pt:"Mais ferramentas",ru:"Ещё инструменты"},
    "Fewer tools": {zh:"收起工具",ja:"ツールを折りたたむ",ko:"도구 접기",de:"Weniger Tools",fr:"Masquer les outils",es:"Menos herramientas",pt:"Menos ferramentas",ru:"Свернуть инструменты"},
    "Weekly project digest": {zh:"每周项目简报",ja:"プロジェクト週報",ko:"주간 프로젝트 소식",de:"Projektwochenbericht",fr:"Résumé hebdomadaire",es:"Resumen semanal",pt:"Resumo semanal",ru:"Еженедельный обзор"},
    "Save an idea to find projects and papers by keyword, then track them on your board.": {zh:"保存灵感后，系统会用关键词查找相关项目和论文。你可以在看板上持续跟进。",ja:"アイデアを保存すると、キーワードでプロジェクトや論文が検索されます。ボードで進捗を追えます。",ko:"아이디어를 저장하면 키워드로 프로젝트와 논문을 찾습니다. 보드에서 진행 상황을 확인하세요.",de:"Speichere eine Idee, um über Stichwörter Projekte und Artikel zu finden. Verfolge sie auf deinem Board.",fr:"Enregistrez une idée pour trouver des projets et des articles par mots-clés, puis suivez-les sur le tableau.",es:"Guarda una idea para buscar proyectos y artículos por palabras clave y seguirlos en tu tablero.",pt:"Salve uma ideia para encontrar projetos e artigos por palavra-chave e acompanhá-los no quadro.",ru:"Сохраните идею, чтобы найти проекты и статьи по ключевым словам и следить за ними на доске."},
    "Where would you like to start?": {zh:"想从哪里开始？",ja:"どこから始めますか？",ko:"어디에서 시작할까요?",de:"Wo möchtest du starten?",fr:"Par où commencer ?",es:"¿Por dónde quieres empezar?",pt:"Por onde começar?",ru:"С чего начать?"},
    "Choose a start page. You can change it anytime.": {zh:"选择启动时打开的页面，随时可以更改。",ja:"起動時のページはいつでも変更できます。",ko:"시작 페이지를 선택하세요. 언제든지 바꿀 수 있습니다.",de:"Wähle eine Startseite. Du kannst sie jederzeit ändern.",fr:"Choisissez une page de démarrage. Vous pourrez la changer à tout moment.",es:"Elige una página de inicio. Puedes cambiarla cuando quieras.",pt:"Escolha uma página inicial. Você pode alterá-la a qualquer momento.",ru:"Выберите стартовую страницу. Её всегда можно изменить."},
    "Track projects": {zh:"跟进开源项目",ja:"プロジェクトを追跡",ko:"프로젝트 추적",de:"Projekte verfolgen",fr:"Suivre des projets",es:"Seguir proyectos",pt:"Acompanhar projetos",ru:"Следить за проектами"},
    "Move GitHub projects through stages on a board": {zh:"按跟进阶段管理 GitHub 项目",ja:"GitHub プロジェクトを段階別にボードで管理",ko:"보드에서 GitHub 프로젝트를 단계별로 관리",de:"GitHub-Projekte nach Phase auf dem Board anordnen",fr:"Classer les projets GitHub par étape sur le tableau",es:"Organiza proyectos de GitHub por etapas en el tablero",pt:"Organize os projetos do GitHub por etapa no quadro",ru:"Распределяйте проекты GitHub по этапам на доске"},
    "Organize ideas": {zh:"整理灵感",ja:"アイデアを整理",ko:"아이디어 정리",de:"Ideen ordnen",fr:"Organiser les idées",es:"Organizar ideas",pt:"Organizar ideias",ru:"Упорядочить идеи"},
    "Group notes, chats and ideas by source": {zh:"按来源归类灵感，查看关联项目",ja:"メモやチャットのアイデアを出典別に整理",ko:"메모, 대화, 아이디어를 출처별로 분류",de:"Notizen, Chats und Ideen nach Quelle gruppieren",fr:"Regrouper notes, conversations et idées par source",es:"Agrupa notas, chats e ideas por origen",pt:"Agrupe notas, conversas e ideias por origem",ru:"Группируйте заметки, чаты и идеи по источнику"},
    "Follow research": {zh:"追踪文献",ja:"研究を追跡",ko:"연구 동향 추적",de:"Forschung verfolgen",fr:"Suivre la recherche",es:"Seguir investigaciones",pt:"Acompanhar pesquisas",ru:"Следить за исследованиями"},
    "See publications and citation changes on a timeline": {zh:"用时间轴追踪论文发表和引用变化",ja:"論文の公開と引用数の変化を時系列で確認",ko:"타임라인에서 논문 발표와 인용 수 변화 확인",de:"Veröffentlichungen und Zitate im Zeitverlauf ansehen",fr:"Voir les publications et les citations sur la chronologie",es:"Consulta publicaciones y citas en la línea de tiempo",pt:"Veja publicações e citações na linha do tempo",ru:"Смотрите публикации и изменения цитирований на шкале времени"},
    "Collapse advanced tools": {zh:"收起高级工具",ja:"高度なツールを折りたたむ",ko:"고급 도구 접기",de:"Erweiterte Tools einklappen",fr:"Masquer les outils avancés",es:"Ocultar herramientas avanzadas",pt:"Recolher ferramentas avançadas",ru:"Свернуть дополнительные инструменты"},
    "Search works without a key": {zh:"基础检索无需密钥",ja:"検索にキーは不要です",ko:"검색에는 키가 필요 없습니다",de:"Suche ohne API-Schlüssel",fr:"Recherche sans clé API",es:"Búsqueda sin clave API",pt:"Pesquisa sem chave de API",ru:"Поиск работает без ключа"},
    "Skip": {zh:"跳过",ja:"スキップ",ko:"건너뛰기",de:"Überspringen",fr:"Passer",es:"Omitir",pt:"Pular",ru:"Пропустить"},
    "Apply and start": {zh:"一键配置并开始",ja:"適用して開始",ko:"적용하고 시작",de:"Übernehmen und starten",fr:"Appliquer et démarrer",es:"Aplicar y empezar",pt:"Aplicar e começar",ru:"Применить и начать"},
    "Language": {zh:"语言",ja:"言語",ko:"언어",de:"Sprache",fr:"Langue",es:"Idioma",pt:"Idioma",ru:"Язык"},
    "Project board": {zh:"项目看板",ja:"プロジェクトボード",ko:"프로젝트 보드",de:"Projektboard",fr:"Tableau des projets",es:"Tablero de proyectos",pt:"Quadro de projetos",ru:"Доска проектов"},
    "Idea tracker": {zh:"灵感收集器",ja:"アイデアトラッカー",ko:"아이디어 추적기",de:"Ideen-Tracker",fr:"Suivi des idées",es:"Seguimiento de ideas",pt:"Rastreador de ideias",ru:"Трекер идей"},
    "Projects": {zh:"项目全景",ja:"プロジェクト",ko:"프로젝트",de:"Projekte",fr:"Projets",es:"Proyectos",pt:"Projetos",ru:"Проекты"},
    "Project progress": {zh:"项目进度",ja:"プロジェクトの進捗",ko:"프로젝트 진행 상황",de:"Projektfortschritt",fr:"Avancement du projet",es:"Progreso del proyecto",pt:"Progresso do projeto",ru:"Прогресс проекта"},
    "Papers": {zh:"相关文献",ja:"関連論文",ko:"관련 논문",de:"Verwandte Arbeiten",fr:"Articles associés",es:"Artículos relacionados",pt:"Artigos relacionados",ru:"Связанные статьи"},
    "Ideas": {zh:"灵感库",ja:"アイデア",ko:"아이디어",de:"Ideen",fr:"Idées",es:"Ideas",pt:"Ideias",ru:"Идеи"},
    "Inbox": {zh:"对话候选",ja:"受信トレイ",ko:"받은 편지함",de:"Posteingang",fr:"Boîte de réception",es:"Bandeja de entrada",pt:"Caixa de entrada",ru:"Входящие"},
    "Runs": {zh:"采集记录",ja:"実行履歴",ko:"실행 기록",de:"Läufe",fr:"Exécutions",es:"Ejecuciones",pt:"Execuções",ru:"Запуски"},
    "Collection runs": {zh:"采集记录",ja:"収集履歴",ko:"수집 실행 기록",de:"Sammlungsläufe",fr:"Exécutions de collecte",es:"Ejecuciones de recopilación",pt:"Execuções de coleta",ru:"Запуски сбора"},
    "Deployments": {zh:"部署比较",ja:"デプロイ比較",ko:"배포 비교",de:"Deployments vergleichen",fr:"Comparaison des déploiements",es:"Comparar despliegues",pt:"Comparar implantações",ru:"Сравнение развёртываний"},
    "Change theme": {zh:"切换主题",ja:"テーマを切り替え",ko:"테마 변경",de:"Theme wechseln",fr:"Changer de thème",es:"Cambiar tema",pt:"Mudar tema",ru:"Сменить тему"},
    "Switch language": {zh:"切换语言",ja:"言語を切り替え",ko:"언어 변경",de:"Sprache wechseln",fr:"Changer de langue",es:"Cambiar idioma",pt:"Mudar idioma",ru:"Сменить язык"},
    "Theme": {zh:"主题",ja:"テーマ",ko:"테마",de:"Theme",fr:"Thème",es:"Tema",pt:"Tema",ru:"Тема"},
    "System": {zh:"跟随系统",ja:"システム",ko:"시스템",de:"System",fr:"Système",es:"Sistema",pt:"Sistema",ru:"Система"},
    "Light": {zh:"浅色",ja:"ライト",ko:"밝게",de:"Hell",fr:"Clair",es:"Claro",pt:"Claro",ru:"Светлая"},
    "Dark": {zh:"深色",ja:"ダーク",ko:"어둡게",de:"Dunkel",fr:"Sombre",es:"Oscuro",pt:"Escuro",ru:"Тёмная"},
    "Dimmed": {zh:"柔和深色",ja:"落ち着いたダーク",ko:"차분한 어두운 테마",de:"Gedämpft dunkel",fr:"Sombre atténué",es:"Oscuro tenue",pt:"Escuro suave",ru:"Приглушённая тёмная"},
    "Add idea": {zh:"录入灵感",ja:"アイデアを追加",ko:"아이디어 추가",de:"Idee hinzufügen",fr:"Ajouter une idée",es:"Añadir idea",pt:"Adicionar ideia",ru:"Добавить идею"},
    "Guide": {zh:"使用引导",ja:"ガイド",ko:"가이드",de:"Anleitung",fr:"Guide",es:"Guía",pt:"Guia",ru:"Инструкция"},
    "Open user guide": {zh:"打开使用文档",ja:"ユーザーガイドを開く",ko:"사용자 가이드 열기",de:"Benutzerhandbuch öffnen",fr:"Ouvrir le guide",es:"Abrir la guía",pt:"Abrir o guia",ru:"Открыть руководство"},
    "User guide": {zh:"使用文档",ja:"ユーザーガイド",ko:"사용자 가이드",de:"Benutzerhandbuch",fr:"Guide utilisateur",es:"Guía de usuario",pt:"Guia do usuário",ru:"Руководство пользователя"},
    "GPT prompts": {zh:"GPT 提示词",ja:"GPT プロンプト",ko:"GPT 프롬프트",de:"GPT-Prompts",fr:"Prompts GPT",es:"Prompts de GPT",pt:"Prompts GPT",ru:"Промпты GPT"},
    "Loading local data…": {zh:"正在读取本地记录…",ja:"ローカルデータを読み込み中…",ko:"로컬 데이터를 불러오는 중…",de:"Lokale Daten werden geladen …",fr:"Chargement des données locales…",es:"Cargando datos locales…",pt:"Carregando dados locais…",ru:"Загрузка локальных данных…"},
    "Daily ideas": {zh:"每日灵感",ja:"毎日のアイデア",ko:"오늘의 아이디어",de:"Tägliche Ideen",fr:"Idées du jour",es:"Ideas diarias",pt:"Ideias diárias",ru:"Идеи дня"},
    "Views and actions": {zh:"视图与操作",ja:"表示と操作",ko:"보기 및 작업",de:"Ansichten und Aktionen",fr:"Vues et actions",es:"Vistas y acciones",pt:"Vistas e ações",ru:"Виды и действия"},
    "Switch view": {zh:"切换视图",ja:"表示を切り替え",ko:"보기 전환",de:"Ansicht wechseln",fr:"Changer de vue",es:"Cambiar vista",pt:"Mudar visualização",ru:"Сменить вид"},
    "Board": {zh:"看板",ja:"ボード",ko:"보드",de:"Board",fr:"Tableau",es:"Tablero",pt:"Quadro",ru:"Доска"},
    "Timeline": {zh:"时间轴",ja:"タイムライン",ko:"타임라인",de:"Zeitachse",fr:"Chronologie",es:"Cronología",pt:"Linha do tempo",ru:"Хронология"},
    "Table": {zh:"表格",ja:"表",ko:"표",de:"Tabelle",fr:"Tableau",es:"Tabla",pt:"Tabela",ru:"Таблица"},
    "Modules": {zh:"模块设置",ja:"モジュール",ko:"모듈",de:"Module",fr:"Modules",es:"Módulos",pt:"Módulos",ru:"Модули"},
    "Compare deployments": {zh:"比较部署",ja:"デプロイを比較",ko:"배포 비교",de:"Deployments vergleichen",fr:"Comparer les déploiements",es:"Comparar despliegues",pt:"Comparar implantações",ru:"Сравнить развёртывания"},
    "Batch deploy": {zh:"批量部署",ja:"一括デプロイ",ko:"일괄 배포",de:"Stapelbereitstellung",fr:"Déploiement groupé",es:"Despliegue por lotes",pt:"Implantação em lote",ru:"Пакетное развёртывание"},
    "Search projects, ideas or keywords": {zh:"搜索项目、灵感或关键词",ja:"プロジェクト、アイデア、キーワードを検索",ko:"프로젝트, 아이디어 또는 키워드 검색",de:"Projekte, Ideen oder Schlüsselwörter suchen",fr:"Rechercher des projets, idées ou mots-clés",es:"Buscar proyectos, ideas o palabras clave",pt:"Pesquisar projetos, ideias ou palavras-chave",ru:"Поиск проектов, идей или ключевых слов"},
    "Search": {zh:"搜索",ja:"検索",ko:"검색",de:"Suchen",fr:"Rechercher",es:"Buscar",pt:"Pesquisar",ru:"Поиск"},
    "Research area": {zh:"研究方向",ja:"研究分野",ko:"연구 분야",de:"Forschungsbereich",fr:"Domaine de recherche",es:"Área de investigación",pt:"Área de pesquisa",ru:"Область исследования"},
    "Activity or source": {zh:"活跃度或来源",ja:"活動またはソース",ko:"활동 또는 출처",de:"Aktivität oder Quelle",fr:"Activité ou source",es:"Actividad o fuente",pt:"Atividade ou origem",ru:"Активность или источник"},
    "Sort by": {zh:"排序",ja:"並べ替え",ko:"정렬 기준",de:"Sortieren nach",fr:"Trier par",es:"Ordenar por",pt:"Ordenar por",ru:"Сортировать по"},
    "Group board by": {zh:"看板分列",ja:"ボードのグループ",ko:"보드 그룹화",de:"Board gruppieren nach",fr:"Grouper le tableau par",es:"Agrupar tablero por",pt:"Agrupar quadro por",ru:"Группировать доску по"},
    "By activity": {zh:"按更新时间",ja:"活動別",ko:"활동별",de:"Nach Aktivität",fr:"Par activité",es:"Por actividad",pt:"Por atividade",ru:"По активности"},
    "By stage": {zh:"按跟进阶段",ja:"段階別",ko:"단계별",de:"Nach Phase",fr:"Par étape",es:"Por etapa",pt:"Por etapa",ru:"По этапу"},
    "Previous period": {zh:"上一个时间段",ja:"前の期間",ko:"이전 기간",de:"Vorheriger Zeitraum",fr:"Période précédente",es:"Periodo anterior",pt:"Período anterior",ru:"Предыдущий период"},
    "Time range": {zh:"时间跨度",ja:"期間",ko:"기간",de:"Zeitraum",fr:"Période",es:"Período",pt:"Период"},
    "3 months": {zh:"3 个月",ja:"3 か月",ko:"3개월",de:"3 Monate",fr:"3 mois",es:"3 meses",pt:"3 meses",ru:"3 месяца"},
    "6 months": {zh:"6 个月",ja:"6 か月",ko:"6개월",de:"6 Monate",fr:"6 mois",es:"6 meses",pt:"6 meses",ru:"6 месяцев"},
    "12 months": {zh:"12 个月",ja:"12 か月",ko:"12개월",de:"12 Monate",fr:"12 mois",es:"12 meses",pt:"12 meses",ru:"12 месяцев"},
    "24 months": {zh:"24 个月",ja:"24 か月",ko:"24개월",de:"24 Monate",fr:"24 mois",es:"24 meses",pt:"24 meses",ru:"24 месяца"},
    "Next period": {zh:"下一个时间段",ja:"次の期間",ko:"다음 기간",de:"Nächster Zeitraum",fr:"Période suivante",es:"Periodo siguiente",pt:"Próximo período",ru:"Следующий период"},
    "Today": {zh:"今天",ja:"今日",ko:"오늘",de:"Heute",fr:"Aujourd’hui",es:"Hoy",pt:"Hoje",ru:"Сегодня"},
    "Close": {zh:"关闭",ja:"閉じる",ko:"닫기",de:"Schließen",fr:"Fermer",es:"Cerrar",pt:"Fechar",ru:"Закрыть"},
    "Copy prompt": {zh:"复制提示词",ja:"プロンプトをコピー",ko:"프롬프트 복사",de:"Prompt kopieren",fr:"Copier le prompt",es:"Copiar prompt",pt:"Copiar prompt",ru:"Копировать промпт"},
    "Scheduled client task": {zh:"客户端定时任务",ja:"クライアントの定期タスク",ko:"클라이언트 예약 작업",de:"Geplante Client-Aufgabe",fr:"Tâche client planifiée",es:"Tarea programada del cliente",pt:"Tarefa agendada do cliente",ru:"Запланированная задача клиента"},
    "Client": {zh:"客户端",ja:"クライアント",ko:"클라이언트",de:"Client",fr:"Client",es:"Cliente",pt:"Cliente",ru:"Клиент"},
    "Paste into": {zh:"复制到",ja:"貼り付け先",ko:"붙여넣기 위치",de:"Einfügen in",fr:"Coller dans",es:"Pegar en",pt:"Colar em",ru:"Вставить в"},
    "Task editor": {zh:"任务编辑器",ja:"タスクエディター",ko:"작업 편집기",de:"Aufgaben-Editor",fr:"Éditeur de tâches",es:"Editor de tareas",pt:"Editor de tarefas",ru:"Редактор задач"},
    "Collection scope": {zh:"采集范围",ja:"収集範囲",ko:"수집 범위",de:"Sammelbereich",fr:"Périmètre de collecte",es:"Ámbito de recopilación",pt:"Escopo da coleta",ru:"Область сбора"},
    "Project modules": {zh:"本项目的模块",ja:"プロジェクトのモジュール",ko:"프로젝트 모듈",de:"Projektmodule",fr:"Modules du projet",es:"Módulos del proyecto",pt:"Módulos do projeto",ru:"Модули проекта"},
    "Comparison engine": {zh:"关联分析引擎",ja:"比較エンジン",ko:"비교 엔진",de:"Vergleichsmodul",fr:"Moteur de comparaison",es:"Motor de comparación",pt:"Mecanismo de comparação",ru:"Механизм сравнения"},
    "Find repositories and papers": {zh:"搜索公开仓库和文献",ja:"公開リポジトリと論文を検索",ko:"공개 저장소와 논문 찾기",de:"Öffentliche Repositories und Arbeiten suchen",fr:"Rechercher des dépôts et articles publics",es:"Buscar repositorios y artículos públicos",pt:"Buscar repositórios e artigos públicos",ru:"Найти открытые репозитории и статьи"},
    "What does your project do?": {zh:"本项目主要功能",ja:"プロジェクトの主な機能",ko:"프로젝트의 주요 기능",de:"Was macht dein Projekt?",fr:"Que fait votre projet ?",es:"¿Qué hace tu proyecto?",pt:"O que seu projeto faz?",ru:"Что делает ваш проект?"},
    "Module names and keywords": {zh:"模块名称与关键词",ja:"モジュール名とキーワード",ko:"모듈 이름 및 키워드",de:"Modulnamen und Schlüsselwörter",fr:"Noms de modules et mots-clés",es:"Nombres de módulos y palabras clave",pt:"Nomes de módulos e palavras-chave",ru:"Названия модулей и ключевые слова"},
    "Use defaults": {zh:"填入默认值",ja:"既定値を使用",ko:"기본값 사용",de:"Standardwerte verwenden",fr:"Utiliser les valeurs par défaut",es:"Usar valores predeterminados",pt:"Usar padrões",ru:"Использовать значения по умолчанию"},
    "Save and match": {zh:"保存并重新匹配",ja:"保存して再照合",ko:"저장하고 다시 매칭",de:"Speichern und abgleichen",fr:"Enregistrer et faire correspondre",es:"Guardar y emparejar",pt:"Salvar e associar",ru:"Сохранить и сопоставить"},
    "Start comparison": {zh:"开始关联分析",ja:"比較を開始",ko:"비교 시작",de:"Vergleich starten",fr:"Démarrer la comparaison",es:"Iniciar comparación",pt:"Iniciar comparação",ru:"Начать сравнение"},
    "Collect ideas": {zh:"手动搜集",ja:"アイデアを収集",ko:"아이디어 수집",de:"Ideen sammeln",fr:"Collecter des idées",es:"Recopilar ideas",pt:"Coletar ideias",ru:"Собрать идеи"},
    "Start collection": {zh:"开始搜集",ja:"収集を開始",ko:"수집 시작",de:"Sammlung starten",fr:"Démarrer la collecte",es:"Iniciar recopilación",pt:"Iniciar coleta",ru:"Начать сбор"},
    "Search keywords": {zh:"检索关键词",ja:"検索キーワード",ko:"검색 키워드",de:"Suchbegriffe",fr:"Mots-clés de recherche",es:"Palabras clave de búsqueda",pt:"Palavras-chave de pesquisa",ru:"Поисковые ключевые слова"},
    "Related projects": {zh:"关联项目",ja:"関連プロジェクト",ko:"관련 프로젝트",de:"Verknüpfte Projekte",fr:"Projets associés",es:"Proyectos relacionados",pt:"Projetos relacionados",ru:"Связанные проекты"},
    "Related ideas": {zh:"关联灵感",ja:"関連アイデア",ko:"관련 아이디어",de:"Verknüpfte Ideen",fr:"Idées associées",es:"Ideas relacionadas",pt:"Ideias relacionadas",ru:"Связанные идеи"},
    "Project details": {zh:"项目详情",ja:"プロジェクト詳細",ko:"프로젝트 세부 정보",de:"Projektdetails",fr:"Détails du projet",es:"Detalles del proyecto",pt:"Detalhes do projeto",ru:"Сведения о проекте"},
    "Idea details": {zh:"灵感详情",ja:"アイデアの詳細",ko:"아이디어 세부 정보",de:"Ideendetails",fr:"Détails de l’idée",es:"Detalles de la idea",pt:"Detalhes da ideia",ru:"Сведения об идее"},
    "Activity history": {zh:"进展记录",ja:"活動履歴",ko:"활동 기록",de:"Aktivitätsverlauf",fr:"Historique d’activité",es:"Historial de actividad",pt:"Histórico de atividade",ru:"История активности"},
    "GitHub repository": {zh:"GitHub 仓库",ja:"GitHubリポジトリ",ko:"GitHub 저장소",de:"GitHub-Repository",fr:"Dépôt GitHub",es:"Repositorio de GitHub",pt:"Repositório GitHub",ru:"Репозиторий GitHub"},
    "No matching records": {zh:"尚无匹配记录",ja:"一致する記録はありません",ko:"일치하는 기록이 없습니다",de:"Keine passenden Einträge",fr:"Aucun enregistrement correspondant",es:"No hay registros coincidentes",pt:"Nenhum registro correspondente",ru:"Подходящих записей нет"},
    "Search again": {zh:"重新检索",ja:"再検索",ko:"다시 검색",de:"Erneut suchen",fr:"Rechercher à nouveau",es:"Buscar de nuevo",pt:"Pesquisar novamente",ru:"Повторить поиск"},
    "Adjust search": {zh:"调整检索条件",ja:"検索条件を調整",ko:"검색 조정",de:"Suche anpassen",fr:"Ajuster la recherche",es:"Ajustar búsqueda",pt:"Ajustar pesquisa",ru:"Настроить поиск"},
    "Clear filters": {zh:"清除筛选",ja:"フィルターをクリア",ko:"필터 지우기",de:"Filter löschen",fr:"Effacer les filtres",es:"Borrar filtros",pt:"Limpar filtros",ru:"Очистить фильтры"},
    "Product design": {zh:"产品设计",ja:"プロダクトデザイン",ko:"제품 디자인",de:"Produktdesign",fr:"Conception produit",es:"Diseño de producto",pt:"Design de produto",ru:"Дизайн продукта"},
    "Technical research": {zh:"技术研究",ja:"技術研究",ko:"기술 연구",de:"Technische Forschung",fr:"Recherche technique",es:"Investigación técnica",pt:"Pesquisa técnica",ru:"Технические исследования"},
    "Market research": {zh:"市场研究",ja:"市場調査",ko:"시장 조사",de:"Marktforschung",fr:"Étude de marché",es:"Investigación de mercado",pt:"Pesquisa de mercado",ru:"Исследование рынка"},
    "User experience": {zh:"用户体验",ja:"ユーザー体験",ko:"사용자 경험",de:"Nutzererfahrung",fr:"Expérience utilisateur",es:"Experiencia de usuario",pt:"Experiência do usuário",ru:"Пользовательский опыт"},
    "Operations and growth": {zh:"运营增长",ja:"運用と成長",ko:"운영 및 성장",de:"Betrieb und Wachstum",fr:"Opérations et croissance",es:"Operaciones y crecimiento",pt:"Operações e crescimento",ru:"Операции и рост"},
    "Other": {zh:"其他",ja:"その他",ko:"기타",de:"Andere",fr:"Autre",es:"Otro",pt:"Outro",ru:"Другое"},
    "To assess": {zh:"待评估",ja:"評価待ち",ko:"평가 대기",de:"Zu bewerten",fr:"À évaluer",es:"Por evaluar",pt:"A avaliar",ru:"На оценку"},
    "Researching": {zh:"调研中",ja:"調査中",ko:"조사 중",de:"In Recherche",fr:"En recherche",es:"Investigando",pt:"Em pesquisa",ru:"Исследуется"},
    "Validating": {zh:"验证中",ja:"検証中",ko:"검증 중",de:"In Validierung",fr:"En validation",es:"Validando",pt:"Em validação",ru:"Проверяется"},
    "Adopted": {zh:"已采纳",ja:"採用済み",ko:"채택됨",de:"Übernommen",fr:"Adopté",es:"Adoptado",pt:"Adotado",ru:"Принято"},
    "Updated today": {zh:"今日更新",ja:"今日更新",ko:"오늘 업데이트됨",de:"Heute aktualisiert",fr:"Mis à jour aujourd’hui",es:"Actualizado hoy",pt:"Atualizado hoje",ru:"Обновлено сегодня"},
    "Active in past 7d": {zh:"近 7 天活跃",ja:"過去7日間に活動",ko:"최근 7일 활성",de:"Aktiv in den letzten 7 Tagen",fr:"Actif ces 7 derniers jours",es:"Activo en los últimos 7 días",pt:"Ativo nos últimos 7 dias",ru:"Активен за последние 7 дней"},
    "Active (7d)": {zh:"近 7 天活跃",ja:"過去7日間に活動",ko:"최근 7일 활성",de:"Aktiv in den letzten 7 Tagen",fr:"Actif ces 7 derniers jours",es:"Activo en los últimos 7 días",pt:"Ativo nos últimos 7 dias",ru:"Активен за последние 7 дней"},
    "Releases": {zh:"版本发布",ja:"リリース",ko:"릴리스",de:"Releases",fr:"Versions",es:"Lanzamientos",pt:"Lançamentos",ru:"Релизы"},
    "Active in past 30d": {zh:"近 30 天活跃",ja:"過去30日間に活動",ko:"최근 30일 활성",de:"Aktiv in den letzten 30 Tagen",fr:"Actif ces 30 derniers jours",es:"Activo en los últimos 30 días",pt:"Ativo nos últimos 30 dias",ru:"Активен за последние 30 дней"},
    "No recent update": {zh:"近期未更新",ja:"最近の更新なし",ko:"최근 업데이트 없음",de:"Keine aktuelle Aktualisierung",fr:"Aucune mise à jour récente",es:"Sin actualización reciente",pt:"Sem atualização recente",ru:"Нет недавних обновлений"},
    "Archived": {zh:"已归档",ja:"アーカイブ済み",ko:"보관됨",de:"Archiviert",fr:"Archivé",es:"Archivado",pt:"Arquivado",ru:"В архиве"},
    "Newest": {zh:"最新录入",ja:"新しく追加",ko:"최신 입력",de:"Neueste",fr:"Plus récent",es:"Más reciente",pt:"Mais recente",ru:"Новые"},
    "Oldest": {zh:"最早录入",ja:"古い順",ko:"가장 오래된 항목",de:"Älteste",fr:"Plus ancien",es:"Más antiguo",pt:"Mais antigo",ru:"Старые"},
    "Recently updated": {zh:"最近更新",ja:"最近更新",ko:"최근 업데이트",de:"Zuletzt aktualisiert",fr:"Mis à jour récemment",es:"Actualizado recientemente",pt:"Atualizado recentemente",ru:"Недавно обновлено"},
    "Most stars": {zh:"星标最多",ja:"スター数が多い",ko:"별이 가장 많음",de:"Meiste Sterne",fr:"Plus d’étoiles",es:"Más estrellas",pt:"Mais estrelas",ru:"Больше всего звёзд"},
    "Name": {zh:"名称排序",ja:"名前",ko:"이름",de:"Name",fr:"Nom",es:"Nombre",pt:"Nome",ru:"Имя"},
    "Feature relevance": {zh:"功能关联度最高",ja:"機能関連度",ko:"기능 관련성",de:"Funktionsrelevanz",fr:"Pertinence fonctionnelle",es:"Relevancia funcional",pt:"Relevância funcional",ru:"Релевантность функций"},
    "All ideas": {zh:"全部灵感",ja:"すべてのアイデア",ko:"모든 아이디어",de:"Alle Ideen",fr:"Toutes les idées",es:"Todas las ideas",pt:"Todas as ideias",ru:"Все идеи"},
    "Release": {zh:"版本发布",ja:"リリース",ko:"릴리스",de:"Release",fr:"Version",es:"Lanzamiento",pt:"Lançamento",ru:"Релиз"},
    "Activity": {zh:"活动",ja:"アクティビティ",ko:"활동",de:"Aktivität",fr:"Activité",es:"Actividad",pt:"Atividade",ru:"Активность"},
    "No activity": {zh:"暂无活动",ja:"アクティビティなし",ko:"활동 없음",de:"Keine Aktivität",fr:"Aucune activité",es:"Sin actividad",pt:"Sem atividade",ru:"Нет активности"},
    "No public activity": {zh:"暂无公开进展",ja:"公開活動なし",ko:"공개 활동 없음",de:"Keine öffentliche Aktivität",fr:"Aucune activité publique",es:"Sin actividad pública",pt:"Sem atividade pública",ru:"Нет открытой активности"},
    "No records": {zh:"暂无记录",ja:"記録なし",ko:"기록 없음",de:"Keine Einträge",fr:"Aucun enregistrement",es:"Sin registros",pt:"Sem registros",ru:"Нет записей"},
    "Searching": {zh:"检索中",ja:"検索中",ko:"검색 중",de:"Suche läuft",fr:"Recherche",es:"Buscando",pt:"Pesquisando",ru:"Поиск"},
    "Search failed": {zh:"检索失败",ja:"検索失敗",ko:"검색 실패",de:"Suche fehlgeschlagen",fr:"Échec de la recherche",es:"Búsqueda fallida",pt:"Falha na pesquisa",ru:"Ошибка поиска"},
    "No matches": {zh:"暂无匹配",ja:"一致なし",ko:"일치 없음",de:"Keine Treffer",fr:"Aucun résultat",es:"Sin coincidencias",pt:"Sem correspondências",ru:"Нет совпадений"},
    "Drop cards here": {zh:"拖动卡片到这里",ja:"カードをここにドロップ",ko:"카드를 여기에 놓으세요",de:"Karten hier ablegen",fr:"Déposez les cartes ici",es:"Suelta las tarjetas aquí",pt:"Solte os cartões aqui",ru:"Перетащите карточки сюда"},
    "No match": {zh:"无关联",ja:"関連なし",ko:"일치 없음",de:"Keine Zuordnung",fr:"Aucune correspondance",es:"Sin coincidencia",pt:"Sem correspondência",ru:"Нет связи"},
    "Weak match": {zh:"弱关联",ja:"弱い関連",ko:"약한 연결",de:"Schwache Zuordnung",fr:"Correspondance faible",es:"Coincidencia débil",pt:"Relação fraca",ru:"Слабая связь"},
    "Medium match": {zh:"中关联",ja:"中程度の関連",ko:"중간 연결",de:"Mittlere Zuordnung",fr:"Correspondance moyenne",es:"Coincidencia media",pt:"Relação média",ru:"Средняя связь"},
    "Strong match": {zh:"强关联",ja:"強い関連",ko:"강한 연결",de:"Starke Zuordnung",fr:"Forte correspondance",es:"Coincidencia fuerte",pt:"Relação forte",ru:"Сильная связь"},
    "Insufficient data": {zh:"资料不足",ja:"データ不足",ko:"데이터 부족",de:"Unzureichende Daten",fr:"Données insuffisantes",es:"Datos insuficientes",pt:"Dados insuficientes",ru:"Недостаточно данных"},
    "Feature analysis pending": {zh:"待功能分析",ja:"機能分析待ち",ko:"기능 분석 대기",de:"Funktionsanalyse ausstehend",fr:"Analyse fonctionnelle en attente",es:"Análisis funcional pendiente",pt:"Análise funcional pendente",ru:"Ожидается анализ функций"},
    "Local": {zh:"初筛",ja:"ローカル",ko:"로컬",de:"Lokal",fr:"Local",es:"Local",pt:"Local",ru:"Локально"},
    "AI collected": {zh:"AI 搜集",ja:"AI収集",ko:"AI 수집",de:"KI gesammelt",fr:"Collecté par IA",es:"Recopilado por IA",pt:"Coletado por IA",ru:"Собрано ИИ"},
    "Manual entry": {zh:"手动录入",ja:"手動入力",ko:"수동 입력",de:"Manuelle Eingabe",fr:"Saisie manuelle",es:"Entrada manual",pt:"Entrada manual",ru:"Ручной ввод"},
    "Refresh projects and papers": {zh:"更新项目和文献",ja:"プロジェクトと論文を更新",ko:"프로젝트와 논문 새로고침",de:"Projekte und Arbeiten aktualisieren",fr:"Actualiser les projets et articles",es:"Actualizar proyectos y artículos",pt:"Atualizar projetos e artigos",ru:"Обновить проекты и статьи"},
    "Refresh papers": {zh:"更新文献",ja:"論文を更新",ko:"논문 새로고침",de:"Arbeiten aktualisieren",fr:"Actualiser les articles",es:"Actualizar artículos",pt:"Atualizar artigos",ru:"Обновить статьи"},
    "Idea Auto Collector / Local data": {zh:"灵感收集器 / 本机数据",ja:"Idea Auto Collector / ローカルデータ",ko:"Idea Auto Collector / 로컬 데이터",de:"Idea Auto Collector / Lokale Daten",fr:"Idea Auto Collector / Données locales",es:"Idea Auto Collector / Datos locales",pt:"Idea Auto Collector / Dados locais",ru:"Idea Auto Collector / Локальные данные"},
    "GitHub repositories · Crossref metadata": {zh:"GitHub 公开项目 · Crossref 文献元数据",ja:"GitHubリポジトリ · Crossrefメタデータ",ko:"GitHub 저장소 · Crossref 메타데이터",de:"GitHub-Repositories · Crossref-Metadaten",fr:"Dépôts GitHub · Métadonnées Crossref",es:"Repositorios de GitHub · Metadatos de Crossref",pt:"Repositórios GitHub · Metadados Crossref",ru:"Репозитории GitHub · Метаданные Crossref"},
    "Local mode": {zh:"本机模式",ja:"ローカルモード",ko:"로컬 모드",de:"Lokaler Modus",fr:"Mode local",es:"Modo local",pt:"Modo local",ru:"Локальный режим"},
    "OpenRouter configured": {zh:"已配置 OpenRouter",ja:"OpenRouter は設定済み",ko:"OpenRouter 구성됨",de:"OpenRouter konfiguriert",fr:"OpenRouter configuré",es:"OpenRouter configurado",pt:"OpenRouter configurado",ru:"OpenRouter настроен"},
    "No records yet · Add an idea to get started": {zh:"尚无记录 · 点击录入灵感即可开始",ja:"まだ記録がありません · アイデアを追加して開始",ko:"기록이 없습니다 · 아이디어를 추가해 시작하세요",de:"Noch keine Einträge · Idee hinzufügen, um zu beginnen",fr:"Aucun enregistrement · Ajoutez une idée pour commencer",es:"Aún no hay registros · Añade una idea para empezar",pt:"Ainda não há registros · Adicione uma ideia para começar",ru:"Записей пока нет · Добавьте идею, чтобы начать"},
    "Compare features": {zh:"关联分析",ja:"機能を比較",ko:"기능 비교",de:"Funktionen vergleichen",fr:"Comparer les fonctionnalités",es:"Comparar funciones",pt:"Comparar funcionalidades",ru:"Сравнить функции"},
    "Refresh all": {zh:"全部更新",ja:"すべて更新",ko:"모두 새로고침",de:"Alles aktualisieren",fr:"Tout actualiser",es:"Actualizar todo",pt:"Atualizar tudo",ru:"Обновить всё"},
    "All areas": {zh:"全部方向",ja:"すべての分野",ko:"모든 분야",de:"Alle Bereiche",fr:"Tous les domaines",es:"Todas las áreas",pt:"Todas as áreas",ru:"Все области"},
    "All statuses": {zh:"全部状态",ja:"すべての状態",ko:"모든 상태",de:"Alle Status",fr:"Tous les statuts",es:"Todos los estados",pt:"Todos os estados",ru:"Все статусы"},
    "Least recently updated": {zh:"最早更新",ja:"更新が古い順",ko:"가장 오래된 업데이트",de:"Am längsten nicht aktualisiert",fr:"Mis à jour le moins récemment",es:"Menos recientemente actualizado",pt:"Atualizado há mais tempo",ru:"Давно не обновлялось"},
    "Search similarity": {zh:"检索相似度",ja:"検索類似度",ko:"검색 유사도",de:"Suchähnlichkeit",fr:"Similarité de recherche",es:"Similitud de búsqueda",pt:"Similaridade da pesquisa",ru:"Сходство поиска"},
    "Add an idea to find public projects and papers.": {zh:"录入一条灵感，自动查找相关开源项目和文献。",ja:"アイデアを追加して関連する公開プロジェクトと論文を探します。",ko:"아이디어를 추가해 관련 오픈 소스 프로젝트와 논문을 찾으세요.",de:"Füge eine Idee hinzu, um öffentliche Projekte und Fachartikel zu finden.",fr:"Ajoutez une idée pour trouver des projets publics et des articles associés.",es:"Añade una idea para encontrar proyectos públicos y artículos relacionados.",pt:"Adicione uma ideia para encontrar projetos públicos e artigos relacionados.",ru:"Добавьте идею, чтобы найти открытые проекты и статьи."},
    "Add your first idea": {zh:"录入第一条灵感",ja:"最初のアイデアを追加",ko:"첫 아이디어 추가",de:"Erste Idee hinzufügen",fr:"Ajouter votre première idée",es:"Añadir tu primera idea",pt:"Adicionar sua primeira ideia",ru:"Добавьте первую идею"},
    "1–6 days ago": {zh:"1–6 天前",ja:"1～6日前",ko:"1~6일 전",de:"Vor 1–6 Tagen",fr:"Il y a 1 à 6 jours",es:"Hace 1–6 días",pt:"Há 1–6 dias",ru:"1–6 дней назад"},
    "7–29 days ago": {zh:"7–29 天前",ja:"7～29日前",ko:"7~29일 전",de:"Vor 7–29 Tagen",fr:"Il y a 7 à 29 jours",es:"Hace 7–29 días",pt:"Há 7–29 dias",ru:"7–29 дней назад"},
    "Older or archived": {zh:"更早或已归档",ja:"それ以前またはアーカイブ済み",ko:"더 오래되었거나 보관됨",de:"Älter oder archiviert",fr:"Ancien ou archivé",es:"Antiguo o archivado",pt:"Antigo ou arquivado",ru:"Старые или в архиве"}
  };

  const replaceVars = (value, vars) => String(value ?? "").replace(/\{(\w+)\}/g, (_, key) =>
    Object.prototype.hasOwnProperty.call(vars || {}, key) ? String(vars[key]) : `{${key}}`);
  const fromStorage = () => {
    try {
      const value = localStorage.getItem("ideaCollector.language");
      return supported.includes(value) ? value : null;
    } catch { return null; }
  };
  const fromBrowser = () => {
    const list = Array.isArray(navigator.languages) ? navigator.languages : [navigator.language];
    for (const item of list) {
      const lower = String(item || "").toLowerCase();
      for (const code of ["zh", "ja", "ko", "de", "fr", "es", "pt", "ru", "en"]) {
        if (lower.startsWith(code)) return code;
      }
    }
    return "en";
  };
  // Keep English as the deterministic default. A user can choose another
  // language explicitly, and that choice is persisted across both pages.
  const current = () => fromStorage() || "en";
  const locale = code => locales[supported.includes(code) ? code : "en"].html;
  const label = code => locales[supported.includes(code) ? code : "en"].native;
  const translate = (english, chinese, code, vars) => {
    const lang = supported.includes(code) ? code : "en";
    const enRaw = String(english ?? "");
    const zhRaw = String(chinese ?? "");
    const en = enRaw.trim() || zhRaw.trim();
    const zh = zhRaw || enRaw;
    const value = lang === "zh" ? zh : lang === "en" ? (enRaw || zhRaw) : (messages[en]?.[lang] || enRaw || zhRaw);
    return replaceVars(value, vars);
  };
  const selectOptions = select => {
    if (!select) return;
    const old = select.value;
    select.replaceChildren(...supported.map(code => new Option(label(code), code)));
    select.value = supported.includes(old) ? old : current();
  };
  const bind = (select, onChange) => {
    selectOptions(select);
    if (!select) return;
    select.value = current();
    select.addEventListener("change", () => {
      const value = supported.includes(select.value) ? select.value : "en";
      try { localStorage.setItem("ideaCollector.language", value); } catch {}
      onChange?.(value);
      window.dispatchEvent(new CustomEvent("ideaCollector:language", {detail: value}));
    });
    window.addEventListener("storage", event => {
      if (event.key === "ideaCollector.language" && supported.includes(event.newValue)) {
        select.value = event.newValue;
        onChange?.(event.newValue);
      }
    });
  };
  global.IdeaI18n = {supported, locales, messages, current, locale, label, translate, selectOptions, bind};
})(window);
