"""変換用辞書のバージョン。

変換結果が変わる変更(docs/repository-structure.md「辞書のバージョンを上げる条件」)では、
両方を更新する(docs/development-guidelines.md「変換用辞書を変えるときの手順」)。
"""

from typing import Final

# YYYY.MM.patch。同じ月ならpatchを1つ上げ、月が変わったら0にする
DICTIONARY_VERSION: Final = "2026.12.0"
# そのバージョンを決めた日(DictionaryMeta.built_at)。ビルドの決定性のため実行時刻は使わない
BUILT_AT: Final = "2026-12-14"
# 元データ(DictionaryMeta.wordnet_version)。data/wnjpn.db.sha256 と合わせる
WORDNET_VERSION: Final = "wnjpn-1.1"
