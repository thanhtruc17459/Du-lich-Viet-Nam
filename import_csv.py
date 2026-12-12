"""Nhập danh sách địa điểm từ các file CSV trong thư mục data/nguon/ vào data/places.json.
Cách chạy:  python import_csv.py            (đọc mọi file *.csv trong data/nguon/)
Chạy lại nhiều lần được: địa điểm đã có sẽ được cập nhật, quán do chủ quán đã nhận (có tài khoản) thì giữ nguyên.
Tọa độ, ảnh, giờ mở cửa, số điện thoại được lấy thêm từ data/google_maps_cache.json (khớp theo tên và địa chỉ). Địa điểm không khớp thì chưa ghim lên bản đồ."""
import glob, hashlib, json, os, re, sys, urllib.parse
import pandas as pd
from import_excel import phan_loai, bo_dau

THU_MUC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CHUNG = {"cafe", "coffee", "quan", "nha", "hang", "quy", "nhon", "tiem", "banh", "an", "khach", "san", "hotel", "homestay", "resort", "bun", "com", "hai", "san", "tuoi", "song", "cua", "hang"}


def tk(s):
    return re.findall(r"[a-z0-9]+", bo_dau(s))


def khop(ten, dc, cache):
    # Tìm quán trong cache Google Maps trùng tên và đúng đường. Trả về None nếu không chắc chắn.
    a = set(tk(ten))
    pho = set(tk(re.sub(r"^[\d/a-z-]+\s+", "", dc.strip(), flags=re.I))) if not bo_dau(dc).startswith("khu") else set()
    tot, diem_tot = None, 0
    for c in cache:
        b = set(tk(c["ten"]))
        inter = a & b
        if not inter or not (inter - CHUNG):
            continue
        diem = len(inter) / len(a | b)
        if not (diem >= 0.55 or (len(inter) >= 2 and len(inter) == min(len(a), len(b)))):
            continue
        if len(pho) >= 2 and not pho <= set(tk(c["dia_chi"])):
            continue
        if diem > diem_tot:
            tot, diem_tot = c, diem
    return tot


def gan_dung(dc, cache):
    # Không khớp được quán: lấy vị trí giữa các quán khác trên cùng con đường (hoặc cùng khu) làm vị trí gần đúng
    pho = " ".join(tk(re.sub(r"^[\d/a-z-]+\s+", "", dc.strip(), flags=re.I)))
    if len(pho.split()) < 2:
        return None
    gan = [c for c in cache if pho in " ".join(tk(c["dia_chi"])) and 13.55 <= c["lat"] <= 13.95 and 109.05 <= c["lng"] <= 109.5]
    if not gan:
        return None
    gan.sort(key=lambda c: c["lat"])
    giua = gan[len(gan) // 2]
    return giua["lat"], giua["lng"]


def so(x):
    try:
        return float(x) if pd.notna(x) else None
    except (TypeError, ValueError):
        return None


def chuoi(x):
    return str(x).strip() if pd.notna(x) else ""


def link_http(x):
    s = chuoi(x)
    return s if s.startswith(("http://", "https://")) else ""


def main():
    with open(os.path.join(THU_MUC, "google_maps_cache.json"), encoding="utf-8") as f:
        cache = json.load(f)
    with open(os.path.join(THU_MUC, "places.json"), encoding="utf-8") as f:
        cu = json.load(f)
    giu = [p for p in cu if p.get("chu")]
    da_nhan = {p["id"] for p in giu}
    moi, thieu_toa_do = [], 0
    for fp in sorted(glob.glob(os.path.join(THU_MUC, "nguon", "*.csv"))):
        ten_file = bo_dau(os.path.basename(fp))
        kieu = "dich_vu" if "dich_vu" in ten_file else "du_lich" if "du_lich" in ten_file else "an_uong"
        df = pd.read_csv(fp, encoding="utf-8-sig")
        for _, r in df.iterrows():
            ten, loai, dc = chuoi(r["Tên địa điểm"]), chuoi(r["Loại hình"]), chuoi(r["Địa chỉ / khu vực"])
            if not ten:
                continue
            pid = "cs-" + hashlib.md5((" ".join(tk(ten)) + "|" + " ".join(tk(dc))).encode()).hexdigest()[:8]
            if pid in da_nhan or any(p["id"] == pid for p in moi):
                continue
            nhom, mon = phan_loai(ten, loai, kieu)
            c = khop(ten, dc, cache)
            thap, cao = so(r["Giá thấp nhất (VND)"]), so(r["Giá cao nhất (VND)"])
            tt_gia = chuoi(r["Trạng thái giá"])
            sao, luot, nen = so(r["Điểm đánh giá (0-5)"]), so(r["Số lượt đánh giá"]), chuoi(r["Nền tảng đánh giá"])
            if sao is None and c and c["sao"]:
                sao, luot, nen = c["sao"], c["luot"], "Google Maps"
            vi_tri = (c["lat"], c["lng"]) if c else gan_dung(dc, cache)
            if not vi_tri:
                thieu_toa_do += 1
            dia_chi = dc if "Quy Nhơn" in dc else (dc + ", Quy Nhơn, Gia Lai")
            hien_thi, don_vi = chuoi(r["Khoảng giá hiển thị"]), chuoi(r["Đơn vị tính giá"])
            moi.append(dict(
                id=pid, ten=ten, nhom=nhom, mon=mon, loai_hinh=loai, lat=vi_tri[0] if vi_tri else None, lng=vi_tri[1] if vi_tri else None, toa_do_gan_dung=bool(vi_tri and not c),
                gia=int(thap) if thap is not None else None, gia_cao=int(cao) if cao is not None else None,
                gia_text=(hien_thi + (" / " + don_vi if don_vi else "")) if hien_thi else "Chưa rõ giá",
                gia_uoc=tt_gia.startswith("Ước tính"), gia_nguon=tt_gia,
                gio_mo=c["gio_mo"] if c else "", gio_dong=c["gio_dong"] if c else "",
                cho_ngoi=nhom in ("ca_phe", "nha_hang", "com", "quan_nhau", "bun", "an_vat", "pho_mi_quang", "mi_cay", "ga_ran", "tra_sua"),
                mai_che=False, dat_ban=False, realtime=False, chu="", ban="", ngay="", trang_thai="", dia_chi=dia_chi,
                sdt=c["sdt"] if c else "", zalo="", facebook=link_http(r["Fanpage Facebook"]), tiktok="", website=link_http(r["Website"]),
                link_dat_ban=c["dat_ban"] if c else "", anh=c["anh"] if c else "", sao=sao, luot_danh_gia=int(luot or 0), nen_tang_sao=nen,
                hang_sao=chuoi(r["Hạng sao lưu trú (nếu có)"]), xac_minh=chuoi(r["Trạng thái xác minh"]),
                chi_duong="https://www.google.com/maps/dir/?api=1&destination=" + urllib.parse.quote("%s, %s" % (ten, dia_chi)),
                mo_ta="%s tại Quy Nhơn." % loai, mo_ta_en="%s in Quy Nhon." % loai,
                tag=["nhom", "cap_doi"] + (["mot_minh"] if nhom in ("ca_phe", "bun", "com", "pho_mi_quang", "tra_sua", "luu_tru", "tham_quan") else []),
                khuyen_mai="", nguon="csv"))
    for p in giu:
        for k, v in (("gia_cao", None), ("gia_uoc", False), ("gia_nguon", ""), ("nen_tang_sao", ""), ("hang_sao", ""), ("xac_minh", ""), ("chi_duong", ""), ("toa_do_gan_dung", False)):
            p.setdefault(k, v)
    with open(os.path.join(THU_MUC, "places.json"), "w", encoding="utf-8") as f:
        json.dump(giu + moi, f, ensure_ascii=False, indent=0)
    dem = {}
    for p in moi:
        dem[p["nhom"]] = dem.get(p["nhom"], 0) + 1
    print("Đã nhập %d địa điểm từ CSV (giữ %d quán của chủ quán)." % (len(moi), len(giu)))
    print("Khớp chính xác với Google Maps: %d. Vị trí gần đúng theo tên đường: %d. Chưa có vị trí: %d. Có ảnh: %d." % (sum(1 for p in moi if p["lat"] and not p["toa_do_gan_dung"]), sum(1 for p in moi if p["toa_do_gan_dung"]), thieu_toa_do, sum(1 for p in moi if p["anh"])))
    print("Theo nhóm:", dem)


if __name__ == "__main__":
    main()
