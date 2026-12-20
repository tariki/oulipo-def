# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/lemma_filter.py
"""置換先から除外する語のリストで、自動で選ばない語義を決める(ExcludedLemmaFilter)。

PRDのF2「置換先から除外する語」と機能設計書「Sense」の auto_selectable。S+7との違い: 見出し語を
除くのではなく、定義文にリストの語を含む概念の語義を、自動では選ばない語義にする。
"""

from collections.abc import Mapping, Set
from pathlib import Path

from deflitbuilder.errors import BuildError


def read_excluded_lemmas(path: Path) -> frozenset[str]:
    """除外リストを読む。1行1語で、# 以降はコメント。前後の空白と空行は無視する。

    Args:
        path: リストのファイル(data/excluded-lemmas.txt)。

    Returns:
        除外する語の集合。

    Raises:
        BuildError: ファイルが無い、または1語も無いとき(リストを入れ忘れたまま公開しないため)。
    """
    if not path.is_file():
        raise BuildError(f"置換先から除外する語のリストがありません: {path}")
    words = frozenset(
        word
        # BOM付きのUTF-8で保存されても、先頭の語に BOM が付かないようにする
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if (word := line.split("#", 1)[0].strip())
    )
    if not words:
        raise BuildError(f"置換先から除外する語のリストに語がありません: {path}")
    return words


def find_unselectable(definitions: Mapping[str, str], excluded: Set[str]) -> frozenset[str]:
    """語義を自動では選ばない概念を見つける。

    定義文が空の概念(括弧書きを除いて空になったもの。機能設計書「5. 定義文の事前解析」)と、
    定義文にリストの語のどれかを文字列として含む概念。部分一致のため関係の無い概念が外れることが
    あるが、安全側に倒す(機能設計書「Sense」の制約)。

    Args:
        definitions: 概念ID → 表示用の定義文(加工した後の Synset.definition)。
        excluded: 除外する語。

    Returns:
        自動では選ばない概念IDの集合。
    """
    # 本物のリスト(数十語)と約5.5万概念では、1語ずつ探しても十分に速い
    return frozenset(
        synset_id
        for synset_id, definition in definitions.items()
        if not definition or any(word in definition for word in excluded)
    )
