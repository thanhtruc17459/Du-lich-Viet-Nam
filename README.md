# Du lịch Việt Nam – bản demo web Quy Nhơn

## Chạy trên máy
1. Cài Python 3 (nhớ tick "Add python.exe to PATH"). Mở terminal trong thư mục này.
2. `python -m pip install -r requirements.txt`
3. `copy .env.example .env` (Windows). Mở `.env` điền: `AI_API_KEY` (khóa Anthropic, để trống vẫn chạy), `SECRET_KEY` (chuỗi bất kỳ dài), `DEMO_PASS` (mật khẩu tài khoản `demo`).
4. `python app.py` rồi mở http://127.0.0.1:5000

## Dữ liệu hiện tại
- Danh sách quán lấy từ 4 file CSV trong `data/nguon/` (ăn uống, cà phê, du lịch, dịch vụ): tên, loại hình, địa chỉ, khoảng giá, website, fanpage, điểm đánh giá, hạng sao khách sạn.
- File CSV KHÔNG có tọa độ, ảnh, giờ mở cửa. Các thông tin này được bổ sung từ `data/google_maps_cache.json` (làm từ các file Excel Google Maps), khớp theo tên và địa chỉ:
  - khớp chắc chắn: ghim đúng vị trí, có ảnh, giờ mở cửa, số điện thoại;
  - không khớp: ghim gần đúng theo tên đường (có ghi chú), hoặc chưa ghim được; không có ảnh và giờ mở cửa.
- Nút "Chỉ đường" mở Google Maps theo ĐÚNG tên và địa chỉ đang hiển thị, nên thông tin và đường đi luôn khớp nhau.
- Giá hiển thị đúng như trong CSV, kèm ghi chú nguồn giá (ví dụ "Ước tính theo mặt bằng thị trường"). Chủ quán nhận quán rồi có thể nhập giá thật.

## Cách cập nhật dữ liệu (cần `python -m pip install pandas openpyxl` một lần)
**A. Thêm hoặc sửa quán bằng CSV (cách thường dùng)**
1. Chép file CSV mới vào `data/nguon/` (giữ nguyên các file cũ). Tên file phải chứa một trong các cụm `an_uong`, `ca_phe`, `du_lich`, `dich_vu`, và có đúng các cột như file mẫu.
2. Chạy `python import_csv.py`. Mỗi lần chạy, web dựng lại danh sách từ TẤT CẢ file CSV trong `data/nguon/`. Muốn xóa một quán thì xóa dòng đó khỏi CSV rồi chạy lại.
3. Quán do chủ quán đã nhận (có tài khoản) thì được giữ nguyên, không bị ghi đè.

**B. Bổ sung tọa độ, ảnh, giờ mở cửa từ Excel Google Maps mới**
1. `python tao_cache_excel.py ten_file.xlsx` (đưa nhiều file cùng lúc được).
2. Chạy lại `python import_csv.py` để các quán mới khớp được thêm thông tin.

**C. Đưa dữ liệu mới lên web Render**
Upload các file `data/places.json` và `data/google_maps_cache.json` lên GitHub (đè file cũ). Render tự cập nhật sau vài phút.

## Chủ quán
- Bấm "Chủ quán" > "Tạo tài khoản" (tên đăng nhập 3-30 ký tự: chữ, số, `_ . -`; mật khẩu từ 6 ký tự). Mật khẩu được mã hóa, mỗi người chỉ sửa được quán của mình.
- Chủ quán NHẬN quán đã có (nhập đúng số điện thoại của quán trên bản đồ để xác nhận) hoặc THÊM quán mới: địa chỉ, giờ mở/đóng, chỗ ngồi, mái che, nhận đặt bàn, Zalo/Facebook/TikTok/Website, khuyến mãi, hôm nay có bán hay nghỉ, mức đông, vị trí trên bản đồ.
- Chỉ quán có số điện thoại trong dữ liệu mới nhận được. Quán chưa có số thì thêm quán mới.
- Có thể đặt `DEMO_PASS` để có tài khoản `demo`. KHÔNG đặt khi đưa web lên mạng công khai.

## Khung chat "Hỏi AI"
Bấm nút Hỏi AI ở góc dưới bên phải để hỏi bằng câu tự nhiên. Có `AI_API_KEY` thì AI viết câu trả lời, không có thì web tự trả lời bằng danh sách quán phù hợp.

## Đưa lên Render
Đặt biến môi trường `SECRET_KEY`, `AI_API_KEY`. Gói miễn phí xóa dữ liệu ghi thêm khi khởi động lại (tài khoản chủ quán, quán thêm mới, đặt bàn sẽ mất).
