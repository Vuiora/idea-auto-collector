// The maps load on demand. Keep their copy with them and out of the initial dashboard bundle.
export const languages = ["zh", "ja", "ko", "de", "fr", "es", "pt", "ru"];
export const messages = {
  // Papers
  "Link type": ["连线类型", "リンクの種類", "연결 유형", "Verbindungsart", "Type de lien", "Tipo de enlace", "Tipo de ligação", "Тип связи"],
  "Similar papers": ["相似文献", "類似論文", "유사 논문", "Ähnliche Arbeiten", "Articles similaires", "Artículos similares", "Artigos semelhantes", "Похожие статьи"],
  "Direct citations": ["直接引用", "直接引用", "직접 인용", "Direkte Zitate", "Citations directes", "Citas directas", "Citações diretas", "Прямые цитирования"],
  "Citing → cited": ["引用方 → 被引用方", "引用元 → 引用先", "인용한 논문 → 인용된 논문", "Zitierende → zitierte Arbeit", "Article citant → article cité", "Artículo que cita → artículo citado", "Artigo que cita → artigo citado", "Кто цитирует → кого цитируют"],
  "Hide external DOIs": ["收起库外参考", "外部 DOI を隠す", "외부 DOI 숨기기", "Externe DOIs ausblenden", "Masquer les DOI externes", "Ocultar DOI externos", "Ocultar DOI externos", "Скрыть внешние DOI"],
  "Shared references or citers": ["共同参考或共同施引", "共通の参考文献または引用元", "공통 참고문헌 또는 두 논문을 모두 인용한 문헌", "Gemeinsame Quellen oder zitierende Arbeiten", "Références ou articles citants en commun", "Referencias o artículos citantes en común", "Referências ou artigos citantes em comum", "Общие источники или цитирующие статьи"],
  "Same idea": ["同一灵感", "同じアイデア", "같은 아이디어", "Gleiche Idee", "Même idée", "Misma idea", "Mesma ideia", "Общая идея"],
  "First {0} only": ["仅展示前 {0} 篇", "先頭の {0} 件のみ", "처음 {0}편만 표시", "Nur die ersten {0}", "Les {0} premiers uniquement", "Solo los primeros {0}", "Apenas os primeiros {0}", "Только первые {0}"],
  "Links: {0}": ["{0} 条连线", "リンク数：{0}", "연결 {0}개", "Verbindungen: {0}", "Liens : {0}", "Enlaces: {0}", "Ligações: {0}", "Связей: {0}"],
  "With reference DOIs": ["含参考 DOI", "参考文献の DOI あり", "참고문헌 DOI 포함", "Mit Quellen-DOIs", "Avec DOI des références", "Con DOI de referencias", "Com DOI das referências", "С DOI источников"],
  "Paper network": ["文献关系图", "論文の関係図", "논문 관계도", "Publikationsnetz", "Réseau d’articles", "Red de artículos", "Rede de artigos", "Сеть статей"],
  "Size = citations": ["圆越大，被引越多", "大きさ＝被引用数", "크기 = 피인용 수", "Größe = Zitationen", "Taille = citations", "Tamaño = citas", "Tamanho = citações", "Размер = число цитирований"],
  "Zoom out": ["缩小", "縮小", "축소", "Verkleinern", "Zoom arrière", "Alejar", "Reduzir", "Уменьшить"],
  "Zoom in": ["放大", "拡大", "확대", "Vergrößern", "Zoom avant", "Acercar", "Ampliar", "Увеличить"],
  "Fit to view": ["适应窗口", "全体を表示", "화면에 맞추기", "Ansicht einpassen", "Ajuster à la fenêtre", "Ajustar a la ventana", "Ajustar à janela", "Вписать в окно"],
  "Cannot read local references. Refresh the page.": [
    "无法读取本地引用数据，请刷新页面。",
    "ローカルの参考文献を読み込めません。ページを再読み込みしてください。",
    "로컬 참고문헌을 읽을 수 없습니다. 페이지를 새로고침하세요.",
    "Lokale Quellen konnten nicht geladen werden. Bitte lade die Seite neu.",
    "Impossible de lire les références locales. Actualisez la page.",
    "No se pudieron leer las referencias locales. Actualiza la página.",
    "Não foi possível ler as referências locais. Atualize a página.",
    "Не удалось прочитать локальные данные о ссылках. Обновите страницу."
  ],
  "Refresh papers to retrieve reference DOIs. Not all works have public references.": [
    "点击「更新文献」获取 Crossref 参考 DOI。没有公开参考列表的文献可能没有连线。",
    "論文を更新すると Crossref から参考文献の DOI を取得できます。参考文献を公開していない論文もあります。",
    "논문을 새로고침하면 Crossref에서 참고문헌 DOI를 가져옵니다. 참고문헌을 공개하지 않는 논문도 있습니다.",
    "Aktualisiere die Arbeiten, um die Quellen-DOIs von Crossref abzurufen. Nicht alle Quellenlisten sind öffentlich.",
    "Actualisez les articles pour obtenir les DOI des références via Crossref. Certaines bibliographies ne sont pas publiques.",
    "Actualiza los artículos para obtener los DOI de las referencias de Crossref. No todas las bibliografías son públicas.",
    "Atualize os artigos para obter os DOI das referências no Crossref. Nem todas as bibliografias são públicas.",
    "Обновите статьи, чтобы получить DOI источников из Crossref. Списки литературы не всегда открыты."
  ],
  "Crossref references and in-library citing papers only. Some links may be missing.": [
    "引用来自 Crossref，施引限本库。缺少连线不代表没有引用。",
    "参考文献は Crossref、引用元はライブラリ内の論文に限られるため、一部のリンクが表示されない場合があります。",
    "Crossref 참고문헌과 보관함에 있는 인용 논문만 반영합니다. 일부 연결이 누락될 수 있습니다.",
    "Berücksichtigt werden nur Quellen aus Crossref und zitierende Arbeiten in deiner Bibliothek. Verbindungen können fehlen.",
    "Seules les références de Crossref et les citations provenant de votre bibliothèque sont prises en compte. Des liens peuvent manquer.",
    "Solo se incluyen referencias de Crossref y citas de artículos de tu biblioteca. Pueden faltar enlaces.",
    "Só são consideradas as referências do Crossref e as citações de artigos da sua biblioteca. Algumas ligações podem faltar.",
    "Учтены только источники из Crossref и цитирующие статьи из библиотеки. Некоторые связи могут отсутствовать."
  ],
  "External {0}": ["库外 {0}", "外部 {0}", "외부 {0}", "Extern {0}", "Externe {0}", "Externo {0}", "Externo {0}", "Внешняя {0}"],
  "Mutual citations": ["相互引用", "相互引用", "상호 인용", "Gegenseitige Zitate", "Citations réciproques", "Citas mutuas", "Citações mútuas", "Взаимное цитирование"],
  "Cited by selection": ["所选文献引用了", "選択中の論文が引用", "선택한 논문에서 인용함", "Von der Auswahl zitiert", "Cité par l’article sélectionné", "Citado por el artículo seleccionado", "Citado pelo artigo selecionado", "Цитируется в выбранной статье"],
  "Cites selection": ["引用了所选文献", "選択中の論文を引用", "선택한 논문을 인용함", "Zitiert die Auswahl", "Cite l’article sélectionné", "Cita el artículo seleccionado", "Cita o artigo selecionado", "Цитирует выбранную статью"],
  "Same idea · not citation evidence": ["同一灵感 · 非引用证据", "同じアイデア・引用の根拠なし", "같은 아이디어 · 인용 근거 아님", "Gleiche Idee · kein Zitationsbeleg", "Même idée · ne prouve pas une citation", "Misma idea · no acredita una cita", "Mesma ideia · não comprova uma citação", "Общая идея · не подтверждает цитирование"],
  "Shared references: {0}": ["共同参考 {0} 篇", "共通の参考文献：{0} 件", "공통 참고문헌 {0}편", "Gemeinsame Quellen: {0}", "Références communes : {0}", "Referencias comunes: {0}", "Referências comuns: {0}", "Общих источников: {0}"],
  "Shared citers: {0}": ["共同施引 {0} 篇", "共通の引用元：{0} 件", "두 논문을 인용한 문헌 {0}편", "Gemeinsame zitierende Arbeiten: {0}", "Articles citants communs : {0}", "Artículos citantes en común: {0}", "Artigos citantes em comum: {0}", "Статей, цитирующих обе работы: {0}"],
  "External reference": ["库外参考文献", "外部の参考文献", "외부 참고문헌", "Externe Quelle", "Référence externe", "Referencia externa", "Referência externa", "Внешний источник"],
  "Center paper": ["中心文献", "中心の論文", "중심 논문", "Zentrale Arbeit", "Article central", "Artículo central", "Artigo central", "Статья в центре"],
  "Selected paper": ["选中文献", "選択中の論文", "선택한 논문", "Ausgewählte Arbeit", "Article sélectionné", "Artículo seleccionado", "Artigo selecionado", "Выбранная статья"],
  "Hops: {0}": ["距中心 {0} 步", "中心から {0} ステップ", "중심에서 {0}단계", "Schritte: {0}", "Étapes : {0}", "Saltos: {0}", "Passos: {0}", "Шагов до центра: {0}"],
  "Open via DOI": ["通过 DOI 打开", "DOI で開く", "DOI로 열기", "Über DOI öffnen", "Ouvrir via le DOI", "Abrir con DOI", "Abrir via DOI", "Открыть по DOI"],
  "Paper details": ["文献详情", "論文の詳細", "논문 세부 정보", "Publikationsdetails", "Détails de l’article", "Detalles del artículo", "Detalhes do artigo", "Об этой статье"],
  "Recenter": ["设为中心", "中心にする", "중심으로 설정", "Zentrieren", "Recentrer", "Centrar", "Centralizar", "В центр"],
  "Explore references": ["探索库外", "外部の文献を見る", "외부 참고문헌 탐색", "Quellen erkunden", "Explorer les références", "Explorar referencias", "Explorar referências", "Изучить источники"],
  "Citation links": ["引用关系", "引用関係", "인용 관계", "Zitationsbeziehungen", "Liens de citation", "Enlaces de citas", "Ligações de citação", "Связи по цитированию"],
  "Connected papers": ["相连文献", "関連論文", "연결된 논문", "Verknüpfte Arbeiten", "Articles liés", "Artículos vinculados", "Artigos relacionados", "Связанные статьи"],
  "Only one paper in view. Try removing filters.": ["当前只有一篇文献，可放宽筛选条件。", "表示中の論文は 1 件です。絞り込みを解除してみてください。", "논문이 한 편만 보입니다. 필터를 해제해 보세요.", "Nur eine Arbeit sichtbar. Entferne einige Filter.", "Un seul article est affiché. Essayez de retirer des filtres.", "Solo hay un artículo visible. Prueba a quitar filtros.", "Apenas um artigo visível. Tente remover alguns filtros.", "Видна только одна статья. Попробуйте снять фильтры."],
  "No direct citations in this selection.": ["在当前范围内未找到直接引用。", "この範囲に直接引用はありません。", "선택한 범위에 직접 인용이 없습니다.", "Keine direkten Zitate in dieser Auswahl.", "Aucune citation directe dans cette sélection.", "No hay citas directas en esta selección.", "Não há citações diretas nesta seleção.", "В этой выборке нет прямых цитирований."],
  "No connected papers in this selection.": ["当前范围内未找到相连文献。", "この範囲に関連論文はありません。", "선택한 범위에 연결된 논문이 없습니다.", "Keine verknüpften Arbeiten in dieser Auswahl.", "Aucun article lié dans cette sélection.", "No hay artículos vinculados en esta selección.", "Não há artigos relacionados nesta seleção.", "В этой выборке нет связанных статей."],
  "Reference DOIs": ["参考文献 DOI", "参考文献の DOI", "참고문헌 DOI", "DOIs der Quellen", "DOI des références", "DOI de las referencias", "DOI das referências", "DOI источников"],
  // Projects
  "Overview": ["项目全景", "プロジェクト概要", "프로젝트 개요", "Übersicht", "Vue d’ensemble", "Descripción general", "Visão geral", "Обзор"],
  "References": ["引用仓库", "参照リポジトリ", "참조 저장소", "Referenzen", "Références", "Referencias", "Referências", "Ссылки"],
  "Dependencies": ["依赖", "依存関係", "종속성", "Abhängigkeiten", "Dépendances", "Dependencias", "Dependências", "Зависимости"],
  "Code search": ["代码搜索", "コード検索", "코드 검색", "Codesuche", "Recherche de code", "Búsqueda de código", "Pesquisa de código", "Поиск кода"],
  "README search": ["提及搜索", "README 検索", "README 검색", "README-Suche", "Recherche dans les README", "Búsqueda en README", "Pesquisa em README", "Поиск в README"],
  "Reading GitHub…": ["正在读取 GitHub…", "GitHub を読み込み中…", "GitHub 읽는 중…", "GitHub wird gelesen …", "Lecture de GitHub…", "Leyendo GitHub…", "Lendo o GitHub…", "Чтение GitHub…"],
  "Arrows show forks, references or dependencies. Dashes mean a shared idea only.": ["箭头表示 Fork、引用或依赖方向，虚线仅表示同一灵感。", "矢印は Fork、参照、依存関係の方向を示します。破線は同じアイデアだけを表します。", "화살표는 Fork, 참조 또는 종속성 방향을 나타냅니다. 점선은 같은 아이디어만 의미합니다.", "Pfeile zeigen die Richtung von Forks, Referenzen oder Abhängigkeiten. Gestrichelt bedeutet nur gleiche Idee.", "Les flèches indiquent les forks, références ou dépendances. Les pointillés indiquent uniquement une idée commune.", "Las flechas muestran la dirección de forks, referencias o dependencias. Las líneas discontinuas indican solo una idea compartida.", "As setas mostram a direção de forks, referências ou dependências. Linhas tracejadas indicam apenas uma ideia em comum.", "Стрелки показывают направление fork, ссылок или зависимостей. Пунктир означает только общую идею."],
  "Upstream → fork. Sampled by descending stars.": ["上游仓库 → Fork。按 Star 从高到低抽样。", "上流リポジトリ → Fork。Star の多い順に抽出。", "상위 저장소 → Fork. Star 내림차순으로 샘플링합니다.", "Upstream → Fork. Nach Stars absteigend ausgewählt.", "Dépôt amont → fork. Échantillon trié par nombre d’étoiles.", "Repositorio upstream → fork. Muestra ordenada por estrellas.", "Repositório upstream → fork. Amostra ordenada por estrelas.", "Исходный репозиторий → fork. Выборка по убыванию числа звёзд."],
  "Mentioning → mentioned. Search matches do not prove a dependency.": ["提及方 → 被提及方。搜索命中不代表依赖。", "言及元 → 言及先。検索結果は依存関係を証明しません。", "언급한 저장소 → 언급된 저장소. 검색 결과가 종속성을 증명하지는 않습니다.", "Erwähnend → erwähnt. Suchtreffer belegen keine Abhängigkeit.", "Article qui mentionne → article mentionné. Un résultat de recherche ne prouve pas une dépendance.", "Quien menciona → mencionado. Una coincidencia de búsqueda no prueba una dependencia.", "Quem menciona → mencionado. Um resultado de pesquisa não prova uma dependência.", "Упоминающий → упомянутый. Совпадение поиска не доказывает зависимость."],
  " No GitHub credentials: README search only.": [" 未配置 GitHub 凭据，仅检索 README。", " GitHub 認証情報がないため、README のみ検索します。", " GitHub 인증 정보가 없어 README만 검색합니다.", " Keine GitHub-Zugangsdaten: nur README-Suche.", " Aucun identifiant GitHub : recherche dans les README uniquement.", " Sin credenciales de GitHub: solo se busca en README.", " Sem credenciais do GitHub: somente pesquisa em README.", " Нет учётных данных GitHub: поиск только в README."],
  "Project → direct dependency. Only direct GitHub SBOM entries with identifiable repositories are plotted.": ["项目 → 直接依赖。只画 GitHub SBOM 中能定位到仓库的直接依赖。", "プロジェクト → 直接依存。GitHub SBOM でリポジトリを特定できる直接依存のみ表示します。", "프로젝트 → 직접 종속성. GitHub SBOM에서 저장소를 확인할 수 있는 직접 종속성만 표시합니다.", "Projekt → direkte Abhängigkeit. Nur direkte SBOM-Abhängigkeiten mit identifizierbarem GitHub-Repository werden angezeigt.", "Projet → dépendance directe. Seules les dépendances directes du SBOM GitHub associées à un dépôt sont affichées.", "Proyecto → dependencia directa. Solo se muestran dependencias directas del SBOM de GitHub con repositorio identificable.", "Projeto → dependência direta. Apenas dependências diretas do SBOM do GitHub com repositório identificável são exibidas.", "Проект → прямая зависимость. Показаны только прямые зависимости SBOM GitHub с определяемым репозиторием."],
  "Analyze repository": ["分析仓库", "リポジトリを分析", "저장소 분석", "Repository analysieren", "Analyser le dépôt", "Analizar repositorio", "Analisar repositório", "Анализировать репозиторий"],
  "Repository relationships": ["仓库关系", "リポジトリの関係", "저장소 관계", "Repository-Beziehungen", "Relations entre dépôts", "Relaciones del repositorio", "Relações do repositório", "Связи репозитория"],
  "Reference direction": ["引用方向", "参照方向", "참조 방향", "Referenzrichtung", "Sens de la référence", "Dirección de referencia", "Direção da referência", "Направление ссылки"],
  "Both directions": ["全部方向", "すべての方向", "양방향", "Beide Richtungen", "Les deux directions", "Ambas direcciones", "Ambas as direções", "Оба направления"],
  "Mentions this project": ["提及本项目", "このプロジェクトを言及", "이 프로젝트를 언급", "Erwähnt dieses Projekt", "Mentionne ce projet", "Menciona este proyecto", "Menciona este projeto", "Упоминает этот проект"],
  "Mentioned by this project": ["本项目提及", "このプロジェクトが言及", "이 프로젝트가 언급", "Von diesem Projekt erwähnt", "Mentionné par ce projet", "Mencionado por este proyecto", "Mencionado por este projeto", "Упоминается этим проектом"],
  "Refresh graph": ["更新关系", "関係を更新", "관계 새로고침", "Beziehungen aktualisieren", "Actualiser le graphe", "Actualizar relaciones", "Atualizar relações", "Обновить связи"],
  "Repository network": ["开源项目关系图", "オープンソースプロジェクトの関係図", "오픈 소스 프로젝트 관계도", "Netzwerk der Open-Source-Projekte", "Réseau de projets open source", "Red de proyectos de código abierto", "Rede de projetos de código aberto", "Сеть проектов с открытым исходным кодом"],
  "Size = stars": ["圆越大，Star 越多", "大きい円ほど Star が多い", "원이 클수록 Star가 많습니다", "Größe = Stars", "Taille = étoiles", "Tamaño = estrellas", "Tamanho = estrelas", "Размер = число звёзд"],
  "Up to 12 per sample, separately for each reference direction. Hollow = unknown stars.": ["每组最多展示 12 条样本，引用按方向分组。空心点表示 Star 未知。", "各サンプルは最大 12 件です。参照方向ごとに分けています。中抜きの点は Star 不明を示します。", "샘플마다 최대 12개를 표시하며 참조 방향별로 나눕니다. 빈 원은 Star를 알 수 없다는 뜻입니다.", "Bis zu 12 je Stichprobe, getrennt nach Referenzrichtung. Hohl bedeutet unbekannte Stars.", "Jusqu’à 12 éléments par échantillon, séparés par sens de référence. Un cercle vide signifie que les étoiles sont inconnues.", "Hasta 12 por muestra, separados por dirección de referencia. Un círculo vacío indica estrellas desconocidas.", "Até 12 por amostra, separados por direção de referência. Círculo vazio indica estrelas desconhecidas.", "До 12 элементов в выборке, отдельно по направлению ссылок. Пустой круг означает неизвестное число звёзд."],
  "Some sources unavailable": ["部分来源不可用", "一部のソースを利用できません", "일부 소스를 사용할 수 없음", "Einige Quellen nicht verfügbar", "Certaines sources sont indisponibles", "Algunas fuentes no están disponibles", "Algumas fontes indisponíveis", "Некоторые источники недоступны"],
  "Shared idea · not GitHub evidence": ["同一灵感 · 非 GitHub 证据", "同じアイデア・GitHub の証拠ではありません", "같은 아이디어 · GitHub 근거 아님", "Gleiche Idee · kein GitHub-Beleg", "Même idée · pas une preuve GitHub", "Misma idea · no es evidencia de GitHub", "Mesma ideia · não é evidência do GitHub", "Общая идея · не доказательство GitHub"],
  "Forked from": ["上游仓库", "Fork 元", "Fork한 원본", "Geforkt von", "Forké depuis", "Bifurcado de", "Fork a partir de", "Ответвлено от"],
  "Fork of this project": ["从此项目 Fork", "このプロジェクトから Fork", "이 프로젝트에서 Fork", "Fork dieses Projekts", "Fork de ce projet", "Fork de este proyecto", "Fork deste projeto", "Fork этого проекта"],
  " · Pushed ": [" · 推送于 ", " · プッシュ：", " · 푸시됨 ", " · Gepusht am ", " · Poussé le ", " · Último push ", " · Enviado em ", " · Отправлено "],
  "Depends on": ["直接依赖", "直接依存", "직접 종속", "Hängt ab von", "Dépend de", "Depende de", "Depende de", "Зависит от"],
  "Depends on this repository": ["依赖此仓库", "このリポジトリに依存", "이 저장소에 종속", "Hängt von diesem Repository ab", "Dépend de ce dépôt", "Depende de este repositorio", "Depende deste repositório", "Зависит от этого репозитория"],
  "README link": ["README 链接", "README のリンク", "README 링크", "README-Link", "Lien README", "Enlace del README", "Link do README", "Ссылка в README"],
  "README match": ["README 搜索命中", "README の検索一致", "README 검색 일치", "README-Treffer", "Correspondance README", "Coincidencia en README", "Correspondência no README", "Совпадение в README"],
  "Mentions": ["提及了", "言及", "언급함", "Erwähnt", "Mentionne", "Menciona", "Menciona", "Упоминает"],
  "Mentions this repository": ["提及此仓库", "このリポジトリを言及", "이 저장소를 언급", "Erwähnt dieses Repository", "Mentionne ce dépôt", "Menciona este repositorio", "Menciona este repositório", "Упоминает этот репозиторий"],
  "Tracked project": ["跟踪项目", "追跡中のプロジェクト", "추적 프로젝트", "Verfolgtes Projekt", "Projet suivi", "Proyecto seguido", "Projeto acompanhado", "Отслеживаемый проект"],
  "Related repository": ["关联仓库", "関連リポジトリ", "관련 저장소", "Verknüpftes Repository", "Dépôt associé", "Repositorio relacionado", "Repositório relacionado", "Связанный репозиторий"],
  "Project details": ["项目详情", "プロジェクトの詳細", "프로젝트 세부 정보", "Projektdetails", "Détails du projet", "Detalles del proyecto", "Detalhes do projeto", "Сведения о проекте"],
  "Analyze this project": ["分析此项目", "このプロジェクトを分析", "이 프로젝트 분석", "Dieses Projekt analysieren", "Analyser ce projet", "Analizar este proyecto", "Analisar este projeto", "Анализировать этот проект"],
  "Visible links": ["可见关系", "表示中の関係", "표시된 연결", "Sichtbare Verbindungen", "Liens visibles", "Enlaces visibles", "Ligações visíveis", "Видимые связи"],
  "Source": ["证据", "ソース", "출처", "Quelle", "Source", "Fuente", "Fonte", "Источник"],
  "No links to show. Switch types or refresh the graph.": ["未找到可显示的关系，可切换类型或更新关系。", "表示できる関係がありません。種類を切り替えるか、グラフを更新してください。", "표시할 연결이 없습니다. 유형을 바꾸거나 관계를 새로고침하세요.", "Keine Verbindungen zum Anzeigen. Wechsle den Typ oder aktualisiere den Graphen.", "Aucun lien à afficher. Changez de type ou actualisez le graphe.", "No hay enlaces que mostrar. Cambia de tipo o actualiza el grafo.", "Não há ligações para exibir. Altere o tipo ou atualize o grafo.", "Нет связей для отображения. Смените тип или обновите граф."],
  "{0} of {1} sampled forks had pushes in the last 30 days.": ["抽样的 {1} 个 Fork 中，{0} 个近 30 天有推送。", "抽出した {1} 件の Fork のうち、{0} 件は過去 30 日にプッシュされました。", "샘플링한 Fork {1}개 중 {0}개가 최근 30일 내 푸시되었습니다.", "Bei {0} von {1} ausgewählten Forks gab es in den letzten 30 Tagen Pushes.", "Parmi les {1} forks échantillonnés, {0} ont reçu un push au cours des 30 derniers jours.", "De los {1} forks muestreados, {0} tuvieron actividad de push en los últimos 30 días.", "Dos {1} forks amostrados, {0} receberam push nos últimos 30 dias.", "У {0} из {1} выбранных fork были отправки за последние 30 дней."],
  "Found mentions in {0} repositories.": ["检索到 {0} 个仓库提及本项目。", "このプロジェクトへの言及が {0} 件のリポジトリで見つかりました。", "이 프로젝트를 언급한 저장소 {0}개를 찾았습니다.", "Erwähnungen in {0} Repositories gefunden.", "{0} dépôts mentionnent ce projet.", "Se encontraron menciones en {0} repositorios.", "Foram encontradas menções em {0} repositórios.", "Упоминания найдены в репозиториях: {0}."],
  "No incoming mentions found in this search.": ["本次检索未发现提及本项目的仓库。", "今回の検索では、このプロジェクトへの言及は見つかりませんでした。", "이번 검색에서 이 프로젝트를 언급한 저장소를 찾지 못했습니다.", "In dieser Suche wurden keine eingehenden Erwähnungen gefunden.", "Aucune mention entrante trouvée dans cette recherche.", "No se encontraron menciones entrantes en esta búsqueda.", "Nenhuma menção recebida foi encontrada nesta pesquisa.", "В этом поиске входящих упоминаний не найдено."],
  "README links to {0} repositories.": ["README 链接到 {0} 个仓库。", "README から {0} 件のリポジトリにリンクしています。", "README가 저장소 {0}개로 연결됩니다.", "README verlinkt {0} Repositories.", "Le README contient des liens vers {0} dépôts.", "El README enlaza a {0} repositorios.", "O README contém links para {0} repositórios.", "README содержит ссылки на репозитории: {0}."],
  "{0} direct SBOM packages map to {1} identifiable repositories.": ["SBOM 列出 {0} 个直接依赖项，可定位到 {1} 个仓库。", "SBOM の {0} 件の直接依存パッケージのうち、{1} 件をリポジトリとして特定できます。", "SBOM의 직접 패키지 {0}개 중 {1}개를 저장소로 확인할 수 있습니다.", "{0} direkte SBOM-Pakete lassen sich {1} identifizierbaren Repositories zuordnen.", "{0} paquets directs du SBOM correspondent à {1} dépôts identifiables.", "{0} paquetes directos del SBOM corresponden a {1} repositorios identificables.", "{0} pacotes diretos do SBOM correspondem a {1} repositórios identificáveis.", "Прямые пакеты SBOM: {0}, из них репозитории определены для {1}."],
  "Refresh failed, showing cached data: ": ["更新失败，正在显示缓存：", "更新に失敗したため、キャッシュを表示しています：", "새로고침에 실패하여 캐시를 표시합니다: ", "Aktualisierung fehlgeschlagen, Cache wird angezeigt: ", "Échec de l’actualisation, affichage du cache : ", "La actualización falló, se muestra la caché: ", "Falha ao atualizar, mostrando o cache: ", "Обновление не удалось, показаны данные из кэша: "],
  "Local data only: ": ["仅显示本地信息：", "ローカルデータのみ：", "로컬 데이터만 표시: ", "Nur lokale Daten: ", "Données locales uniquement : ", "Solo datos locales: ", "Somente dados locais: ", "Только локальные данные: "],
  "Open issues + PRs": ["未关议题及 PR", "未解決 Issue と PR", "열린 이슈 및 PR", "Offene Issues + PRs", "Issues et PR ouverts", "Issues y PR abiertos", "Issues e PRs abertos", "Открытые issues и PR"],
  "Subscribers": ["订阅者", "購読者", "구독자", "Abonnenten", "Abonnés", "Suscriptores", "Assinantes", "Подписчики"]
};

const localeIndexes = {zh: 0, ja: 1, ko: 2, de: 3, fr: 4, es: 5, pt: 6, ru: 7};
const replaceValue = (template, values) => template.replace(/\{(\d+)\}/g, (_, i) => values[Number(i)] ?? "");
const localized = (key, language, ...values) => {
  const row = messages[key];
  if (!row) return null;
  const index = localeIndexes[language];
  return index == null ? null : replaceValue(row[index], values);
};

// Translate the existing Chinese/English pair used by the map. Dynamic labels
// retain their numbers while the stable sentence is looked up in this table.
export function translate(language, zh, en) {
  if (language === "zh") return zh;
  if (language === "en" || !language) return en;
  const exact = localized(en, language);
  if (exact != null) return exact;
  let match;
  if ((match = en.match(/^First (\d+) only · $/))) return `${localized("First {0} only", language, match[1])} · `;
  if ((match = en.match(/^(\d+) links$/))) return localized("Links: {0}", language, match[1]) ?? en;
  if ((match = en.match(/^External (\d+)$/))) return localized("External {0}", language, match[1]) ?? en;
  if ((match = en.match(/^(\d+) shared references$/))) return localized("Shared references: {0}", language, match[1]) ?? en;
  if ((match = en.match(/^(\d+) shared citers$/))) return localized("Shared citers: {0}", language, match[1]) ?? en;
  if ((match = en.match(/^(\d+) hops$/))) return localized("Hops: {0}", language, match[1]) ?? en;
  if ((match = en.match(/^(\d+) of (\d+) sampled forks had pushes in the last 30 days\.$/))) return localized("{0} of {1} sampled forks had pushes in the last 30 days.", language, match[1], match[2]) ?? en;
  if ((match = en.match(/^Found mentions in (\d+) repositories\.$/))) return localized("Found mentions in {0} repositories.", language, match[1]) ?? en;
  if ((match = en.match(/^README links to (\d+) repositories\.$/))) return localized("README links to {0} repositories.", language, match[1]) ?? en;
  if ((match = en.match(/^(\d+) direct SBOM packages map to (\d+) identifiable repositories\.$/))) return localized("{0} direct SBOM packages map to {1} identifiable repositories.", language, match[1], match[2]) ?? en;
  return en;
}
