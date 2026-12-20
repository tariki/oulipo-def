# 流用元: oulipo-s-7@b2c3771 server/tests/fixtures/sample_wordnet.py
"""テスト用の小さな日本語WordNet(wnjpn_sample.sql)と、それに合わせた除外リスト。"""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Final

SAMPLE_SQL: Final = Path(__file__).with_name("wnjpn_sample.sql")

# 「禁止語」は 92000003-v の定義文に含まれる。「存在しない語」はどの定義文にも無い
# (リストの語数には数える)
SAMPLE_EXCLUDED: Final = "# テスト用\n禁止語\n存在しない語  # 前後の空白とコメントは無視する\n\n"


def create_sample_wordnet(path: Path) -> Path:
    """wnjpn_sample.sql から wnjpn.db の代わりになるSQLiteのファイルを作る。"""
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(SAMPLE_SQL.read_text(encoding="utf-8"))
    return path
