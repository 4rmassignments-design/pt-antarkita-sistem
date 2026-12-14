import streamlit as st
import pandas as pd
from datetime import date, datetime
from streamlit_gsheets import GSheetsConnection

st.set_page_config(
    page_title="PT AntarKita | Ekspedisi Terpadu",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------- KONFIGURASI ----------
ADMIN_PASSWORD = "admin123"

DEFAULT_SERVICES = {
    "Reguler": {"tarif": 10000, "biaya": 4000, "estimasi": "2–3 hari"},
    "Express": {"tarif": 15000, "biaya": 6000, "estimasi": "1 hari"},
    "Same Day": {"tarif": 20000, "biaya": 9000, "estimasi": "Hari yang sama"},
}

if "services" not in st.session_state:
    st.session_state.services = DEFAULT_SERVICES.copy()

# ---------- KONEKSI GOOGLE SHEETS ----------
conn = st.connection("gsheets", type=GSheetsConnection)

def hitung_status_otomatis(row):
    if str(row.get("Status")) == "Dibatalkan":
        return "Dibatalkan"
    try:
        waktu_pesan = pd.to_datetime(row["Waktu Pesan"])
        selisih_detik = (datetime.now() - waktu_pesan).total_seconds()
        if selisih_detik < 15:
            return "Menunggu Penjemputan"
        elif selisih_detik < 30:
            return "Diproses di Gudang"
        elif selisih_detik < 45:
            return "Dalam Perjalanan"
        else:
            return "Terkirim"
    except Exception:
        return row.get("Status", "Diproses di Gudang")

def load_shipments():
    df = conn.read(worksheet="shipments", ttl=0)
    cols = [
        "No. Resi", "Tanggal", "Pelanggan", "No. HP", "Tujuan",
        "Layanan", "Jumlah Paket", "Tarif", "Pendapatan",
        "Biaya Operasional", "Status", "Waktu Pesan"
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)
    df = df.dropna(how="all")
    if df.empty:
        return pd.DataFrame(columns=cols)
    for col in cols:
        if col not in df.columns:
            df[col] = ""
    df["Tanggal"] = pd.to_datetime(df["Tanggal"]).dt.date
    for col in ["Jumlah Paket", "Tarif", "Pendapatan", "Biaya Operasional"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
    df["Status"] = df.apply(hitung_status_otomatis, axis=1)
    return df

def load_expenses():
    df = conn.read(worksheet="expenses", ttl=0)
    cols = ["Tanggal", "Kategori", "Keterangan", "Nominal"]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)
    df = df.dropna(how="all")
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["Tanggal"] = pd.to_datetime(df["Tanggal"]).dt.date
    df["Nominal"] = pd.to_numeric(df["Nominal"], errors="coerce").fillna(0).astype(int)
    return df

def load_settings():
    df = conn.read(worksheet="settings", ttl=0)
    settings_dict = {"modal_awal": 5000000, "target_harian": 30}
    if df is not None and not df.empty:
        df = df.dropna(how="all")
        for _, row in df.iterrows():
            settings_dict[str(row["Key"])] = int(row["Value"])
    return settings_dict

def save_shipments(df):
    df_save = df.copy()
    df_save["Tanggal"] = df_save["Tanggal"].astype(str)
    df_save["Waktu Pesan"] = df_save["Waktu Pesan"].astype(str)
    conn.update(worksheet="shipments", data=df_save)

def save_expenses(df):
    df_save = df.copy()
    df_save["Tanggal"] = df_save["Tanggal"].astype(str)
    conn.update(worksheet="expenses", data=df_save)

def save_settings(modal, target):
    df_set = pd.DataFrame([
        {"Key": "modal_awal", "Value": int(modal)},
        {"Key": "target_harian", "Value": int(target)}
    ])
    conn.update(worksheet="settings", data=df_set)

# ---------- STYLE ----------
st.markdown("""
<style>
    @import url('https://googleapis.com');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .stApp { background: #F4F7FB; }
    section[data-testid="stSidebar"] { background: #102B46; }
    section[data-testid="stSidebar"] * { color: #F4F8FC !important; }
    .brand { font-size: 25px; font-weight: 800; color: #FFFFFF; letter-spacing: .2px; }
    .brand-sub { color: #B9D1E3; font-size: 11px; letter-spacing: 1.5px; }
    .page-kicker { color: #1685B7; font-size: 12px; font-weight: 700; letter-spacing: 1.4px; }
    .page-title { color: #153653; font-size: 30px; font-weight: 800; margin: 0 0 4px 0; }
    .page-desc { color: #64748B; font-size: 14px; margin-bottom: 22px; }
    div[data-testid="stMetric"] {
        background: #FFFFFF; border: 1px solid #E4EAF1;
        padding: 17px 18px; border-radius: 14px;
        box-shadow: 0 3px 12px rgba(16,43,70,.04);
    }
    div[data-testid="stMetricLabel"] p { color: #64748B !important; font-size: 13px; }
    div[data-testid="stMetricValue"] { color: #153653; font-weight: 800; }
    .info-box {
        background: #FFFFFF; border: 1px solid #E4EAF1; border-radius: 14px;
        padding: 18px 20px; margin-bottom: 12px;
    }
    .small-muted { color: #64748B; font-size: 12px; }
    div.stButton > button[kind="primary"] {
        background: #087EAA; border: 0; border-radius: 9px; font-weight: 600;
    }
    footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# ---------- FUNGSI BANTU ----------
def rupiah(value):
    return "Rp" + f"{int(value):,}".replace(",", ".")

def generate_resi(df_shipments):
    urut = len(df_shipments) + 1
    return f"AK-{date.today():%y%m%d}-{urut:04d}"

def page_header(kicker, title, description):
    st.markdown(f'<div class="page-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="page-title">{title}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="page-desc">{description}</div>', unsafe_allow_html=True)

# ---------- SIDEBAR ----------
with st.sidebar:
    st.markdown('<div class="brand">📦 AntarKita</div>', unsafe_allow_html=True)
    st.markdown('<div class="brand-sub">SISTEM EKSPEDISI TERPADU</div>', unsafe_allow_html=True)
    st.markdown("---")
    akses = st.radio("MODE PENGGUNA", ["👤 Portal Pelanggan", "🔐 Admin Perusahaan"])
    st.markdown("---")

# ==========================================================
# MODE 1: PORTAL PELANGGAN
# ==========================================================
if akses == "👤 Portal Pelanggan":
    with st.sidebar:
        menu_pelanggan = st.radio("MENU PELANGGAN", ["Kirim Paket Baru", "Lacak Paket (Cek Resi)"])
        st.markdown("---")
        st.caption("PT ANTARKITA")
        st.caption("Antar Cepat, Sampai Tepat")

    if menu_pelanggan == "Kirim Paket Baru":
        page_header("LAYANAN PELANGGAN", "Kirim Paket Sekarang", "Pesanan Anda langsung masuk ke database pusat PT AntarKita.")
        with st.form("customer_order_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                customer = st.text_input("Nama lengkap pengirim *", placeholder="Contoh: Andi Saputra")
                phone = st.text_input("Nomor WhatsApp / HP *", placeholder="Contoh: 081234567890")
                destination = st.text_input("Alamat / Kota tujuan *", placeholder="Contoh: Padang")
            with col2:
                service_name = st.selectbox("Pilih jenis layanan", list(st.session_state.services.keys()))
                quantity = st.number_input("Jumlah paket", min_value=1, max_value=100, value=1, step=1)
                st.info("Tarif otomatis dihitung berdasarkan layanan & jumlah paket.")
            submitted = st.form_submit_button("📦 Buat Pesanan Pengiriman", type="primary", use_container_width=True)

        if submitted:
            if not customer.strip() or not destination.strip() or not phone.strip():
                st.error("Nama, Nomor HP, dan Tujuan pengiriman wajib diisi.")
            else:
                df_ship = load_shipments()
                resi_baru = generate_resi(df_ship)
                service = st.session_state.services[service_name]
                tariff = int(service["tarif"])
                cost = int(service["biaya"])
                total_bayar = tariff * int(quantity)

                new_row = pd.DataFrame([{
                    "No. Resi": resi_baru,
                    "Tanggal": date.today(),
                    "Pelanggan": customer.strip(),
                    "No. HP": phone.strip(),
                    "Tujuan": destination.strip(),
                    "Layanan": service_name,
                    "Jumlah Paket": int(quantity),
                    "Tarif": tariff,
                    "Pendapatan": total_bayar,
                    "Biaya Operasional": cost * int(quantity),
                    "Status": "Menunggu Penjemputan",
                    "Waktu Pesan": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }])

                df_updated = pd.concat([df_ship, new_row], ignore_index=True)
                save_shipments(df_updated)
                st.success(f"Pesanan berhasil dikirim ke pusat! Simpan Nomor Resi Anda: **{resi_baru}**")
                st.info(f"Total ongkos kirim: **{rupiah(total_bayar)}**. Cek menu **Lacak Paket** untuk melihat pergerakan paket setiap 15 detik.")

        st.markdown("### Daftar Menu & Tarif Layanan")
        service_cards = st.columns(max(1, len(st.session_state.services)))
        for idx, (name, data) in enumerate(st.session_state.services.items()):
            with service_cards[idx]:
                st.metric(name, rupiah(data["tarif"]))
                st.caption(f"Estimasi tiba: {data['estimasi']}")

    elif menu_pelanggan == "Lacak Paket (Cek Resi)":
        page_header("TRACKING PENGIRIMAN", "Lacak Status Paket (Real-Time)", "Status pengiriman otomatis diperbarui setiap 15 detik.")
        col_cari, col_btn = st.columns([3, 1])
        with col_cari:
            cari_resi = st.text_input("Masukkan Nomor Resi (Contoh: AK-261214-0001)")
        with col_btn:
            st.write("")
            st.write("")
            if st.button("🔄 Refresh Status Live", type="primary"):
                st.rerun()

        df_ship = load_shipments()
            if cari_resi:
