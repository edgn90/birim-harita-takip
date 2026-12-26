import re
import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title="Birim Harita Takip Sistemi", layout="wide")

SHEET_ID = "1tOqL-lVLWFse1SnEaRVjr-om4KeSb-pAHcGmmcy686U"
GID = "0"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}"

# Kategorik özellikler için otomatik yedek palet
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

# Kategorik özellikler için sabit renkler
SABIT_RENKLER = {
    "ketem": ("blue", "#007bff"),
    "ketem temas hastane": ("red", "#dc3545"),
    "shm": ("green", "#28a745"),
    "shb": ("green", "#28a745"),
    "sağlıklı hayat merkezi": ("green", "#28a745"),
    "asm": ("cadetblue", "#5f9ea0"),
    "mobil tarama aracı": ("purple", "#6f42c1"),
    "aktif": ("green", "#28a745"),
    "var": ("green", "#28a745"),
    "yakında açılacak": ("gray", "#6c757d"),
    "yakında açılacaklar": ("gray", "#6c757d"),
    "planlama": ("orange", "#fd7e14"),
    "süreçte": ("orange", "#fd7e14"),
    "pasif": ("darkred", "#8b0000"),
    "yok": ("red", "#dc3545"),
}

# Sayısal değerler için azdan çoğa renk gradyanları
SAYISAL_PALETLER = {
    "Kırmızı → Sarı → Yeşil (Azdan Çoğa)": [
        (0.00, (215, 48, 39)),    # Koyu Kırmızı (En Az)
        (0.25, (252, 141, 89)),   # Turuncu
        (0.50, (254, 224, 139)),  # Sarı
        (0.75, (145, 207, 96)),   # Açık Yeşil
        (1.00, (26, 152, 80)),    # Koyu Yeşil (En Çok)
    ],
    "Açık Mavi → Lacivert (Azdan Çoğa)": [
        (0.00, (222, 235, 247)),
        (0.35, (158, 202, 225)),
        (0.70, (49, 130, 189)),
        (1.00, (8, 48, 107)),
    ],
    "Sarı → Turuncu → Koyu Kırmızı (Azdan Çoğa)": [
        (0.00, (255, 255, 178)),
        (0.35, (254, 204, 92)),
        (0.70, (240, 59, 32)),
        (1.00, (128, 0, 38)),
    ],
}

# KANTAR kurum adlarını Google Sheets 'kurum' sütunuyla eşleştirme sözlüğü
KANTAR_TO_SHEETS = {
    "istanbul pendik ilce saglik mudurlugu merkez saglikli hayat merkezi": "Pendik SHM",
    "istanbul umraniye ilce saglik mudurlugu dudullu saglikli hayat merkezi": "Ümraniye SHM",
    "istanbul esenyurt ilce saglik mudurlugu": "Esenyurt SHM",
    "istanbul avcilar ilce saglik mudurlugu avcilar kanser erken teshis tarama ve egitim merkezi birimi": "Avcılar KETEM",
    "istanbul maltepe ilce saglik mudurlugu aydinevler saglikli hayat merkezi": "Maltepe Aydınevler SHM",
    "istanbul sultangazi ilce saglik mudurlugu merkez saglikli hayat merkezi": "Sultangazi SHM",
    "istanbul bagcilar ilce saglik mudurlugu merkez saglikli hayat merkezi": "Bağcılar Merkez SHM",
    "istanbul kucukcekmece ilce saglik mudurlugu kemalpasa saglikli hayat merkezi": "Kemalpaşa SHM",
    "istanbul gaziosmanpasa ilce saglik mudurlugu kanser erken teshis ve tarama birimi": "Gaziosmanpaşa KETEM",
    "istanbul bagcilar ilce saglik mudurlugu kirazli saglikli hayat merkezi": "Bağcılar Kirazlı SHM",
    "istanbul bahcelievler ilce saglik mudurlugu kanser erken teshis tarama ve egitim birimi": "Bahçelievler KETEM",
    "istanbul cekmekoy ilce saglik mudurlugu camlik saglikli hayat merkezi": "Çekmeköy Çamlık SHM",
    "istanbul kucukcekmece ilce saglik mudurlugui atakent 3 etap saglikli hayat merkezi": "Atakent 3.etap SHM",
    "istanbul basaksehir ilce saglik mudurlugu 14 nolu saglikli hayat merkezi": "Başakşehir Kayaşehir SHM",
    "istanbul uskudar ilce saglik mudurlugu saglikli hayat merkezi": "Üsküdar SHM",
    "istanbul sultanbeyli ilce saglik mudurlugu farabi saglikli hayat merkezi": "Sultanbeyli Farabi SHM",
    "istanbul bakirkoy ilce saglik mudurlugu merkez saglikli hayat merkezi": "Bakırköy SHM",
    "t c saglik bakanligi eyupsultan devlet hastanesi": "Eyüpsultan Devlet Hastanesi",
    "istanbul kartal ilce saglik mudurlugu yakacik saglikli hayat merkezi": "Kartal Yakacık SHM",
    "istanbul besiktas ilce saglik mudurlugu merkez saglikli hayat merkezi": "Beşiktaş SHM",
    "istanbul buyukcekmece ilce saglik mudurlugu merkez saglikli hayat merkezi": "Büyükçekmece SHM",
    "istanbul fatih ilce saglik mudurlugu hirka i serif saglikli hayat merkezi": "Fatih SHM",
    "istanbul basaksehir ilce saglik mudurlugu bahcesehir kanser erken teshis tarama ve egitim birimi": "Bahçeşehir KETEM",
    "t c saglik bakanligi esenler kadin dogum ve cocuk hastaliklari hastanesi": "Esenler Kadın Doğum ve Çocuk Hastalıkları Hastanesi",
    "istanbul kagithane ilce saglik mudurlugu merkez saglikli hayat birimi": "Kağıthane SHB",
    "istanbul egitim ve arastirma hastanesi suleymaniye kadin dogum ve cocuk hastaliklari ek hizmet b": "İstanbul Eğitim ve Araştırma Hastanesi /Süleymaniye Ek Hizmet Binası /",
    "istanbul beylikduzu ilce saglik mudurlugu beylikduzu saglikli hayat merkezi": "Beylikdüzü SHM",
    "t c saglik bakanligi bahcelievler devlet hastanesi": "Bahçelievler Devlet Hastanesi",
    "t c saglik bakanligi bayrampasa devlet hastanesi": "Bayrampaşa Devlet Hastanesi",
    "istanbul silivri ilce saglik mudurlugu merkez saglikli hayat merkezi": "Silivri SHM",
    "t c saglik bakanligi catalca ilyas cokay devlet hastanesi": "Çatalca İlyas Çokay Devlet Hastanesi",
    "istanbul sultanbeyli ilce saglik mudurlugu dervis ali hesna ceylan saglikli hayat merkezi": "Sultanbeyli Derviş Ali Hesna Ceylan SHM (Sultanbeyli SHM)",
    "t c saglik bakanligi istanbul istinye devlet hastanesi": "İstinye Devlet Hastanesi",
    "t c saglik bakanligi beykoz devlet hastanesi": "Beykoz Devlet Hastanesi",
    "t c saglik bakanligi beylikduzu devlet hastanesi": "Beylikdüzü Devlet Hastanesi",
    "t c saglik bakanligi taksim egitim ve arastirma hastanesi": "Taksim Eğitim ve Araştırma Hastanesi",
    "t c saglik bakanligi kartal dr lutfi kirdar sehir hastanesi": "Kartal Dr. Lütfi Kırdar Şehir Hastanesi",
    "t c saglik bakanligi tuzla devlet hastanesi": "Tuzla Devlet Hastanesi",
    "t c saglik bakanligi esenyurt necmi kadioglu devlet hastanesi": "Esenyurt Necmi Kadıoğlu Devlet Hastanesi",
    "t c saglik bakanligi sancaktepe sehit prof dr ilhan varank egitim ve arastirma hastanesi": "Sancaktepe Şehit Prof. Dr. İlhan Varank Eğitim ve Araştırma Hastanesi",
    "t c saglik bakanligi sile devlet hastanesi": "Şile Devlet Hastanesi",
    "t c saglik bakanligi avcilar murat koluk devlet hastanesi": "Avcılar Murat Kölük Devlet Hastanesi",
    "t c saglik bakanligi arnavutkoy devlet hastanesi": "Arnavutköy Devlet Hastanesi",
    "t c saglik bakanligi istanbul prof dr cemil tascioglu sehir hastanesi": "Prof. Dr. Cemil Taşcığlu Şehir Hastanesi",
    "t c saglik bakanligi umraniye egitim ve arastirma hastanesi": "Ümraniye Eğitim ve Araştırma Hastanesi",
    "t c saglik bakanligi buyukcekmece mimar sinan devlet hastanesi": "Büyükçekmece Mimar Sinan Devlet Hastanesi",
    "t c saglik bakanligi bagcilar egitim ve arastirma hastanesi": "Bağcılar Eğitim ve Araştırma Hastanesi",
    "t c saglik bakanligi sultanbeyli devlet hastanesi": "Sultanbeyli Devlet Hastanesi",
    "t c saglik bakanligi uskudar devlet hastanesi": "Üsküdar Devlet Hastanesi",
    "t c saglik bakanligi istanbul zeynep kamil kadin ve cocuk hastaliklari eah": "Zeynep Kamil Kadın ve Çocuk Hastalıkları Eğitim ve Araştırma Hastanesi",
    "t c saglik bakanligi marmara universitesi pendik egitim ve arastirma hastanesi": "Marmara Üniversitesi İstanbul Pendik Eğitim ve Araştırma Hastanesi",
}


def metin_normallestir(metin: str) -> str:
    s = str(metin).replace("İ", "i").replace("I", "ı").lower()
    for tr_ch, en_ch in [("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("ı", "i")]:
        s = s.replace(tr_ch, en_ch)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def degerden_renk_uret(deger: float, min_val: float, max_val: float, duraklar: list) -> tuple[str, str]:
    if max_val <= min_val:
        oran = 0.5
    else:
        oran = max(0.0, min(1.0, (deger - min_val) / (max_val - min_val)))

    for i in range(len(duraklar) - 1):
        p0, c0 = duraklar[i]
        p1, c1 = duraklar[i + 1]
        if p0 <= oran <= p1:
            t = 0.0 if p1 == p0 else (oran - p0) / (p1 - p0)
            r = int(round(c0[0] + (c1[0] - c0[0]) * t))
            g = int(round(c0[1] + (c1[1] - c0[1]) * t))
            b = int(round(c0[2] + (c1[2] - c0[2]) * t))
            hex_kod = f"#{r:02x}{g:02x}{b:02x}"
            # Yazı kontrastı için parlaklık hesabı
            parlaklik = 0.299 * r + 0.587 * g + 0.114 * b
            yazi_rengi = "#111827" if parlaklik > 155 else "#ffffff"
            return hex_kod, yazi_rengi

    r, g, b = duraklar[-1][1]
    return f"#{r:02x}{g:02x}{b:02x}", "#ffffff"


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


def kantar_excel_isle(yuklenen_dosya) -> tuple[dict[str, int], list[tuple[str, int]], str, int]:
    # KVKK uyumu: Hasta adı soyadı, yaşı ve doktor sütunları hiç belleğe alınmaz
    gerekli_sutunlar = {"Kurum", "Kayıt Tarihi", "İptal Tarihi"}
    df_exc = pd.read_excel(
        yuklenen_dosya,
        usecols=lambda c: str(c).strip() in gerekli_sutunlar,
    )
    df_exc.columns = [str(c).strip() for c in df_exc.columns]

    if "İptal Tarihi" in df_exc.columns:
        df_exc = df_exc[df_exc["İptal Tarihi"].isna()].copy()

    toplam_cekim = len(df_exc)

    tarih_araligi = ""
    if "Kayıt Tarihi" in df_exc.columns:
        tarihler = pd.to_datetime(df_exc["Kayıt Tarihi"], errors="coerce").dropna()
        if not tarihler.empty:
            tarih_araligi = f"{tarihler.min().strftime('%d.%m.%Y')} - {tarihler.max().strftime('%d.%m.%Y')}"

    sayimlar = df_exc["Kurum"].dropna().astype(str).str.strip().value_counts()
    eslesen_sozluk = {}
    eslesmeyenler = []

    for ham_kurum, adet in sayimlar.items():
        norm = metin_normallestir(ham_kurum)
        hedef_kurum = KANTAR_TO_SHEETS.get(norm)
        if hedef_kurum:
            eslesen_sozluk[hedef_kurum] = eslesen_sozluk.get(hedef_kurum, 0) + int(adet)
        else:
            eslesmeyenler.append((ham_kurum, int(adet)))

    return eslesen_sozluk, eslesmeyenler, tarih_araligi, toplam_cekim


st.title("Birim Koordinat ve Özellik Haritası")

with st.sidebar:
    st.header("Kontrol Paneli")
    if st.button("Verileri Şimdi Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    yuklenen_excel = st.file_uploader(
        "Mamografi Excel Yükle (İsteğe Bağlı)",
        type=["xlsx", "xls"],
        help="KANTAR AccessionList dosyasını yüklediğinizde çekim sayıları otomatik hesaplanıp haritada azdan çoğa renklendirilir.",
    )

try:
    df, eksik_koordinat = veriyi_yukle(CSV_URL)
except Exception as e:
    st.error(f"Google Sheets verisi okunamadı. İnternet bağlantısını veya paylaşım iznini kontrol edin. Detay: {e}")
    st.stop()

if df.empty:
    st.warning("Tabloda geçerli koordinat değerine sahip kayıt bulunamadı.")
    st.stop()

# Excel yüklendiyse Mamografi_Sayisi sütununu oluştur ve kurumlarla eşleştir
excel_yuklendi = False
eslesmeyen_kurumlar = []
if yuklenen_excel is not None:
    try:
        kurum_sayimlari, eslesmeyen_kurumlar, tarih_araligi, toplam_cekim = kantar_excel_isle(yuklenen_excel)
        # Doğrudan normalize kurum adı eşleşmesini de destekle
        norm_sheets_map = {metin_normallestir(k): k for k in df["kurum"].dropna().unique()}

        def sayi_bul(kurum_adi):
            if pd.isna(kurum_adi):
                return 0
            if kurum_adi in kurum_sayimlari:
                return kurum_sayimlari[kurum_adi]
            norm_k = metin_normallestir(kurum_adi)
            if norm_k in norm_sheets_map and norm_sheets_map[norm_k] in kurum_sayimlari:
                return kurum_sayimlari[norm_sheets_map[norm_k]]
            return 0

        df["Mamografi_Sayisi"] = df["kurum"].apply(sayi_bul).astype(int)
        excel_yuklendi = True
        with st.sidebar:
            st.success(f"Kapsam: {tarih_araligi}\n\nGeçerli Çekim: {toplam_cekim:,}".replace(",", "."))
            if eslesmeyen_kurumlar:
                uyari_metni = "\n".join([f"- {k} ({v})" for k, v in eslesmeyen_kurumlar])
                st.warning(f"Sheets'te koordinatı eksik kurumlar:\n{uyari_metni}")
    except Exception as e:
        st.sidebar.error(f"Excel okunurken hata oluştu: {e}")

# Sayısal sütunları otomatik tespit et
haric_sutunlar = {"kurum", "adres", "koordinat", "Enlem", "Boylam", "Not"}
ozellik_sutunlari = [c for c in df.columns if c not in haric_sutunlar]

sayisal_sutunlar = set()
for col in ozellik_sutunlari:
    temiz_seri = (
        df[col]
        .dropna()
        .astype(str)
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
        .str.strip()
    )
    temiz_seri = temiz_seri[temiz_seri != ""]
    if not temiz_seri.empty:
        donusen = pd.to_numeric(temiz_seri, errors="coerce")
        if donusen.notna().mean() >= 0.8:
            sayisal_sutunlar.add(col)
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", ".", regex=False).str.strip(),
                errors="coerce",
            ).fillna(0)

with st.sidebar:
    # Excel yüklendiyse veya tabloda Mamografi_Sayisi varsa varsayılan olarak onu seç
    if excel_yuklendi and "Mamografi_Sayisi" in ozellik_sutunlari:
        varsayilan_indeks = ozellik_sutunlari.index("Mamografi_Sayisi")
    elif "Mamografi_Sayisi" in ozellik_sutunlari:
        varsayilan_indeks = ozellik_sutunlari.index("Mamografi_Sayisi")
    elif "tur" in ozellik_sutunlari:
        varsayilan_indeks = ozellik_sutunlari.index("tur")
    else:
        varsayilan_indeks = 0

    renk_sutunu = st.selectbox(
        "Renklendirme Özelliği Seçin",
        options=ozellik_sutunlari if ozellik_sutunlari else df.columns.tolist(),
        index=varsayilan_indeks,
    )

    sayisal_mod = renk_sutunu in sayisal_sutunlar

    if "Ilce" in df.columns:
        df["Ilce"] = df["Ilce"].fillna("Belirtilmemiş").astype(str).str.strip()
        ilceler = sorted(df["Ilce"].unique().tolist())
        secili_ilceler = st.multiselect("İlçe Filtresi", options=ilceler, default=ilceler)
        df = df[df["Ilce"].isin(secili_ilceler)]

    if sayisal_mod:
        secili_palet_adi = st.selectbox(
            "Renk Skalası (Azdan Çoğa)",
            options=list(SAYISAL_PALETLER.keys()),
            index=0,
        )
        min_sinir = int(df[renk_sutunu].min()) if not df.empty else 0
        max_sinir = int(df[renk_sutunu].max()) if not df.empty else 100
        if max_sinir > min_sinir:
            aralik = st.slider(
                f"{renk_sutunu} Aralığı",
                min_value=min_sinir,
                max_value=max_sinir,
                value=(min_sinir, max_sinir),
            )
            df_filtreli = df[(df[renk_sutunu] >= aralik[0]) & (df[renk_sutunu] <= aralik[1])].copy()
        else:
            df_filtreli = df.copy()
    else:
        df[renk_sutunu] = df[renk_sutunu].fillna("Belirtilmemiş").astype(str).str.strip()
        df.loc[df[renk_sutunu] == "", renk_sutunu] = "Belirtilmemiş"
        tum_degerler = sorted(df[renk_sutunu].unique().tolist())
        secili_degerler = st.multiselect(
            f"{renk_sutunu} Filtresi",
            options=tum_degerler,
            default=tum_degerler,
        )
        df_filtreli = df[df[renk_sutunu].isin(secili_degerler)].copy()

    if eksik_koordinat > 0:
        st.caption(f"Not: Google Sheets'te koordinatı boş olan {eksik_koordinat} satır haritada gösterilmiyor.")

merkez_lat = float(df_filtreli["Enlem"].mean()) if not df_filtreli.empty else 41.0151
merkez_lon = float(df_filtreli["Boylam"].mean()) if not df_filtreli.empty else 28.9795

harita = folium.Map(location=[merkez_lat, merkez_lon], zoom_start=10, tiles=None)
folium.TileLayer("OpenStreetMap", name="Sokak Haritası").add_to(harita)
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Esri",
    name="Uydu Görünümü",
).add_to(harita)

if sayisal_mod:
    duraklar = SAYISAL_PALETLER[secili_palet_adi]
    min_deger = float(df_filtreli[renk_sutunu].min()) if not df_filtreli.empty else 0.0
    max_deger = float(df_filtreli[renk_sutunu].max()) if not df_filtreli.empty else 1.0

    # Düşük değerler altta, yüksek değerler üstte görünsün
    df_cizim = df_filtreli.sort_values(by=renk_sutunu, ascending=True)

    for _, satir in df_cizim.iterrows():
        sayi_degeri = float(satir[renk_sutunu])
        sayi_tam = int(round(sayi_degeri))
        hex_kod, yazi_rengi = degerden_renk_uret(sayi_degeri, min_deger, max_deger, duraklar)
        birim_adi = satir.get("kurum") if pd.notna(satir.get("kurum")) else satir.get("tur", "Birim")

        # Azdan çoğa orantılı dairesel boyut (26px - 38px)
        oran = 0.5 if max_deger <= min_deger else (sayi_degeri - min_deger) / (max_deger - min_deger)
        cap = int(round(26 + oran * 12))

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

        rozet_html = f"""
        <div style="
            background-color: {hex_kod};
            color: {yazi_rengi};
            width: {cap}px;
            height: {cap}px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-family: Arial, sans-serif;
            font-size: 11px;
            font-weight: bold;
            border: 2px solid #ffffff;
            box-shadow: 0 2px 6px rgba(0,0,0,0.35);
        ">{sayi_tam}</div>
        """

        folium.Marker(
            location=[float(satir["Enlem"]), float(satir["Boylam"])],
            popup=folium.Popup(popup_html, max_width=340),
            tooltip=f"{birim_adi} — {renk_sutunu}: {sayi_tam}",
            icon=folium.DivIcon(
                icon_size=(cap, cap),
                icon_anchor=(cap // 2, cap // 2),
                html=rozet_html,
            ),
        ).add_to(harita)

    # Sürekli renk skalası lejandı
    renk_durak_css = ", ".join(
        [f"rgb({rgb[0]},{rgb[1]},{rgb[2]}) {int(pos * 100)}%" for pos, rgb in duraklar]
    )
    orta_deger = int(round((min_deger + max_deger) / 2))
    lejant_html = f"""
    <div style="position: fixed; bottom: 30px; right: 30px; z-index: 9999;
                background-color: white; padding: 12px 14px; border-radius: 8px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.18); font-family: Arial, sans-serif; font-size: 12px; min-width: 210px;">
        <div style="font-weight: bold; margin-bottom: 6px; color: #111827;">
            {renk_sutunu} (Azdan Çoğa)
        </div>
        <div style="height: 14px; width: 100%; border-radius: 4px;
                    background: linear-gradient(to right, {renk_durak_css});
                    border: 1px solid rgba(0,0,0,0.15);"></div>
        <div style="display: flex; justify-content: space-between; margin-top: 4px; color: #374151; font-weight: 600;">
            <span>{int(round(min_deger))}</span>
            <span>{orta_deger}</span>
            <span>{int(round(max_deger))}</span>
        </div>
    </div>
    """
    harita.get_root().html.add_child(folium.Element(lejant_html))

else:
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

folium.LayerControl(position="topright").add_to(harita)

col1, col2 = st.columns([3, 1])
with col1:
    st_folium(harita, width=None, height=640, returned_objects=[])
with col2:
    m1, m2 = st.columns(2)
    m1.metric("Gösterilen Birim", len(df_filtreli))
    if sayisal_mod:
        m2.metric(f"Toplam {renk_sutunu}", f"{int(df_filtreli[renk_sutunu].sum()):,}".replace(",", "."))
    else:
        m2.metric("İlçe Sayısı", df_filtreli["Ilce"].nunique() if "Ilce" in df_filtreli.columns else 0)

    gosterilecek_sutunlar = list(dict.fromkeys([c for c in ["kurum", "Ilce", renk_sutunu] if c in df_filtreli.columns]))
    tablo_df = df_filtreli[gosterilecek_sutunlar].copy()
    if sayisal_mod:
        tablo_df = tablo_df.sort_values(by=renk_sutunu, ascending=False)

    st.dataframe(
        tablo_df,
        use_container_width=True,
        hide_index=True,
        height=540,
    )
