# 流用元: oulipo-s-7@b2c3771 server/src/s7/domain/transform.py
"""段の展開の中間の型と結果の型。

機能設計書「6. 段の展開」の「中間の型」と、「変換リクエストとレスポンス(APIの型)」の WordStatus。
サービスどうしが型のためだけに互いを取り込まないよう、ここにまとめる。
"""

from dataclasses import dataclass
from typing import Literal

from deflit.domain.token import Token

# 語が次の段でどうなったか(PRDの5つの状態と、最も深い段の unexpanded)
WordStatus = Literal[
    "replaced",
    "not_in_dictionary",
    "cannot_inflect",
    "no_usable_sense",
    "excluded",
    "unexpanded",
]

# 打ち切りの理由。値を増やすことはAPIの互換性の無い変更(機能設計書「APIの互換性」)
TruncationReason = Literal["stage_too_long"]


@dataclass(frozen=True, slots=True)
class StageToken:
    """段の中の Token と、前の段との対応。

    Attributes:
        token: Token。
        origin: 前の段のどの語(word_index)の定義文から来たか。
        carried_from: 前の段から置き換わらずに引き継いだ語なら、前の段での word_index。
    """

    token: Token
    origin: int | None
    carried_from: int | None


@dataclass(frozen=True, slots=True)
class StageTokens:
    """1つの段。作った後に書き換えない。

    Attributes:
        depth: 段の深さ(原文は0)。
        tokens: 段の中身。語には先頭から0始まりの word_index を数えて対応させる。
        char_count: 段の文字数(コードポイント数)。
    """

    depth: int
    tokens: tuple[StageToken, ...]
    char_count: int


@dataclass(frozen=True, slots=True)
class WordOutcome:
    """段の中の語が、次の段でどうなったか。

    Attributes:
        status: 状態。
        synset_id: 次の段で使った語義の概念ID。replaced のときだけ。
        representative_lemma: その概念の代表語(系譜の表示用)。replaced のときだけ。
    """

    status: WordStatus
    synset_id: str | None
    representative_lemma: str | None


@dataclass(frozen=True, slots=True)
class ExpansionResult:
    """1段分の展開の結果。

    Attributes:
        outcomes: 元の段の語ごと(word_index の順)の、次の段での扱い。
        next_stage: 作った次の段。打ち切ったらNone。
        generated_chars: 作った文字数(打ち切った場合は、超えた時点までに作った分)。
    """

    outcomes: tuple[WordOutcome, ...]
    next_stage: StageTokens | None
    generated_chars: int


@dataclass(frozen=True, slots=True)
class Truncation:
    """打ち切りの情報(PRDのF3)。

    Attributes:
        depth: 作らなかった最初の段の深さ(作れた最も深い段の深さ + 1)。
        reason: 打ち切った理由。
    """

    depth: int
    reason: TruncationReason


@dataclass(frozen=True, slots=True)
class TransformResult:
    """変換の結果。

    Attributes:
        stages: 深さ0から作れた最も深い段まで。
        outcomes: 段ごとの語の扱い。最も深い段はすべて unexpanded。
        truncation: 打ち切りの情報。無ければNone。
        generated_chars: 利用制限の「生成した文字数」に記録する値。
    """

    stages: tuple[StageTokens, ...]
    outcomes: tuple[tuple[WordOutcome, ...], ...]
    truncation: Truncation | None
    generated_chars: int
