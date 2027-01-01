"""Supported output languages, local comparison explanations and tray labels.

API field names, category values and stored run statuses stay language-neutral
or retain their original values so existing dashboards can read the same data.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    # Model instructions are in Chinese. Only allow these literal names in a prompt.
    prompt_name: str
    unknown_summary: str
    no_views: str
    pair: str
    brief: str
    modules: str
    module_score: str
    tray_open: str
    tray_quit: str


LANGUAGES = {
    "en": Language(
        prompt_name="英文",
        unknown_summary="Insufficient information",
        no_views="No shared repository views.",
        pair="Cosine similarity between two sampled repositories.",
        brief="Compared against the project description.",
        modules="Compared against the mean module vector.",
        module_score="Module text cosine similarity",
        tray_open="Open Idea Auto Collector",
        tray_quit="Quit",
    ),
    "zh": Language(
        prompt_name="中文",
        unknown_summary="主要功能资料不足",
        no_views="没有可对比的共同仓库视图。",
        pair="两个仓库的抽样视图拼接后计算余弦相似度。",
        brief="按本项目功能说明比较。",
        modules="按各模块的平均向量比较。",
        module_score="模块文本相似度",
        tray_open="打开灵感收集器",
        tray_quit="退出",
    ),
    "ja": Language(
        prompt_name="日语",
        unknown_summary="情報が不足しています",
        no_views="比較できる共通のリポジトリビューがありません。",
        pair="2つのリポジトリから抽出したサンプル間のコサイン類似度です。",
        brief="プロジェクトの機能説明と比較しました。",
        modules="各モジュールの平均ベクトルと比較しました。",
        module_score="モジュールの説明文のコサイン類似度",
        tray_open="Idea Auto Collector を開く",
        tray_quit="終了",
    ),
    "ko": Language(
        prompt_name="韩语",
        unknown_summary="정보가 부족합니다",
        no_views="두 저장소에서 비교할 수 있는 공통 뷰가 없습니다.",
        pair="두 저장소에서 추출한 표본 간의 코사인 유사도입니다.",
        brief="프로젝트의 기능 설명과 비교했습니다.",
        modules="모듈의 평균 벡터와 비교했습니다.",
        module_score="모듈 텍스트의 코사인 유사도",
        tray_open="Idea Auto Collector 열기",
        tray_quit="종료",
    ),
    "de": Language(
        prompt_name="德语",
        unknown_summary="Unzureichende Informationen",
        no_views="Keine gemeinsamen Repository-Ansichten für den Vergleich.",
        pair="Kosinusähnlichkeit der Stichproben aus beiden Repositorys.",
        brief="Vergleich mit der Projektbeschreibung.",
        modules="Vergleich mit dem mittleren Vektor aller Module.",
        module_score="Kosinusähnlichkeit des Modultexts",
        tray_open="Idea Auto Collector öffnen",
        tray_quit="Beenden",
    ),
    "fr": Language(
        prompt_name="法语",
        unknown_summary="Informations insuffisantes",
        no_views="Les dépôts n’ont aucune vue commune à comparer.",
        pair="Similarité cosinus entre les échantillons des deux dépôts.",
        brief="Comparaison avec la description du projet.",
        modules="Comparaison avec le vecteur moyen des modules.",
        module_score="Similarité cosinus du texte du module",
        tray_open="Ouvrir Idea Auto Collector",
        tray_quit="Quitter",
    ),
    "es": Language(
        prompt_name="西班牙语",
        unknown_summary="Información insuficiente",
        no_views="Los repositorios no tienen vistas en común para comparar.",
        pair="Similitud del coseno entre las muestras de los dos repositorios.",
        brief="Comparación con la descripción del proyecto.",
        modules="Comparación con el vector medio de los módulos.",
        module_score="Similitud del coseno del texto del módulo",
        tray_open="Abrir Idea Auto Collector",
        tray_quit="Salir",
    ),
    "pt": Language(
        prompt_name="葡萄牙语",
        unknown_summary="Informações insuficientes",
        no_views="Os repositórios não têm visões em comum para comparar.",
        pair="Similaridade de cosseno entre as amostras dos dois repositórios.",
        brief="Comparação com a descrição do projeto.",
        modules="Comparação com o vetor médio dos módulos.",
        module_score="Similaridade de cosseno do texto do módulo",
        tray_open="Abrir Idea Auto Collector",
        tray_quit="Sair",
    ),
    "ru": Language(
        prompt_name="俄语",
        unknown_summary="Недостаточно информации",
        no_views="У репозиториев нет общих представлений для сравнения.",
        pair="Косинусное сходство выборок из двух репозиториев.",
        brief="Сравнение с описанием проекта.",
        modules="Сравнение со средним вектором модулей.",
        module_score="Косинусное сходство текста модуля",
        tray_open="Открыть Idea Auto Collector",
        tray_quit="Выйти",
    ),
}


def require_language(code: object) -> Language:
    """Reject malformed JSON values as well as unknown language codes."""
    if not isinstance(code, str) or code not in LANGUAGES:
        raise ValueError("请求字段无效")
    return LANGUAGES[code]
