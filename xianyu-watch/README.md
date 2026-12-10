# Xianyu Watch

Tự quét Xianyu (goofish.com) mỗi ngày theo các từ khoá cối trong `config.json`,
chỉ báo tin MỚI chưa thấy và đáng nhập, rồi dựng `report.html` (xanh = deal).

## Cài (1 lần, trên máy của bạn)
```bash
pip install playwright && playwright install chromium
python watch.py login    # đăng nhập Xianyu bằng QR, profile lưu trong ./profile
```

## Dùng hằng ngày
```bash
python watch.py run      # quét + in deal mới + (tuỳ chọn) gửi Telegram + ghi report.html
```
Mở `report.html` để lướt. Tự động hoá: cron/Task Scheduler chạy `python watch.py run` mỗi sáng.

## Deal là gì
- Giá ≤ `max_price` bạn đặt cho từ khoá đó, hoặc
- ≤ 80% median giá các tin đã thấy cùng từ khoá (cần ≥ 5 mẫu).
Tin có từ trong `exclude_words` (收, 求购, 同款, 配件…) bị bỏ.

## Giới hạn cần biết
- Chưa test được trên Xianyu thật (môi trường dựng tool bị chặn host). Phần bắt API tìm kiếm
  và nút sắp xếp "新发布" có thể cần chỉnh; nếu không bắt được dữ liệu, tool lưu `debug.png`.
- Xianyu chống bot: quét vừa phải (vài từ khoá/ngày), nếu dính captcha thì `headless: false` và giải tay.
- Chỉnh `max_price` theo giá nhập bạn chấp nhận được; sửa `rate` khi tỷ giá đổi.
