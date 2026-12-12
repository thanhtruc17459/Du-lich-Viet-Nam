"""Nhập địa điểm từ các file Excel (xuất từ Google Maps) vào data/places.json.
Cách chạy (có thể đưa nhiều file cùng lúc):
    python import_excel.py "Ăn_uống_Quy_Nhơn.xlsx" "Cà_phê_Quy_Nhơn_Bình_Định.xlsx" "Du_lịch_Quy_Nhơn.xlsx" "Dịch_vụ_Quy_Nhơn.xlsx"
Chạy lại nhiều lần được. Quán do chủ quán đã nhận (có tài khoản) thì giữ nguyên.
Mọi quán mẫu cũ không có trong Excel sẽ bị xóa. Chỉ giữ địa điểm nằm trong khu vực Quy Nhơn (lọc theo tọa độ)."""
import json, os, re, sys, unicodedata
import pandas as pd

THU_MUC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
LUU_TRU = ("khách sạn", "căn hộ", "biệt thự", "resort", "homestay", "nhà nghỉ", "nhà/căn hộ", "nhà khách", "hostel", "nghỉ dưỡng", "lưu trú", "nhà trọ", "phòng cho thuê")
# Giá ước tính theo loại hình (thấp, cao), Excel không có giá quán ăn
GIA = {"ca_phe": (25000, 45000), "tra_sua": (25000, 45000), "an_vat": (20000, 45000), "bun": (30000, 50000), "pho_mi_quang": (35000, 60000),
       "com": (40000, 70000), "mi_cay": (45000, 70000), "ga_ran": (50000, 100000), "nha_hang": (80000, 200000), "quan_nhau": (120000, 300000)}
AN_UONG_TU = ("nhà hàng", "quán", "cà phê", "ăn", "bar", "pub", "trà", "kem", "bánh")


def bo_dau(s):
    s = str(s).lower().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def co(t, tu):
    # Tìm nguyên từ, ví dụ "ốc" không khớp trong "cốc"
    return re.search(r"(?<!\w)" + re.escape(tu) + r"(?!\w)", t) is not None


def tim_het(t, ds):
    return [x for x in ds if co(t, x)]


def toa_do(link):
    m = re.search(r"!3d([\d.]+)!4d([\d.]+)", str(link))
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


def lay_link(cot):
    kq = []
    try:
        for x in json.loads(str(cot)):
            u = x.get("link", "")
            m = re.search(r"q=(https?://[^&]+)", u)
            kq.append(m.group(1) if m else u)
    except Exception:
        pass
    return [u for u in kq if u.startswith("http")]


def gio_mo_cua(cot):
    try:
        d = json.loads(str(cot))
    except Exception:
        return "", ""
    ds = []
    for v in (d.values() if isinstance(d, dict) else []):
        if not v:
            continue
        if "cả ngày" in v[0].lower():
            ds.append(("00:00", "23:59"))
            continue
        m = re.match(r"(\d{1,2}:\d{2})\D+(\d{1,2}:\d{2})", v[0])
        if m:
            ds.append((m.group(1).zfill(5), m.group(2).zfill(5)))
    return max(set(ds), key=ds.count) if ds else ("", "")


def phan_loai(ten, loai, kieu_file):
    t = (str(ten) + " | " + str(loai)).lower()
    l = str(loai).lower()
    if kieu_file == "dich_vu":
        return "dich_vu", [l]
    if kieu_file == "du_lich" and not any(k in l for k in AN_UONG_TU):
        if any(k in l for k in LUU_TRU):
            return "luu_tru", [k for k in ("khách sạn", "căn hộ", "biệt thự", "resort", "homestay", "nhà nghỉ") if k in t] or ["lưu trú"]
        return "tham_quan", ["tham quan", l]
    if tim_het(t, ("trà sữa", "trà trân châu", "milk tea", "bubble tea", "tiệm trà", "trà chanh")):
        return "tra_sua", ["trà sữa"] + tim_het(t, ("trà chanh",))
    if any(k in t for k in ("cà phê", "cafe", "café", "coffee", "espresso", "cà phơ")):
        return "ca_phe", ["cà phê"]
    if tim_het(t, ("gà rán", "gà chiên", "fried chicken", "kfc", "lotteria", "jollibee", "popeyes")):
        return "ga_ran", ["gà rán"]
    if co(t, "mì cay"):
        return "mi_cay", ["mì cay"]
    mon = tim_het(t, ("phở", "mì quảng", "hủ tiếu", "bánh canh", "miến"))
    if mon:
        return "pho_mi_quang", mon
    if "bún" in t:
        return "bun", ["bún"] + tim_het(t, ("bún rạm", "bún tôm", "bún chả cá", "bún cua", "bún bò", "bún riêu", "bún đậu", "bún sứa"))
    if co(t, "cơm"):
        return "com", ["cơm"]
    mon = tim_het(t, ("hải sản", "cá ngừ", "ốc", "ghẹ", "cua", "tôm hùm", "mực"))
    if mon or "hải sản" in t:
        return "quan_nhau", ["hải sản"] + [m for m in mon if m != "hải sản"]
    if tim_het(t, ("beer", "nhậu", "bia", "pub", "bar", "lẩu bò", "quán nướng")):
        return "quan_nhau", ["quán nhậu", "bia"]
    mon = tim_het(t, ("bánh xèo", "bánh tráng", "bánh khọt", "bánh bèo", "bánh mì", "bánh ướt", "nem", "chè", "kem", "bánh", "ăn vặt", "phố ẩm thực", "bột chiên", "xiên"))
    if mon or any(k in l for k in ("tiệm bánh", "cửa hàng kem", "ăn vặt")):
        return "an_vat", mon or [l]
    return "nha_hang", ["nhà hàng"] + tim_het(t, ("lẩu", "nướng", "buffet", "pizza", "sushi", "chay", "đặc sản", "hàn quốc", "nhật"))


def gia_dem(s):
    # Cột status của khách sạn chứa giá một đêm, ví dụ "729.792 ₫"
    m = re.fullmatch(r"\s*([\d.]+)[\s\xa0]*₫\s*", str(s))
    return int(m.group(1).replace(".", "")) if m else None


def doc_file(duong_dan):
    ten = bo_dau(os.path.basename(duong_dan))
    kieu = "dich_vu" if "dich_vu" in ten else "du_lich" if "du_lich" in ten else "an_uong"
    return kieu, pd.read_excel(duong_dan)


def main(files):
    with open(os.path.join(THU_MUC, "places.json"), encoding="utf-8") as f:
        cu = json.load(f)
    giu = [p for p in cu if p.get("nguon") == "chu_quan" or (p["id"].startswith("gm-") and p.get("chu"))]
    da_co = {p["id"] for p in giu}
    moi, thay_vao, bo_qua = [], 0, 0
    for fp in files:
        kieu, df = doc_file(fp)
        for _, r in df.iterrows():
            pid = "gm-" + str(int(r["cid"]))[-9:]
            lat, lng = toa_do(r["link"])
            if pid in da_co or lat is None or not (13.55 <= lat <= 13.95 and 109.05 <= lng <= 109.50) or pd.isna(r["title"]) or "vĩnh viễn" in str(r["status"]).lower():
                bo_qua += 1
                continue
            da_co.add(pid)
            ten, loai = str(r["title"]).strip(), str(r["category"])
            nhom, mon = phan_loai(ten, loai, kieu)
            mo, dong = gio_mo_cua(r["open_hours"])
            web = str(r["website"]) if pd.notna(r["website"]) else ""
            dat = lay_link(r["reservations"])
            tat_ca = [web] + dat
            gia = gia_dem(r["status"]) if nhom == "luu_tru" else None
            if nhom == "luu_tru" and gia:
                gt, uoc = "~{:,}đ/đêm".format(round(gia, -3)).replace(",", "."), False
            elif nhom in GIA:
                lo, hi = GIA[nhom]
                gia, gt, uoc = (lo + hi) // 2, "~{:,}–{:,}đ".format(lo, hi).replace(",", "."), True
            else:
                gt, uoc = "Chưa rõ giá", False
            sao = float(r["review_rating"]) if pd.notna(r["review_rating"]) else 0
            sao = round(sao / 1e6 if sao > 5 else sao, 1)
            moi.append(dict(
                id=pid, ten=ten, nhom=nhom, mon=mon, lat=lat, lng=lng, gia=gia,
                gia_text=gt, gia_uoc=uoc,
                gio_mo=mo, gio_dong=dong, cho_ngoi=nhom in ("ca_phe", "nha_hang", "com", "quan_nhau", "bun", "an_vat", "pho_mi_quang", "mi_cay", "ga_ran", "tra_sua"),
                mai_che=False, dat_ban=False, realtime=False, chu="", ban="", ngay="", trang_thai="", dia_chi=str(r["address"]),
                sdt=re.sub(r"[^\d+]", "", str(r["phone"])) if pd.notna(r["phone"]) else "",
                zalo=next((u for u in tat_ca if "zalo.me" in u), ""), facebook=next((u for u in tat_ca if "facebook.com" in u), ""), tiktok="",
                website=web if "facebook.com" not in web else "", link_dat_ban=dat[0] if dat else "",
                anh=str(r["thumbnail"]) if pd.notna(r["thumbnail"]) else "", sao=sao or None,
                luot_danh_gia=int(r["review_count"]) if pd.notna(r["review_count"]) else 0,
                mo_ta="%s tại Quy Nhơn (dữ liệu từ Google Maps)." % loai, mo_ta_en="%s in Quy Nhon (data from Google Maps)." % loai,
                tag=["nhom", "cap_doi"] + (["mot_minh"] if nhom in ("ca_phe", "bun", "com", "pho_mi_quang", "tra_sua", "luu_tru", "tham_quan") else []),
                khuyen_mai="", nguon="google_maps"))
    for p in giu:
        p.setdefault("sao", None), p.setdefault("luot_danh_gia", 0), p.setdefault("website", ""), p.setdefault("link_dat_ban", ""), p.setdefault("gia_uoc", False)
    with open(os.path.join(THU_MUC, "places.json"), "w", encoding="utf-8") as f:
        json.dump(giu + moi, f, ensure_ascii=False, indent=0)
    dem = {}
    for p in moi:
        dem[p["nhom"]] = dem.get(p["nhom"], 0) + 1
    print("Đã nhập", len(moi), "địa điểm (bỏ qua", bo_qua, "dòng trùng/đóng cửa/thiếu tọa độ). Theo nhóm:", dem)


if __name__ == "__main__":
    print("File này không còn dùng để nhập quán. Hãy dùng: python import_csv.py (nhập từ CSV) hoặc python tao_cache_excel.py (bổ sung tọa độ/ảnh từ Excel). Xem README.md.")
