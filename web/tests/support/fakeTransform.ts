/**
 * テスト用の変換の偽物(ユニットテストと E2E の両方で使う)。小さな辞書の規則で、
 * サーバーと同じ形の段と区切り(origin・carriedFrom)を作る。
 */

interface FakeWord {
  type: 'word';
  text: string;
}
type FakePiece = string | FakeWord;

const w = (text: string): FakeWord => ({ type: 'word', text });

/** 置き換える語と、その定義文(語と文字列の並び)。 */
const DEFINITIONS: Record<string, FakePiece[]> = {
  猫: [w('ネコ科'), 'の', w('動物')],
  動物: ['生きて動く', w('生き物')],
  生き物: ['命のある', w('物')],
  名前: ['人や物を', w('呼ぶ'), 'ための', w('言葉')],
  言葉: ['話したり書いたりする', w('語')],
};

/** 置き換えない語と、その状態。 */
const UNCHANGED: Record<string, 'not_in_dictionary' | 'cannot_inflect' | 'no_usable_sense'> = {
  ネコ科: 'not_in_dictionary',
  呼ぶ: 'not_in_dictionary',
  語: 'not_in_dictionary',
  早さ: 'cannot_inflect',
  物: 'no_usable_sense',
};

/** 文章の中で語として見つける表記(長いものを先に試す)。 */
const WORDS = [...Object.keys(DEFINITIONS), ...Object.keys(UNCHANGED)].sort(
  (a, b) => b.length - a.length,
);

export const FAKE_DICTIONARY_VERSION = '2026.12.0';
export const FAKE_MAX_STAGE_CHARS = 100_000;

interface Seg {
  type: 'text' | 'word';
  text: string;
  wordIndex?: number;
  origin?: number;
  carriedFrom?: number;
}

/** 置き換えない見出し語([P1: F6])。偽物では、見出し語は語の表記と同じ。 */
let excludedNow: ReadonlySet<string> = new Set();

function wordStatus(text: string, isLast: boolean): string {
  if (isLast) {
    return 'unexpanded';
  }
  if (excludedNow.has(text)) {
    return 'excluded';
  }
  return DEFINITIONS[text] === undefined ? (UNCHANGED[text] ?? 'not_in_dictionary') : 'replaced';
}

/** 文章を語と文字列に分ける(深さ0)。 */
function analyze(text: string): Seg[] {
  const segments: Seg[] = [];
  let rest = text;
  let plain = '';
  let wordIndex = 0;
  while (rest.length > 0) {
    const word = WORDS.find((candidate) => rest.startsWith(candidate));
    if (word === undefined) {
      plain += rest.charAt(0);
      rest = rest.slice(1);
      continue;
    }
    if (plain !== '') {
      segments.push({ type: 'text', text: plain });
      plain = '';
    }
    segments.push({ type: 'word', text: word, wordIndex });
    wordIndex += 1;
    rest = rest.slice(word.length);
  }
  if (plain !== '') {
    segments.push({ type: 'text', text: plain });
  }
  return segments;
}

/** 前の段から次の段を作る。 */
function expand(previous: readonly Seg[]): Seg[] {
  const next: Seg[] = [];
  let wordIndex = 0;
  for (const segment of previous) {
    if (segment.type === 'text') {
      next.push({ type: 'text', text: segment.text });
      continue;
    }
    const definition = excludedNow.has(segment.text) ? undefined : DEFINITIONS[segment.text];
    if (definition === undefined) {
      next.push({ type: 'word', text: segment.text, wordIndex, carriedFrom: segment.wordIndex });
      wordIndex += 1;
      continue;
    }
    for (const piece of definition) {
      if (typeof piece === 'string') {
        next.push({ type: 'text', text: piece, origin: segment.wordIndex });
      } else {
        next.push({ type: 'word', text: piece.text, wordIndex, origin: segment.wordIndex });
        wordIndex += 1;
      }
    }
  }
  return next;
}

function toApiSegment(segment: Seg, isLast: boolean): Record<string, unknown> {
  const extra = {
    ...(segment.origin === undefined ? {} : { origin: segment.origin }),
    ...(segment.carriedFrom === undefined ? {} : { carriedFrom: segment.carriedFrom }),
  };
  if (segment.type === 'text') {
    return { type: 'text', text: segment.text, ...extra };
  }
  const status = wordStatus(segment.text, isLast);
  const isReplaced = status === 'replaced';
  return {
    type: 'word',
    wordIndex: segment.wordIndex,
    text: segment.text,
    pos: 'n',
    ...(UNCHANGED[segment.text] === 'not_in_dictionary' ? {} : { lemma: segment.text }),
    status,
    ...(isReplaced ? { synsetId: '00000000-n', representativeLemma: segment.text } : {}),
    ...extra,
  };
}

export interface FakeTransformOptions {
  /** 1段の上限(既定100,000文字)。超えた段とそれより深い段は作らない。 */
  maxStageChars?: number;
  /** [P1: F6] 置き換えない見出し語。辞書に無い語(偽物の辞書の語でないもの)は使わずに返す。 */
  excludedLemmas?: readonly { lemma: string; pos: string }[];
}

/** 文章を深さの分だけ変換した、APIの応答(TransformResponse の形)。 */
export function fakeTransform(
  text: string,
  depth: number,
  options: FakeTransformOptions = {},
): Record<string, unknown> {
  const maxStageChars = options.maxStageChars ?? FAKE_MAX_STAGE_CHARS;
  const requested = options.excludedLemmas ?? [];
  const isKnown = (lemma: string) => lemma in DEFINITIONS || lemma in UNCHANGED;
  excludedNow = new Set(requested.filter((key) => isKnown(key.lemma)).map((key) => key.lemma));
  const stages: Seg[][] = [analyze(text)];
  let truncation: Record<string, unknown> | null = null;
  for (let k = 1; k <= depth; k += 1) {
    const next = expand(stages[k - 1] ?? []);
    if (Array.from(next.map((s) => s.text).join('')).length > maxStageChars) {
      truncation = { depth: k, reason: 'stage_too_long', maxStageChars };
      break;
    }
    stages.push(next);
  }
  const reached = stages.length - 1;
  const first = stages[0] ?? [];
  const firstWords = first.filter((s) => s.type === 'word');
  const statuses = firstWords.map((s) => wordStatus(s.text, reached === 0));
  const response = {
    stages: stages.map((segments, k) => {
      const stageText = segments.map((s) => s.text).join('');
      return {
        depth: k,
        text: stageText,
        charCount: Array.from(stageText).length,
        segments: segments.map((s) => toApiSegment(s, k === reached)),
      };
    }),
    meta: {
      depth,
      reachedDepth: reached,
      truncation,
      firstStage: {
        wordCount: firstWords.length,
        excludedCount: statuses.filter((s) => s === 'excluded').length,
        replacedCount: statuses.filter((s) => s === 'replaced').length,
        cannotInflectCount: statuses.filter((s) => s === 'cannot_inflect').length,
        inflectableCount: statuses.filter((s) => s === 'cannot_inflect').length,
      },
      ignoredExcludedLemmas: requested.filter((key) => !isKnown(key.lemma)),
      ignoredSenseOverrides: [],
      dictionaryVersion: FAKE_DICTIONARY_VERSION,
      attribution: '出典',
    },
  };
  excludedNow = new Set();
  return response;
}
