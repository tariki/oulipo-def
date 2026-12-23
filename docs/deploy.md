# Cloud Run デプロイ手順

<!-- 流用元: oulipo-s-7@b2c3771 docs/deploy.md -->

Google Cloud の Cloud Run へデプロイして公開するまでの手順と、各手順の意味を説明します。アプリの構成と設定値の理由は `architecture.md` の「インフラとデプロイ」「デプロイの確認と戻し方」「利用制限」「コールドスタート対策」「費用の見込み」を参照してください。

S+7メーカー(`oulipo-s-7` の `docs/deploy.md`)と同じ手順に、このアプリの名前と、費用の上限(spend cap)・ログの保持期間の設定を加えたものです。

コマンドはすべて Dev Container のターミナルで、リポジトリのルート(`/workspaces/oulipo-def`)で実行する前提です。Dev Container には Docker が無いため、イメージは Google Cloud 側(Cloud Build)で作ります。

## 全体の流れ

```text
準備                    Google Cloud の設定                      公開と確認
① gcloud を入れる  ─▶  ③ プロジェクト作成      ─▶  ⑥ 費用の上限        ─▶  ⑧ イメージのビルド
② ログイン              ④ API を有効にする           ⑦ ログの保持期間       ⑨ デプロイ
                        ⑤ サービスアカウントと                              ⑩ 動作の確認
                          イメージの置き場所                                ⑪ 切り替えと戻し方
```

①〜⑦は最初の1回だけ行います。コードを更新したときは⑧〜⑪を繰り返します(GitHub Actions からの自動のデプロイ `deploy.yml` は、公開後の作業で作ります。`architecture.md`「CI/CD」)。

### 最初に決めておくこと

| 項目 | 値 | 理由 |
| --- | --- | --- |
| プロジェクト | **このアプリ用に新しく作る**(S+7メーカーとは別) | 費用の上限(spend cap)はプロジェクトの Cloud Run に掛かる。S+7メーカーと同じプロジェクトにすると、片方の乱用で両方が止まる(PRDの運用要件「障害や利用制限が互いに影響しないように」)。請求先アカウントは S+7メーカーと同じでよい |
| リージョン(サーバーを置く場所) | `asia-northeast1`(東京) | 主な利用者が日本(`architecture.md`「Cloud Runの設定」) |
| サービス名 | `deflit-maker` | S+7メーカー(`s7-maker`)とは別のサービス |
| 月額費用の上限 | ¥500 | `product-requirements.md`「運用」。⑥の spend cap に使う |

### 事前に必要なもの

* Google アカウントで、プロジェクトを作れる権限があること。組織(Google Workspace または Cloud Identity)の中に作る場合は、プロジェクト作成者の権限
* **請求先アカウント**: Cloud Run を使うには、クレジットカードを登録した請求先アカウントが必要です。予算を円で設定するため、請求先アカウントの通貨は日本円にします。S+7メーカーで使っているものがあれば、それを使えます(無料枠は請求先アカウントごとに数えるため、S+7メーカーと分け合います。`architecture.md`「費用の見込み」)

本アプリは秘密情報(APIキーなど)を持たず、実行時に Google Cloud の API を呼びません(`architecture.md`「セキュリティアーキテクチャ」)。そのため Secret Manager は使わず、実行用のサービスアカウントにも権限を付けません。

## ① gcloud(Google Cloud のコマンドツール)を入れる

**意味**: Google Cloud をターミナルから操作するための公式ツールです。ブラウザの管理画面(コンソール)でできることを、コマンドで行えます。

Dev Container(Debian 12)では、公式の apt リポジトリから入れます。

```bash
sudo apt-get update
sudo apt-get install -y apt-transport-https ca-certificates gnupg curl
curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo gpg --batch --yes --dearmor -o /usr/share/keyrings/cloud.google.gpg
echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee /etc/apt/sources.list.d/google-cloud-sdk.list
sudo apt-get update
sudo apt-get install -y google-cloud-cli
gcloud --version
```

> Dev Container を作り直すと gcloud は消えます(`.devcontainer/` には入れていません)。そのときはこの手順をもう一度実行してください。ログインの情報も消えるため、②も必要です。

## ② ログインする

**意味**: gcloud に、あなたの Google アカウントで操作する権限を与えます。

```bash
gcloud auth login --no-launch-browser
```

Dev Container の中ではブラウザが開かないため、`--no-launch-browser` を付けます。表示された URL を手元のブラウザで開き、Google アカウントでログインして許可し、表示されたコードをターミナルに貼り付けます。

> コードを入力するため、**VS Code のターミナル**(Dev Container の中)で実行してください。Claude Code のプロンプトの `!` で実行すると、入力ができずに `EOFError` で終わります。

## ③ プロジェクトを作り、請求先アカウントをつなぐ

**意味**: プロジェクトは、Google Cloud で使うものをまとめる「箱」です。費用も権限も、費用の上限(spend cap)も、プロジェクト単位で管理されます。

### 3-1. 請求先アカウントを用意する

まだ持っていない場合は、ブラウザで Google Cloud コンソールの「お支払い」を開き、クレジットカードを登録して作成します。

### 3-2. プロジェクトを作る

プロジェクト ID は世界中で重複しない名前にする必要があります(例: `deflit-maker-` の後に好きな英数字)。以降のコマンドで使うため、最初に変数に入れておきます。

```bash
# 自分で決めたプロジェクト ID に置き換える
PROJECT_ID=deflit-maker-xxxx

# 組織の中に作る場合: 組織の ID(数字)を調べて --organization を付ける
gcloud organizations list
ORGANIZATION_ID=123456789012
gcloud projects create "$PROJECT_ID" --name="Deflit Maker" --organization="$ORGANIZATION_ID"

# 組織を使わない場合は --organization を外す
# gcloud projects create "$PROJECT_ID" --name="Deflit Maker"

# 以降のコマンドの既定のプロジェクトとリージョンを設定する
gcloud config set project "$PROJECT_ID"
gcloud config set run/region asia-northeast1
```

「既に使われている」というエラーが出たら、別の ID にしてください。失敗しても何も作られません。表示名(`--name`)に使えるのは英数字・空白・ハイフン・引用符・感嘆符だけです(日本語は使えないため「Deflit Maker」にしています)。

### 3-3. 請求先アカウントをつなぐ

```bash
# 請求先アカウントの ID(XXXXXX-XXXXXX-XXXXXX の形)を調べる
gcloud billing accounts list

# 調べた ID に置き換える(⑥でも使う)
BILLING_ACCOUNT=XXXXXX-XXXXXX-XXXXXX

gcloud billing projects link "$PROJECT_ID" --billing-account="$BILLING_ACCOUNT"
```

### 途中で再開するとき

ターミナルを閉じると変数は消えます。再開するときは、次をまとめて実行してから続きの手順に進んでください(値は自分のものに置き換える)。

```bash
PROJECT_ID=deflit-maker-xxxx
BILLING_ACCOUNT=XXXXXX-XXXXXX-XXXXXX
REGION=asia-northeast1
SERVICE=deflit-maker
IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/deflit-maker/deflit-maker"
BUILD_SA="deflit-build@$PROJECT_ID.iam.gserviceaccount.com"
RUNTIME_SA="deflit-runtime@$PROJECT_ID.iam.gserviceaccount.com"
gcloud config set project "$PROJECT_ID"
```

## ④ 使うサービス(API)を有効にする

**意味**: Google Cloud のサービスは、プロジェクトごとに「使う」と宣言してから使います。

```bash
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  billingbudgets.googleapis.com \
  logging.googleapis.com
```

| サービス | 役割 |
| --- | --- |
| Cloud Run | アプリを動かし、公開 URL を発行する |
| Cloud Build | ソースコードから Docker イメージを作る(`Dockerfile` のマルチステージビルド) |
| Artifact Registry | 作った Docker イメージを保管する |
| Cloud Billing Budget | ⑥の費用の上限(spend cap)を設定する |
| Cloud Logging | アプリのログ(KPIの集計に使う)を保管する。⑦で保持期間を延ばす |

1〜2分かかることがあります。

## ⑤ サービスアカウントとイメージの置き場所を作る

**意味**: サービスアカウントは、人ではなくプログラムが Google Cloud を操作するときに使うアカウントです。用途ごとに分け、必要な権限だけを与えます。

| サービスアカウント | 使う場面 | 権限 |
| --- | --- | --- |
| `deflit-build` | ⑧で Cloud Build がイメージを作るとき | ソースの読み取り、ビルドのログの書き込み、イメージの置き場所への書き込み |
| `deflit-runtime` | Cloud Run でアプリが動くとき | **なし**(アプリは Google Cloud の API を呼ばない) |

Google が自動で作る既定のサービスアカウント(Compute Engine の既定のサービスアカウント)は使いません。組織の外のプロジェクトでは、これにプロジェクトのほぼすべてを変更できる「編集者」の権限が付くことがあり、組織の中のプロジェクトでは逆に何の権限も付きません(組織のポリシー `iam.automaticIamGrantsForDefaultServiceAccounts`)。どちらにしても、専用のものを作るほうが権限が分かりやすくなります。

### 5-1. サービスアカウントを作る

```bash
REGION=asia-northeast1
BUILD_SA="deflit-build@$PROJECT_ID.iam.gserviceaccount.com"
RUNTIME_SA="deflit-runtime@$PROJECT_ID.iam.gserviceaccount.com"

gcloud iam service-accounts create deflit-build --display-name="定義文学メーカーのビルド"
gcloud iam service-accounts create deflit-runtime --display-name="定義文学メーカーの実行"
```

### 5-2. イメージの置き場所(Artifact Registry のリポジトリ)を作る

**意味**: ⑧で作るイメージを保管する場所です。古いイメージは、クリーンアップポリシーで自動で消します。前の版へ戻せるよう、直近の3つは残します(`architecture.md`「デプロイの確認と戻し方」)。

```bash
IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/deflit-maker/deflit-maker"

gcloud artifacts repositories create deflit-maker \
  --repository-format=docker \
  --location="$REGION" \
  --description="定義文学メーカーのイメージ"

gcloud artifacts repositories set-cleanup-policies deflit-maker \
  --location="$REGION" \
  --policy=deploy/cloudrun/cleanup-policy.json
```

`deploy/cloudrun/cleanup-policy.json` は「直近3つを残し、それより古いものを消す」設定です。`--dry-run` を付けなければ、実際に消す動作になります(`gcloud artifacts repositories describe deflit-maker --location="$REGION"` の `cleanupPolicyDryRun` が空なら、消す動作です)。

### 5-3. ビルド用のサービスアカウントに権限を付ける

```bash
# イメージの置き場所への書き込み(このリポジトリだけ)
gcloud artifacts repositories add-iam-policy-binding deflit-maker \
  --location="$REGION" \
  --member="serviceAccount:$BUILD_SA" \
  --role="roles/artifactregistry.writer"

# ビルドのログの書き込み
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$BUILD_SA" \
  --role="roles/logging.logWriter" --condition=None

# アップロードしたソースの読み取り(gcloud が Cloud Storage に置く)
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$BUILD_SA" \
  --role="roles/storage.objectViewer" --condition=None
```

実行用の `deflit-runtime` には何も付けません。Cloud Run がイメージを取得する権限は、Cloud Run 自身(サービスエージェント)が持っています。

## ⑥ 費用の上限を設定する

**意味**: 月¥500 を超えないようにします(`product-requirements.md`「運用」、PRDの設計判断 #22)。**公開する前に**設定します。Google Cloud の予算の **spend cap** を、このプロジェクトの Cloud Run に掛けます(`architecture.md`「費用の見込み」)。

最大3台の制限(⑨)と利用制限だけでは、多数の接続元から送られると、台数分が動き続けて¥500を超えうります(1台を1ヶ月動かし続けると月約¥9,000〜10,000の概算)。spend cap は、上限に達したらこのプロジェクトの Cloud Run の新しい利用を止めます。

> 通知だけの予算(課金を止めない予算)は作りません(2026-12-23に決めた。開発者のほかのアプリと同じ運用)。spend cap の予算にも、50%・80%・100%の通知が自動で付きます。spend cap の対象外のサービス(Artifact Registry・Cloud Build・Cloud Logging。月数十円以下の見込み)の費用は通知されません。

### 6-1. spend cap の予算を作る(コンソール)

Google Cloud の公式の説明「Manage spend cap budgets」(https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)の手順です。コンソールが日本語表示のときは、名前が訳されて表示されることがあります(括弧は英語の表示)。

1. コンソールの「お支払い」を開き、請求先アカウントを選んで、「予算とアラート」(Budgets & alerts)を開く
2. 「新しい予算を作成」(Create new budget)を押す
3. **定義**(Define): 「Spend cap enforcement」(「アラートのみ」ではない方)を選び、名前を入れる(例: 「oulipo-def Cloud Run上限」)。「次へ」
4. **範囲**(Scope): 期間は「毎月」に固定されている。プロジェクトに `$PROJECT_ID` を、サービスに **Cloud Run** を1つだけ選ぶ(「Cloud Run functions」ではない)。「次へ」
5. **金額**(Amount): 種類は「指定した金額」に固定されている。目標の金額(Target amount)に **500** を入れる。「次へ」
6. **アクション**(Actions): 50%・80%・100% の通知は自動で設定され、変えられない。「完了」(Finish)で保存すると有効になる

必要な権限: 請求先アカウントの「請求先アカウント管理者」(Billing Account Administrator)。

### 6-2. 設定を確かめる

```bash
gcloud billing budgets list --billing-account="$BILLING_ACCOUNT" \
  --format="table(displayName,budgetFilter.projects,budgetFilter.services,amount.specifiedAmount.units,spendCap.outputState)"
```

次のとおりなら設定できています。

| 項目 | 値 |
| --- | --- |
| `budgetFilter.projects` | `projects/<プロジェクトの番号>`(`gcloud projects describe "$PROJECT_ID" --format="value(projectNumber)"` と同じ) |
| `budgetFilter.services` | `services/152E-C115-5142`(Cloud Run) |
| 金額 | 500(円) |
| `spendCap.outputState` | `CONFIGURED`(有効で、まだ上限に達していない) |

### 上限に達したとき

公式の説明による振る舞いです。

- このプロジェクトの Cloud Run の新しい利用が、その月の終わりまで止まる。画面も API も使えない
- 処理中のリクエストは最後まで処理され、その分は請求される
- 判定は見積もりの費用で行うため、止まるまでに遅れがあり、超えた分も請求される(公式の説明は、上限よりやや低めの設定を勧めている。このアプリは¥500のままにし、わずかに超えることを許容する)
- リソースやデータは消えない。翌月の初め(1日)に自動で再開する
- 通知は、請求先アカウントの管理者とプロジェクトのオーナーにメールで届き、コンソールにも表示される

### 早く再開したいとき(spend cap を外す)

1. 「予算とアラート」の spend cap のお知らせから、「View spend cap details」を開く
2. 予算の名前を押して編集の画面を開き、「Lift spend cap」を押す
3. 「Confirm」を押す

元に戻るまで最大1時間かかります。外すと、その月は目標の金額を上げない限り、再び止まりません。止まっている間は、予算を編集・削除できません(先に外す)。

## ⑦ ログの保持期間を延ばす

**意味**: KPI(3ヶ月の目標と、公開から3ヶ月目の1ヶ月間の Web API の利用)を、アプリのログから集計します。既定の保持期間(30日)では足りないため、120日に延ばし、ログに SQL で問い合わせる Log Analytics を有効にします(`architecture.md`「アクセス解析」「ログの保持」)。30日を超える分は保存料がかかりますが、月1円未満の見込みです。

```bash
gcloud logging buckets update _Default \
  --location=global \
  --retention-days=120 \
  --enable-analytics

# 確かめる(retentionDays が120、analyticsEnabled が true)
gcloud logging buckets describe _Default --location=global
```

> プライバシーポリシー(「このアプリについて」の `#privacy`)には「最長120日間保存します」と書いています。保持期間を変えるときは、プライバシーポリシーとそのテストも直してください。

## ⑧ イメージをビルドする

**意味**: 手元のソースコードを Google Cloud に送り、Cloud Build が `Dockerfile` からイメージを作って⑤の置き場所に保管します。ビルドの中で日本語WordNetを取得し、変換用辞書を作ります(`architecture.md`「コンテナのビルド」)。

```bash
SERVICE=deflit-maker
TAG=$(git rev-parse --short HEAD)

gcloud builds submit \
  --config=deploy/cloudrun/cloudbuild.yaml \
  --region="$REGION" \
  --service-account="projects/$PROJECT_ID/serviceAccounts/$BUILD_SA" \
  --substitutions="_IMAGE=$IMAGE,_TAG=$TAG" \
  .
```

| 項目 | 意味 |
| --- | --- |
| `--config` | ビルドの手順。`Dockerfile` が BuildKit の機能(`RUN --mount`)を使うため、BuildKit を有効にして `docker build` する |
| `--service-account` | ⑤の `deflit-build` でビルドする |
| `_TAG` | イメージのタグをコミットのハッシュにする。どのコードから作ったイメージかが分かる |
| `.` | リポジトリのルートを送る。`.gitignore` で除外したもの(`node_modules`、`data/source`、`data/build` など)は送られない |

**main の、コミット済みの状態でビルドしてください**(未コミットの変更もそのまま送られ、タグのハッシュと中身がずれるため)。GitHub Actions の `docker.yml` では、ビルドは約1分でした(2026-12-21)。Cloud Build ではそれより長くかかることがあります。最後に `SUCCESS` と表示されれば完了です。

## ⑨ デプロイする

**意味**: ⑧のイメージで Cloud Run のサービスを作り(2回目からは新しい版=リビジョンを足し)、公開 URL を発行します。

```bash
gcloud run deploy "$SERVICE" \
  --image="$IMAGE:$TAG" \
  --region="$REGION" \
  --service-account="$RUNTIME_SA" \
  --memory=1Gi \
  --cpu=1 \
  --concurrency=20 \
  --timeout=30 \
  --min-instances=0 \
  --max-instances=3 \
  --cpu-boost \
  --startup-probe=httpGet.path=/readyz,periodSeconds=1,failureThreshold=30,timeoutSeconds=1 \
  --set-env-vars=DEFLIT_TRUSTED_PROXY_HOPS=1 \
  --no-invoker-iam-check \
  --no-traffic \
  --tag=candidate
```

| オプション | 意味 |
| --- | --- |
| `--memory` / `--cpu` / `--concurrency` / `--timeout` | `architecture.md`「Cloud Runの設定」の値(1GiB、1 vCPU、同時20リクエスト、30秒) |
| `--min-instances=0` | アクセスが無いときはサーバーを0台にして、費用をかけない |
| `--max-instances=3` | 3台までに抑える。利用制限は台数ごとに数えるため、実際の上限が3倍を超えないようにする。確認用の版を並べている間も、サービス全体で3台まで |
| `--cpu-boost` | 起動の間だけ CPU を増やし、コールドスタートを短くする |
| `--startup-probe` | `/readyz` が200を返したら(変換用辞書の読み込みが終わったら)起動したとみなす。1秒ごとに、30秒まで確かめる。Cloud Run は起動確認が通るまでの間だけ CPU を十分に割り当てるため、辞書の読み込みをその間に済ませる(`architecture.md`「コールドスタート対策」) |
| `DEFLIT_TRUSTED_PROXY_HOPS=1` | Cloud Run は `X-Forwarded-For` の末尾に実際の接続元を足して渡す。末尾から1番目を接続元として使う |
| `--no-invoker-iam-check` | ログインなしで誰でも使えるようにする(一般公開)。下の補足を参照 |
| `--no-traffic` / `--tag=candidate` | 新しい版に利用者のリクエストを流さず、確認用の URL だけを発行する(⑩で確かめてから⑪で切り替える) |

**初めてのデプロイのとき**は、まだ前の版が無いため `--no-traffic` と `--tag` は付けられません。この2つを外して実行します(新しい版がすぐに公開されます)。その場合も、⑩の確認は公開 URL に対して行います。

`DEFLIT_DICTIONARY_PATH`・`DEFLIT_STATIC_DIR` は `Dockerfile` で絶対パスを指定しているため、ここでは渡しません。

> **一般公開の方法について**: 一般公開には、`--allow-unauthenticated`(誰でも呼べるという権限 `allUsers` をサービスに付ける)を使う方法もあります。組織の中のプロジェクトでは、組織のポリシー(ドメインで制限した共有 `iam.allowedPolicyMemberDomains`)により `allUsers` を付けられないことが多いため、呼び出し元の権限の確認そのものを外す `--no-invoker-iam-check` を使います(S+7メーカーと同じ)。組織のポリシーを緩める必要はありません。

## ⑩ 動作を確かめる

**意味**: 利用者に見せる前に、新しい版が正しく動くことを確かめます(`architecture.md`「デプロイの確認と戻し方」)。

```bash
# 確認用の URL(初回は公開 URL)
CANDIDATE_URL=$(gcloud run services describe "$SERVICE" --region="$REGION" \
  --format='value(status.traffic[].url)' | tr ';' '\n' | grep '^https://candidate---')
echo "$CANDIDATE_URL"

scripts/check-deployment.sh "$CANDIDATE_URL"
```

初回は `CANDIDATE_URL` の代わりに公開 URL を使います。

```bash
URL=$(gcloud run services describe "$SERVICE" --region="$REGION" --format='value(status.url)')
scripts/check-deployment.sh "$URL"
```

`scripts/check-deployment.sh` が確かめること:

| 確認 | 内容 |
| --- | --- |
| 起動 | `/api/v1/meta` が200になるまで待ち、かかった秒数を表示する(台数0からならコールドスタートの目安) |
| 変換 | 標準の文章(`wagahai`)を深さ3で変換し、スナップショット(`server/tests/snapshot/expected/wagahai.json`)の段ごとの文字数・深さ1と2の文章・深さ0の語と一致する |
| 語義の一覧 | 変換で置き換えた語の語義の一覧(`POST /api/v1/senses`)を引け、変換で使った語義が入っている |
| 画面 | `/` が HTML で、`Content-Security-Policy` が付いている |
| 接続元の取り方 | `X-Forwarded-For` の先頭を毎回変えて送っても、同じ接続元として数えられ、上限で429になる(`DEFLIT_TRUSTED_PROXY_HOPS` が正しい) |

`/healthz`・`/readyz` は確かめません。どちらも起動確認の専用です。`/healthz` は、Cloud Run では Google の前段の予約のパスになっていて、外からは404(Google のエラーページ)になります(`/readyz` は外からも届きます)。⑨の `--startup-probe` はコンテナに直接届くので、デプロイが成功したことで、辞書の読み込みまで終わっていることが分かります。

> 最後の確認で、`/api/v1/meta` の利用制限(1分間に120回)を使い切ります。実行してから1分間は、同じ回線からのアクセスの一部が429になります。

### ブラウザでの確認

URL をブラウザで開き、次を確かめます。

- 文章を入力して変換でき、段のタブで切り替えられる
- 定義文のまとまりを選ぶと、系譜と語義の一覧が出る
- 「このアプリについて」と API 仕様書(`/api/docs`)が表示される

### ログの確認

うまく動かないときは、サーバーのログを確認します。

```bash
gcloud run services logs read "$SERVICE" --region="$REGION" --limit=50
```

## ⑪ 切り替える・戻す

**意味**: ⑩で確かめた新しい版に、利用者のリクエストを流します。問題が見つかったら前の版へ戻します。

```bash
# 版の一覧(新しい順)。左の名前がリビジョン名
gcloud run revisions list --service="$SERVICE" --region="$REGION"

# いま利用者のリクエストを受けている版を控えておく(戻すときに使う)
PREVIOUS_REVISION=$(gcloud run services describe "$SERVICE" --region="$REGION" \
  --format='value(status.traffic[0].revisionName)')
NEW_REVISION=$(gcloud run services describe "$SERVICE" --region="$REGION" \
  --format='value(status.latestCreatedRevisionName)')

# 新しい版に切り替える
gcloud run services update-traffic "$SERVICE" --region="$REGION" \
  --to-revisions="$NEW_REVISION=100"
```

前の版へ戻すとき:

```bash
gcloud run services update-traffic "$SERVICE" --region="$REGION" \
  --to-revisions="$PREVIOUS_REVISION=100"
```

⑩の確認で失敗したら、切り替えずにそのままにします(利用者には前の版が見え続けます)。原因を直してから⑧からやり直します。

## デプロイ後の運用

| やりたいこと | 方法 |
| --- | --- |
| コードを更新した | main にマージしてから、⑧〜⑪を実行する |
| 前の版に戻したい | ⑪の「前の版へ戻すとき」 |
| 費用が上限に近い(⑥の spend cap の50%・80%の通知が来た) | まず請求の内訳(コンソールの「お支払い」→「レポート」)で原因を見る。乱用なら最大台数を下げる(`gcloud run services update "$SERVICE" --region="$REGION" --max-instances=1`) |
| spend cap で止まった | 翌月の初めに自動で再開する。原因(429の増加など)が分かって早く再開したいときは、⑥の「早く再開したいとき」で上限を外す(PRDのリスク12) |
| 一時的に止めたい | `gcloud run services update "$SERVICE" --region="$REGION" --invoker-iam-check`(一般公開をやめる。`--no-invoker-iam-check` で再開) |
| すべて消したい | `gcloud projects delete "$PROJECT_ID"`(30日以内なら復元できる) |

費用の目安: 台数0のときは Cloud Run の費用はかかりません。主にかかるのは、リクエストを処理している時間の CPU・メモリ(無料枠あり)、イメージの保存(Artifact Registry。0.5GB を超えた分。イメージは約600MBで、直近3つを残す)、ビルドの時間(Cloud Build。無料枠あり)、ログの保存(30日を超える分)です。

## 公開の作業で確かめて記録すること

最初の公開のときに、次を確かめて `architecture.md` の該当する節に書き足します(各節に「公開の作業で確かめる」と書いてあるもの)。

| 確かめること | 書き足す先 |
| --- | --- |
| コールドスタートの時間(台数0から、ページを開いて最初の変換結果が出るまで。5回の最大値。目標10秒以内) | 「コールドスタート対策」 |
| Cloud Run での辞書の読み込みの時間とメモリ(目標: 768MiB 以下) | 「コールドスタート対策」「リソース使用量」 |
| Cloud Run が残すアクセスの記録の項目と保存期間。違えばプライバシーポリシーを直す | 「利用制限」 |
| spend cap で止まったときに、新しいリクエストに返る HTTP のステータス(公式の説明に書かれていない。止まったときに確かめる) | 「費用の見込み」 |

## つまずきやすい点

| 症状 | 対処 |
| --- | --- |
| ③で「権限がない」と出る | 組織の中にプロジェクトを作るには、組織の管理者からプロジェクト作成者(`roles/resourcemanager.projectCreator`)の権限をもらう必要がある |
| ⑥で「通貨が違う」と出る | 請求先アカウントの通貨が円でない。その通貨の額で目標の金額を指定する |
| ⑧でビルドの権限エラーが出る | ⑤-3の権限を確認する。エラーに表示されたサービスアカウントとロールが `deflit-build` 以外なら、`--service-account` を付け忘れている |
| ⑧で `the --mount option requires BuildKit` と出る | `--config=deploy/cloudrun/cloudbuild.yaml` を付けずに実行している(BuildKit が有効にならない) |
| ⑨で組織のポリシーのエラーが出る(`run.managed.requireInvokerIam`) | 組織のポリシーで、呼び出し元の確認を外すことが禁止されている。組織の管理者に、このプロジェクトだけ例外にしてもらう |
| `/healthz` を開くと404(Google のエラーページ)になる | 正常。Cloud Run の予約のパスで、外からは届かない(⑩の補足)。起動確認には `/readyz` を使っている |
| ⑨で起動確認が失敗する(`STARTUP HTTP probe failed`) | 30秒以内に辞書の読み込みが終わっていない。ログで、辞書の読み込みのエラー(`ERROR`)が出ていないか、`--cpu-boost` と `--memory=1Gi` が付いているかを確かめる |
| ③で「display name contains invalid characters」と出る | 表示名に使えない文字(日本語や `+` など)がある。英数字・空白・ハイフンだけにする |
| ⑩の変換の確認が失敗する | 辞書のバージョンか変換の処理が、スナップショットと違う。main の状態でビルドしたか(⑧)を確かめる。手元で `pytest -m snapshot` が通る状態のコミットをデプロイする |
| ⑩の接続元の確認が失敗する | `DEFLIT_TRUSTED_PROXY_HOPS` が1になっているか確認する(`gcloud run services describe "$SERVICE" --region="$REGION"`)。それでも失敗するなら、アプリの `WARNING`(接続元を取れなかった)がログに出ていないか見る |
| ⑩の起動待ちで時間切れになる | ログで辞書の読み込みのエラーを探す(読み込みに失敗するとプロセスが終了し、Cloud Run が再起動を繰り返す)。`--memory` が1Gi未満になっていないか確認する |
| 画面もAPIも使えない | spend cap で止まっていないか、⑥の通知とコンソール、`spendCap.outputState`(⑥-2のコマンド)で確かめる(「デプロイ後の運用」) |
| 変数が空でコマンドが失敗する | ターミナルを開き直した。③の「途中で再開するとき」を実行する |

## 関連ドキュメント

- `architecture.md` - 「インフラとデプロイ」「デプロイの確認と戻し方」「利用制限」「コールドスタート対策」「費用の見込み」「アクセス解析」
- `deploy/cloudrun/` - Cloud Build の設定とクリーンアップポリシー
- `scripts/check-deployment.sh` - デプロイした版の確認
- `scripts/smoke-test-image.sh`、`.github/workflows/docker.yml` - Docker イメージのビルドと起動の確認を行うCI
