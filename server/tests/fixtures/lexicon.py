"""小さな日本語WordNet(wnjpn_sample.sql)の概念IDの名前。中身の説明は wnjpn_sample.sql の冒頭。"""

from typing import Final

# 名詞
CAT: Final = "91000001-n"  # 猫・ネコ
CAT_BEAST: Final = "91000002-n"  # 猫(頻度が CAT と同点)
DOG: Final = "91000003-n"  # 犬
DOG_SPY: Final = "91000004-n"  # 犬(犬の1番目の語義)
INVOLVEMENT: Final = "91000005-n"  # 関与(名詞)
ANIMAL: Final = "91000006-n"  # 動物
LIBRARY: Final = "91000007-n"  # 図書館(末尾の括弧書き)
BANNED_WORD: Final = "91000008-n"  # 禁止語
THING: Final = "91000009-n"  # 物(定義文の前後に空白)
ASTERISK: Final = "91000010-n"  # 星印(記号で終わる)
MYSTERY_EMPTY: Final = "91000011-n"  # 謎(括弧書きだけ。加工すると空)
MYSTERY: Final = "91000012-n"  # 謎
RUNNER: Final = "91000013-n"  # 走者(名詞の定義文が動詞で終わる)
NO_JAPANESE_LEMMA: Final = "91000090-n"
# 動詞
VANISH: Final = "92000001-v"  # 消える
RUN: Final = "92000002-v"  # 走る
FLEE: Final = "92000003-v"  # 走る(定義文に除外リストの語)
INVOLVE: Final = "92000004-v"  # 関与(動詞)
ANGER: Final = "92000005-v"  # 怒る(末尾が「せる」)
HIDE: Final = "92000006-v"  # 隠れる(末尾が「ない」)
END: Final = "92000007-v"  # 完了(動詞。末尾が過去の「だ」)
# 形容詞
BEAUTIFUL: Final = "93000001-a"  # 美しい
SPLENDID: Final = "93000002-a"  # 立派
QUIET: Final = "93000003-a"  # 静か(末尾が形状詞 + 「だ」)
FAST: Final = "93000004-a"  # 速い(末尾が助詞)
# 副詞(読まない)
SLOWLY: Final = "94000001-r"
