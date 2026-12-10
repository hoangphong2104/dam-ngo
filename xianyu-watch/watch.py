#!/usr/bin/env python3
"""Theo dõi Xianyu (goofish.com): tìm tin mới theo từ khoá, chấm deal, xuất report.html.

  python watch.py login     # mở trình duyệt, đăng nhập 1 lần (lưu profile)
  python watch.py run       # quét tất cả từ khoá, in/gửi deal mới
  python watch.py report    # chỉ dựng lại report.html từ DB
"""
import json, re, sqlite3, statistics, sys, time, html, urllib.request, urllib.parse
from pathlib import Path

HERE = Path(__file__).parent
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
DB = sqlite3.connect(HERE / "seen.db")
DB.execute("""CREATE TABLE IF NOT EXISTS items(
  id TEXT PRIMARY KEY, query TEXT, title TEXT, price REAL, area TEXT, seller TEXT,
  pic TEXT, url TEXT, first_seen REAL, notified INTEGER DEFAULT 0, deal INTEGER DEFAULT 0)""")


def parse_items(payload):
    """Rút tin từ JSON của API tìm kiếm Xianyu. Viết phòng thủ vì schema có thể đổi."""
    out = []
    for e in (payload.get("data") or {}).get("resultList") or []:
        try:
            main = e["data"]["item"]["main"]
            ex = main["exContent"]
            args = main.get("clickParam", {}).get("args", {})
            iid = str(ex.get("itemId") or args.get("item_id"))
            raw = ex.get("price")
            if isinstance(raw, list):
                raw = "".join(p.get("text", "") for p in raw)
            price = float(re.sub(r"[^\d.]", "", str(raw or args.get("price") or "")) or 0)
            out.append(dict(id=iid, title=ex.get("title") or "", price=price,
                            area=ex.get("area") or "", seller=ex.get("userNickName") or "",
                            pic=ex.get("picUrl") or "",
                            url=f"https://www.goofish.com/item?id={iid}"))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def excluded(title):
    return any(w in title for w in CFG["exclude_words"])


def score(item, q):
    """Trả (is_deal, lý do). Deal = dưới trần giá của bạn hoặc rẻ hơn median của mẫu."""
    p = item["price"]
    if p <= 0:
        return False, ""
    why = []
    if q.get("max_price") and p <= q["max_price"]:
        why.append(f"≤ trần ¥{q['max_price']}")
    hist = [r[0] for r in DB.execute("SELECT price FROM items WHERE query=? AND price>0", (q["q"],))]
    if len(hist) >= CFG["min_samples"]:
        med = statistics.median(hist)
        if p <= med * CFG["deal_ratio"]:
            why.append(f"rẻ hơn median ¥{med:.0f} ({p/med:.0%})")
    return bool(why), "; ".join(why)


def vnd(y):
    return f"{round(y * CFG['rate']):,}".replace(",", ".") + "đ"


def scrape(ctx, q):
    page = ctx.new_page()
    got = {}

    def on_resp(r):
        if "search" in r.url and "mtop" in r.url:
            try:
                for it in parse_items(r.json()):
                    got[it["id"]] = it
            except Exception:
                pass
    page.on("response", on_resp)
    page.goto("https://www.goofish.com/search?q=" + urllib.parse.quote(q["q"]), wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    for label in ("新发布", "最新"):  # sắp xếp mới nhất nếu có nút
        loc = page.get_by_text(label, exact=True)
        if loc.count():
            loc.first.click(); page.wait_for_timeout(3000); break
    for _ in range(CFG["max_pages_scroll"]):
        page.mouse.wheel(0, 4000); page.wait_for_timeout(2500)
    if not got:
        page.screenshot(path=str(HERE / "debug.png"))
        print(f"  ! không bắt được dữ liệu cho '{q['q']}' (xem debug.png: có thể cần login / captcha)")
    page.close()
    return list(got.values())


def notify(text):
    t = CFG.get("telegram", {})
    if not t.get("bot_token"):
        return
    data = urllib.parse.urlencode({"chat_id": t["chat_id"], "text": text}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{t['bot_token']}/sendMessage", data, timeout=15)
    except Exception as e:
        print("  ! gửi Telegram lỗi:", e)


def ingest(q, items):
    new_deals = []
    for it in items:
        if excluded(it["title"]) or DB.execute("SELECT 1 FROM items WHERE id=?", (it["id"],)).fetchone():
            continue
        deal, why = score(it, q)
        DB.execute("INSERT INTO items(id,query,title,price,area,seller,pic,url,first_seen,deal) VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (it["id"], q["q"], it["title"], it["price"], it["area"], it["seller"], it["pic"], it["url"], time.time(), int(deal)))
        if deal:
            new_deals.append((it, why))
    DB.commit()
    return new_deals


def report():
    rows = DB.execute("SELECT query,title,price,area,seller,pic,url,first_seen,deal FROM items ORDER BY first_seen DESC LIMIT 400").fetchall()
    cards = []
    for q, t, p, a, s, pic, u, fs, d in rows:
        pic = ("https:" + pic) if pic.startswith("//") else pic
        cards.append(f"""<a class="c{' d' if d else ''}" href="{html.escape(u)}" target="_blank">
<img src="{html.escape(pic)}" loading="lazy" referrerpolicy="no-referrer"><b>¥{p:g} · {vnd(p)}</b>
<span>{html.escape(t[:80])}</span><small>{html.escape(a)} · {html.escape(s)} · {time.strftime('%d/%m %H:%M', time.localtime(fs))} · {html.escape(q)}</small></a>""")
    (HERE / "report.html").write_text(f"""<!DOCTYPE html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Deal Xianyu</title><style>body{{font:15px system-ui;margin:12px;background:#faf8f6}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}}
.c{{display:flex;flex-direction:column;gap:4px;background:#fff;border:1px solid #e6dfd8;border-radius:10px;padding:8px;color:#1d1612;text-decoration:none}}
.c.d{{border:2px solid #17703f;background:#e9f6ee}}.c img{{width:100%;aspect-ratio:1;object-fit:cover;border-radius:6px}}small{{color:#6b5f57}}</style>
<h1>Deal Xianyu (xanh = deal)</h1><div class=g>{''.join(cards)}</div>""", encoding="utf-8")
    print("Đã ghi report.html")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "report":
        return report()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(HERE / "profile"),
              headless=(CFG["headless"] and cmd == "run"), locale="zh-CN", viewport={"width": 1280, "height": 900})
        if cmd == "login":
            ctx.new_page().goto("https://www.goofish.com/")
            input("Đăng nhập trên cửa sổ vừa mở (quét QR Taobao/Alipay), xong bấm Enter ở đây...")
            return ctx.close()
        total = []
        for q in CFG["queries"]:
            print("→", q["q"])
            deals = ingest(q, scrape(ctx, q))
            total += deals
            time.sleep(3)
        ctx.close()
    for it, why in total:
        line = f"🔥 ¥{it['price']:g} ≈ {vnd(it['price'])} | {it['title'][:60]} | {it['area']} | {why}\n{it['url']}"
        print(line); notify(line)
    print(f"{len(total)} deal mới.")
    report()


if __name__ == "__main__":
    main()
