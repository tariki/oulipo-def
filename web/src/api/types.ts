// 流用元: oulipo-s-7@b2c3771 web/src/api/types.ts
// APIの型。サーバーのOpenAPI仕様から生成した型(generated/schema.d.ts)に短い名前を付けて公開する。
// 画面のほかの場所は generated/ を直接参照せず、ここから取り込む(手で同じ形の型を書かない)。
import type { components } from './generated/schema';

type Schemas = components['schemas'];

export type TransformRequest = Schemas['TransformRequest'];
export type LemmaKey = Schemas['LemmaKey'];
export type SenseOverride = Schemas['SenseOverride'];
export type TransformResponse = Schemas['TransformResponse'];
export type TransformMeta = Schemas['TransformMeta'];
export type Stage = Schemas['Stage'];
export type StageCounts = Schemas['StageCounts'];
export type Truncation = Schemas['Truncation'];
export type Segment = Stage['segments'][number];
export type TextSegment = Schemas['TextSegment'];
export type WordSegment = Schemas['WordSegment'];
export type WordStatus = WordSegment['status'];
export type PartOfSpeech = WordSegment['pos'];

// 語義の一覧([P1: F7])
export type SenseListRequest = Schemas['SenseListRequest'];
export type SenseListResponse = Schemas['SenseListResponse'];
export type SenseItem = Schemas['SenseItemSchema'];

export type MetaResponse = Schemas['MetaResponse'];
export type ErrorResponse = Schemas['ErrorResponse'];
export type ErrorCode = Schemas['ErrorBody']['code'];

export type PageViewEvent = Schemas['PageViewEvent'];
export type TransformEvent = Schemas['TransformEvent'];
export type StageViewEvent = Schemas['StageViewEvent'];
export type CopyEvent = Schemas['CopyEvent'];
export type AnalyticsEvent = PageViewEvent | TransformEvent | StageViewEvent | CopyEvent;
