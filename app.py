import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title="Birim Harita Takip Sistemi", layout="wide")

# Google Sheets tablo kimliğinizi buraya yazın
SHEET_ID = "1tOqL-lVLWFse1SnEaRVjr-om4KeSb-pAHcGmmcy686U"
GID = "0"  # İlk sekme için 0, farklı sekme ise URL'deki gid numarası
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}"

# Harita işaretçileri için renk paleti ve Türkçe karşılıkları
RENK_PALETI = [
    ("green", "Yeşil", "#28a745"),
    ("blue", "Mavi", "#007bff"),
    ("red", "Kırmızı", "#dc3545"),
    ("orange", "Turuncu", "#fd7e14"),
    ("purple", "Mor", "#6f42c1"),
    ("gray", "Gri", "#6c757d"),
    ("cadetblue", "Petrol Mavisi", "#5f9ea0"),
    ("darkred", "Koyu Kırmızı", "#8b0000"),
    ("darkgreen", "Koyu Yeşil", "#006400"),
    ("pink", "Pembe", "#e83e8c"),
]

# Sabit anlamlı varsayılan renk eşleşmeleri
SABIT_RENKLER = {
    "Aktif": ("green", "#28a745"),
    "Yakında Açılacak": ("gray", "#6c757d"),
    "Planlama": ("orange", "#fd7e14"),
    "Pasif": ("red", "#dc3545"),
    "KETEM": ("blue", "#007bff"),
    "Entegre Hastane": ("red", "#dc3545"),
}


@st.cache_data(ttl=60)
def veriyi_yukle(url: str) -> pd.DataFrame:
    df = pd.read_csv(url)
    df.columns = [str(c).strip() for c in df.columns]

    # Virgüllü ondalık koordinatları noktaya çevir ve sayıya dönüştür
    for col in ["Enlem", "Boylam"]:
        if col in df.columns:
            df[col] = (
                df[col]
                .astype(str)
                .str.replace(",", ".", regex=False)
                .str.strip()
            )
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Geçerli koordinatı olan satırları tut
    df = df.dropna(subset=["Enlem", "Boylam"]).copy()
    return df


st.title("Birim Koordinat ve Özellik Haritası")

with st.sidebar:
    st.header("Kontrol Paneli")
    if st.button("Verileri Şimdi Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

try:
    df = veriyi_yukle(CSV_URL)
except Exception as e:
    st.error(f"Google Sheets verisi okunamadı. Paylaşım ayarını kontrol edin. Detay: {e}")
    st.stop()

if df.empty:
    st.warning("Tabloda geçerli Enlem ve Boylam değerine sahip kayıt bulunamadı.")
    st.stop()

# Renklendirme için kullanılabilecek özellik sütunlarını bul
haric_sutunlar = {"Birim_Adi", "Enlem", "Boylam", "Not", "Sorumlu_Telefon"}
ozellik_sutunlari = [c for c in df.columns if c not in haric_sutunlar]

with st.sidebar:
    renk_sutunu = st.selectbox(
        "Renklendirme Özelliği Seçin",
        options=ozellik_sutunlari if ozellik_sutunlari else df.columns.tolist(),
        index=ozellik_sutunlari.index("Durum") if "Durum" in ozellik_sutunlari else 0,
    )

    # Seçili özelliğe göre filtreleme
    df[renk_sutunu] = df[renk_sutunu].fillna("Belirtilmemiş").astype(str).str.strip()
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

df_filtreli = df[df[renk_sutunu].isin(secili_degerler)].copy()

# Her benzersiz özellik değerine renk ata
renk_haritasi = {}
palet_indeksi = 0
for deger in tum_degerler:
    if deger in SABIT_RENKLER:
        renk_haritasi[deger] = SABIT_RENKLER[deger]
    else:
        folium_renk, _, hex_kod = RENK_PALETI[palet_indeksi % len(RENK_PALETI)]
        renk_haritasi[deger] = (folium_renk, hex_kod)
        palet_indeksi += 1

# Harita merkezini mevcut koordinatların ortalamasına göre ayarla
merkez_lat = df_filtreli["Enlem"].mean() if not df_filtreli.empty else 41.0151
merkez_lon = df_filtreli["Boylam"].mean() if not df_filtreli.empty else 28.9795

harita = folium.Map(location=[merkez_lat, merkez_lon], zoom_start=11, tiles="CartoDB positron")

for _, satir in df_filtreli.iterrows():
    ozellik_degeri = satir[renk_sutunu]
    folium_renk, _ = renk_haritasi.get(ozellik_degeri, ("blue", "#007bff"))
    birim_adi = satir.get("Birim_Adi", "Birim")

    # Tablodaki tüm sütunları popup kartında listele
    satirlar_html = ""
    for sutun in df_filtreli.columns:
        if sutun not in ["Enlem", "Boylam"] and pd.notna(satir[sutun]):
            satirlar_html += f"<b>{sutun}:</b> {satir[sutun]}<br>"

    popup_html = f"""
    <div style="font-family: Arial, sans-serif; font-size: 13px; min-width: 200px;">
        <h4 style="margin: 0 0 6px 0; color: #1f2937;">{birim_adi}</h4>
        {satirlar_html}
    </div>
    """

    folium.Marker(
        location=[satir["Enlem"], satir["Boylam"]],
        popup=folium.Popup(popup_html, max_width=320),
        tooltip=f"{birim_adi} ({ozellik_degeri})",
        icon=folium.Icon(color=folium_renk, icon="info-sign"),
    ).add_to(harita)

# Harita üzerinde sağ altta otomatik renk lejandı göster
lejant_ogeleri = ""
for deger, (_, hex_kod) in renk_haritasi.items():
    adet = int((df_filtreli[renk_sutunu] == deger).sum())
    lejant_ogeleri += f"""
    <div style="display: flex; align-items: center; margin-bottom: 4px;">
        <span style="width: 12px; height: 12px; background-color: {hex_kod};
                     border-radius: 50%; display: inline-block; margin-right: 8px;"></span>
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

# Üst özet metrikleri ve harita görünümü
col1, col2 = st.columns([3, 1])
with col1:
    st_folium(harita, width=None, height=620, returned_objects=[])
with col2:
    st.metric("Haritada Gösterilen Birim", len(df_filtreli))
    st.dataframe(
        df_filtreli[[c for c in ["Birim_Adi", "Ilce", renk_sutunu] if c in df_filtreli.columns]],
        use_container_width=True,
        hide_index=True,
    )
