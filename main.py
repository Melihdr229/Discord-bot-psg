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
    "allahı sikeyim",
    "kuranı sikeyim",
    "allahı",
    "kuranı",
    "küfür1",
    "küfür2",
]

SAATLIK_BILGI_SORULARI = [
    {
        "soru": "Hangi futbol takımı, Şampiyonlar Ligi'ni en çok kazanan kulüptür?",
        "cevap": "real madrid",
    },
    {
        "soru": "Türkiye'nin yüz ölçümü bakımından en büyük şehri hangisidir?",
        "cevap": "konya",
    },
    {
        "soru": "Bilgisayar biliminin babası olarak bilinen ve yapay zekanın temellerini atan ünlü İngiliz matematikçi kimdir?",
        "cevap": "alan turing",
    },
    {
        "soru": "'Grand Line' hangi ünlü anime serisinde yer alan okyanus yoludur?",
        "cevap": "one piece",
    },
    {
        "soru": "Güneş sistemindeki en büyük gezegen hangisidir?",
        "cevap": "jüpiter",
    },
    {
        "soru": "İstanbul hangi yıl fethedilmiştir?",
        "cevap": "1453",
    },
    {
        "soru": "Periyodik tablonun ilk elementi ve evrende en bol bulunan kimyasal element hangisidir?",
        "cevap": "hidrojen",
    },
    {
        "soru": "Mona Lisa tablosunu çizen dünyaca ünlü İtalyan sanatçı kimdir?",
        "cevap": "leonardo da vinci",
    },
    {
        "soru": "Türkiye Cumhuriyeti hangi yıl kurulmuştur?",
        "cevap": "1923",
    },
    {
        "soru": "İnsan vücudundaki en büyük organ hangisidir?",
        "cevap": "deri",
    },
]

ASMACA_KATEGORILERI = {
    "lol": [
        "yasuo", "thresh", "lee sin", "lux", "ahri",
        "zed", "blitzcrank", "jinx", "kled", "warwick", "sett",
    ],
    "valorant": [
        "jett", "reyna", "sage", "omen", "vandal",
        "phantom", "cypher", "sova", "spike", "bind", "ascent",
    ],
    "minecraft": [
        "diamond", "creeper", "enderman", "obsidian", "nether",
        "redstone", "steve", "zombie", "pickaxe", "village",
    ],
    "tarih": [
        "istanbul", "malazgirt", "osmanlı", "selçuklu", "cumhuriyet",
        "atatürk", "çanakkale", "fatih", "milli mücadele",
    ],
    "matematik": [
        "türev", "integral", "geometri", "matris", "fonksiyon",
        "trigonometri", "logaritma", "olasılık", "parabol",
    ],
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
        {
            "soru": "League of Legends oyununda 'Baron Nashor' katledildiğinde takıma hangi güçlendirme verilir?",
            "secenekler": [
                "A) Elixir of Iron",
                "B) Hand of Baron (Nashor Gücü)",
                "C) Aspect of the Dragon",
                "D) Crest of Cinders",
            ],
            "cevap": "b",
        },
        {
            "soru": "Hangisi League of Legends evrelerinde bir orman kampı değildir?",
            "secenekler": [
                "A) Kurtlar",
                "B) Kayacıllar",
                "C) Ejderha",
                "D) Ejderha Yavrusu Yuvası",
            ],
            "cevap": "d",
        },
        {
            "soru": "Blitzcrank karakterinin Q yeteneğinin adı nedir?",
            "secenekler": [
                "A) Rocket Grab",
                "B) Power Fist",
                "C) Static Field",
                "D) Overdrive",
            ],
            "cevap": "a",
        },
        {
            "soru": "League of Legends'da dereceli sistemde Ustalık ile Şampiyonluk arasında yer alan lig hangisidir?",
            "secenekler": [
                "A) Elmas",
                "B) Üstadlık (Grandmaster)",
                "C) Zümrüt",
                "D) Demir",
            ],
            "cevap": "b",
        },
        {
            "soru": "Faker kariyerindeki Dünya Şampiyonluklarını hangi takım altında kazanmıştır?",
            "secenekler": [
                "A) Gen.G",
                "B) T1 (SKT)",
                "C) Damwon",
                "D) KT Rolster",
            ],
            "cevap": "b",
        },
    ],
    "valorant": [
        {
            "soru": "Valorant oyununda bomba olarak adlandırılan nesnenin resmi adı nedir?",
            "secenekler": [
                "A) C4",
                "B) Spike",
                "C) Bomb",
                "D) Dinamit",
            ],
            "cevap": "b",
        },
        {
            "soru": "Ajan Brimstone hangi sınıfa (Role) aittir?",
            "secenekler": [
                "A) Düellocu",
                "B) Kontrol Uzmanı",
                "C) Öncü",
                "D) Gözcü",
            ],
            "cevap": "b",
        },
        {
            "soru": "Hangisi Valorant'ın Öncü ajanlarından biri değildir?",
            "secenekler": [
                "A) Sova",
                "B) Skye",
                "C) Jett",
                "D) Fade",
            ],
            "cevap": "c",
        },
        {
            "soru": "Valorant oyununda Spike'ı yerleştirmek normal şartlarda kaç saniye sürer?",
            "secenekler": [
                "A) 2 saniye",
                "B) 4 saniye",
                "C) 6 saniye",
                "D) 8 saniye",
            ],
            "cevap": "b",
        },
        {
            "soru": "Valorant'ta en yüksek rekabetçi rütbe kademesi aşağıdakilerden hangisidir?",
            "secenekler": [
                "A) Yücelik",
                "B) Ölümsüzlük",
                "C) Radiant (Radyant)",
                "D) Elmas",
            ],
            "cevap": "c",
        },
    ],
    "tarih": [
        {
            "soru": "İstanbul kaç yılında Fatih Sultan Mehmet tarafından fethedilmiştir?",
            "secenekler": [
                "A) 1299",
                "B) 1453",
                "C) 1517",
                "D) 1923",
            ],
            "cevap": "b",
        },
        {
            "soru": "Türkiye Cumhuriyeti'nin ilk başbakanı kimdir?",
            "secenekler": [
                "A) İsmet İnönü",
                "B) Celâl Bayar",
                "C) Fevzi Çakmak",
                "D) Kazım Karabekir",
            ],
            "cevap": "a",
        },
        {
            "soru": "Mustafa Kemal Atatürk'e 'Gazi' unvanı hangi savaştan sonra verilmiştir?",
            "secenekler": [
                "A) Çanakkale",
                "B) Sakarya Meydan Muharebesi",
                "C) Büyük Taarruz",
                "D) I. İnönü",
            ],
            "cevap": "b",
        },
        {
            "soru": "Türk tarihinde 'Yurt Açan Savaş' olarak bilinen savaş hangisidir?",
            "secenekler": [
                "A) Miryokefalon",
                "B) Malazgirt",
                "C) Dandanakan",
                "D) Pasinler",
            ],
            "cevap": "b",
        },
        {
            "soru": "Osmanlı İmparatorluğu'nun kuruluş yılı resmi olarak genellikle hangi yıl kabul edilir?",
            "secenekler": [
                "A) 1299",
                "B) 1302",
                "C) 1453",
                "D) 1071",
            ],
            "cevap": "a",
        },
    ],
    "coğrafya": [
        {
            "soru": "Türkiye'nin yüz ölçümü bakımından en büyük ili hangisidir?",
            "secenekler": [
                "A) Ankara",
                "B) Sivas",
                "C) Konya",
                "D) Van",
            ],
            "cevap": "c",
        },
        {
            "soru": "Türkiye'nin en yüksek dağı olan Ağrı Dağı hangi ilimiz sınırları içerisindedir?",
            "secenekler": [
                "A) Erzurum",
                "B) Van",
                "C) Iğdır / Ağrı",
                "D) Kars",
            ],
            "cevap": "c",
        },
        {
            "soru": "Dünyanın en uzun nehirleri arasında gösterilen Nil Nehri hangi kıtada yer alır?",
            "secenekler": [
                "A) Asya",
                "B) Afrika",
                "C) Güney Amerika",
                "D) Avrupa",
            ],
            "cevap": "b",
        },
        {
            "soru": "Hangi kıta yüz ölçümü bakımından dünyanın en küçük kıtasıdır?",
            "secenekler": [
                "A) Avrupa",
                "B) Antarktika",
                "C) Okyanusya (Avustralya)",
                "D) Güney Amerika",
            ],
            "cevap": "c",
        },
        {
            "soru": "Dünyanın en derin okyanus çukuru olan 'Mariana Çukuru' hangi okyanusta yer alır?",
            "secenekler": [
                "A) Atlas",
                "B) Hint",
                "C) Pasifik (Büyük Okyanus)",
                "D) Arktik",
            ],
            "cevap": "c",
        },
    ],
    "müzik": [
        {
            "soru": "Müzik notalarında 'sol anahtarı' portenin kaçıncı çizgisinden başlar?",
            "secenekler": [
                "A) 1. Çizgi",
                "B) 2. Çizgi",
                "C) 3. Çizgi",
                "D) 4. Çizgi",
            ],
            "cevap": "b",
        },
        {
            "soru": "Aşağıdaki enstrümanlardan hangisi yaylı çalgılar grubuna girer?",
            "secenekler": [
                "A) Flüt",
                "B) Viyolonsel (Çello)",
                "C) Klarnet",
                "D) Trompet",
            ],
            "cevap": "b",
        },
        {
            "soru": "Klasik batı müziğinde 'en yavaş' tempo terimi aşağıdakilerden hangisidir?",
            "secenekler": [
                "A) Allegro",
                "B) Andante",
                "C) Largo",
                "D) Presto",
            ],
            "cevap": "c",
        },
        {
            "soru": "Türkiye'de 'Dönence' ve 'Aldırma Gönül' gibi unutulmaz eserlere imza atmış Anadolu Rock grubu hangisidir?",
            "secenekler": [
                "A) Duman",
                "B) Moğollar",
                "C) MFÖ",
                "D) Athena",
            ],
            "cevap": "b",
        },
        {
            "soru": "Dünyaca ünlü 'Bohemian Rhapsody' şarkısı hangi efsanevi müzik grubuna aittir?",
            "secenekler": [
                "A) The Beatles",
                "B) Pink Floyd",
                "C) Queen",
                "D) Led Zeppelin",
            ],
            "cevap": "c",
        },
    ],
    "futbol": [
        {
            "soru": "Bir futbol maçında kaleci dışında bir oyuncunun elle müdahale etmesi sonucu hakemin verdiği ceza atışı hangisidir?",
            "secenekler": [
                "A) Taç",
                "B) Korner",
                "C) Penaltı",
                "D) Endirekt Vuruş",
            ],
            "cevap": "c",
        },
        {
            "soru": "Türkiye A Milli Futbol Takımı, FIFA Dünya Kupası tarihindeki en iyi derecesi olan üçüncülüğü hangi yılda elde etmiştir?",
            "secenekler": [
                "A) 1996",
                "B) 2002",
                "C) 2008",
                "D) 2020",
            ],
            "cevap": "b",
        },
        {
            "soru": "Dünyada 'Kral' lakabıyla tanınan ve 3 kez Dünya Kupası kazanan efsanevi Brezilyalı futbolcu kimdir?",
            "secenekler": [
                "A) Maradona",
                "B) Pele",
                "C) Ronaldinho",
                "D) Ronaldo",
            ],
            "cevap": "b",
        },
        {
            "soru": "Hangi futbol kulübü UEFA Şampiyonlar Ligi'ni tarihte en çok kazanan takımdır?",
            "secenekler": [
                "A) AC Milan",
                "B) Barcelona",
                "C) Real Madrid",
                "D) Bayern Munich",
            ],
            "cevap": "c",
        },
        {
            "soru": "Resmi bir futbol maçında bir takımın sahada en az kaç oyuncusu kalırsa maç tatil edilir?",
            "secenekler": [
                "A) 5 oyuncu",
                "B) 6 oyuncu",
                "C) 7 oyuncu",
                "D) 9 oyuncu",
            ],
            "cevap": "c",
        },
    ],
    "genel": [
        {
            "soru": "Güneş sistemindeki en büyük gezegen aşağıdakilerden hangisidir?",
            "secenekler": [
                "A) Satürn",
                "B) Jüpiter",
                "C) Neptün",
                "D) Mars",
            ],
            "cevap": "b",
        },
        {
            "soru": "Mona Lisa tablosunu çizen dünyaca ünlü İtalyan sanatçı ve deha kimdir?",
            "secenekler": [
                "A) Donatello",
                "B) Leonardo da Vinci",
                "C) Michelangelo",
                "D) Raphael",
            ],
            "cevap": "b",
        },
        {
            "soru": "Nobel Ödülleri hangi ülkede verilmektedir?",
            "secenekler": [
                "A) Almanya",
                "B) İsviçre",
                "C) İsveç",
                "D) Fransa",
            ],
            "cevap": "c",
        },
        {
            "soru": "Periyodik tablonun ilk elementi ve evrende en bol bulunan kimyasal element hangisidir?",
            "secenekler": [
                "A) Helyum",
                "B) Oksijen",
                "C) Hidrojen",
                "D) Karbon",
            ],
            "cevap": "c",
        },
        {
            "soru": "Dünyanın çevresini ilk kez dolaşan denizci kimdir?",
            "secenekler": [
                "A) Vasco da Gama",
                "B) Kristof Kolomb",
                "C) Juan Sebastián Elcano",
                "D) Amerigo Vespucci",
            ],
            "cevap": "c",
        },
    ],
    "teknoloji": [
        {
            "soru": "İnternetin temelini oluşturan ve 'Ağların Ağı' anlamına gelen küresel sistemin kısaltması nedir?",
            "secenekler": [
                "A) WWW",
                "B) HTTP",
                "C) TCP",
                "D) LAN",
            ],
            "cevap": "a",
        },
        {
            "soru": "Linux işletim sisteminin maskotu olan sevimli penguenin adı nedir?",
            "secenekler": [
                "A) Pingu",
                "B) Tux",
                "C) Linuxy",
                "D) Waddle",
            ],
            "cevap": "b",
        },
        {
            "soru": "Yapay zeka alanında sıkça kullanılan 'ChatGPT' dil modelini geliştiren şirketin adı nedir?",
            "secenekler": [
                "A) Google",
                "B) Microsoft",
                "C) OpenAI",
                "D) Apple",
            ],
            "cevap": "c",
        },
        {
            "soru": "Bilgisayarlarda veri depolamak için kullanılan ve elektrik kesildiğinde verileri silinmeyen kalıcı bellek hangisidir?",
            "secenekler": [
                "A) RAM",
                "B) Cache",
                "C) SSD / Sabit Disk",
                "D) Register",
            ],
            "cevap": "c",
        },
        {
            "soru": "İlk programlanabilir elektronik bilgisayar olarak kabul edilen ve 1945 yılında geliştirilen devasa cihazın adı nedir?",
            "secenekler": [
                "A) ENIAC",
                "B) UNIVAC",
                "C) Altair 8800",
                "D) IBM 5100",
            ],
            "cevap": "a",
        },
    ],
}

ODULLER = ["1.000 TL", "10.000 TL", "50.000 TL", "250.000 TL", "1.000.000 TL"]


async def uye_onayla_ve_karsila(member: discord.Member, test_modu: bool = False):
    guild = member.guild
    if not test_modu:
        verilecek_rol_adi = sunucu_autorol.get(guild.id, "Üye")
        rol = discord.utils.get(guild.roles, name=verilecek_rol_adi)
        if not rol:
            rol = (
                discord.utils.get(guild.roles, name="Üye")
                or discord.utils.get(guild.roles, name="uye")
            )
        if rol:
            try:
                await member.add_roles(rol, reason="Bot kontrol doğrulaması tamamlandı")
            except Exception:
                pass

    log_kanal = discord.utils.get(guild.text_channels, name="mod-log")
    if log_kanal:
        embed = discord.Embed(
            title="✅ Üye Doğrulandı ve Katıldı",
            description=(
                f"**Üye:** {member.mention} ({member.name})\n"
                f"**Toplam Üye:** {guild.member_count}"
            ),
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        try:
            await log_kanal.send(embed=embed)
        except Exception:
            pass

    channel = (
        discord.utils.get(guild.text_channels, name="hosgeldin")
        or discord.utils.get(guild.text_channels, name="giriş")
    )
    if channel and not test_modu:
        embed = discord.Embed(
            title="🎉 Sunucuya Biri Katıldı!",
            description=(
                f"Aramıza hoş geldin, {member.mention}! "
                "Güvenlik doğrulamasını geçtin ve rolün verildi. "
                f"Seninle beraber **{guild.member_count}** kişi olduk."
            ),
            color=discord.Color.gold(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        try:
            await channel.send(embed=embed)
        except Exception:
            pass


class DogrulamaButonu(discord.ui.Button):
    def __init__(self, etiket: str, dogru_mu: bool):
        super().__init__(
            label=etiket,
            style=(
                discord.ButtonStyle.primary
                if dogru_mu
                else discord.ButtonStyle.secondary
            ),
            emoji="🛡️" if dogru_mu else "🤖",
        )
        self.dogru_mu = dogru_mu

    async def callback(self, interaction: discord.Interaction):
        view: DogrulamaView = self.view
        if interaction.user.id != view.member.id:
            await interaction.response.send_message(
                "⛔ Bu doğrulama kanalı sadece ilgili kullanıcıya aittir!",
                ephemeral=True,
            )
            return

        if self.dogru_mu:
            view.tamamlandi = True
            view.stop()
            for child in view.children:
                child.disabled = True
            await interaction.response.edit_message(
                content=(
                    f"✅ **Doğrulama Başarılı!** Hoş geldin {view.member.mention}, "
                    "rolün tanımlandı. Bu kanal **3 saniye** içinde otomatik silinecek..."
                ),
                embed=None,
                view=view,
            )
            await uye_onayla_ve_karsila(view.member, test_modu=view.test_modu)
            await asyncio.sleep(3)
            aktif_dogrulama_kanallari.pop(view.member.id, None)
            try:
                await view.kanal.delete(reason="Doğrulama tamamlandı")
            except Exception:
                pass
        else:
            view.yanlis_hak -= 1
            if view.yanlis_hak <= 0:
                view.tamamlandi = True
                view.stop()
                await interaction.response.edit_message(
                    content=(
                        "❌ **3 kez yanlış kod seçtin!** "
                        "Güvenlik nedeniyle kanal kapatılıyor..."
                    ),
                    embed=None,
                    view=None,
                )
                await asyncio.sleep(2)
                aktif_dogrulama_kanallari.pop(view.member.id, None)
                try:
                    await view.kanal.delete(reason="Doğrulama başarısız")
                except Exception:
                    pass
                if not view.test_modu:
                    try:
                        await view.member.kick(
                            reason="Bot kontrol doğrulamasını geçemedi"
                        )
                    except Exception:
                        pass
            else:
                kalan_hak = view.yanlis_hak
                await interaction.response.send_message(
                    "⚠️ Yanlış kodu seçtin! Yukarıdaki **5 haneli kodu** "
                    f"kontrol edip tekrar dene. *(Kalan hak: **{kalan_hak}**)*",
                    ephemeral=True,
                )


class DogrulamaView(discord.ui.View):
    def __init__(
        self,
        member: discord.Member,
        kanal: discord.TextChannel,
        dogru_kod: str,
        test_modu: bool = False,
    ):
        super().__init__(timeout=180)
        self.member = member
        self.kanal = kanal
        self.dogru_kod = dogru_kod
        self.test_modu = test_modu
        self.yanlis_hak = 3
        self.tamamlandi = False

        sahte_kod_1 = str(random.randint(10000, 99999))
        while sahte_kod_1 == dogru_kod:
            sahte_kod_1 = str(random.randint(10000, 99999))

        sahte_kod_2 = str(random.randint(10000, 99999))
        while sahte_kod_2 in (dogru_kod, sahte_kod_1):
            sahte_kod_2 = str(random.randint(10000, 99999))

        secenekler = [
            (f"Kod: {dogru_kod}", True),
            (f"Kod: {sahte_kod_1}", False),
            (f"Kod: {sahte_kod_2}", False),
        ]
        random.shuffle(secenekler)
        for etiket, dogru_mu in secenekler:
            self.add_item(DogrulamaButonu(etiket, dogru_mu))

    async def on_timeout(self):
        if self.tamamlandi:
            return
        aktif_dogrulama_kanallari.pop(self.member.id, None)
        try:
            await self.kanal.send(
                "⏰ **Süre doldu!** Doğrulama yapılmadığı için bu kanal siliniyor..."
            )
            await asyncio.sleep(2)
            await self.kanal.delete(reason="Doğrulama süresi doldu")
        except Exception:
            pass
        if not self.test_modu:
            try:
                await self.member.kick(reason="Bot kontrol doğrulama süresi doldu")
            except Exception:
                pass


async def ozel_dogrulama_baslat(member: discord.Member, test_modu: bool = False):
    guild = member.guild
    if member.id in aktif_dogrulama_kanallari:
        eski_kanal = guild.get_channel(aktif_dogrulama_kanallari[member.id])
        if eski_kanal:
            return eski_kanal

    izinler = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        member: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=False,
            read_message_history=True,
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            manage_channels=True,
            read_message_history=True,
        ),
    }

    temiz_ad = "".join(c for c in member.name.lower() if c.isalnum())[:15] or "uye"
    try:
        kanal = await guild.create_text_channel(
            name=f"doğrulama-{temiz_ad}",
            overwrites=izinler,
            reason=f"{member.name} için özel bot kontrol kanalı",
        )
    except Exception as e:
        print(f"Doğrulama kanalı açılamadı: {e}")
        await uye_onayla_ve_karsila(member, test_modu=test_modu)
        return None

    aktif_dogrulama_kanallari[member.id] = kanal.id
    dogru_kod = str(random.randint(10000, 99999))

    embed = discord.Embed(
        title="🛡️ Güvenlik ve Bot Kontrolü",
        description=(
            f"Merhaba {member.mention}, sunucuya erişebilmek için "
            "insan olduğunu doğrulamalısın.\n\n"
            f"🔑 **Senin Doğrulama Kodun:** `{dogru_kod}`\n\n"
            "Aşağıdaki butonlardan **yukarıdaki kod ile aynı olanı** seç. "
            "Doğrulama tamamlandığında bu özel kanal otomatik silinecektir.\n"
            "*(Bu kanalı sadece sen ve bot görebilir • Süre: **3 dakika**)*"
        ),
        color=discord.Color.blurple(),
    )
    embed.set_thumbnail(url=member.display_avatar.url)

    view = DogrulamaView(
        member=member,
        kanal=kanal,
        dogru_kod=dogru_kod,
        test_modu=test_modu,
    )
    await kanal.send(content=member.mention, embed=embed, view=view)
    return kanal


def hedef_sohbet_kanali_bul(guild: discord.Guild):
    if guild.id in refleks_kanallari:
        kanal = guild.get_channel(refleks_kanallari[guild.id])
        if kanal:
            return kanal
    sohbet_kanali = next(
        (c for c in guild.text_channels if "sohbet" in tr_lower(c.name)),
        None,
    )
    if sohbet_kanali:
        return sohbet_kanali
    for kanal in guild.text_channels:
        if guild.me and kanal.permissions_for(guild.me).send_messages:
            return kanal
    return None


@bot.event
async def on_ready():
    print(f"Giriş yapıldı! Bot aktif: {bot.user} (v6.2 Kararlı)")
    try:
        aktivite = discord.CustomActivity(name="Uganda Başkanı Yardımcısı")
        await bot.change_presence(status=discord.Status.online, activity=aktivite)
    except Exception as e:
        print(f"Durum güncellenemedi: {e}")

    for dongu in (
        istatistik_guncelle,
        saatlik_soru_gonderici,
        onbes_dakika_refleks,
        otomatik_kayit_dongusu,
    ):
        if not dongu.is_running():
            dongu.start()


@tasks.loop(seconds=60)
async def otomatik_kayit_dongusu():
    veri_kaydet()


@otomatik_kayit_dongusu.before_loop
async def before_otomatik_kayit():
    await bot.wait_until_ready()


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    elif isinstance(error, commands.MissingRequiredArgument):
        eksik = error.param.name
        await ctx.send(
            f"⚠️ Eksik bilgi girdin! Kullanım için `!yardım` yaz. *(Eksik: `{eksik}`)*"
        )
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("⛔ Bu komutu kullanmak için yeterli sunucu yetkin yok!")
    elif (
        isinstance(error, (commands.BotMissingPermissions, commands.CommandInvokeError))
        and "Forbidden" in str(error)
    ):
        await ctx.send(
            "⚠️ Botun bu işlem için yetkisi yetmiyor! "
            "**Sunucu Ayarları → Roller** kısmından botun rolünü en üste alıp "
            "**Yönetici** yetkisi ver."
        )
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send("❌ Kullanıcı bulunamadı! Kişiyi `@etiket` şeklinde seçmelisin.")
    elif isinstance(error, commands.RoleNotFound):
        await ctx.send("❌ Rol bulunamadı! Rolü `@rol` şeklinde etiketlemelisin.")
    elif isinstance(error, commands.ChannelNotFound):
        await ctx.send("❌ Kanal bulunamadı! Kanalı `#kanal` şeklinde etiketlemelisin.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send(
            "⚠️ Geçersiz değer girdin (örneğin sayı yerine yazı yazmış olabilirsin)."
        )
    else:
        await ctx.send(f"⚠️ Komut çalışırken bir hata oluştu: `{error}`")


@tasks.loop(minutes=15)
async def istatistik_guncelle():
    for guild in bot.guilds:
        for channel in guild.voice_channels:
            hedef_isim = None
            if "Toplam Üye:" in channel.name:
                hedef_isim = f"📊 Toplam Üye: {guild.member_count}"
            elif "Kullanıcı:" in channel.name:
                uye_sayisi = sum(1 for m in guild.members if not m.bot)
                hedef_isim = f"👤 Kullanıcı: {uye_sayisi}"
            elif "Bot Sayısı:" in channel.name:
                bot_sayisi = sum(1 for m in guild.members if m.bot)
                hedef_isim = f"🤖 Bot Sayısı: {bot_sayisi}"

            if hedef_isim and channel.name != hedef_isim:
                try:
                    await channel.edit(name=hedef_isim)
                except Exception:
                    pass


@istatistik_guncelle.before_loop
async def before_istatistik():
    await bot.wait_until_ready()


@tasks.loop(hours=3)
async def saatlik_soru_gonderici():
    secilen = random.choice(SAATLIK_BILGI_SORULARI)
    soru_metni = secilen["soru"]
    for guild_id, kanal_id in list(soru_kanallari.items()):
        guild = bot.get_guild(guild_id)
        if guild:
            kanal = guild.get_channel(kanal_id)
            if kanal:
                aktif_sorular[kanal.id] = secilen["cevap"]
                try:
                    await kanal.send(
                        "⏰ **3 Saatte Bir Gelen Bilgi Zamanı!**\n"
                        f"🧠 {soru_metni}\n"
                        "*(Doğru cevabı yazarak övgüyü kazan!)*"
                    )
                except Exception:
                    pass


@saatlik_soru_gonderici.before_loop
async def before_saatlik_soru():
    await bot.wait_until_ready()


@tasks.loop(minutes=15)
async def onbes_dakika_refleks():
    for guild in bot.guilds:
        kanal = hedef_sohbet_kanali_bul(guild)
        if kanal and kanal.id not in refleks_oyunlari:
            rastgele_kelime = random.choice(REFLEKS_KELIMELERI)
            refleks_oyunlari[kanal.id] = {
                "baslangic": time.time(),
                "aktif": False,
                "kelime": rastgele_kelime,
            }
            try:
                await kanal.send(
                    "⚡ **15 Dakikalık Hızlı Refleks Vakti!**\n"
                    "Hazırlanın... Rastgele bir komut patlayacak!"
                )
            except Exception:
                refleks_oyunlari.pop(kanal.id, None)
                continue

            await asyncio.sleep(random.randint(3, 8))

            if kanal.id in refleks_oyunlari:
                refleks_oyunlari[kanal.id]["aktif"] = True
                refleks_oyunlari[kanal.id]["baslangic"] = time.time()
                try:
                    await kanal.send(
                        f"🚨 **ŞİMDİ YAZ!** Sohbete ilk **`{rastgele_kelime}`** yazan kazanır!"
                    )
                except Exception:
                    refleks_oyunlari.pop(kanal.id, None)


@onbes_dakika_refleks.before_loop
async def before_onbes_dakika_refleks():
    await bot.wait_until_ready()


@bot.event
async def on_member_join(member):
    if member.bot:
        return
    if member.guild.id in dogrulama_kapali_sunucular:
        await uye_onayla_ve_karsila(member, test_modu=False)
        return
    await ozel_dogrulama_baslat(member, test_modu=False)


@bot.event
async def on_member_remove(member):
    if not member.guild:
        return
    if member.id in aktif_dogrulama_kanallari:
        kanal_id = aktif_dogrulama_kanallari.pop(member.id)
        kanal = member.guild.get_channel(kanal_id)
        if kanal:
            try:
                await kanal.delete(reason="Kullanıcı doğrulamayı tamamlamadan ayrıldı")
            except Exception:
                pass
    log_kanal = discord.utils.get(member.guild.text_channels, name="mod-log")
    if not log_kanal:
        return
    try:
        async for entry in member.guild.audit_logs(
            limit=1,
            action=discord.AuditLogAction.kick,
        ):
            if entry.target and entry.target.id == member.id:
                sebep = entry.reason or "Belirtilmedi"
                embed = discord.Embed(
                    title="👢 Üye Kicklendi (Atıldı)",
                    description=(
                        f"**Atılan:** {member.mention} ({member.name})\n"
                        f"**Atan Yetkili:** {entry.user.mention}\n"
                        f"**Sebep:** {sebep}"
                    ),
                    color=discord.Color.orange(),
                )
                await log_kanal.send(embed=embed)
                return
    except Exception:
        pass
    embed = discord.Embed(
        title="📤 Sunucudan Ayrıldı",
        description=f"**Üye:** {member.mention} ({member.name})",
        color=discord.Color.dark_gray(),
    )
    try:
        await log_kanal.send(embed=embed)
    except Exception:
        pass


@bot.event
async def on_member_ban(guild, user):
    log_kanal = discord.utils.get(guild.text_channels, name="mod-log")
    if log_kanal:
        try:
            async for entry in guild.audit_logs(
                limit=1,
                action=discord.AuditLogAction.ban,
            ):
                if entry.target and entry.target.id == user.id:
                    sebep = entry.reason or "Belirtilmedi"
                    embed = discord.Embed(
                        title="🔨 Üye Banlandı (Yasaklandı)",
                        description=(
                            f"**Yasaklanan:** {user.mention} ({user.name})\n"
                            f"**Yasaklayan Yetkili:** {entry.user.mention}\n"
                            f"**Sebep:** {sebep}"
                        ),
                        color=discord.Color.dark_red(),
                    )
                    await log_kanal.send(embed=embed)
                    return
        except Exception:
            pass


@bot.event
async def on_member_unban(guild, user):
    log_kanal = discord.utils.get(guild.text_channels, name="mod-log")
    if log_kanal:
        embed = discord.Embed(
            title="🔓 Üye Banı Kaldırıldı",
            description=f"**Affedilen Üye:** {user.mention} ({user.name})",
            color=discord.Color.blue(),
        )
        try:
            await log_kanal.send(embed=embed)
        except Exception:
            pass


@bot.event
async def on_message_delete(message):
    if message.author.bot or not message.guild:
        return
    log_kanal = discord.utils.get(message.guild.text_channels, name="mod-log")
    if log_kanal:
        icerik = message.content or "İçerik yok/Medya"
        embed = discord.Embed(
            title="🗑️ Mesaj Silindi",
            description=(
                f"**Kanal:** {message.channel.mention}\n"
                f"**Yazan:** {message.author.mention}\n"
                f"**İçerik:** `{icerik}`"
            ),
            color=discord.Color.red(),
        )
        embed.set_footer(text=f"Kullanıcı ID: {message.author.id}")
        try:
            await log_kanal.send(embed=embed)
        except Exception:
            pass


@bot.event
async def on_message_edit(before, after):
    if before.author.bot or not before.guild or before.content == after.content:
        return
    log_kanal = discord.utils.get(before.guild.text_channels, name="mod-log")
    if log_kanal:
        embed = discord.Embed(
            title="✏️ Mesaj Düzenlendi",
            description=(
                f"**Kanal:** {before.channel.mention}\n"
                f"**Yazan:** {before.author.mention}\n"
                f"**Eski Hali:** `{before.content}`\n"
                f"**Yeni Hali:** `{after.content}`"
            ),
            color=discord.Color.gold(),
        )
        try:
            await log_kanal.send(embed=embed)
        except Exception:
            pass


@bot.event
async def on_member_update(before, after):
    log_kanal = discord.utils.get(before.guild.text_channels, name="mod-log")
    if not log_kanal:
        return
    if before.nick != after.nick:
        eski_isim = before.nick or before.name
        yeni_isim = after.nick or after.name
        embed = discord.Embed(
            title="✍️ Kullanıcı Adı (Nick) Değişti",
            description=(
                f"**Üye:** {after.mention}\n"
                f"**Eski İsim:** `{eski_isim}`\n"
                f"**Yeni İsim:** `{yeni_isim}`"
            ),
            color=discord.Color.blue(),
        )
        try:
            await log_kanal.send(embed=embed)
        except Exception:
            pass
    if before.roles != after.roles:
        eklenen = [r for r in after.roles if r not in before.roles]
        silinen = [r for r in before.roles if r not in after.roles]
        if eklenen or silinen:
            islem_yapan = "Bilinmiyor / Bot"
            await asyncio.sleep(0.5)
            try:
                async for entry in before.guild.audit_logs(
                    limit=1,
                    action=discord.AuditLogAction.member_role_update,
                ):
                    if entry.target and entry.target.id == after.id:
                        islem_yapan = entry.user.mention
                        break
            except Exception:
                pass
            desc = (
                f"**Üye:** {after.mention}\n"
                f"**İşlemi Yapan Yetkili:** {islem_yapan}\n"
            )
            if eklenen:
                eklenen_str = ", ".join(r.name for r in eklenen)
                desc += f"➕ **Eklenen Rol(ler):** {eklenen_str}\n"
            if silinen:
                silinen_str = ", ".join(r.name for r in silinen)
                desc += f"➖ **Alınan Rol(ler):** {silinen_str}\n"
            embed = discord.Embed(
                title="🏷️ Rol Güncellendi",
                description=desc,
                color=discord.Color.purple(),
            )
            try:
                await log_kanal.send(embed=embed)
            except Exception:
                pass


@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return
    log_kanal = discord.utils.get(member.guild.text_channels, name="mod-log")
    if log_kanal:
        try:
            if before.channel is not None and after.channel is None:
                durum_mesaji = (
                    f"🔇 **{member.mention}** adlı kullanıcı "
                    f"**{before.channel.name}** ses kanalından ayrıldı."
                )
                await asyncio.sleep(0.5)
                try:
                    async for entry in member.guild.audit_logs(
                        limit=1,
                        action=discord.AuditLogAction.member_move,
                    ):
                        if entry.target and entry.target.id == member.id:
                            durum_mesaji = (
                                f"🔌 **{member.mention}**, **{entry.user.mention}** "
                                f"tarafından **{before.channel.name}** kanalından "
                                "atıldı/bağlantısı kesildi!"
                            )
                            break
                except Exception:
                    pass
                await log_kanal.send(
                    embed=discord.Embed(
                        title="🔌 Ses Bağlantısı Kesildi",
                        description=durum_mesaji,
                        color=discord.Color.purple(),
                    )
                )
            elif before.channel is None and after.channel is not None:
                await log_kanal.send(
                    embed=discord.Embed(
                        title="🔊 Ses Kanalına Girdi",
                        description=(
                            f"{member.mention} kullanıcısı "
                            f"**{after.channel.name}** kanalına katıldı."
                        ),
                        color=discord.Color.blue(),
                    )
                )
            elif (
                before.channel != after.channel
                and before.channel is not None
                and after.channel is not None
            ):
                await log_kanal.send(
                    embed=discord.Embed(
                        title="🔀 Ses Kanalı Değiştirdi",
                        description=(
                            f"{member.mention} kullanıcısı "
                            f"**{before.channel.name}** kanalından "
                            f"**{after.channel.name}** kanalına geçiş yaptı."
                        ),
                        color=discord.Color.gold(),
                    )
                )
        except Exception:
            pass

    if before.channel and (
        "in Odası" in before.channel.name or "Among Us Odası" in before.channel.name
    ):
        if len(before.channel.members) == 0:
            kilitli_odalilar.discard(before.channel.id)
            try:
                await before.channel.delete()
            except Exception:
                pass

    if after.channel and after.channel.name == "➕ Oda Oluştur":
        try:
            yeni_kanal = await member.guild.create_voice_channel(
                f"🔊 | {member.name}'in Odası",
                category=after.channel.category,
            )
            await member.move_to(yeni_kanal)
        except Exception:
            pass

    if after.channel and after.channel.name == "➕ Among Us Odası":
        try:
            yeni_kanal = await member.guild.create_voice_channel(
                f"🚀 | {member.name}'in Among Us Odası",
                category=after.channel.category,
                user_limit=12,
            )
            await member.move_to(yeni_kanal)
        except Exception:
            pass

    simdiki_zaman = time.time()
    if before.channel is None and after.channel is not None:
        if not after.self_mute and not after.self_deaf:
            ses_takip[member.id] = simdiki_zaman
    elif before.channel is not None and after.channel is None:
        if member.id in ses_takip:
            dakika = int((simdiki_zaman - ses_takip.pop(member.id)) // 60)
            if dakika > 0:
                puan = dakika * random.randint(10, 20)
                ses_xp[member.id] = ses_xp.get(member.id, 0) + puan
                veri_isaretle()


@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    eski_oyunlari_temizle(message.channel.id)
    mesaj_metni = tr_lower(message.content.strip())

    if message.channel.id in refleks_oyunlari:
        oyun = refleks_oyunlari[message.channel.id]
        if oyun["aktif"] and mesaj_metni == oyun["kelime"]:
            gecen_sure = round(time.time() - oyun["baslangic"], 2)
            del refleks_oyunlari[message.channel.id]
            espri = random.choice(ESPRILER)
            await message.channel.send(
                f"🏆 **Tebrikler {message.author.mention}!** Şimşek gibi çakarak "
                f"**{gecen_sure} saniyede** doğru kelimeyi yazdın ve kazandın!\n\n"
                f"🎁 **Ödülün (Günün Esprisi):** {espri}"
            )
            return

    if message.channel.id in hizli_yaz_oyunlari:
        oyun = hizli_yaz_oyunlari[message.channel.id]
        hedef_cumle = oyun["cumle"]
        if mesaj_metni == "iptal":
            del hizli_yaz_oyunlari[message.channel.id]
            await message.channel.send("🛑 Hızlı yazma yarışması iptal edildi.")
            return
        if mesaj_metni == hedef_cumle:
            del hizli_yaz_oyunlari[message.channel.id]
            await message.channel.send(
                f"🏆 Tebrikler {message.author.mention}! "
                "Cümleyi en hızlı ve hatasız yazarak yarışı kazandın! "
                "**Çok akıllısın maşallah!** 👑✨"
            )
            return

    if message.channel.id in milyoner_oyunlari:
        oyun = milyoner_oyunlari[message.channel.id]
        if message.author.id == oyun["oyuncu_id"] and mesaj_metni == "iptal":
            del milyoner_oyunlari[message.channel.id]
            await message.channel.send("🛑 Milyoner yarışması iptal edildi.")
            return
        if mesaj_metni in ("a", "b", "c", "d") and message.author.id == oyun["oyuncu_id"]:
            oyun["baslangic"] = time.time()
            aktif_soru = oyun["sorular"][oyun["tur"]]
            if mesaj_metni == aktif_soru["cevap"]:
                oyun["tur"] += 1
                if oyun["tur"] >= 5:
                    del milyoner_oyunlari[message.channel.id]
                    await message.channel.send(
                        f"🏆 İNANILMAZ! {message.author.mention} tüm soruları doğru bildi ve "
                        "**1.000.000 TL** Büyük Ödülü kazandı! "
                        "**Çok akıllısın maşallah!** 👑✨"
                    )
                else:
                    sonraki_soru = oyun["sorular"][oyun["tur"]]
                    secenekler_metni = "\n".join(sonraki_soru["secenekler"])
                    soru_no = oyun["tur"] + 1
                    odul_metni = ODULLER[oyun["tur"]]
                    soru_metni = sonraki_soru["soru"]
                    embed = discord.Embed(
                        title=f"💰 Milyoner Yarışması | Soru {soru_no} / 5",
                        description=(
                            f"✅ **Doğru bildin!** Sıradaki Ödül: **{odul_metni}**\n\n"
                            f"**Soru:** {soru_metni}\n\n"
                            f"{secenekler_metni}\n\n"
                            "*Cevap vermek için harf yaz (A, B, C, D) | Çıkmak için: `iptal`*"
                        ),
                        color=discord.Color.gold(),
                    )
                    await message.channel.send(embed=embed)
            else:
                dogru_cevap = aktif_soru["cevap"].upper()
                del milyoner_oyunlari[message.channel.id]
                await message.channel.send(
                    "❌ Yanlış cevap! Yarışmadan elendin. "
                    f"Doğru cevap: **{dogru_cevap}** şıkkıydı."
                )
            return

    if message.channel.id in adam_asmaca_oyunlari:
        oyun = adam_asmaca_oyunlari[message.channel.id]
        if mesaj_metni == "iptal":
            kelime_ust = oyun["kelime"].upper()
            del adam_asmaca_oyunlari[message.channel.id]
            await message.channel.send(
                f"🛑 Adam Asmaca iptal edildi. Kelime: **{kelime_ust}**"
            )
            return
        if mesaj_metni == oyun["kelime"]:
            kelime_ust = oyun["kelime"].upper()
            del adam_asmaca_oyunlari[message.channel.id]
            await message.channel.send(
                f"🎉 Tebrikler {message.author.mention}! Kelimeyi tek seferde bildin: "
                f"**{kelime_ust}**. **Çok akıllısın maşallah!** 👑"
            )
            return
        if len(mesaj_metni) == 1 and mesaj_metni.isalpha():
            oyun["baslangic"] = time.time()
            harf = mesaj_metni
            if harf in oyun["tahminler"]:
                await message.channel.send(
                    "⚠️ Bu harfi zaten söyledin!",
                    delete_after=4,
                )
            elif harf in oyun["kelime"]:
                oyun["tahminler"].append(harf)
                gizli_goruntu = " ".join(
                    h if h in oyun["tahminler"] or h == " " else "_"
                    for h in oyun["kelime"]
                )
                if "_" not in gizli_goruntu:
                    kelime_ust = oyun["kelime"].upper()
                    del adam_asmaca_oyunlari[message.channel.id]
                    await message.channel.send(
                        f"🎉 Tebrikler {message.author.mention}! Kelimeyi bildin: "
                        f"**{kelime_ust}**. **Çok akıllısın maşallah!** 👑"
                    )
                else:
                    soylenenler = ", ".join(oyun["tahminler"])
                    await message.channel.send(
                        f"✅ Doğru harf! Durum: `{gizli_goruntu}`\n"
                        f"Söylenenler: {soylenenler}"
                    )
            else:
                oyun["tahminler"].append(harf)
                oyun["can"] -= 1
                if oyun["can"] <= 0:
                    kelime_ust = oyun["kelime"].upper()
                    del adam_asmaca_oyunlari[message.channel.id]
                    await message.channel.send(
                        f"💀 Oyunu kaybettin! Doğru kelime: **{kelime_ust}**"
                    )
                else:
                    gizli_goruntu = " ".join(
                        h if h in oyun["tahminler"] or h == " " else "_"
                        for h in oyun["kelime"]
                    )
                    kalan_can = oyun["can"]
                    await message.channel.send(
                        f"❌ Yanlış harf! Kalan Can: **{kalan_can}** ❤️\n"
                        f"Durum: `{gizli_goruntu}`"
                    )

    if message.channel.id in aktif_sorular:
        if aktif_sorular[message.channel.id] in mesaj_metni:
            del aktif_sorular[message.channel.id]
            await message.channel.send(
                f"🎉 Helal olsun {message.author.mention}, doğru bildin! "
                "**Çok akıllısın maşallah!** 👑"
            )

    if mesaj_metni in OTO_CEVAPLAR:
        await message.channel.send(OTO_CEVAPLAR[mesaj_metni])

    if message.mentions:
        for user in message.mentions:
            if user.id in afk_kullanicilar:
                sebep = afk_kullanicilar[user.id]
                await message.channel.send(
                    f"💤 **{user.name}** şu an uzakta (AFK). Sebep: *{sebep}*"
                )

    if message.author.id in afk_kullanicilar and not mesaj_metni.startswith("!afk"):
        del afk_kullanicilar[message.author.id]
        try:
            await message.channel.send(
                f"👋 Hoş geldin {message.author.mention}, AFK modundan çıktın!",
                delete_after=5,
            )
        except Exception:
            pass

    if message.channel.id in aktif_tahminler:
        oyun = aktif_tahminler[message.channel.id]
        if mesaj_metni == "iptal":
            gizli_sayi = aktif_tahminler.pop(message.channel.id)["sayi"]
            await message.channel.send(
                f"🛑 Sayı tahmin oyunu iptal edildi. Tutulan sayı **{gizli_sayi}** idi."
            )
            return
        try:
            tahmin_sayi = int(message.content.strip())
            gizli_sayi = oyun["sayi"]
            if tahmin_sayi == gizli_sayi:
                del aktif_tahminler[message.channel.id]
                await message.channel.send(
                    f"🎉 Helal olsun {message.author.mention}, doğru tahmin ettin! "
                    f"Sayı **{gizli_sayi}** idi. 🏆"
                )
            elif tahmin_sayi < gizli_sayi:
                await message.add_reaction("⬆️")
            else:
                await message.add_reaction("⬇️")
        except ValueError:
            pass

    for kelime in YASAKLI_KELIMELER:
        if kelime in mesaj_metni:
            try:
                await message.delete()
                await message.channel.send(
                    f"⚠️ {message.author.mention}, bu sunucuda küfür ve hakaretlere izin verilmiyor!",
                    delete_after=5,
                )
                return
            except Exception:
                pass

    user_xp[message.author.id] = user_xp.get(message.author.id, 0) + random.randint(5, 15)
    veri_isaretle()

    await bot.process_commands(message)


@bot.command(name="not")
async def not_ekle(ctx, *, icerik: str = None):
    if not icerik or not icerik.strip():
        await ctx.send("⚠️ Kullanım: `!not <not metni>`")
        return
    temiz_icerik = icerik.strip()[:300]
    anahtar = f"{ctx.guild.id}:{ctx.author.id}"
    notlar = not_veritabani.setdefault(anahtar, [])
    if len(notlar) >= 20:
        await ctx.send(
            "⚠️ En fazla **20** not kaydedebilirsin. "
            "Yeni not eklemek için `!not-sil <no>` kullan."
        )
        return
    notlar.append(temiz_icerik)
    veri_kaydet(zorla=True)
    not_no = len(notlar)
    await ctx.send(f"📝 Not kaydedildi (**#{not_no}**): *{temiz_icerik}*")


@bot.command(name="notlar")
async def not_listele(ctx):
    anahtar = f"{ctx.guild.id}:{ctx.author.id}"
    notlar = not_veritabani.get(anahtar, [])
    if not notlar:
        await ctx.send(
            "ℹ️ Kayıtlı notun bulunmuyor. Eklemek için: `!not <not metni>`"
        )
        return
    satirlar = [f"**{i + 1}.** {n}" for i, n in enumerate(notlar)]
    embed = discord.Embed(
        title=f"📓 {ctx.author.display_name} — Not Defteri",
        description="\n".join(satirlar),
        color=discord.Color.blurple(),
    )
    embed.set_footer(text="Silmek için: !not-sil <numara>")
    await ctx.send(embed=embed)


@bot.command(name="not-sil", aliases=["notsil"])
async def not_sil(ctx, sira: int = None):
    anahtar = f"{ctx.guild.id}:{ctx.author.id}"
    notlar = not_veritabani.get(anahtar, [])
    if not notlar:
        await ctx.send("ℹ️ Silinecek kayıtlı notun bulunmuyor.")
        return
    if sira is None or sira < 1 or sira > len(notlar):
        toplam = len(notlar)
        await ctx.send(f"⚠️ Geçerli bir not numarası girin (1 - {toplam}).")
        return
    silinen = notlar.pop(sira - 1)
    veri_kaydet(zorla=True)
    await ctx.send(f"🗑️ Not silindi: *{silinen}*")


@bot.command(name="temizlik-raporu", aliases=["temizlikraporu", "saglik", "sağlık"])
@commands.has_permissions(manage_guild=True)
async def temizlik_raporu(ctx):
    g = ctx.guild
    bot_sayisi = sum(1 for m in g.members if m.bot)
    uye_sayisi = max(0, g.member_count - bot_sayisi)
    aktif_ses_uyesi = sum(
        1 for vc in g.voice_channels for m in vc.members if not m.bot
    )
    refleks_durum = "Aktif" if onbes_dakika_refleks.is_running() else "Kapalı"
    hatirlatici_sayisi = len(aktif_hatirlaticilar)
    afk_sayisi = len(afk_kullanicilar)
    embed = discord.Embed(
        title=f"🩺 {g.name} — Sunucu Sağlık Raporu",
        color=discord.Color.green(),
    )
    embed.add_field(
        name="👥 Üye Dağılımı",
        value=(
            f"Toplam: **{g.member_count}** | "
            f"Üye: **{uye_sayisi}** | Bot: **{bot_sayisi}**"
        ),
        inline=False,
    )
    embed.add_field(
        name="🗂️ Kanal & Ses Durumu",
        value=(
            f"Kategori: **{len(g.categories)}** | "
            f"Metin: **{len(g.text_channels)}** | "
            f"Ses: **{len(g.voice_channels)}** "
            f"(Seste aktif üye: **{aktif_ses_uyesi}**)"
        ),
        inline=False,
    )
    embed.add_field(
        name="⚙️ Bot Bellek & Görevler",
        value=(
            f"Aktif Hatırlatıcı: **{hatirlatici_sayisi}** | "
            f"AFK Üye: **{afk_sayisi}** | "
            f"15dk Refleks: **{refleks_durum}**"
        ),
        inline=False,
    )
    await ctx.send(embed=embed)


@bot.command(name="hatırlat", aliases=["hatirlat"])
async def hatirlat(ctx, sure: int, *, mesaj: str):
    if sure < 1 or sure > 86400:
        await ctx.send(
            "⚠️ Süre **1** ile **86400** saniye (24 saat) arasında olmalıdır! "
            "Örnek: `!hatırlat 60 Duyuru at`"
        )
        return

    hatirlatici_id = f"{ctx.author.id}_{int(time.time() * 1000)}"
    aktif_hatirlaticilar[hatirlatici_id] = {
        "kullanici_id": ctx.author.id,
        "kanal_id": ctx.channel.id,
        "mesaj": mesaj,
    }
    await ctx.send(
        f"⏰ Tamam {ctx.author.mention}, **{sure} saniye** sonra seni "
        f"şu notla hatırlatacağım: *{mesaj}*"
    )

    async def zamanlayici():
        try:
            await asyncio.sleep(sure)
            kanal = bot.get_channel(ctx.channel.id)
            if kanal:
                await kanal.send(
                    f"🔔 Hatırlatma {ctx.author.mention}: **{mesaj}**"
                )
        finally:
            aktif_hatirlaticilar.pop(hatirlatici_id, None)

    asyncio.create_task(zamanlayici())


@bot.command(name="refleks")
async def refleks(ctx):
    if ctx.channel.id in refleks_oyunlari:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir refleks yarışı var!")
        return
    rastgele_kelime = random.choice(REFLEKS_KELIMELERI)
    refleks_oyunlari[ctx.channel.id] = {
        "baslangic": time.time(),
        "aktif": False,
        "kelime": rastgele_kelime,
    }
    await ctx.send(
        "⚡ **Refleks Oyunu Başladı!** Dikkatli ol, birazdan komut patlayacak..."
    )
    await asyncio.sleep(random.randint(3, 7))
    if ctx.channel.id in refleks_oyunlari:
        refleks_oyunlari[ctx.channel.id]["aktif"] = True
        refleks_oyunlari[ctx.channel.id]["baslangic"] = time.time()
        await ctx.send(
            f"🚨 **ŞİMDİ YAZ!** Sohbete ilk **`{rastgele_kelime}`** yazan kazanır!"
        )


@bot.command(name="milyoner")
async def milyoner(ctx, kategori: str = None):
    eski_oyunlari_temizle(ctx.channel.id)
    if ctx.channel.id in milyoner_oyunlari:
        await ctx.send(
            "⚠️ Bu kanalda zaten devam eden bir Milyoner yarışması var! "
            "Bitirmek için `iptal` yaz."
        )
        return
    kategori = tr_lower(kategori) if kategori else None
    tum_kategoriler = list(MILYONER_VERITABANI.keys())
    if kategori and kategori in tum_kategoriler:
        secilen_kat = kategori
    else:
        secilen_kat = random.choice(tum_kategoriler)
    kategori_sorulari = MILYONER_VERITABANI[secilen_kat]
    secilen_tur_sorulari = random.sample(
        kategori_sorulari,
        min(5, len(kategori_sorulari)),
    )
    milyoner_oyunlari[ctx.channel.id] = {
        "oyuncu_id": ctx.author.id,
        "sorular": secilen_tur_sorulari,
        "tur": 0,
        "baslangic": time.time(),
    }
    ilk_soru = secilen_tur_sorulari[0]
    secenekler_metni = "\n".join(ilk_soru["secenekler"])
    ilk_odul = ODULLER[0]
    ilk_soru_metni = ilk_soru["soru"]
    kat_ust = secilen_kat.upper()
    embed = discord.Embed(
        title=f"💰 Kim Milyoner Olmak İster? ({kat_ust})",
        description=(
            f"🎯 Yarışmacı: {ctx.author.mention}\n"
            f"1. Soru Ödülü: **{ilk_odul}**\n\n"
            f"**Soru:** {ilk_soru_metni}\n\n"
            f"{secenekler_metni}\n\n"
            "*Cevap için harf yaz (A, B, C, D) | Çıkmak için: `iptal`*"
        ),
        color=discord.Color.gold(),
    )
    await ctx.send(embed=embed)


@bot.command(name="adam-asmaca", aliases=["adamasmaca"])
async def adam_asmaca(ctx, kategori: str = None):
    eski_oyunlari_temizle(ctx.channel.id)
    if ctx.channel.id in adam_asmaca_oyunlari:
        await ctx.send(
            "⚠️ Bu kanalda zaten devam eden bir Adam Asmaca oyunu var! "
            "İptal için `iptal` yaz."
        )
        return
    kategori = tr_lower(kategori) if kategori else None
    if kategori and kategori in ASMACA_KATEGORILERI:
        secilen_kelime = random.choice(ASMACA_KATEGORILERI[kategori])
        kategori_adi = kategori.upper()
    else:
        rastgele_kat = random.choice(list(ASMACA_KATEGORILERI.keys()))
        secilen_kelime = random.choice(ASMACA_KATEGORILERI[rastgele_kat])
        kategori_adi = rastgele_kat.upper()
    adam_asmaca_oyunlari[ctx.channel.id] = {
        "kelime": secilen_kelime,
        "tahminler": [],
        "can": 6,
        "baslangic": time.time(),
    }
    gizli_goruntu = " ".join("_" if h != " " else "  " for h in secilen_kelime)
    embed = discord.Embed(
        title=f"🎮 Adam Asmaca Başladı! ({kategori_adi})",
        description=(
            "Kelimeyi bulmak için tek harf veya kelimenin tamamını yaz!\n\n"
            f"**Kelime:** `{gizli_goruntu}`\n"
            "❤️ **Kalan Can:** 6\n"
            "*(İptal etmek için `iptal` yaz)*"
        ),
        color=discord.Color.blue(),
    )
    await ctx.send(embed=embed)


@bot.command(name="hizli-yaz", aliases=["hızlı-yaz", "hizliyaz", "hızlıyaz"])
async def hizli_yaz(ctx):
    eski_oyunlari_temizle(ctx.channel.id)
    if ctx.channel.id in hizli_yaz_oyunlari:
        await ctx.send(
            "⚠️ Bu kanalda zaten devam eden bir Hızlı Yazma yarışması var! "
            "İptal için `iptal` yaz."
        )
        return
    secilen_cumle = random.choice(HIZLI_YAZ_METINLERI)
    hizli_yaz_oyunlari[ctx.channel.id] = {
        "cumle": secilen_cumle,
        "baslangic": time.time(),
    }
    embed = discord.Embed(
        title="⚡ Hızlı Yazma Yarışması Başladı!",
        description=(
            "Aşağıdaki cümleyi **en hızlı ve hatasız şekilde** yazan kazanır!\n\n"
            f"> `{secilen_cumle}`"
        ),
        color=discord.Color.blurple(),
    )
    await ctx.send(embed=embed)


@bot.command(name="oyun-iptal", aliases=["oyuniptal"])
async def oyun_iptal(ctx):
    cid = ctx.channel.id
    iptal_edilen = []
    for ad, sozluk in (
        ("Refleks", refleks_oyunlari),
        ("Milyoner", milyoner_oyunlari),
        ("Adam Asmaca", adam_asmaca_oyunlari),
        ("Hızlı Yazma", hizli_yaz_oyunlari),
        ("Sayı Tahmin", aktif_tahminler),
    ):
        if cid in sozluk:
            del sozluk[cid]
            iptal_edilen.append(ad)
    if iptal_edilen:
        kapatilanlar = ", ".join(iptal_edilen)
        await ctx.send(f"🛑 Bu kanaldaki aktif oyun(lar) kapatıldı: **{kapatilanlar}**")
    else:
        await ctx.send("ℹ️ Bu kanalda şu an aktif bir oyun bulunmuyor.")


@bot.command(name="satranç", aliases=["satranc"])
async def satranc(ctx):
    embed = discord.Embed(
        title="♟️ Çevrimiçi Satranç Masası",
        description="Arkadaşlarınla anında satranç oynamak için aşağıdaki butona tıkla!",
        color=discord.Color.dark_theme(),
    )
    view = discord.ui.View()
    view.add_item(
        discord.ui.Button(
            label="♟️ Satranç Oyna (Lichess)",
            url="https://lichess.org/",
            style=discord.ButtonStyle.link,
        )
    )
    await ctx.send(embed=embed, view=view)


@bot.command(name="gartic")
async def gartic(ctx):
    embed = discord.Embed(
        title="🎨 Gartic Phone Odası",
        description="Arkadaşlarınla eğlenceli çizim oynamak için hemen özel oda kur!",
        color=discord.Color.orange(),
    )
    view = discord.ui.View()
    view.add_item(
        discord.ui.Button(
            label="🎨 Gartic Phone Odası Kur",
            url="https://garticphone.com/tr",
            style=discord.ButtonStyle.link,
        )
    )
    await ctx.send(embed=embed, view=view)


@bot.command(name="tahmin")
async def tahmin(ctx):
    eski_oyunlari_temizle(ctx.channel.id)
    if ctx.channel.id in aktif_tahminler:
        await ctx.send(
            "⚠️ Bu kanalda zaten devam eden bir sayı tahmin oyunu var! "
            "(1-100 arası sayı yaz veya `iptal` de)"
        )
        return
    aktif_tahminler[ctx.channel.id] = {
        "sayi": random.randint(1, 100),
        "baslangic": time.time(),
    }
    await ctx.send("🎮 Sayı tahmin oyunu başladı (1-100)! Sohbete sayı yazarak tahmin et.")


@bot.command(name="zar")
async def zar(ctx):
    sonuc = random.randint(1, 6)
    await ctx.send(f"🎲 Zar: **{sonuc}**")


@bot.command(name="yazıtura", aliases=["yazitura", "yazı-tura", "yazi-tura"])
async def yazitura(ctx):
    sonuc = random.choice(["Yazı", "Tura"])
    await ctx.send(f"🪙 Sonuç: **{sonuc}**")


@bot.command(name="durum", aliases=["aktif"])
async def durum(ctx):
    eski_oyunlari_temizle(ctx.channel.id)
    guild = ctx.guild

    ses_satirlari = []
    for vc in guild.voice_channels:
        uyeler = [m.display_name for m in vc.members if not m.bot]
        if uyeler:
            uyeler_str = ", ".join(uyeler[:8])
            ses_satirlari.append(f"🔊 **{vc.name}** ({len(uyeler)}): {uyeler_str}")
    ses_metni = (
        "\n".join(ses_satirlari)
        if ses_satirlari
        else "Şu an ses kanallarında kimse yok."
    )

    aktif_oyunlar = []
    for ad, sozluk in (
        ("Refleks", refleks_oyunlari),
        ("Milyoner", milyoner_oyunlari),
        ("Adam Asmaca", adam_asmaca_oyunlari),
        ("Hızlı Yazma", hizli_yaz_oyunlari),
        ("Sayı Tahmin", aktif_tahminler),
    ):
        if ctx.channel.id in sozluk:
            aktif_oyunlar.append(ad)
    oyun_metni = (
        ", ".join(aktif_oyunlar)
        if aktif_oyunlar
        else "Bu kanalda aktif oyun yok."
    )

    dogrulama_durumu = (
        "Kapalı" if guild.id in dogrulama_kapali_sunucular else "Aktif"
    )
    embed = discord.Embed(
        title=f"📡 {guild.name} — Canlı Durum",
        color=discord.Color.teal(),
    )
    embed.add_field(name="🎙️ Aktif Ses Odaları", value=ses_metni, inline=False)
    embed.add_field(name="🎮 Kanal Oyun Durumu", value=oyun_metni, inline=False)
    embed.add_field(
        name="🛡️ Sunucu Özet",
        value=f"Üye: **{guild.member_count}** | Bot Kontrol: **{dogrulama_durumu}**",
        inline=False,
    )
    await ctx.send(embed=embed)


@bot.command(name="seviye")
async def seviye(ctx, member: discord.Member = None):
    member = member or ctx.author
    xp = user_xp.get(member.id, 0)
    seviye_no = xp // 100
    await ctx.send(
        embed=discord.Embed(
            title=f"⭐ {member.name} Seviye",
            description=f"XP: **{xp}** (Seviye: **{seviye_no}**)",
            color=discord.Color.orange(),
        )
    )


@bot.command(name="ses-seviye", aliases=["sesseviye"])
async def ses_seviye(ctx, member: discord.Member = None):
    member = member or ctx.author
    puan = ses_xp.get(member.id, 0)
    await ctx.send(
        embed=discord.Embed(
            title=f"🔊 {member.name} - Ses Puanı",
            description=f"**{puan}** Puan",
            color=discord.Color.blue(),
        )
    )


@bot.command(name="sıralama", aliases=["siralama", "liderlik", "top"])
async def siralama(ctx):
    sirali_xp = sorted(user_xp.items(), key=lambda x: x[1], reverse=True)[:10]
    sirali_ses = sorted(ses_xp.items(), key=lambda x: x[1], reverse=True)[:5]

    mesaj_satirlari = [
        f"**{i + 1}.** <@{uid}> — `{xp} XP` (Seviye {xp // 100})"
        for i, (uid, xp) in enumerate(sirali_xp)
    ]
    mesaj_metni = "\n".join(mesaj_satirlari) or "Henüz mesaj XP verisi yok."

    ses_satirlari = [
        f"**{i + 1}.** <@{uid}> — `{puan} Puan`"
        for i, (uid, puan) in enumerate(sirali_ses)
    ]
    ses_metni = "\n".join(ses_satirlari) or "Henüz ses puanı verisi yok."

    embed = discord.Embed(
        title="🏆 Sunucu Liderlik Tablosu",
        color=discord.Color.gold(),
    )
    embed.add_field(
        name="💬 En Aktif Yazışanlar (İlk 10)",
        value=mesaj_metni,
        inline=False,
    )
    embed.add_field(
        name="🔊 En Aktif Ses Kullanıcıları (İlk 5)",
        value=ses_metni,
        inline=False,
    )
    await ctx.send(embed=embed)


@bot.command(name="afk")
async def afk(ctx, *, sebep: str = "Belirtilmedi"):
    afk_kullanicilar[ctx.author.id] = sebep
    await ctx.send(f"💤 {ctx.author.mention} AFK moduna geçti. Sebep: *{sebep}*")


@bot.command(name="profil")
async def profil(ctx, member: discord.Member = None):
    member = member or ctx.author
    katilim = member.joined_at.strftime("%d/%m/%Y") if member.joined_at else "Bilinmiyor"
    xp = user_xp.get(member.id, 0)
    seviye_no = xp // 100
    s_puan = ses_xp.get(member.id, 0)
    embed = discord.Embed(
        title=f"👤 {member.name}",
        description=(
            f"**Katılım:** {katilim}\n"
            f"**Mesaj XP:** {xp} (Seviye {seviye_no})\n"
            f"**Ses Puanı:** {s_puan}"
        ),
        color=discord.Color.blue(),
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    await ctx.send(embed=embed)


@bot.command(name="kullanıcı-bilgi", aliases=["kullanici-bilgi", "kb"])
async def kullanici_bilgi(ctx, member: discord.Member = None):
    member = member or ctx.author
    katilim = member.joined_at.strftime("%d/%m/%Y") if member.joined_at else "Bilinmiyor"
    hesap_kurulus = member.created_at.strftime("%d/%m/%Y")
    embed = discord.Embed(
        title=f"🔍 {member.name}",
        description=(
            f"**ID:** `{member.id}`\n"
            f"**Hesap Kuruluş:** {hesap_kurulus}\n"
            f"**Sunucuya Katılım:** {katilim}"
        ),
        color=discord.Color.dark_blue(),
    )
    await ctx.send(embed=embed)


@bot.command(name="sunucu-bilgi", aliases=["sunucubilgi", "sb"])
async def sunucu_bilgi(ctx):
    g = ctx.guild
    sahip = g.owner.mention if g.owner else "Bilinmiyor"
    metin_sayisi = len(g.text_channels)
    ses_sayisi = len(g.voice_channels)
    await ctx.send(
        embed=discord.Embed(
            title=f"📊 {g.name}",
            description=(
                f"**Sahip:** {sahip}\n"
                f"**Toplam Üye:** {g.member_count}\n"
                f"**Metin Kanalı:** {metin_sayisi}\n"
                f"**Ses Kanalı:** {ses_sayisi}"
            ),
            color=discord.Color.purple(),
        )
    )


@bot.command(name="sayaç", aliases=["sayac"])
async def sayac(ctx, hedef: int = 100):
    g = ctx.guild
    uye_sayisi = g.member_count
    kalan = max(0, hedef - uye_sayisi)
    embed = discord.Embed(
        title="📊 Sunucu Sayaç & Hedef Durumu",
        description=(
            f"👥 **Toplam Üye:** {uye_sayisi}\n"
            f"🎯 **Hedef Üye:** {hedef}\n"
            f"⏳ **Hedefe Kalan:** {kalan} kişi"
        ),
        color=discord.Color.teal(),
    )
    await ctx.send(embed=embed)


@bot.command(name="öneri", aliases=["oneri"])
async def oneri(ctx, *, metin: str):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    kanal = discord.utils.get(ctx.guild.text_channels, name="öneri") or ctx.channel
    embed = discord.Embed(
        title="💡 Yeni Öneri",
        description=metin,
        color=discord.Color.gold(),
    )
    embed.set_footer(text=f"Gönderen: {ctx.author.name}")
    gonderilen = await kanal.send(embed=embed)
    await gonderilen.add_reaction("👍")
    await gonderilen.add_reaction("👎")


@bot.command(name="git")
async def git(ctx, member: discord.Member):
    if not ctx.author.voice or not ctx.author.voice.channel:
        await ctx.send("❌ Önce bir ses kanalına girmelisin!")
        return
    if not member.voice or not member.voice.channel:
        await ctx.send(f"❌ {member.mention} şu an herhangi bir ses kanalında değil!")
        return
    hedef_kanal = member.voice.channel
    if ctx.author.voice.channel == hedef_kanal:
        await ctx.send(f"⚠️ Zaten {member.mention} ile aynı kanaldasın!")
        return
    await ctx.author.move_to(hedef_kanal)
    await ctx.send(
        f"✅ Başarıyla {member.mention} kullanıcısının yanına "
        f"(**{hedef_kanal.name}**) ışınlandın!"
    )


@bot.command(name="oda-kapat", aliases=["odakapat"])
async def oda_kapat(ctx):
    if ctx.author.voice and ctx.author.voice.channel:
        kanal = ctx.author.voice.channel
        await kanal.set_permissions(ctx.author, connect=True)
        await kanal.set_permissions(ctx.guild.default_role, connect=False)
        kilitli_odalilar.add(kanal.id)
        await ctx.send(f"🔒 **{kanal.name}** odası dışarıdan gelenlere kapatıldı!")
    else:
        await ctx.send("❌ Önce bir ses odasına girmelisin!")


@bot.command(name="oda-aç", aliases=["oda-ac", "odaac"])
async def oda_ac_komut(ctx):
    if ctx.author.voice and ctx.author.voice.channel:
        kanal = ctx.author.voice.channel
        await kanal.set_permissions(ctx.guild.default_role, connect=True)
        kilitli_odalilar.discard(kanal.id)
        await ctx.send(f"🔓 **{kanal.name}** odası yeniden herkese açıldı!")
    else:
        await ctx.send("❌ Önce bir ses odasına girmelisin!")


@bot.command(name="doğrulama-aç", aliases=["dogrulama-ac", "dogrulamaac"])
@commands.has_permissions(administrator=True)
async def dogrulama_ac(ctx):
    dogrulama_kapali_sunucular.discard(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send(
        "✅ Yeni gelenler için **özel kanal bot kontrolü (Captcha)** aktif edildi!"
    )


@bot.command(name="doğrulama-kapat", aliases=["dogrulama-kapat", "dogrulamakapat"])
@commands.has_permissions(administrator=True)
async def dogrulama_kapat(ctx):
    dogrulama_kapali_sunucular.add(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send("❌ Yeni gelenler için özel kanal bot kontrolü **kapatıldı!**")


@bot.command(name="doğrulama-test", aliases=["dogrulama-test", "dogrulamatest"])
@commands.has_permissions(administrator=True)
async def dogrulama_test(ctx):
    kanal = await ozel_dogrulama_baslat(ctx.author, test_modu=True)
    if kanal:
        await ctx.send(
            f"🧪 Test için sana özel doğrulama kanalı açıldı: {kanal.mention}",
            delete_after=10,
        )


@bot.command(name="kurulum")
@commands.has_permissions(administrator=True)
async def kurulum(ctx):
    guild = ctx.guild
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(
            connect=False,
            view_channel=True,
        )
    }
    kategori = await guild.create_category("📊 İstatistikler")
    await guild.create_voice_channel(
        f"📊 Toplam Üye: {guild.member_count}",
        category=kategori,
        overwrites=overwrites,
    )
    uye_sayisi = sum(1 for m in guild.members if not m.bot)
    await guild.create_voice_channel(
        f"👤 Kullanıcı: {uye_sayisi}",
        category=kategori,
        overwrites=overwrites,
    )
    bot_sayisi = sum(1 for m in guild.members if m.bot)
    await guild.create_voice_channel(
        f"🤖 Bot Sayısı: {bot_sayisi}",
        category=kategori,
        overwrites=overwrites,
    )
    await ctx.send(
        "✅ Sunucu istatistik kanalları başarıyla kuruldu ve sayaçlar aktif edildi!"
    )


@bot.command(name="3saatliksoru")
@commands.has_permissions(administrator=True)
async def saatlik_soru_kanal_ayarla(ctx, kanal: discord.TextChannel):
    soru_kanallari[ctx.guild.id] = kanal.id
    veri_kaydet(zorla=True)
    await ctx.send(
        "✅ 3 saatlik bilgi sorularının gönderileceği kanal başarıyla "
        f"{kanal.mention} olarak ayarlandı!"
    )


@bot.command(name="refleks-kanal", aliases=["reflekskanal"])
@commands.has_permissions(administrator=True)
async def refleks_kanal_ayarla(ctx, kanal: discord.TextChannel):
    refleks_kanallari[ctx.guild.id] = kanal.id
    veri_kaydet(zorla=True)
    await ctx.send(
        "✅ 15 dakikalık otomatik refleks oyununun gönderileceği kanal "
        f"{kanal.mention} olarak ayarlandı!"
    )


@bot.command(name="rol-mesaj-kapat")
@commands.has_permissions(administrator=True)
async def rol_mesaj_kapat(ctx):
    rol_mesaj_sistemi_kapali.add(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send(
        "❌ Toplu rol mesajı gönderme özelliği bu sunucu için **kapatıldı!**"
    )


@bot.command(name="rol-mesaj-aç", aliases=["rol-mesaj-ac"])
@commands.has_permissions(administrator=True)
async def rol_mesaj_ac(ctx):
    rol_mesaj_sistemi_kapali.discard(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send(
        "✅ Toplu rol mesajı gönderme özelliği bu sunucu için **tekrar açıldı!**"
    )


@bot.command(name="dm-kapat")
async def dm_kapat(ctx):
    dm_kapali_kullanicilar.add(ctx.author.id)
    veri_kaydet(zorla=True)
    await ctx.send(
        f"🔒 {ctx.author.mention}, toplu rol mesajları senin için **kapatıldı!** "
        "Artık sana özelden duyuru gelmeyecek.",
        delete_after=10,
    )


@bot.command(name="dm-aç", aliases=["dm-ac"])
async def dm_ac(ctx):
    dm_kapali_kullanicilar.discard(ctx.author.id)
    veri_kaydet(zorla=True)
    await ctx.send(
        f"🔓 {ctx.author.mention}, toplu rol mesajları senin için **tekrar açıldı!**",
        delete_after=10,
    )


@bot.command(name="autorol-ayarla")
@commands.has_permissions(administrator=True)
async def autorol_ayarla(ctx, *, rol_girdisi: str):
    if ctx.message.role_mentions:
        bulunan_rol = ctx.message.role_mentions[0]
    else:
        bulunan_rol = discord.utils.get(ctx.guild.roles, name=rol_girdisi.strip())
    if bulunan_rol:
        sunucu_autorol[ctx.guild.id] = bulunan_rol.name
        veri_kaydet(zorla=True)
        await ctx.send(
            "✅ Doğrulamayı geçen yeni üyelere verilecek rol "
            f"**{bulunan_rol.name}** olarak güncellendi!"
        )
    else:
        await ctx.send(
            f"❌ `{rol_girdisi}` adında bir rol bulunamadı. "
            "Rolü `@rol` şeklinde etiketleyerek dene."
        )


@bot.command(name="çekiliş", aliases=["cekilis"])
@commands.has_permissions(administrator=True)
async def cekilis(ctx, sure: int, *, odul: str):
    if sure < 1:
        await ctx.send(
            "⚠️ Süre en az 1 saniye olmalıdır! Örnek: `!çekiliş 60 Nitro`"
        )
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="🎉 ÇEKİLİŞ!",
        description=(
            f"Ödül: **{odul}**\n"
            f"Süre: **{sure} saniye**\n"
            "Katılmak için 🎉 emojisine tıkla!"
        ),
        color=discord.Color.magenta(),
    )
    msg = await ctx.send(embed=embed)
    await msg.add_reaction("🎉")
    await asyncio.sleep(sure)
    try:
        yeni_msg = await ctx.channel.fetch_message(msg.id)
    except Exception:
        return
    reaction = discord.utils.get(yeni_msg.reactions, emoji="🎉")
    users = [u async for u in reaction.users() if not u.bot] if reaction else []
    if users:
        kazanan = random.choice(users)
        await ctx.send(f"🎊 Tebrikler {kazanan.mention}! **{odul}** kazandın!")
    else:
        await ctx.send("❌ Yeterli katılım olmadı.")


@bot.command(name="rol-mesaj")
@commands.has_permissions(administrator=True)
async def rol_mesaj(ctx, role: discord.Role, *, mesaj: str):
    if ctx.guild.id in rol_mesaj_sistemi_kapali:
        await ctx.send(
            "❌ Bu sunucuda toplu rol mesajı gönderme özelliği yöneticiler tarafından "
            "**kapatılmıştır!** Açmak için `!rol-mesaj-aç` yaz."
        )
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    sayac_gonderilen = 0
    engel_sayaci = 0
    for member in role.members:
        if not member.bot:
            if member.id in dm_kapali_kullanicilar:
                engel_sayaci += 1
                continue
            try:
                await member.send(f"📩 **{ctx.guild.name}** duyurusu:\n\n{mesaj}")
                sayac_gonderilen += 1
            except Exception:
                pass
    await ctx.send(
        f"✅ **{sayac_gonderilen}** kişiye özelden mesaj atıldı. "
        f"(DM'sini kapatan **{engel_sayaci}** kişiye gönderilmedi).",
        delete_after=10,
    )


@bot.command(name="uyarı", aliases=["uyari"])
@commands.has_permissions(manage_messages=True)
async def uyari(ctx, member: discord.Member, *, sebep: str = "Belirtilmedi"):
    uyari_veritabani.setdefault(member.id, []).append(sebep)
    veri_kaydet(zorla=True)
    toplam_uyari = len(uyari_veritabani[member.id])
    await ctx.send(
        f"⚠️ {member.mention} uyarıldı. "
        f"Toplam Uyarı: **{toplam_uyari}** | Sebep: *{sebep}*"
    )


@bot.command(name="uyarılar", aliases=["uyarilar"])
@commands.has_permissions(manage_messages=True)
async def uyarilar(ctx, member: discord.Member):
    sebepler = uyari_veritabani.get(member.id, [])
    liste = (
        "\n".join(f"**{i + 1}.** {s}" for i, s in enumerate(sebepler))
        if sebepler
        else "Temiz, hiç uyarısı yok."
    )
    await ctx.send(
        embed=discord.Embed(
            title=f"⚠️ {member.name} Uyarıları",
            description=liste,
            color=discord.Color.red(),
        )
    )


@bot.command(name="uyarı-sil", aliases=["uyari-sil"])
@commands.has_permissions(manage_messages=True)
async def uyari_sil(ctx, member: discord.Member):
    if member.id in uyari_veritabani and uyari_veritabani[member.id]:
        uyari_veritabani[member.id].pop()
        veri_kaydet(zorla=True)
        await ctx.send(f"✅ {member.name} adlı üyenin son uyarısı silindi.")
    else:
        await ctx.send("❌ Bu üyenin silinecek uyarısı yok.")


@bot.command(name="yavaşmod", aliases=["yavasmod", "yavaş-mod", "yavas-mod"])
@commands.has_permissions(manage_channels=True)
async def yavasmod(ctx, saniye: int):
    if saniye < 0 or saniye > 21600:
        await ctx.send("⚠️ Yavaş mod süresi 0 ile 21600 saniye arasında olmalıdır.")
        return
    await ctx.channel.edit(slowmode_delay=saniye)
    if saniye == 0:
        await ctx.send("⏱️ Kanaldaki yavaş mod kapatıldı.")
    else:
        await ctx.send(f"⏱️ Yavaş mod **{saniye} saniye** olarak ayarlandı.")


@bot.command(name="kilit")
@commands.has_permissions(manage_channels=True)
async def kilit(ctx):
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
    await ctx.send("🔒 Kanal mesajlara kilitlendi.")


@bot.command(name="aç", aliases=["ac"])
@commands.has_permissions(manage_channels=True)
async def ac(ctx):
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=True)
    await ctx.send("🔓 Kanal mesajlara açıldı.")


@bot.command(name="kanal-aç", aliases=["kanal-ac"])
@commands.has_permissions(manage_channels=True)
async def kanal_ac(ctx, *, kanal_adi: str):
    yeni = await ctx.guild.create_text_channel(kanal_adi)
    await ctx.send(f"✅ {yeni.mention} kanalı açıldı!")


@bot.command(name="sil")
@commands.has_permissions(manage_messages=True)
async def sil(ctx, miktar: int = 5):
    miktar = max(1, min(100, miktar))
    deleted = await ctx.channel.purge(limit=miktar + 1)
    silinen_sayi = max(0, len(deleted) - 1)
    await ctx.send(f"🧹 **{silinen_sayi}** mesaj silindi!", delete_after=5)


@bot.command(name="kick")
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, sebep: str = "Belirtilmedi"):
    if member == ctx.guild.owner or member.top_role >= ctx.author.top_role:
        await ctx.send("⛔ Bu üyeyi atmak için rolünün ondan yüksek olması gerekir!")
        return
    await member.kick(reason=sebep)
    await ctx.send(f"👢 **{member.name}** sunucudan atıldı. Sebep: *{sebep}*")


@bot.command(name="ban")
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, sebep: str = "Belirtilmedi"):
    if member == ctx.guild.owner or member.top_role >= ctx.author.top_role:
        await ctx.send("⛔ Bu üyeyi yasaklamak için rolünün ondan yüksek olması gerekir!")
        return
    await member.ban(reason=sebep)
    await ctx.send(f"🔨 **{member.name}** sunucudan yasaklandı. Sebep: *{sebep}*")


@bot.command(name="yardim", aliases=["yardım"])
async def yardim(ctx):
    embed = discord.Embed(
        title="🤖 Ultimate Mega Bot v6.2 - Komut Merkezi",
        description="Sunucuyu yönetmek, korumak ve eğlenmek için tüm komutlar:",
        color=discord.Color.green(),
    )

    embed.add_field(
        name="⚡ 1. Oyun & Refleks",
        value=(
            "• `!refleks` - Refleks yarışmasını manuel başlatır\n"
            "• `!hızlı-yaz` - Hızlı yazma yarışması\n"
            "• `!milyoner [kategori]` - 5 turlu Milyoner yarışması\n"
            "• `!adam-asmaca [kategori]` - Adam asmaca oyunu\n"
            "• `!oyun-iptal` - Kanaldaki takılı kalan oyunları kapatır\n"
            "• `!satranç` / `!gartic` - Satranç ve Gartic Phone bağlantısı\n"
            "• `!tahmin` / `!zar` / `!yazıtura` - Şans ve tahmin oyunları"
        ),
        inline=False,
    )

    embed.add_field(
        name="👤 2. Üye, Durum, Not & Profil",
        value=(
            "• `!not <metin>` / `!notlar` / `!not-sil <no>` - Kişisel sunucu not defteri\n"
            "• `!hatırlat <süre_sn> <mesaj>` - Belirtilen süre sonra hatırlatma atar\n"
            "• `!durum` (`!aktif`) - Aktif ses odalarını, oyunları ve sunucu özetini gösterir\n"
            "• `!seviye` / `!ses-seviye` - Mesaj XP ve ses puanını gösterir\n"
            "• `!sıralama` - En aktif üyelerin liderlik tablosu\n"
            "• `!profil` / `!kullanıcı-bilgi` - Kullanıcı bilgilerini gösterir\n"
            "• `!sunucu-bilgi` / `!sayaç` - Sunucu ve üye hedef durumu\n"
            "• `!afk <sebep>` - Uzakta moduna geçiş yapar\n"
            "• `!öneri <mesaj>` - Sunucuya öneri gönderir\n"
            "• `!dm-kapat` / `!dm-aç` - Toplu rol mesajlarını kendin için kapatır / açar"
        ),
        inline=False,
    )

    embed.add_field(
        name="🚪 3. Ses Odaları",
        value=(
            "• `!git @kullanıcı` - Belirttiğin kişinin ses kanalına ışınlanırsın\n"
            "• `!oda-kapat` / `!oda-aç` - Bulunduğun ses odasını kilitler / açar\n"
            "• *Not: '➕ Oda Oluştur' veya '➕ Among Us Odası'na girerek özel oda açabilirsin.*"
        ),
        inline=False,
    )

    embed.add_field(
        name="🛠️ 4. Güvenlik, Yönetim & Yetkili Komutları",
        value=(
            "• `!temizlik-raporu` - Üye, kanal ve bot görev özetini çıkarır\n"
            "• `!doğrulama-aç` / `!doğrulama-kapat` - Yeni girenlere özel kanal bot kontrolünü açar / kapatır\n"
            "• `!doğrulama-test` - Özel doğrulama kanalını kendin üzerinde test edersin\n"
            "• `!refleks-kanal #kanal` - 15 dakikalık otomatik refleks kanalını ayarlar\n"
            "• `!rol-mesaj-kapat` / `!rol-mesaj-aç` - Toplu rol mesajı sistemini kapatır / açar\n"
            "• `!3saatliksoru #kanal` - 3 saatlik soruların atılacağı kanalı ayarlar\n"
            "• `!kurulum` - İstatistik sayaç kanallarını kurar\n"
            "• `!autorol-ayarla <@rol>` - Doğrulanan yeni gelenlere otomatik rol verir\n"
            "• `!çekiliş <saniye> <ödül>` - Ödüllü çekiliş başlatır\n"
            "• `!rol-mesaj <@rol> <mesaj>` - Roldeki herkese özelden mesaj atar\n"
            "• `!uyarı` / `!uyarılar` / `!uyarı-sil` - Üye uyarı sistemi\n"
            "• `!yavaşmod <saniye>` / `!kilit` / `!aç` / `!kanal-aç` / `!sil` / `!kick` / `!ban`"
        ),
        inline=False,
    )

    embed.set_footer(text="Ultimate Mega Bot v6.2 • Kararlı Sürüm")
    await ctx.send(embed=embed)


if __name__ == "__main__":
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError(
            "DISCORD_TOKEN ortam değişkeni bulunamadı! Render Environment ayarlarını kontrol et."
        )

    keep_alive()
    bot.run(token)
