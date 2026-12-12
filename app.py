import json, os, re, secrets, unicodedata
from datetime import datetime, timedelta, timezone
import requests
from flask import Flask, jsonify, request, send_file
from itsdangerous import URLSafeTimedSerializer
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
THU_MUC = os.path.join(os.path.dirname(__file__), "data")
KHOA = URLSafeTimedSerializer(os.getenv("SECRET_KEY", "doi-khoa-bi-mat-nay"))

NHOM = {  # khóa: (tên Việt, tên Anh, biểu tượng)
    "an_vat": ("Ăn vặt", "Snacks", "🥟"), "bun": ("Bún", "Noodle soups (bún)", "🍜"),
    "pho_mi_quang": ("Phở / Mì Quảng", "Phở / Mì Quảng", "🍲"), "mi_cay": ("Mì cay", "Spicy noodles", "🌶️"),
    "ga_ran": ("Gà rán", "Fried chicken", "🍗"), "tra_sua": ("Trà sữa", "Milk tea", "🧋"),
    "ca_phe": ("Cà phê", "Coffee", "☕"), "com": ("Cơm", "Rice dishes", "🍚"), "nha_hang": ("Nhà hàng", "Restaurants", "🍽️"),
    "luu_tru": ("Lưu trú", "Stay", "🏨"), "dich_vu": ("Dịch vụ", "Services", "🧰"),
    "quan_nhau": ("Quán nhậu / Hải sản", "Seafood & drinks", "🍻"), "tham_quan": ("Tham quan nổi bật", "Attractions", "🏝️"),
    "luu_tru": ("Lưu trú", "Stays", "🏨"), "dich_vu": ("Dịch vụ", "Services", "🧰")}
KHONG_CHIA = {"tham_quan", "luu_tru", "dich_vu"}  # nhóm không chia theo chỗ ngồi
TU_BO_QUA = {"toi", "nay", "muon", "nguoi", "mot", "minh", "di", "uong", "gan", "quan", "cho", "va", "co", "khong", "gia", "nhom", "ban", "be", "k", "dong", "duoi", "tren", "khoang", "tam", "ngon", "nao", "dau", "hai", "nguoi", "gan", "thich"}


def doc(ten):
    with open(os.path.join(THU_MUC, ten), encoding="utf-8") as f:
        return json.load(f)


def ghi(ten, du_lieu):
    with open(os.path.join(THU_MUC, ten), "w", encoding="utf-8") as f:
        json.dump(du_lieu, f, ensure_ascii=False, indent=1)


def bo_dau(s):
    s = s.lower().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def bay_gio():
    return datetime.now(timezone(timedelta(hours=7)))


def phut(gio):
    h, m = gio.split(":")
    return int(h) * 60 + int(m)


def dang_mo(p):
    try:
        b = bay_gio()
        now, mo, dong = b.hour * 60 + b.minute, phut(p["gio_mo"]), phut(p["gio_dong"])
        return mo <= now <= dong if mo <= dong else (now >= mo or now <= dong)
    except Exception:
        return False


def cong_khai(p):
    q = {k: v for k, v in p.items() if k != "chu"}
    q["dang_mo"] = dang_mo(p)
    q["hom_nay"] = p["ban"] if p.get("ngay") == bay_gio().strftime("%Y-%m-%d") and p.get("ban") else "chua"
    q["nhom_ten"] = NHOM[p["nhom"]][:2]
    return q


def tu_khoa(nq, ds):
    tu_vung = set()
    for p in ds:
        tu_vung.update(bo_dau(m) for m in p["mon"])
    for vi, _, _ in NHOM.values():
        tu_vung.update(bo_dau(x.strip()) for x in re.split(r"/", vi))
    cau = " " + nq + " "
    khop = [v for v in tu_vung if " " + v + " " in cau]
    return [v for v in khop if not any(v != w and v in w for w in khop)]


def hieu(cau):
    t = cau.lower()
    kq = {"ngan_sach": None, "kieu": None}
    m = re.search(r"(\d+)\s*(k|nghìn|ngàn)", t)
    if m:
        kq["ngan_sach"] = int(m.group(1)) * 1000
    if "một mình" in t:
        kq["kieu"] = "mot_minh"
    elif "nhóm" in t or "bạn bè" in t or "gia đình" in t or "đông người" in t:
        kq["kieu"] = "nhom"
    elif "cặp đôi" in t or "người yêu" in t or "2 người" in t or "hai người" in t:
        kq["kieu"] = "cap_doi"
    return kq


@app.route("/")
def trang_chu():
    # Gửi thẳng file HTML, không qua bộ mẫu Jinja để tránh nhầm ký tự {# {{ trong CSS và JavaScript
    return send_file(os.path.join(os.path.dirname(__file__), "templates", "index.html"))


@app.route("/api/weather")
def thoi_tiet():
    url = ("https://api.open-meteo.com/v1/forecast?latitude=13.7765&longitude=109.2237"
           "&current=temperature_2m,precipitation,weather_code&hourly=precipitation_probability"
           "&daily=precipitation_probability_max&timezone=Asia%2FBangkok&forecast_days=1")
    try:
        d = requests.get(url, timeout=5).json()
        gio = d["hourly"]["time"].index(d["current"]["time"][:13] + ":00")
        ba_gio = d["hourly"]["precipitation_probability"][gio:gio + 3]
        return jsonify({"ok": True, "nhiet_do": d["current"]["temperature_2m"], "ma": d["current"]["weather_code"],
                        "dang_mua": d["current"]["precipitation"] > 0, "mua_3h": max(ba_gio),
                        "mua_ngay": d["daily"]["precipitation_probability_max"][0]})
    except Exception:
        return jsonify({"ok": False, "nhiet_do": 28, "ma": 2, "dang_mua": False, "mua_3h": 20, "mua_ngay": 30})


@app.route("/api/danh-muc")
def danh_muc():
    ds = [cong_khai(p) for p in doc("places.json")]
    top = lambda l, n: [{"id": p["id"], "ten": p["ten"]} for p in sorted(l, key=lambda p: -(p.get("sao") or 0))[:n]]
    kq = []
    for k, (vi, en, icon) in NHOM.items():
        trong = [p for p in ds if p["nhom"] == k]
        if not trong:
            continue
        chia = k not in KHONG_CHIA

        def sub(mon, l):
            ngoi = [p for p in l if p["cho_ngoi"]]
            khong = [p for p in l if not p["cho_ngoi"]]
            if not chia:
                return {"mon": mon, "n": len(l), "ngoi": top(l, 8), "khong": [], "n_ngoi": len(l), "n_khong": 0}
            return {"mon": mon, "n": len(l), "ngoi": top(ngoi, 6), "khong": top(khong, 6), "n_ngoi": len(ngoi), "n_khong": len(khong)}
        dem = {}
        for p in trong:
            for m in p["mon"]:
                dem[m] = dem.get(m, 0) + 1
        hang_dau = sorted(dem, key=lambda m: -dem[m])[:14]
        subs = [sub("", trong)] + [sub(m, [p for p in trong if m in p["mon"]]) for m in sorted(hang_dau)]
        kq.append({"k": k, "vi": vi, "en": en, "icon": icon, "chia": chia, "subs": subs})
    return jsonify(kq)


def chay_tim(a):
    q = a.get("q", "")
    nq = bo_dau(q)
    h = hieu(q)
    ngan_sach = int(a["gia"]) if a.get("gia") else h["ngan_sach"]
    kieu = a.get("kieu") or h["kieu"]
    ds = [cong_khai(p) for p in doc("places.json")]
    if a.get("nhom"):
        ds = [p for p in ds if p["nhom"] == a["nhom"]]
    if a.get("ten"):
        ds = [p for p in ds if bo_dau(a["ten"]) in bo_dau(p["ten"])]
    if a.get("mon"):
        ds = [p for p in ds if a["mon"] in p["mon"]]
    kws = tu_khoa(nq, ds) if nq and not a.get("mon") else []
    khong_thay = False
    con_lai = []
    if kws:
        ds = [p for p in ds if any(any(k in bo_dau(t) for t in p["mon"] + [p["ten"], NHOM[p["nhom"]][0]]) for k in kws)]
    if kws:
        da_co = " ".join(kws).split()
        con_lai = [w for w in re.findall(r"[a-z]+", nq) if len(w) >= 3 and w not in TU_BO_QUA and w not in da_co]
    if not kws and nq and not a.get("mon") and not a.get("nhom"):
        tu = [w for w in re.findall(r"[a-z]+", nq) if len(w) >= 2 and w not in TU_BO_QUA]
        if tu:
            cum = nq.strip()
            theo_cum = [p for p in ds if re.search(r"\b" + re.escape(cum) + r"\b", bo_dau(p["ten"]))]
            if theo_cum:
                ds = theo_cum
            else:
                ds = [p for p in ds if all(w in bo_dau(p["ten"] + " " + " ".join(p["mon"])) for w in tu)]
            khong_thay = not ds
    if ngan_sach:
        ds = [p for p in ds if p["gia"] is None or p["gia"] <= ngan_sach]
    if kieu:
        ds = [p for p in ds if kieu in p["tag"]]
    cho = a.get("cho")
    if cho == "ngoi":
        ds = [p for p in ds if p["cho_ngoi"]]
    elif cho == "mai_che":
        ds = [p for p in ds if p["mai_che"]]
    elif cho == "khong":
        ds = [p for p in ds if p["cho_ngoi"] is False]
    if a.get("mo") == "1":
        ds = [p for p in ds if p["dang_mo"] and p["hom_nay"] != "khong"]
    mua = a.get("mua") == "1"
    sx = a.get("sort", "noi_bat")
    if sx == "gia_tang":
        ds.sort(key=lambda p: (p["gia"] is None, p["gia"] or 0))
    elif sx == "gia_giam":
        ds.sort(key=lambda p: (p["gia"] is None, -(p["gia"] or 0)))
    elif sx == "sao":
        ds.sort(key=lambda p: -(((p.get("sao") or 0) * (p.get("luot_danh_gia") or 0) + 4.0 * 20) / ((p.get("luot_danh_gia") or 0) + 20)))
    else:
        def diem(p):
            d = 3 if p["realtime"] and p["hom_nay"] == "co" else 0
            d += 2 if mua and p["mai_che"] else 0
            d += 1 if p["dang_mo"] else 0
            d -= 5 if p["hom_nay"] == "khong" else 0
            d -= 1 if p["trang_thai"] == "dong" else 0
            d += (p.get("sao") or 0) / 5
            d += 2 if con_lai and any(w in bo_dau(p["ten"]) for w in con_lai) else 0 + min((p.get("luot_danh_gia") or 0) / 500, 1)
            return -d
        ds.sort(key=diem)
    dong = [p for p in ds if p["trang_thai"] == "dong"]
    thay_the = []
    for p in dong:
        q2 = next((x for x in ds if x["nhom"] == p["nhom"] and x["trang_thai"] != "dong" and x["hom_nay"] != "khong"), None)
        if q2:
            thay_the.append({"ten": p["ten"], "thay": q2["ten"]})
    return ds, thay_the, con_lai, kws, khong_thay


@app.route("/api/tim")
def tim():
    a = request.args
    ds, thay_the, con_lai, kws, khong_thay = chay_tim(a)
    trang = max(int(a.get("trang", 1) or 1), 1)
    return jsonify({"ket_qua": ds[(trang - 1) * 24: trang * 24], "tong": len(ds), "khong_thay": khong_thay, "luu_y": con_lai[:3], "thay_the": thay_the[:5], "tu_khoa": kws})


@app.route("/api/hoi-ai", methods=["POST"])
def hoi_ai():
    # Khung chat: tìm quán bằng đúng bộ lọc của ô tìm kiếm, rồi nhờ AI viết câu trả lời. Không có AI thì tự viết câu trả lời ngắn.
    d = request.get_json(force=True)
    cau = str(d.get("cau_hoi", ""))[:300]
    ds = chay_tim({"q": cau, "mua": "1" if d.get("mua") else "0"})[0]
    ung_vien = ds[:12]
    top3 = ung_vien[:3]
    if not ung_vien:
        return jsonify({"nguon": "du_phong", "tra_loi": "Mình chưa tìm thấy quán phù hợp. Bạn thử nói rõ món, ngân sách hoặc khu vực nhé.", "quan": []})
    tra_loi = "Mình tìm được %d nơi phù hợp. Nổi bật: %s." % (len(ds), "; ".join("%s%s" % (p["ten"], " (%s sao)" % p["sao"] if p.get("sao") else "") for p in top3))
    chon, nguon = top3, "du_phong"
    khoa = os.getenv("AI_API_KEY")
    if khoa:
        danh_sach = "\n".join("%s | %s | %s | sao %s | %s" % (p["id"], p["ten"], p["gia_text"], p.get("sao"), p["mo_ta"]) for p in ung_vien)
        nd = ("Bạn là trợ lý du lịch Quy Nhơn, trả lời thân thiện, ngắn gọn (tối đa 4 câu) bằng ngôn ngữ của câu hỏi. Chỉ nhắc tới quán trong danh sách, không bịa.\n"
              "Trời mưa: %s\nCâu hỏi: %s\nDanh sách (id | tên | giá | sao | mô tả):\n%s\n"
              'Trả về JSON dạng {"tra_loi":"...","ids":["id1","id2"]} (tối đa 3 id) và không viết gì thêm.' % ("có" if d.get("mua") else "không", cau, danh_sach))
        try:
            r = requests.post("https://api.anthropic.com/v1/messages",
                              headers={"x-api-key": khoa, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                              json={"model": os.getenv("AI_MODEL", "claude-haiku-5-5"), "max_tokens": 500, "messages": [{"role": "user", "content": nd}]}, timeout=10)
            kq = json.loads(r.json()["content"][0]["text"].replace("```json", "").replace("```", "").strip())
            theo_id = {p["id"]: p for p in ung_vien}
            ds_chon = [theo_id[i] for i in kq.get("ids", []) if i in theo_id][:3]
            if kq.get("tra_loi") and ds_chon:
                tra_loi, chon, nguon = str(kq["tra_loi"])[:600], ds_chon, "ai"
        except Exception:
            pass
    return jsonify({"nguon": nguon, "tra_loi": tra_loi, "quan": chon})


@app.route("/api/ai-chon", methods=["POST"])
def ai_chon():
    # AI chọn 3 nơi nổi bật trong các quán đã lọc. Lỗi hoặc quá 10 giây thì trả gợi ý dự phòng.
    d = request.get_json(force=True)
    theo_id = {p["id"]: p for p in doc("places.json")}
    ds = [theo_id[i] for i in d.get("ids", [])[:15] if i in theo_id]
    du_phong = [{"id": p["id"], "ly_do": p["mo_ta"]} for p in ds[:3]]
    khoa = os.getenv("AI_API_KEY")
    if not khoa or not ds:
        return jsonify({"nguon": "du_phong", "chon": du_phong})
    danh_sach = "\n".join("%s | %s | %s | %s" % (p["id"], p["ten"], p["gia_text"], p["mo_ta"]) for p in ds)
    nd = ("Bạn là trợ lý du lịch Quy Nhơn. Chỉ được chọn trong danh sách, không bịa.\nCâu hỏi: %s\nTrời mưa: %s\n"
          "Danh sách (id | tên | giá | mô tả):\n%s\nChọn tối đa 3 nơi hợp nhất, trả JSON dạng "
          '[{"id":"...","ly_do":"..."}] và không viết gì thêm.' % (d.get("cau_hoi", ""), "có" if d.get("mua") else "không", danh_sach))
    try:
        r = requests.post("https://api.anthropic.com/v1/messages",
                          headers={"x-api-key": khoa, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                          json={"model": os.getenv("AI_MODEL", "claude-haiku-5-5"), "max_tokens": 500,
                                "messages": [{"role": "user", "content": nd}]}, timeout=10)
        chu = r.json()["content"][0]["text"].replace("```json", "").replace("```", "").strip()
        chon = [c for c in json.loads(chu) if c.get("id") in theo_id][:3]
        if chon:
            return jsonify({"nguon": "ai", "chon": chon})
    except Exception:
        pass
    return jsonify({"nguon": "du_phong", "chon": du_phong})


# ---------- Chủ quán ----------
def nguoi_dung():
    try:
        return KHOA.loads(request.headers.get("X-Token", ""), max_age=7 * 86400)["u"]
    except Exception:
        return None


@app.route("/api/chu-quan/dang-ky", methods=["POST"])
def dang_ky():
    d = request.get_json(force=True)
    u, mk = str(d.get("user", "")).lower(), str(d.get("pass", ""))
    if not re.fullmatch(r"[a-z0-9_.-]{3,30}", u) or len(mk) < 6:
        return jsonify({"loi": "Tên đăng nhập 3-30 ký tự (chữ, số, dấu _ . -), mật khẩu từ 6 ký tự"}), 400
    ds = doc("owners.json")
    if any(o["user"] == u for o in ds):
        return jsonify({"loi": "Tên đăng nhập đã có người dùng"}), 400
    ds.append({"user": u, "hash": generate_password_hash(mk)})
    ghi("owners.json", ds)
    return jsonify({"token": KHOA.dumps({"u": u}), "user": u})


@app.route("/api/chu-quan/dang-nhap", methods=["POST"])
def dang_nhap():
    d = request.get_json(force=True)
    u = str(d.get("user", "")).lower()
    o = next((o for o in doc("owners.json") if o["user"] == u), None)
    if not o or not check_password_hash(o["hash"], str(d.get("pass", ""))):
        return jsonify({"loi": "Sai tên đăng nhập hoặc mật khẩu"}), 401
    return jsonify({"token": KHOA.dumps({"u": u}), "user": u})


def link(s):
    s = str(s or "").strip()[:200]
    return s if s.startswith(("http://", "https://")) else ""


@app.route("/api/chu-quan/quan", methods=["GET", "POST"])
def quan_cua_toi():
    u = nguoi_dung()
    if not u:
        return jsonify({"loi": "Cần đăng nhập"}), 401
    ds = doc("places.json")
    if request.method == "GET":
        return jsonify([p for p in ds if p["chu"] == u])
    d = request.get_json(force=True)
    p = next((x for x in ds if x["id"] == d.get("id")), None)
    if p is None:
        if not str(d.get("ten", "")).strip() or d.get("nhom") not in NHOM:
            return jsonify({"loi": "Cần tên quán và loại"}), 400
        p = {"id": "q" + secrets.token_hex(4), "chu": u, "realtime": True, "ban": "", "ngay": "", "trang_thai": "vang",
             "tag": ["cap_doi", "nhom", "mot_minh"], "anh": "", "website": "", "link_dat_ban": "", "sao": None, "luot_danh_gia": 0, "gia": None, "gia_uoc": False, "nguon": "chu_quan", "mo_ta_en": "", "mon": [], "lat": 13.7765, "lng": 109.2237}
        ds.append(p)
    elif p["chu"] != u:
        return jsonify({"loi": "Không phải quán của bạn"}), 403
    for t in ("ten", "dia_chi", "gia_text", "sdt", "khuyen_mai", "mo_ta"):
        if t in d:
            p[t] = str(d[t]).strip()[:200]
    for t in ("zalo", "facebook", "tiktok", "website", "link_dat_ban"):
        if t in d:
            p[t] = link(d[t])
    for t in ("cho_ngoi", "mai_che", "dat_ban"):
        if t in d:
            p[t] = bool(d[t])
    for t in ("gio_mo", "gio_dong"):
        if t in d and re.fullmatch(r"\d{2}:\d{2}", str(d[t])):
            p[t] = d[t]
    if d.get("nhom") in NHOM:
        p["nhom"] = d["nhom"]
    if "mon" in d:
        p["mon"] = [m.strip()[:40] for m in str(d["mon"]).split(",") if m.strip()][:10]
    if d.get("trang_thai") in ("vang", "vua", "dong"):
        p["trang_thai"] = d["trang_thai"]
    if d.get("ban") in ("co", "khong"):
        p["ban"], p["ngay"] = d["ban"], bay_gio().strftime("%Y-%m-%d")
    for t in ("gia", "lat", "lng"):
        try:
            if t in d:
                p[t] = int(d[t]) if t == "gia" else float(d[t])
        except ValueError:
            pass
    if "gia" in d and "gia_text" not in d and p.get("gia") is not None:
        p["gia_text"] = "~{:,}đ".format(p["gia"]).replace(",", ".")
        p["gia_uoc"] = False
    ghi("places.json", ds)
    return jsonify({"ok": True, "id": p["id"]})


@app.route("/api/chu-quan/nhan", methods=["POST"])
def nhan_quan():
    # Chủ quán nhận một quán đã có trên web: phải nhập đúng số điện thoại của quán để xác nhận
    u = nguoi_dung()
    if not u:
        return jsonify({"loi": "Cần đăng nhập"}), 401
    d = request.get_json(force=True)
    ds = doc("places.json")
    p = next((x for x in ds if x["id"] == d.get("id")), None)
    so = re.sub(r"\D", "", str(d.get("sdt", "")))
    if not p or p["chu"]:
        return jsonify({"loi": "Quán không tồn tại hoặc đã có chủ"}), 400
    if len(so) < 8 or not p["sdt"] or re.sub(r"\D", "", p["sdt"])[-8:] != so[-8:]:
        return jsonify({"loi": "Số điện thoại không khớp với số của quán trên bản đồ"}), 400
    p["chu"], p["realtime"] = u, True
    ghi("places.json", ds)
    return jsonify({"ok": True})


@app.route("/api/dat-cho", methods=["GET", "POST"])
def dat_cho():
    bk = doc("bookings.json")
    ds = doc("places.json")
    if request.method == "GET":
        u = nguoi_dung()
        if not u:
            return jsonify({"loi": "Cần đăng nhập"}), 401
        cua_toi = {p["id"] for p in ds if p["chu"] == u}
        return jsonify([b for b in bk if b.get("id") in cua_toi])
    d = request.get_json(force=True)
    p = next((x for x in ds if x["id"] == d.get("id")), None)
    if not p or not p["dat_ban"]:
        return jsonify({"loi": "Quán này không nhận đặt bàn"}), 400
    if not d.get("ten") or not d.get("sdt"):
        return jsonify({"loi": "Thiếu tên hoặc số điện thoại"}), 400
    bk.append({"id": p["id"], "dia_diem": p["ten"], **{k: str(d.get(k, ""))[:100] for k in ("ten", "sdt", "so_nguoi", "gio")}})
    ghi("bookings.json", bk)
    return jsonify({"ok": True})


def tao_chu_demo():
    mk = os.getenv("DEMO_PASS")
    if mk and not any(o["user"] == "demo" for o in doc("owners.json")):
        ghi("owners.json", doc("owners.json") + [{"user": "demo", "hash": generate_password_hash(mk)}])


tao_chu_demo()

if __name__ == "__main__":
    # Chạy trên máy: DEBUG=1 trong .env để bật debug. Khi đưa lên mạng thì không bật.
    app.run(debug=os.getenv("DEBUG") == "1")
