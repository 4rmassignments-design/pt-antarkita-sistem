import streamlit as st
import pandas as pd
from datetime import date, datetime
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="PT AntarKita | Ekspedisi Terpadu", page_icon="📦", layout="wide")

ADMIN_PASSWORD = "admin123"
SERVICES = {
    "Reguler": {"tarif": 10000, "biaya": 4000, "estimasi": "2–3 hari"},
    "Express": {"tarif": 15000, "biaya": 6000, "estimasi": "1 hari"},
    "Same Day": {"tarif": 20000, "biaya": 9000, "estimasi": "Hari yang sama"},
}

conn = st.connection("gsheets", type=GSheetsConnection)

def rupiah(v):
    return "Rp" + f"{int(v):,}".replace(",", ".")

def status_otomatis(row):
    if str(row.get("Status")) == "Dibatalkan":
        return "Dibatalkan"
    try:
        selisih = (datetime.now() - pd.to_datetime(row["Waktu Pesan"])).total_seconds()
        if selisih < 15:
            return "Menunggu Penjemputan"
        elif selisih < 30:
            return "Diproses di Gudang"
        elif selisih < 45:
            return "Dalam Perjalanan"
        return "Terkirim"
    except Exception:
        return row.get("Status", "Diproses di Gudang")

def load_shipments():
    cols = ["No. Resi", "Tanggal", "Pelanggan", "No. HP", "Tujuan", "Layanan", "Jumlah Paket", "Tarif", "Pendapatan", "Biaya Operasional", "Status", "Waktu Pesan"]
    df = conn.read(worksheet="shipments", ttl=0)
    if df is None or df.dropna(how="all").empty:
        return pd.DataFrame(columns=cols)
    df = df.dropna(how="all")
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    df["Tanggal"] = pd.to_datetime(df["Tanggal"]).dt.date
    for c in ["Jumlah Paket", "Tarif", "Pendapatan", "Biaya Operasional"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    df["Status"] = df.apply(status_otomatis, axis=1)
    return df

def load_expenses():
    cols = ["Tanggal", "Kategori", "Keterangan", "Nominal"]
    df = conn.read(worksheet="expenses", ttl=0)
    if df is None or df.dropna(how="all").empty:
        return pd.DataFrame(columns=cols)
    df = df.dropna(how="all")
    df["Tanggal"] = pd.to_datetime(df["Tanggal"]).dt.date
    df["Nominal"] = pd.to_numeric(df["Nominal"], errors="coerce").fillna(0).astype(int)
    return df

def load_settings():
    df = conn.read(worksheet="settings", ttl=0)
    res = {"modal_awal": 5000000, "target_harian": 30}
    if df is not None and not df.dropna(how="all").empty:
        for _, r in df.dropna(how="all").iterrows():
            res[str(r["Key"])] = int(r["Value"])
    return res

def save_shipments(df):
    d = df.copy()
    d["Tanggal"] = d["Tanggal"].astype(str)
    d["Waktu Pesan"] = d["Waktu Pesan"].astype(str)
    conn.update(worksheet="shipments", data=d)

def save_expenses(df):
    d = df.copy()
    d["Tanggal"] = d["Tanggal"].astype(str)
    conn.update(worksheet="expenses", data=d)

def save_settings(modal, target):
    conn.update(worksheet="settings", data=pd.DataFrame([{"Key": "modal_awal", "Value": int(modal)}, {"Key": "target_harian", "Value": int(target)}]))

with st.sidebar:
    st.title("📦 PT AntarKita")
    st.caption("SISTEM EKSPEDISI TERPADU")
    akses = st.radio("MODE PENGGUNA", ["👤 Portal Pelanggan", "🔐 Admin Perusahaan"])

if akses == "👤 Portal Pelanggan":
    menu_p = st.sidebar.radio("MENU PELANGGAN", ["Kirim Paket Baru", "Lacak Paket (Cek Resi)"])
    if menu_p == "Kirim Paket Baru":
        st.header("📦 Kirim Paket Sekarang")
        st.caption("Pesanan Anda langsung masuk ke database pusat PT AntarKita.")
        with st.form("order_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            nama = c1.text_input("Nama lengkap pengirim *")
            hp = c1.text_input("Nomor WhatsApp / HP *")
            tujuan = c1.text_input("Alamat / Kota tujuan *")
            layanan = c2.selectbox("Pilih jenis layanan", list(SERVICES.keys()))
            qty = c2.number_input("Jumlah paket", min_value=1, value=1)
            if st.form_submit_button("Buat Pesanan Pengiriman", type="primary", use_container_width=True):
                if not nama.strip() or not hp.strip() or not tujuan.strip():
                    st.error("Nama, Nomor HP, dan Tujuan wajib diisi.")
                else:
                    df_s = load_shipments()
                    resi = f"AK-{date.today():%y%m%d}-{len(df_s)+1:04d}"
                    srv = SERVICES[layanan]
                    total = srv["tarif"] * int(qty)
                    baru = pd.DataFrame([{"No. Resi": resi, "Tanggal": date.today(), "Pelanggan": nama.strip(), "No. HP": hp.strip(), "Tujuan": tujuan.strip(), "Layanan": layanan, "Jumlah Paket": int(qty), "Tarif": srv["tarif"], "Pendapatan": total, "Biaya Operasional": srv["biaya"] * int(qty), "Status": "Menunggu Penjemputan", "Waktu Pesan": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}])
                    save_shipments(pd.concat([df_s, baru], ignore_index=True))
                    st.success(f"Pesanan masuk ke pusat! Nomor Resi Anda: **{resi}** (Total: {rupiah(total)})")
        st.subheader("Menu Layanan & Tarif")
        cols = st.columns(len(SERVICES))
        for i, (k, v) in enumerate(SERVICES.items()):
            cols[i].metric(k, rupiah(v["tarif"]), f"Estimasi {v['estimasi']}")

    else:
        st.header("🔍 Lacak Status Paket (Real-Time)")
        st.caption("Status otomatis berubah tiap 15 detik (Menunggu -> Gudang -> Perjalanan -> Terkirim).")
        c1, c2 = st.columns([3, 1])
        cari = c1.text_input("Masukkan Nomor Resi")
        if c2.button("🔄 Refresh Status Live", type="primary"):
            st.rerun()
        df_s = load_shipments()
        if cari:
            hasil = df_s[df_s["No. Resi"].astype(str).str.contains(cari.strip(), case=False, na=False)]
            if not hasil.empty:
                st.dataframe(hasil[["No. Resi", "Tanggal", "Pelanggan", "Tujuan", "Layanan", "Jumlah Paket", "Status"]], use_container_width=True, hide_index=True)
            else:
                st.warning("Nomor resi tidak ditemukan.")

else:
    pwd = st.sidebar.text_input("Password Admin", type="password")
    if pwd != ADMIN_PASSWORD:
        st.warning("Masukkan password admin perusahaan di panel kiri.")
        st.stop()

    menu = st.sidebar.radio("NAVIGASI PUSAT", ["Dashboard", "Input Pengiriman", "Data Pengiriman", "Layanan & Tarif", "Pengeluaran", "Laporan Keuangan", "Pengaturan"])
    df_s = load_shipments()
    df_e = load_expenses()
    cfg = load_settings()
    modal_awal, target_harian = cfg["modal_awal"], cfg["target_harian"]

    if menu == "Dashboard":
        st.header("📊 Dashboard Perusahaan Pusat")
        today = date.today()
        s_today = df_s[df_s["Tanggal"] == today] if not df_s.empty else df_s
        e_today = df_e[df_e["Tanggal"] == today] if not df_e.empty else df_e
        pkt = int(s_today["Jumlah Paket"].sum()) if not s_today.empty else 0
        rev = int(s_today["Pendapatan"].sum()) if not s_today.empty else 0
        cost = (int(s_today["Biaya Operasional"].sum()) if not s_today.empty else 0) + (int(e_today["Nominal"].sum()) if not e_today.empty else 0)
        laba_hari = rev - cost
        laba_total = (int(df_s["Pendapatan"].sum()) if not df_s.empty else 0) - ((int(df_s["Biaya Operasional"].sum()) if not df_s.empty else 0) + (int(df_e["Nominal"].sum()) if not df_e.empty else 0))

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Paket Hari Ini", f"{pkt} paket", f"Target {target_harian}")
        m2.metric("Pendapatan Hari Ini", rupiah(rev))
        m3.metric("Pengeluaran Hari Ini", rupiah(cost))
        m4.metric("Laba / Rugi Hari Ini", rupiah(laba_hari))

        st.progress(min(pkt / target_harian, 1.0) if target_harian > 0 else 0)
        st.caption(f"Pencapaian target harian: {pkt} / {target_harian} paket")

        k1, k2, k3 = st.columns(3)
        k1.metric("1. Modal Awal Perusahaan", rupiah(modal_awal))
        k2.metric("Akumulasi Laba Bersih", rupiah(laba_total))
        k3.metric("Saldo Kas Saat Ini", rupiah(modal_awal + laba_total))

        st.subheader("Pesanan Terbaru Masuk (Semua Perangkat)")
        if not df_s.empty:
            st.dataframe(df_s.iloc[::-1].head(10).drop(columns=["Waktu Pesan"], errors="ignore"), use_container_width=True, hide_index=True)

    elif menu == "Input Pengiriman":
        st.header("➕ Input Pengiriman Loket")
        with st.form("admin_form", clear_on_submit=True):
            nama = st.text_input("Nama Pelanggan *")
            hp = st.text_input("Nomor HP")
            tujuan = st.text_input("Kota Tujuan *")
            tgl = st.date_input("Tanggal", value=date.today())
            layanan = st.selectbox("Layanan", list(SERVICES.keys()))
            qty = st.number_input("Jumlah Paket", min_value=1, value=1)
            if st.form_submit_button("Simpan Transaksi", type="primary"):
                if nama.strip() and tujuan.strip():
                    srv = SERVICES[layanan]
                    baru = pd.DataFrame([{"No. Resi": f"AK-{date.today():%y%m%d}-{len(df_s)+1:04d}", "Tanggal": tgl, "Pelanggan": nama.strip(), "No. HP": hp.strip(), "Tujuan": tujuan.strip(), "Layanan": layanan, "Jumlah Paket": int(qty), "Tarif": srv["tarif"], "Pendapatan": srv["tarif"] * int(qty), "Biaya Operasional": srv["biaya"] * int(qty), "Status": "Menunggu Penjemputan", "Waktu Pesan": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}])
                    save_shipments(pd.concat([df_s, baru], ignore_index=True))
                    st.success("Tersimpan ke database pusat!")
                    st.rerun()

    elif menu == "Data Pengiriman":
        st.header("📋 Data Pengiriman Pusat")
        if st.button("🔄 Refresh Status Otomatis"):
            st.rerun()
        if not df_s.empty:
            st.dataframe(df_s.drop(columns=["Waktu Pesan"], errors="ignore"), use_container_width=True, hide_index=True)
            resi_batal = st.selectbox("Batalkan Pesanan (Manual Override)", df_s["No. Resi"].tolist())
            if st.button("Batalkan Pesanan"):
                df_s.loc[df_s["No. Resi"] == resi_batal, "Status"] = "Dibatalkan"
                save_shipments(df_s)
                st.rerun()

    elif menu == "Layanan & Tarif":
        st.header("🏷️ Menu Layanan & Margin")
        rows = [{"Layanan": k, "Tarif": rupiah(v["tarif"]), "Biaya Ops": rupiah(v["biaya"]), "Margin/Paket": rupiah(v["tarif"] - v["biaya"]), "Estimasi": v["estimasi"]} for k, v in SERVICES.items()]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    elif menu == "Pengeluaran":
        st.header("💸 Pengeluaran Operasional")
        with st.form("exp_form", clear_on_submit=True):
            tgl = st.date_input("Tanggal", value=date.today())
            kat = st.selectbox("Kategori", ["Bahan bakar", "Gaji", "Perawatan", "Perlengkapan", "Lainnya"])
            ket = st.text_input("Keterangan")
            nom = st.number_input("Nominal (Rp)", min_value=1, value=50000, step=5000)
            if st.form_submit_button("Simpan Pengeluaran", type="primary") and ket.strip():
                baru = pd.DataFrame([{"Tanggal": tgl, "Kategori": kat, "Keterangan": ket.strip(), "Nominal": int(nom)}])
                save_expenses(pd.concat([df_e, baru], ignore_index=True))
                st.rerun()
        if not df_e.empty:
            st.dataframe(df_e, use_container_width=True, hide_index=True)

    elif menu == "Laporan Keuangan":
        st.header("📈 Laporan Untung Rugi Harian / Periode")
        c1, c2 = st.columns(2)
        d1 = c1.date_input("Dari Tanggal", value=date.today())
        d2 = c2.date_input("Sampai Tanggal", value=date.today())
        sp = df_s[(df_s["Tanggal"] >= d1) & (df_s["Tanggal"] <= d2) & (df_s["Status"] != "Dibatalkan")] if not df_s.empty else df_s
        ep = df_e[(df_e["Tanggal"] >= d1) & (df_e["Tanggal"] <= d2)] if not df_e.empty else df_e
        rev = int(sp["Pendapatan"].sum()) if not sp.empty else 0
        cost = (int(sp["Biaya Operasional"].sum()) if not sp.empty else 0) + (int(ep["Nominal"].sum()) if not ep.empty else 0)
        profit = rev - cost
        m1, m2, m3 = st.columns(3)
        m1.metric("Pendapatan Kotor", rupiah(rev))
        m2.metric("Total Biaya Operasional", rupiah(cost))
        m3.metric("Laba / Rugi Bersih", rupiah(profit))

    elif menu == "Pengaturan":
        st.header("⚙️ Pengaturan Modal Awal & Target")
        with st.form("cfg_form"):
            m = st.number_input("1. Modal Awal Perusahaan (Rp)", min_value=0, value=modal_awal, step=100000)
            t = st.number_input("3. Target Paket Harian", min_value=1, value=target_harian, step=1)
            if st.form_submit_button("Simpan Pengaturan", type="primary"):
                save_settings(m, t)
                st.success("Tersimpan ke database pusat!")
                st.rerun()
