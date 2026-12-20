# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/dictionary_builder.py
"""日本語WordNetとSudachiから変換用辞書を作る(DictionaryBuilder)。

機能設計書「DictionaryBuilder」の処理を順に呼ぶ。S+7との違い: 読みと兄弟の関係の代わりに、
定義文を解析して body と ending に分ける。除外リストは見出し語ではなく語義の選び方に使う。
"""

import hashlib
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from deflit.adapters.tokenizer import Tokenizer
from deflit.domain.dictionary import DictionaryMeta, EndingClass, Lemma, Sense, Synset
from deflit.domain.token import WordPos
from deflit.logging_config import log_app
from deflit.repositories.dictionary_schema import FORMAT_VERSION
from deflit.services.word_extractor import WordExtractor
from deflitbuilder.build_report import BuildReport, check_usable_ratio, summarize_senses
from deflitbuilder.definition_analyzer import AnalyzedDefinition, DefinitionAnalyzer
from deflitbuilder.dictionary_writer import DictionaryContents, write_dictionary
from deflitbuilder.excluded_lemma_filter import find_unselectable, read_excluded_lemmas
from deflitbuilder.lemma_indexer import LemmaIndexer
from deflitbuilder.sense_ranker import rank_senses
from deflitbuilder.version import BUILT_AT, DICTIONARY_VERSION, WORDNET_VERSION
from deflitbuilder.wordnet_reader import WordNetData, read_wordnet


class DictionaryBuilder:
    """変換用辞書を作る。"""

    def __init__(
        self,
        tokenizer: Tokenizer,
        sudachidict_version: str,
        wordnet_license: str,
        sudachipy_version: str = "unknown",
    ) -> None:
        """ビルドに使う部品を受け取る。

        Args:
            tokenizer: 定義文の解析に使う形態素解析。
            sudachidict_version: 定義文の解析に使うSudachiDict(例: "core-20261015")。
            wordnet_license: 日本語WordNetのライセンス全文(変換用辞書の meta に入れる)。
            sudachipy_version: SudachiPy の版(ビルドの報告に書く。例: "0.7.0")。
        """
        self._tokenizer = tokenizer
        self._sudachidict_version = sudachidict_version
        self._sudachipy_version = sudachipy_version
        self._wordnet_license = wordnet_license

    def build(self, wordnet_db: Path, excluded_lemmas: Path, output: Path) -> BuildReport:
        """変換用辞書を作って書き出す。

        Args:
            wordnet_db: 日本語WordNet(wnjpn.db)。
            excluded_lemmas: 置換先から除外する語のリスト。
            output: 変換用辞書の出力先。

        Returns:
            ビルドの報告。

        Raises:
            BuildError: 入力が無い・不正、自動で選べる語義が無い見出し語が1%を超える、または
                整合性の検査に失敗したとき。出力先は変えない。
        """
        # リストの入れ忘れに早く気付くよう、大きな元データより先に読む
        excluded = read_excluded_lemmas(excluded_lemmas)
        wordnet = read_wordnet(wordnet_db)
        indexer = LemmaIndexer(wordnet.lemma_synsets)
        analyzed = self._analyze(wordnet, indexer)
        unselectable = find_unselectable(
            {synset_id: a.definition for synset_id, a in analyzed.items()}, excluded
        )
        senses = _rank(indexer.lemmas, wordnet, unselectable)
        stats = summarize_senses(senses)
        check_usable_ratio(stats)  # 書き出す前に確かめ、超えたら出力先を変えない
        synsets = _synsets(
            analyzed, _pos_of_synsets(wordnet), indexer.representative_lemmas(wordnet.lemma_synsets)
        )
        meta = self._meta(indexer.lemmas, len(synsets))
        write_dictionary(
            DictionaryContents(indexer.lemmas, synsets, senses, meta, self._wordnet_license),
            output,
        )
        return BuildReport(
            meta=meta,
            excluded_list_size=len(excluded),
            non_auto_selectable_sense_count=stats.non_auto_selectable_sense_count,
            no_usable_sense_lemma_count=stats.no_usable_sense_lemma_count,
            no_usable_sense_lemma_ratio=stats.no_usable_sense_lemma_ratio,
            empty_definition_count=sum(not a.definition for a in analyzed.values()),
            ending_class_counts=_ending_class_counts(synsets),
            parenthetical_removed_count=sum(a.parenthetical_removed for a in analyzed.values()),
            sudachipy_version=self._sudachipy_version,
            wordnet_sha256=_sha256(wordnet_db),
        )

    def _analyze(
        self, wordnet: WordNetData, indexer: LemmaIndexer
    ) -> dict[str, AnalyzedDefinition]:
        analyzer = DefinitionAnalyzer(WordExtractor(self._tokenizer, indexer))
        log_app("定義文の解析を始めます", definition_count=len(wordnet.definitions))
        started = time.perf_counter()
        analyzed = {
            synset_id: analyzer.analyze(definition)
            for synset_id, definition in wordnet.definitions.items()
        }
        log_app(
            "定義文の解析が終わりました",
            definition_count=len(analyzed),
            duration_seconds=round(time.perf_counter() - started, 1),
        )
        return analyzed

    def _meta(self, lemmas: Sequence[Lemma], synset_count: int) -> DictionaryMeta:
        by_pos = Counter(lemma.pos for lemma in lemmas)
        return DictionaryMeta(
            dictionary_version=DICTIONARY_VERSION,
            wordnet_version=WORDNET_VERSION,
            sudachidict_version=self._sudachidict_version,
            built_at=BUILT_AT,
            format_version=FORMAT_VERSION,
            lemma_count=len(lemmas),
            lemma_count_by_pos={pos: by_pos[pos] for pos in ("a", "n", "v")},
            synset_count=synset_count,
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rank(
    lemmas: Sequence[Lemma], wordnet: WordNetData, unselectable: frozenset[str]
) -> list[Sense]:
    return [
        sense
        for lemma in lemmas
        for sense in rank_senses(
            lemma.id,
            wordnet.lemma_synsets[lemma.pos, lemma.surface],
            wordnet.english_frequencies,
            unselectable,
        )
    ]


def _pos_of_synsets(wordnet: WordNetData) -> dict[str, WordPos]:
    # 概念の品詞は、その概念を語義に持つ見出し語の品詞(概念IDの末尾と同じことを読み込みで確かめた)
    return {
        synset_id: pos
        for (pos, _surface), synset_ids in wordnet.lemma_synsets.items()
        for synset_id in synset_ids
    }


def _synsets(
    analyzed: Mapping[str, AnalyzedDefinition],
    pos_of: Mapping[str, WordPos],
    representatives: Mapping[str, str],
) -> list[Synset]:
    return [
        Synset(
            id=synset_id,
            pos=pos_of[synset_id],
            definition=a.definition,
            body=a.body,
            ending=a.ending,
            representative_lemma=representatives[synset_id],
        )
        for synset_id, a in analyzed.items()
    ]


def _ending_class_counts(synsets: Sequence[Synset]) -> dict[WordPos, dict[EndingClass, int]]:
    """品詞ごとの定義文の末尾の種類の数。末尾の語が無い(空の)定義文は数えない。"""
    counts: dict[WordPos, Counter[EndingClass]] = {}
    for synset in synsets:
        if synset.ending is not None:
            counts.setdefault(synset.pos, Counter())[synset.ending.ending_class] += 1
    return {pos: dict(sorted(counts[pos].items())) for pos in sorted(counts)}
