# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/routers/docs.py
"""GET /api/docs(API仕様書)。

FastAPI が作る Swagger UI の上に、画面と同じ見出しの帯を付ける
(「Littérature définitionnelle」とメニュー)。
API仕様書から変換画面・「このアプリについて」へ移れるようにするため
(docs/functional-design.md「API仕様書(/api/docs)」)。
"""

from fastapi import APIRouter
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse

DOCS_PATH = "/api/docs"
OPENAPI_PATH = "/api/openapi.json"
TITLE = "定義文学メーカー API"

# 色は web/src/styles/tokens.css、形は web/src/components/SiteHeader.tsx・Wordmark.tsx と同じにする
# (帯は小さく変わることも少ないため、画面と部品を共有する仕組みは作らない)
_HEADER_STYLE = """<style>
body { margin: 0; }
.deflit-header { font-family: system-ui, 'Hiragino Sans', 'Noto Sans JP', sans-serif;
  line-height: 1.7; }
.deflit-band { color: #ffffff; background: #4f4746; }
.deflit-inner { display: flex; flex-wrap: wrap; align-items: flex-end;
  justify-content: space-between;
  gap: 1rem; max-width: 72rem; margin: 0 auto; padding: 0 1rem; box-sizing: border-box; }
.deflit-home { display: block; padding-top: 1rem; color: inherit; font-size: 2rem; font-weight: 900;
  line-height: 1; letter-spacing: -0.02em; text-decoration: none; }
.deflit-nav { display: flex; flex-wrap: wrap; gap: 0.25rem 1rem; padding-bottom: 1rem; }
.deflit-nav a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 0.5rem;
  color: #ffffff; text-decoration: none; border-left: 6px solid; }
.deflit-nav a:hover, .deflit-nav a[aria-current='page'] { text-decoration: underline;
  text-underline-offset: 4px; }
.deflit-nav .deflit-transform { border-left-color: #c9b3ec; }
.deflit-nav .deflit-about { border-left-color: #e8c46e; }
.deflit-nav .deflit-api { border-left-color: #b5d27a; }
.deflit-band :focus-visible { outline: 2px solid #ffffff; outline-offset: 2px; }
.deflit-tagline { margin: 0; padding: 0.5rem 0; font-size: 1.1em; color: #4f4746;
  background: #ffffff; border-bottom: 1px solid #efe8ef; }
.deflit-tagline .deflit-inner { display: block; }
@media (min-width: 768px) {
    .deflit-nav { flex-direction: column; }
}
</style>
"""

_HEADER = """<header class="deflit-header">
<div class="deflit-band"><div class="deflit-inner">
<a href="/" class="deflit-home" aria-label="定義文学メーカー">Littérature<br>définitionnelle</a>
<nav aria-label="ページ" class="deflit-nav">
<a href="/" class="deflit-transform">変換する</a>
<a href="/about" class="deflit-about">このアプリについて</a>
<a href="/api/docs" class="deflit-api" aria-current="page">API</a>
</nav>
</div></div>
<p class="deflit-tagline"><span class="deflit-inner">
定義文学メーカー ― 文章の語を辞書の定義文に置き換え、それを繰り返す</span></p>
</header>
"""

router = APIRouter()


@router.get(DOCS_PATH, include_in_schema=False)
async def get_docs() -> HTMLResponse:
    """Swagger UI の HTML に見出しの帯を差し込んで返す。"""
    swagger = get_swagger_ui_html(openapi_url=OPENAPI_PATH, title=TITLE)
    return HTMLResponse(add_header(bytes(swagger.body).decode("utf-8")))


def add_header(html: str) -> str:
    """Swagger UI の HTML の <head> に帯の CSS、<body> の直後に帯を差し込む。

    Raises:
        ValueError: 差し込む位置が見つからない(FastAPI の更新で HTML の形が変わった)。
    """
    for marker in ("</head>", "<body>"):
        if html.count(marker) != 1:
            raise ValueError(f"Swagger UI の HTML に {marker} が1つではありません")
    with_style = html.replace("</head>", _HEADER_STYLE + "</head>")
    return with_style.replace("<body>", "<body>\n" + _HEADER)
