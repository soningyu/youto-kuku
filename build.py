import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

SITE_NAME = "정보통 - 크크"
SITE_URL = "https://youto.edgeone.dev"
DEFAULT_SUPABASE_URL = "https://gjidxipjnrfxowksmech.supabase.co"
DEFAULT_SUPABASE_ANON_KEY = "sb_publishable_hZtRkSdGBdz22qbInz3S3g_twbNizqZ"


def normalize_supabase_url(raw_url: str | None) -> str:
    cleaned = (raw_url or "").strip().rstrip("/")
    if not cleaned:
        cleaned = DEFAULT_SUPABASE_URL
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    return cleaned.rstrip("/")


SUPABASE_URL = normalize_supabase_url(os.environ.get("SUPABASE_URL"))
SUPABASE_ANON_KEY = (
    os.environ.get("SUPABASE_ANON_KEY") or DEFAULT_SUPABASE_ANON_KEY
).strip()


def fetch_published_places():
    params = urllib.parse.urlencode({
        "select": "*",
        "status": "eq.published",
        "order": "created_at.desc",
    })
    url = f"{SUPABASE_URL}/rest/v1/places?{params}"
    req = urllib.request.Request(
        url,
        headers={
            "apikey": SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def to_iso_date(value):
    if not value:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return str(value)[:10]


def render_place_html(place):
    pid = str(place.get("id", "")).strip()
    name = str(place.get("name", "")).strip()
    region = str(place.get("region", "")).strip()
    category = str(place.get("category", "")).strip()
    address = str(place.get("address", "")).strip()
    description = str(place.get("description", "")).strip()
    lat = place.get("lat", "")
    lng = place.get("lng", "")
    photos = place.get("photos") if isinstance(place.get("photos"), list) else []

    page_url = f"{SITE_URL}/place/{urllib.parse.quote(pid)}/"
    title = f"{name} - {region} {category} | {SITE_NAME}".strip()
    meta_desc = f"{region} {name} ({category}). {address} {description}".strip()[:155]
    if not meta_desc:
        meta_desc = f"{region} {category} {name} 위치 및 정보"

    ld_json = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": name,
        "description": description or meta_desc,
        "address": {
            "@type": "PostalAddress",
            "addressRegion": region,
            "streetAddress": address,
            "addressCountry": "KR",
        },
        "url": page_url,
    }
    if lat not in ("", None) and lng not in ("", None):
        ld_json["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": lat,
            "longitude": lng,
        }

    photos_html = ""
    if photos:
        cards = "\n".join(
            f'<img src="{escape(str(src))}" alt="{escape(name)} 사진 {idx + 1}" loading="lazy" />'
            for idx, src in enumerate(photos[:12])
        )
        photos_html = f'<section class="gallery"><h2>사진</h2><div class="grid">{cards}</div></section>'

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(meta_desc)}" />
  <link rel="canonical" href="{escape(page_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="{escape(SITE_NAME)}" />
  <meta property="og:title" content="{escape(title)}" />
  <meta property="og:description" content="{escape(meta_desc)}" />
  <meta property="og:url" content="{escape(page_url)}" />
  <script type="application/ld+json">{json.dumps(ld_json, ensure_ascii=False)}</script>
  <style>
    body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #f9fafb; color: #111827; line-height: 1.6; }}
    .wrap {{ max-width: 760px; margin: 0 auto; padding: 24px 16px; }}
    .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 20px; }}
    .badges {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
    .badge {{ font-size: 12px; background: #eff6ff; color: #1d4ed8; padding: 3px 10px; border-radius: 999px; }}
    h1 {{ margin: 0 0 8px; font-size: 26px; }}
    .meta {{ color: #4b5563; font-size: 14px; margin-bottom: 14px; }}
    .desc {{ white-space: pre-wrap; margin: 14px 0; }}
    .gallery {{ margin-top: 20px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 10px; }}
    .grid img {{ width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: 8px; border: 1px solid #e5e7eb; }}
    .btn {{ display: inline-block; margin-top: 16px; padding: 10px 14px; background: #2563eb; color: #fff; text-decoration: none; border-radius: 8px; font-weight: 600; font-size: 14px; }}
  </style>
</head>
<body>
  <main class="wrap">
    <article class="card">
      <div class="badges">
        <span class="badge">{escape(region)}</span>
        <span class="badge">{escape(category)}</span>
      </div>
      <h1>{escape(name)}</h1>
      <div class="meta">주소: {escape(address or "미입력")}</div>
      <div class="desc">{escape(description or "등록된 설명이 없습니다.")}</div>
      {photos_html}
      <a class="btn" href="/">{escape(SITE_NAME)} 전체 지도에서 보기</a>
    </article>
  </main>
</body>
</html>
"""


def build():
    places = fetch_published_places()
    place_dir = Path("place")
    place_dir.mkdir(exist_ok=True)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sitemap_urls = [
        f"""  <url>
    <loc>{SITE_URL}/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>"""
    ]
    rss_items = []

    for place in places:
        pid = str(place.get("id", "")).strip()
        if not pid:
            continue
        name = str(place.get("name", "")).strip()
        region = str(place.get("region", "")).strip()
        category = str(place.get("category", "")).strip()
        description = str(place.get("description", "")).strip()
        lastmod = to_iso_date(place.get("created_at"))

        out_dir = place_dir / pid
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(render_place_html(place), encoding="utf-8")

        loc = f"{SITE_URL}/place/{urllib.parse.quote(pid)}/"
        sitemap_urls.append(
            f"""  <url>
    <loc>{escape(loc)}</loc>
    <lastmod>{lastmod}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>"""
        )
        rss_items.append(
            f"""    <item>
      <title>{escape(f"{name} ({region} {category})")}</title>
      <link>{escape(loc)}</link>
      <guid>{escape(loc)}</guid>
      <description>{escape(description or f"{region} {category} {name}")}</description>
    </item>"""
        )

    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(sitemap_urls)
        + "\n</urlset>\n"
    )
    Path("sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    rss_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        f"    <title>{escape(SITE_NAME)} - 우리 동네 장소 공유</title>\n"
        f"    <link>{SITE_URL}/</link>\n"
        "    <description>승인된 전국 지역 업체 및 장소 목록</description>\n"
        + "\n".join(rss_items[:50])
        + "\n  </channel>\n"
        "</rss>\n"
    )
    Path("rss.xml").write_text(rss_xml, encoding="utf-8")
    print(f"Generated {len(places)} place pages, sitemap.xml, and rss.xml")


if __name__ == "__main__":
    build()
