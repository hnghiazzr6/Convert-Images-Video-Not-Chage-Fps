# hnghiazzr6 

Công cụ chuyển đổi ảnh và video hàng loạt trên Windows bằng Python (`tkinter` + `Pillow` + `FFmpeg`), hỗ trợ gắn **Watermark logo ngang màn**, chỉnh tỉ lệ/độ mờ/kéo vị trí trực tiếp, lưu cấu hình tự động và đóng gói thành file `.exe` độc lập.

> **Tác giả:** made by hnghiazzr6

---

## Tính năng chính

* **Chuyển đổi ảnh hàng loạt giữ chất lượng:** Hỗ trợ `PNG`, `JPG`/`JPEG`, `WEBP`, `BMP`, `TIFF`; giữ nguyên độ phân giải gốc (không tự ý thu nhỏ làm vỡ hạt), hỗ trợ `EXIF` / `ICC Profile`, tự xoay đúng chiều ảnh, tùy chọn `WEBP Lossless` và chất lượng `JPEG` (`1 - 100`).
* **Chuyển đổi video hàng loạt giữ FPS gốc:** Hỗ trợ `MP4`, `MKV`, `MOV`, `WEBM`, `AVI` thông qua `FFmpeg`; mặc định giữ nguyên FPS gốc (`Giữ FPS gốc`) hoặc tùy chỉnh FPS, hỗ trợ các mức chất lượng `high`, `balanced`, `remux` (đổi container giữ nguyên luồng không mã hóa lại) và tùy chọn tắt tiếng.
* **Watermark logo ngang màn & kéo chỉnh trực tiếp:**
  * Chế độ `horizontal_band` đặt dải logo ngang màn hình với tỉ lệ chiều rộng tính theo `%` khung hình gốc, giữ đúng tỉ lệ logo (`Lanczos` trên ảnh, `flags=lanczos` trên video).
  * Điều chỉnh **Tỉ lệ rộng (%)**, **Độ mờ (`Opacity`)**, mốc căn nhanh (`Trên` / `Giữa` / `Dưới`, `Trái` / `Phải`) hoặc **kéo trực tiếp khung logo trên màn hình xem trước** để cập nhật tọa độ `X` / `Y` (`%`).
* **Kiểm tra thông số & Preset nhanh:** Quét danh sách tệp trong thư mục nguồn hoặc soi 1 tệp lẻ để xem kích thước ảnh, độ phân giải video, FPS và codec (khi có `ffprobe`), kèm bộ preset chuyển đổi nhanh.
* **Lưu cấu hình tự động:** Toàn bộ thiết lập được lưu vào `hnghiazzr6_config.json` ngay cạnh file chạy/file `.exe`.

---

## Cấu trúc thư mục gợi ý

```text
autochage/
├── hi.py                        # Mã nguồn ứng dụng giao diện Tkinter
├── README.md                    # Tài liệu hướng dẫn sử dụng
├── hnghiazzr6_config.json       # File cấu hình sinh tự động khi lưu/chạy
├── ffmpeg.exe                   # (Tùy chọn) Đặt cùng thư mục nếu không dùng PATH
├── ffprobe.exe                  # (Tùy chọn) Dùng để đọc thông số video
└── dist/
    └── hnghiazzr6_MediaStudio_Pro.exe
