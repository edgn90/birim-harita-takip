import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title="Birim Harita Takip Sistemi", layout="wide")

SHEET_ID = "1tOqL-lVLWFse1SnEaRVjr-om4KeSb-pAHcGmmcy686U"
GID = "0"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}"

# Listede tanımlı olmayan yeni kategoriler için otomatik yedek palet
RENK_PALETI = [
    ("green", "Yeşil", "#28a745"),
    ("purple", "Mor", "#6f42c1"),
    ("orange", "Turuncu", "#fd7e14"),
    ("cadetblue", "Petrol Mavisi", "#5f9ea0"),
    ("darkgreen", "Koyu Yeşil", "#006400"),
    ("pink", "Pembe", "#e83e8c"),
    ("darkblue", "Lacivert", "#003366"),
    ("gray", "Gri", "#6c757d"),
]

# Sabit kategori-renk eşleştirmeleri (Anahtarlar küçük harf yazılmalıdır)
SABIT_RENKLER = {
    # Mevcut ve olası birim türleri
    "ketem": ("blue", "#007bff"),
    "ketem temas hastane": ("red", "#dc3545"),
    "shm": ("green", "#28a745"),
    "shb": ("green", "#28a745"),
    "sağlıklı hayat merkezi": ("green", "#28a745"),
    "asm": ("cadetblue", "#5f9ea0"),
    "mobil tarama aracı": ("purple", "#6f42c1"),

    # İleride eklenecek durum / tarama sütunları için sabit renkler
    "aktif": ("green", "#28a745"),
    "var": ("green", "#28a745"),
    "yakında açılacak": ("gray", "#6c757d"),
    "yakında açılacaklar": ("gray", "#6c757d"),
    "planlama": ("orange", "#fd7e14"),
    "süreçte": ("orange", "#fd7e14"),
    "pasif": ("darkred", "#8b0000"),
    "yok": ("red", "#dc3545"),
}


@st.cache_data(ttl=60)
def veriyi_yukle(url: str) -> tuple[pd.DataFrame, int]:
    df = pd.read_csv(url)
    df.columns = [str(c).strip() for c in df.columns]

    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].apply(lambda x: str(x).strip() if pd.notna(x) else x)

    toplam_kayit = len(df)

    if "koordinat" in df.columns:
        parcalar = (
            df["koordinat"]
            .fillna("")
            .astype(str)
            .str.split(",", n=1, expand=True)
        )
        if parcalar.shape[1] == 2:
            df["Enlem"] = pd.to_numeric(parcalar[0].str.strip(), errors="coerce")
            df["Boylam"] = pd.to_numeric(parcalar[1].str.strip(), errors="coerce")

    if "Enlem" not in df.columns or "Boylam" not in df.columns:
        df["Enlem"] = pd.NA
        df["Boylam"] = pd.NA

    df_gecerli = df.dropna(subset=["Enlem", "Boylam"]).copy()
    eksik_sayisi = toplam_kayit - len(df_gecerli)
    return df_gecerli, eksik_sayisi


st.title("Birim Koordinat ve Özellik Haritası")

with st.sidebar:
    st.header("Kontrol Paneli")
    if st.button("Verileri Şimdi Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

try:
    df, eksik_koordinat = veriyi_yukle(CSV_URL)
except Exception as e:
    st.error(f"Google Sheets verisi okunamadı. İnternet bağlantısını veya paylaşım iznini kontrol edin. Detay: {e}")
    st.stop()

if df.empty:
    st.warning("Tabloda geçerli koordinat değerine sahip kayıt bulunamadı.")
    st.stop()

haric_sutunlar = {"kurum", "adres", "koordinat", "Enlem", "Boylam", "Not"}
ozellik_sutunlari = [c for c in df.columns if c not in haric_sutunlar]

with st.sidebar:
    varsayilan_indeks = ozellik_sutunlari.index("tur") if "tur" in ozellik_sutunlari else 0
    renk_sutunu = st.selectbox(
        "Renklendirme Özelliği Seçin",
        options=ozellik_sutunlari if ozellik_sutunlari else df.columns.tolist(),
        index=varsayilan_indeks,
    )

    df[renk_sutunu] = df[renk_sutunu].fillna("Belirtilmemiş").astype(str).str.strip()
    df.loc[df[renk_sutunu] == "", renk_sutunu] = "Belirtilmemiş"

    tum_degerler = sorted(df[renk_sutunu].unique().tolist())
    secili_degerler = st.multiselect(
        f"{renk_sutunu} Filtresi",
        options=tum_degerler,
        default=tum_degerler,
    )

    if "Ilce" in df.columns:
        df["Ilce"] = df["Ilce"].fillna("Belirtilmemiş").astype(str).str.strip()
        ilceler = sorted(df["Ilce"].unique().tolist())
        secili_ilceler = st.multiselect("İlçe Filtresi", options=ilceler, default=ilceler)
        df = df[df["Ilce"].isin(secili_ilceler)]

    if eksik_koordinat > 0:
        st.caption(f"Not: Koordinatı henüz girilmemiş {eksik_koordinat} satır haritada gösterilmiyor.")

df_filtreli = df[df[renk_sutunu].isin(secili_degerler)].copy()

renk_haritasi = {}
palet_indeksi = 0
for deger in tum_degerler:
    anahtar = deger.strip().lower()
    if anahtar in SABIT_RENKLER:
        renk_haritasi[deger] = SABIT_RENKLER[anahtar]
    else:
        folium_renk, _, hex_kod = RENK_PALETI[palet_indeksi % len(RENK_PALETI)]
        renk_haritasi[deger] = (folium_renk, hex_kod)
        palet_indeksi += 1

merkez_lat = float(df_filtreli["Enlem"].mean()) if not df_filtreli.empty else 41.0151
merkez_lon = float(df_filtreli["Boylam"].mean()) if not df_filtreli.empty else 28.9795

# API anahtarı gerektirmeyen Sokak Haritası (varsayılan) ve Uydu Görünümü katmanları
harita = folium.Map(location=[merkez_lat, merkez_lon], zoom_start=10, tiles=None)
folium.TileLayer("OpenStreetMap", name="Sokak Haritası").add_to(harita)
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Esri",
    name="Uydu Görünümü",
).add_to(harita)

for _, satir in df_filtreli.iterrows():
    ozellik_degeri = satir[renk_sutunu]
    folium_renk, _ = renk_haritasi.get(ozellik_degeri, ("blue", "#007bff"))
    birim_adi = satir.get("kurum") if pd.notna(satir.get("kurum")) else satir.get("tur", "Birim")

    satirlar_html = ""
    for sutun in df_filtreli.columns:
        if sutun not in ["kurum", "koordinat", "Enlem", "Boylam"] and pd.notna(satir[sutun]):
            deger_metni = str(satir[sutun]).strip()
            if deger_metni:
                satirlar_html += f"<b>{sutun}:</b> {deger_metni}<br>"

    popup_html = f"""
    <div style="font-family: Arial, sans-serif; font-size: 13px; min-width: 220px; line-height: 1.45;">
        <h4 style="margin: 0 0 6px 0; color: #1f2937;">{birim_adi}</h4>
        {satirlar_html}
    </div>
    """

    folium.Marker(
        location=[float(satir["Enlem"]), float(satir["Boylam"])],
        popup=folium.Popup(popup_html, max_width=340),
        tooltip=f"{birim_adi} ({ozellik_degeri})",
        icon=folium.Icon(color=folium_renk, icon="info-sign"),
    ).add_to(harita)

folium.LayerControl(position="topright").add_to(harita)

lejant_ogeleri = ""
for deger, (_, hex_kod) in renk_haritasi.items():
    adet = int((df_filtreli[renk_sutunu] == deger).sum())
    lejant_ogeleri += f"""
    <div style="display: flex; align-items: center; margin-bottom: 4px;">
        <span style="width: 12px; height: 12px; background-color: {hex_kod};
                     border-radius: 50%; display: inline-block; margin-right: 8px;
                     border: 1px solid rgba(0,0,0,0.2);"></span>
        <span>{deger} ({adet})</span>
    </div>
    """

lejant_html = f"""
<div style="position: fixed; bottom: 30px; right: 30px; z-index: 9999;
            background-color: white; padding: 12px 14px; border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.18); font-family: Arial, sans-serif; font-size: 13px;">
    <div style="font-weight: bold; margin-bottom: 6px; border-bottom: 1px solid #e5e7eb; padding-bottom: 4px;">
        {renk_sutunu}
    </div>
    {lejant_ogeleri}
</div>
"""
harita.get_root().html.add_child(folium.Element(lejant_html))

col1, col2 = st.columns([3, 1])
with col1:
    st_folium(harita, width=None, height=640, returned_objects=[])
with col2:
    m1, m2 = st.columns(2)
    m1.metric("Gösterilen Birim", len(df_filtreli))
    m2.metric("İlçe Sayısı", df_filtreli["Ilce"].nunique() if "Ilce" in df_filtreli.columns else 0)

    gosterilecek_sutunlar = [c for c in ["kurum", "Ilce", renk_sutunu] if c in df_filtreli.columns]
    gosterilecek_sutunlar = list(dict.fromkeys(gosterilecek_sutunlar))
    st.dataframe(
        df_filtreli[gosterilecek_sutunlar],
        use_container_width=True,
        hide_index=True,
        height=540,
    )
