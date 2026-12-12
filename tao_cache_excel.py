"""Đọc các file Excel xuất từ Google Maps và lưu thông tin hữu ích (tọa độ, ảnh, giờ mở cửa, số điện thoại...) vào data/google_maps_cache.json.
File này dùng để bổ sung tọa độ, ảnh, giờ mở cửa cho các quán trong file CSV (khớp theo tên và địa chỉ).
Cách chạy:  python tao_cache_excel.py file1.xlsx file2.xlsx ...   (chạy lại nhiều file được, quán trùng sẽ cập nhật)"""
import json, os, re, sys
import pandas as pd
from import_excel import toa_do, gio_mo_cua, lay_link

DUONG_DAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "google_maps_cache.json")


def main(files):
    cache = {}
    if os.path.exists(DUONG_DAN):
        with open(DUONG_DAN, encoding="utf-8") as f:
            cache = {c["cid"]: c for c in json.load(f)}
    for fp in files:
        df = pd.read_excel(fp)
        for _, r in df.iterrows():
            lat, lng = toa_do(r["link"])
            if lat is None or pd.isna(r["title"]):
                continue
            mo, dong = gio_mo_cua(r["open_hours"])
            sao = float(r["review_rating"]) if pd.notna(r["review_rating"]) else 0
            cid = str(int(r["cid"]))
            cache[cid] = dict(cid=cid, ten=str(r["title"]).strip(), dia_chi=str(r["address"]), lat=lat, lng=lng, gio_mo=mo, gio_dong=dong,
                              sdt=re.sub(r"[^\d+]", "", str(r["phone"])) if pd.notna(r["phone"]) else "",
                              anh=str(r["thumbnail"]) if pd.notna(r["thumbnail"]) else "",
                              sao=round(sao / 1e6 if sao > 5 else sao, 1) or None, luot=int(r["review_count"]) if pd.notna(r["review_count"]) else 0,
                              dat_ban=(lay_link(r["reservations"]) or [""])[0])
    with open(DUONG_DAN, "w", encoding="utf-8") as f:
        json.dump(list(cache.values()), f, ensure_ascii=False)
    print("Đã lưu", len(cache), "địa điểm vào", DUONG_DAN)


if __name__ == "__main__":
    main(sys.argv[1:])
