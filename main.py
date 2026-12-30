import os
import json
import time
import random
import asyncio
import discord
from discord.ext import commands, tasks
from keep_alive import keep_alive

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

VERI_DOSYASI = "bot_verileri.json"
OYUN_ZAMAN_ASIMI = 600
veri_degisti = False


def tr_lower(metin: str) -> str:
    return metin.replace("İ", "i").replace("I", "ı").lower()


# Hafıza Depoları
user_xp = {}
ses_xp = {}
ses_takip = {}
sunucu_autorol = {}
kilitli_odalilar = set()
aktif_tahminler = {}
afk_kullanicilar = {}
uyari_veritabani = {}
not_veritabani = {}
aktif_sorular = {}
adam_asmaca_oyunlari = {}
milyoner_oyunlari = {}
hizli_yaz_oyunlari = {}
refleks_oyunlari = {}
aktif_hatirlaticilar = {}
soru_kanallari = {}
refleks_kanallari = {}
dm_kapali_kullanicilar = set()
rol_mesaj_sistemi_kapali = set()
dogrulama_kapali_sunucular = set()
aktif_dogrulama_kanallari = {}


def veri_isaretle():
    global veri_degisti
    veri_degisti = True


def veri_kaydet(zorla: bool = False):
    global veri_degisti
    if not veri_degisti and not zorla:
        return
    try:
        veri = {
            "user_xp": {str(k): v for k, v in user_xp.items()},
            "ses_xp": {str(k): v for k, v in ses_xp.items()},
            "sunucu_autorol": {str(k): v for k, v in sunucu_autorol.items()},
            "uyari_veritabani": {str(k): v for k, v in uyari_veritabani.items()},
            "not_veritabani": {str(k): v for k, v in not_veritabani.items()},
            "soru_kanallari": {str(k): v for k, v in soru_kanallari.items()},
            "refleks_kanallari": {str(k): v for k, v in refleks_kanallari.items()},
            "dm_kapali_kullanicilar": list(dm_kapali_kullanicilar),
            "rol_mesaj_sistemi_kapali": list(rol_mesaj_sistemi_kapali),
            "dogrulama_kapali_sunucular": list(dogrulama_kapali_sunucular),
        }
        gecici_dosya = f"{VERI_DOSYASI}.tmp"
        with open(gecici_dosya, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        os.replace(gecici_dosya, VERI_DOSYASI)
        veri_degisti = False
    except Exception as e:
        print(f"Veri kaydetme hatası: {e}")


def veri_yukle():
    global user_xp, ses_xp, sunucu_autorol, uyari_veritabani, not_veritabani
    global soru_kanallari, refleks_kanallari, dm_kapali_kullanicilar
    global rol_mesaj_sistemi_kapali, dogrulama_kapali_sunucular
    if not os.path.exists(VERI_DOSYASI):
        return
    try:
        with open(VERI_DOSYASI, "r", encoding="utf-8") as f:
            veri = json.load(f)
        if not isinstance(veri, dict):
            return
        user_xp = {int(k): v for k, v in veri.get("user_xp", {}).items()}
        ses_xp = {int(k): v for k, v in veri.get("ses_xp", {}).items()}
        sunucu_autorol = {int(k): v for k, v in veri.get("sunucu_autorol", {}).items()}
        uyari_veritabani = {int(k): v for k, v in veri.get("uyari_veritabani", {}).items()}
        not_veritabani = {str(k): v for k, v in veri.get("not_veritabani", {}).items()}
        soru_kanallari = {int(k): v for k, v in veri.get("soru_kanallari", {}).items()}
        refleks_kanallari = {int(k): v for k, v in veri.get("refleks_kanallari", {}).items()}
        dm_kapali_kullanicilar = set(veri.get("dm_kapali_kullanicilar", []))
        rol_mesaj_sistemi_kapali = set(veri.get("rol_mesaj_sistemi_kapali", []))
        dogrulama_kapali_sunucular = set(veri.get("dogrulama_kapali_sunucular", []))
    except Exception as e:
        print(f"Veri yükleme hatası: {e}")


def oyun_suresi_doldu_mu(kayit: dict, simdi: float) -> bool:
    baslangic = kayit.get("baslangic")
    return baslangic is not None and (simdi - baslangic) > OYUN_ZAMAN_ASIMI


def eski_oyunlari_temizle(kanal_id: int):
    simdi = time.time()
    for sozluk in (
        milyoner_oyunlari,
        adam_asmaca_oyunlari,
        hizli_yaz_oyunlari,
        aktif_tahminler,
    ):
        if kanal_id in sozluk and oyun_suresi_doldu_mu(sozluk[kanal_id], simdi):
            del sozluk[kanal_id]


veri_yukle()

OTO_CEVAPLAR = {
    "sa": "as",
    "selamun aleyküm": "aleyküm selam",
    "selamın aleyküm": "aleyküm selam",
}

ESPRILER = [
    "Adamın biri gülmüş, karısı da lahana demiş. 🥬",
    "Geçen gün taksi çevirdim, hala dönüyor. 🚖",
    "Temel kalkmış, musluk oturmuş. 🚰",
    "Kelebeğin ömrü bir gün derler, seninkisi ne zaman bitiyor acaba? 🦋",
    "Aydan gelen misafire ne denir? Ay-nasıl geldin? 🌕",
    "Beni horoz mu tırmaladı, yoksa sen her zamanki gibi komik mi sanıyorsun kendini? 🐓",
    "Denizde balık yan yan yürür, senin bu yürüyüş neyin nesi? 🐟",
    "Hayat boştu, bisiklete biniyorum artık. 🚲",
    "Gözlerim kör oldu formattan sonra, ekranı sildim düzeldi. 💻",
    "Neden matematiğim kötü? Çünkü hayatın kendisi bir problem! 📐",
]

REFLEKS_KELIMELERI = [
    "!basla", "!hizli", "!yakala", "!tikla", "!vur",
    "!kac", "!atla", "!tut", "!cek", "!tetik",
    "!firlat", "!dokun", "!vurur", "!zip", "!kos",
    "!savur", "!patlat", "!carp", "!uyan", "!yakalaaz",
]

YASAKLI_KELIMELER = [
    "allahı sikeyim", "kuranı sikeyim", "allahı", "kuranı",
    "küfür1", "küfür2",
]

SAATLIK_BILGI_SORULARI = [
    {"soru": "Hangi futbol takımı, Şampiyonlar Ligi'ni en çok kazanan kulüptür?", "cevap": "real madrid"},
    {"soru": "Türkiye'nin yüz ölçümü bakımından en büyük şehri hangisidir?", "cevap": "konya"},
    {"soru": "Bilgisayar biliminin babası olarak bilinen ve yapay zekanın temellerini atan ünlü İngiliz matematikçi kimdir?", "cevap": "alan turing"},
    {"soru": "'Grand Line' hangi ünlü anime serisinde yer alan okyanus yoludur?", "cevap": "one piece"},
    {"soru": "Güneş sistemindeki en büyük gezegen hangisidir?", "cevap": "jüpiter"},
    {"soru": "İstanbul hangi yıl fethedilmiştir?", "cevap": "1453"},
    {"soru": "Periyodik tablonun ilk elementi ve evrende en bol bulunan kimyasal element hangisidir?", "cevap": "hidrojen"},
    {"soru": "Mona Lisa tablosunu çizen dünyaca ünlü İtalyan sanatçı kimdir?", "cevap": "leonardo da vinci"},
    {"soru": "Türkiye Cumhuriyeti hangi yıl kurulmuştur?", "cevap": "1923"},
    {"soru": "İnsan vücudundaki en büyük organ hangisidir?", "cevap": "deri"},
]

ASMACA_KATEGORILERI = {
    "lol": ["yasuo", "thresh", "lee sin", "lux", "ahri", "zed", "blitzcrank", "jinx", "kled", "warwick", "sett"],
    "valorant": ["jett", "reyna", "sage", "omen", "vandal", "phantom", "cypher", "sova", "spike", "bind", "ascent"],
    "minecraft": ["diamond", "creeper", "enderman", "obsidian", "nether", "redstone", "steve", "zombie", "pickaxe", "village"],
    "tarih": ["istanbul", "malazgirt", "osmanlı", "selçuklu", "cumhuriyet", "atatürk", "çanakkale", "fatih", "milli mücadele"],
    "matematik": ["türev", "integral", "geometri", "matris", "fonksiyon", "trigonometri", "logaritma", "olasılık", "parabol"],
}

HIZLI_YAZ_METINLERI = [
    "discord sunucusunun en hizli ve en dikkatli yazari kim?",
    "programlama ogrenmek sabir ve surekli pratik gerektirir.",
    "yapay zeka teknolojileri gelecegin dunyasini sekillendiriyor.",
    "kim milyoner olmak ister yarismasinda buyuk odule ulasabilecek misin?",
    "hizli yazma yarismasinda parmaklarini konusturma vakti geldi!",
]

MILYONER_VERITABANI = {
    "lol": [
        {"soru": "League of Legends oyununda 'Baron Nashor' katledildiğinde takıma hangi güçlendirme verilir?", "secenekler": ["A) Elixir of Iron", "B) Hand of Baron (Nashor Gücü)", "C) Aspect of the Dragon", "D) Crest of Cinders"], "cevap": "b"},
        {"soru": "Hangisi League of Legends evrelerinde bir orman kampı değildir?", "secenekler": ["A) Kurtlar", "B) Kayacıllar", "C) Ejderha", "D) Ejderha Yavrusu Yuvası"], "cevap": "d"},
        {"soru": "Blitzcrank karakterinin Q yeteneğinin adı nedir?", "secenekler": ["A) Rocket Grab", "B) Power Fist", "C) Static Field", "D) Overdrive"], "cevap": "a"},
        {"soru": "League of Legends'da dereceli sistemde Ustalık ile Şampiyonluk arasında yer alan lig hangisidir?", "secenekler": ["A) Elmas", "B) Üstadlık (Grandmaster)", "C) Zümrüt", "D) Demir"], "cevap": "b"},
        {"soru": "Faker kariyerindeki Dünya Şampiyonluklarını hangi takım altında kazanmıştır?", "secenekler": ["A) Gen.G", "B) T1 (SKT)", "C) Damwon", "D) KT Rolster"], "cevap": "b"},
    ],
    "valorant": [
        {"soru": "Valorant oyununda bomba olarak adlandırılan nesnenin resmi adı nedir?", "secenekler": ["A) C4", "B) Spike", "C) Bomb", "D) Dinamit"], "cevap": "b"},
        {"soru": "Ajan Brimstone hangi sınıfa (Role) aittir?", "secenekler": ["A) Düellocu", "B) Kontrol Uzmanı", "C) Öncü", "D) Gözcü"], "cevap": "b"},
        {"soru": "Hangisi Valorant'ın Öncü ajanlarından biri değildir?", "secenekler": ["A) Sova", "B) Skye", "C) Jett", "D) Fade"], "cevap": "c"},
        {"soru": "Valorant oyununda Spike'ı yerleştirmek normal şartlarda kaç saniye sürer?", "secenekler": ["A) 2 saniye", "B) 4 saniye", "C) 6 saniye", "D) 8 saniye"], "cevap": "b"},
        {"soru": "Valorant'ta en yüksek rekabetçi rütbe kademesi aşağıdakilerden hangisidir?", "secenekler": ["A) Yücelik", "B) Ölümsüzlük", "C) Radiant (Radyant)", "D) Elmas"], "cevap": "c"},
    ],
    "tarih": [
        {"soru": "İstanbul kaç yılında Fatih Sultan Mehmet tarafından fethedilmiştir?", "secenekler": ["A) 1299", "B) 1453", "C) 1517", "D) 1923"], "cevap": "b"},
        {"soru": "Türkiye Cumhuriyeti'nin ilk başbakanı kimdir?", "secenekler": ["A) İsmet İnönü", "B) Celâl Bayar", "C) Fevzi Çakmak", "D) Kazım Karabekir"], "cevap": "a"},
        {"soru": "Mustafa Kemal Atatürk'e 'Gazi' unvanı hangi savaştan sonra verilmiştir?", "secenekler": ["A) Çanakkale", "B) Sakarya Meydan Muharebesi", "C) Büyük Taarruz", "D) I. İnönü"], "cevap": "b"},
        {"soru": "Türk tarihinde 'Yurt Açan Savaş' olarak bilinen savaş hangisidir?", "secenekler": ["A) Miryokefalon", "B) Malazgirt", "C) Dandanakan", "D) Pasinler"], "cevap": "b"},
        {"soru": "Osmanlı İmparatorluğu'nun kuruluş yılı resmi olarak genellikle hangi yıl kabul edilir?", "secenekler": ["A) 1299", "B) 1302", "C) 1453", "D) 1071"], "cevap": "a"},
    ],
    "coğrafya": [
        {"soru": "Türkiye'nin yüz ölçümü bakımından en büyük ili hangisidir?", "secenekler": ["A) Ankara", "B) Sivas", "C) Konya", "D) Van"], "cevap": "c"},
        {"soru": "Türkiye'nin en yüksek dağı olan Ağrı Dağı hangi ilimiz sınırları içerisindedir?", "secenekler": ["A) Erzurum", "B) Van", "C) Iğdır / Ağrı", "D) Kars"], "cevap": "c"},
        {"soru": "Dünyanın en uzun nehirleri arasında gösterilen Nil Nehri hangi kıtada yer alır?", "secenekler": ["A) Asya", "B) Afrika", "C) Güney Amerika", "D) Avrupa"], "cevap": "b"},
        {"soru": "Hangi kıta yüz ölçümü bakımından dünyanın en küçük kıtasıdır?",
