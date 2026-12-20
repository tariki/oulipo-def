-- 流用元: oulipo-s-7@b2c3771 server/tests/fixtures/wnjpn_sample.sql
-- テスト用の小さな日本語WordNet。概念IDは架空(9で始まる)。定数は fixtures/lexicon.py。
-- 本物の wnjpn.db と同じテーブル定義のうち、辞書ビルダーが読むものだけを持つ。
--
-- 名詞(91…-n):
--   91000001 猫・ネコ       ネコ科の動物。(sid=1 の文は使わない。頻度 3 + 2 = 5)
--   91000002 猫             小さな獣(頻度5で 91000001 と同点。概念IDの順で2番目)
--   91000003 犬             イヌ科の動物(頻度 2 + NULL = 2)
--   91000004 犬             人をこっそり見張る者(頻度9。犬の1番目の語義)
--   91000005 関与(名詞)    物事にかかわること
--   91000006 動物           生きていて動く物
--   91000007 図書館         本を集めて貸す建物（公共の）(末尾の括弧書き)
--   91000008 禁止語         使ってはいけない語(禁止語は除外リストの語。見出し語には残る)
--   91000009 物             形のある物(前後に空白)
--   91000090 (日本語の見出し語なし。読まない)
-- 動詞(92…-v):
--   92000001 消える         見えなくなる
--   92000002 走る           速く進む
--   92000003 走る           禁止語を叫んで逃げる(除外リストの語を含む。自動では選ばない)
--   92000004 関与(動詞)    かかわる(名詞の「関与」と同じ表記で、別の見出し語)
-- 形容詞(93…-a):
--   93000001 美しい         見て心地よい(sid=0 に版が2つ。短い版を使う)
--   93000002 立派           優れたさま(sid=0 に同じ長さの版が2つ。文字コード順で先の版を使う)
-- 副詞(94…-r。読まない):
--   94000001 ゆっくり

CREATE TABLE word (wordid integer primary key, lang text, lemma text, pron text, pos text);
CREATE TABLE sense (synset text, wordid integer, lang text, rank text, lexid integer, freq integer, src text);
CREATE TABLE synset (synset text, pos text, name text, src text);
CREATE TABLE synset_def (synset text, lang text, def text, sid text);

INSERT INTO synset VALUES
  ('91000001-n', 'n', 'cat', 'eng30'),
  ('91000002-n', 'n', 'beast', 'eng30'),
  ('91000003-n', 'n', 'dog', 'eng30'),
  ('91000004-n', 'n', 'spy', 'eng30'),
  ('91000005-n', 'n', 'involvement', 'eng30'),
  ('91000006-n', 'n', 'animal', 'eng30'),
  ('91000007-n', 'n', 'library', 'eng30'),
  ('91000008-n', 'n', 'banned', 'eng30'),
  ('91000009-n', 'n', 'thing', 'eng30'),
  ('91000090-n', 'n', 'entity', 'eng30'),
  ('92000001-v', 'v', 'vanish', 'eng30'),
  ('92000002-v', 'v', 'run', 'eng30'),
  ('92000003-v', 'v', 'flee', 'eng30'),
  ('92000004-v', 'v', 'involve', 'eng30'),
  ('93000001-a', 'a', 'beautiful', 'eng30'),
  ('93000002-a', 'a', 'splendid', 'eng30'),
  ('94000001-r', 'r', 'slowly', 'eng30');

INSERT INTO word VALUES
  (1, 'jpn', '猫', NULL, 'n'),
  (2, 'jpn', 'ネコ', NULL, 'n'),
  (3, 'jpn', '犬', NULL, 'n'),
  (4, 'jpn', '関与', NULL, 'n'),
  (5, 'jpn', '動物', NULL, 'n'),
  (6, 'jpn', '図書館', NULL, 'n'),
  (7, 'jpn', '禁止語', NULL, 'n'),
  (8, 'jpn', '物', NULL, 'n'),
  (11, 'jpn', '消える', NULL, 'v'),
  (12, 'jpn', '走る', NULL, 'v'),
  (13, 'jpn', '関与', NULL, 'v'),
  (21, 'jpn', '美しい', NULL, 'a'),
  (22, 'jpn', '立派', NULL, 'a'),
  (31, 'jpn', 'ゆっくり', NULL, 'r'),
  (101, 'eng', 'cat', NULL, 'n'),
  (102, 'eng', 'kitty', NULL, 'n'),
  (103, 'eng', 'beast', NULL, 'n'),
  (104, 'eng', 'dog', NULL, 'n'),
  (105, 'eng', 'hound', NULL, 'n'),
  (106, 'eng', 'spy', NULL, 'n'),
  (107, 'eng', 'entity', NULL, 'n'),
  (111, 'eng', 'run', NULL, 'v');

INSERT INTO sense VALUES
  ('91000001-n', 1, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000001-n', 2, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000002-n', 1, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000003-n', 3, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000004-n', 3, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000005-n', 4, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000006-n', 5, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000007-n', 6, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000008-n', 7, 'jpn', NULL, NULL, NULL, 'hand'),
  ('91000009-n', 8, 'jpn', NULL, NULL, NULL, 'hand'),
  ('92000001-v', 11, 'jpn', NULL, NULL, NULL, 'hand'),
  ('92000002-v', 12, 'jpn', NULL, NULL, NULL, 'hand'),
  ('92000003-v', 12, 'jpn', NULL, NULL, NULL, 'hand'),
  ('92000004-v', 13, 'jpn', NULL, NULL, NULL, 'hand'),
  ('93000001-a', 21, 'jpn', NULL, NULL, NULL, 'hand'),
  ('93000002-a', 22, 'jpn', NULL, NULL, NULL, 'hand'),
  ('94000001-r', 31, 'jpn', NULL, NULL, NULL, 'hand'),
  -- 同じ語義の行が重なっていても1つの語義として扱う
  ('91000001-n', 1, 'jpn', NULL, NULL, NULL, 'mono'),
  -- 英語の語義の頻度。概念ごとに合計し、NULL は0として数える
  ('91000001-n', 101, 'eng', '0', 1, 3, 'eng-30'),
  ('91000001-n', 102, 'eng', '0', 1, 2, 'eng-30'),
  ('91000002-n', 103, 'eng', '0', 1, 5, 'eng-30'),
  ('91000003-n', 104, 'eng', '0', 1, 2, 'eng-30'),
  ('91000003-n', 105, 'eng', '0', 1, NULL, 'eng-30'),
  ('91000004-n', 106, 'eng', '0', 1, 9, 'eng-30'),
  ('91000090-n', 107, 'eng', '0', 1, 4, 'eng-30'),
  ('92000002-v', 111, 'eng', '0', 1, 1, 'eng-30');

INSERT INTO synset_def VALUES
  ('91000001-n', 'jpn', 'ネコ科の動物。', '0'),
  ('91000001-n', 'jpn', '家で飼われる', '1'),
  ('91000001-n', 'eng', 'feline mammal', '0'),
  ('91000001-n', 'img', 'cat.png', '0'),
  ('91000002-n', 'jpn', '小さな獣', '0'),
  ('91000003-n', 'jpn', 'イヌ科の動物', '0'),
  ('91000004-n', 'jpn', '人をこっそり見張る者', '0'),
  ('91000005-n', 'jpn', '物事にかかわること', '0'),
  ('91000006-n', 'jpn', '生きていて動く物', '0'),
  ('91000007-n', 'jpn', '本を集めて貸す建物（公共の）', '0'),
  ('91000008-n', 'jpn', '使ってはいけない語', '0'),
  ('91000009-n', 'jpn', '  形のある物 ', '0'),
  ('91000090-n', 'jpn', '存在するもの', '0'),
  ('92000001-v', 'jpn', '見えなくなる', '0'),
  ('92000002-v', 'jpn', '速く進む', '0'),
  ('92000003-v', 'jpn', '禁止語を叫んで逃げる', '0'),
  ('92000004-v', 'jpn', 'かかわる', '0'),
  -- 本物と同じく、同じ sid に複数の版がありうる。空白だけの版は無視し、最も短い版を使う
  ('93000001-a', 'jpn', '見て心地よいさま', '0'),
  ('93000001-a', 'jpn', '見て心地よい', '0'),
  ('93000001-a', 'jpn', '   ', '0'),
  -- 同じ長さなら文字コード順で先(「優」U+512A は「見」U+898B より先)
  ('93000002-a', 'jpn', '見事なさま', '0'),
  ('93000002-a', 'jpn', '優れたさま', '0'),
  ('94000001-r', 'jpn', '速さが遅く', '0');
