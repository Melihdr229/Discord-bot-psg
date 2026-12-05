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
OYUN_ZAMAN_ASIMI = 600  # 10 dakika (saniye)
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
aktif_sorular = {}
adam_asmaca_oyunlari = {}
milyoner_oyunlari = {}
hizli_yaz_oyunlari = {}
refleks_oyunlari = {}
soru_kanallari = {}
refleks_kanallari = {}
dm_kapali_kullanicilar = set()
rol_mesaj_sistemi_kapali = set()
dogrulama_kapali_sunucular = set()
aktif_dogrulama_kanallari = {}
son_ses_durumu = {}
son_kanal_esprisi = {}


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
    global user_xp, ses_xp, sunucu_autorol, uyari_veritabani
    global soru_kanallari, refleks_kanallari, dm_kapali_kullanicilar
    global rol_mesaj_sistemi_kapali, dogrulama_kapali_sunucular
    if not os.path.exists(VERI_DOSYASI):
        return
    try:
        with open(VERI_DOSYASI, "r", encoding="utf-8") as f:
            veri = json.load(f)
        user_xp = {int(k): v for k, v in veri.get("user_xp", {}).items()}
        ses_xp = {int(k): v for k, v in veri.get("ses_xp", {}).items()}
        sunucu_autorol = {int(k): v for k, v in veri.get("sunucu_autorol", {}).items()}
        uyari_veritabani = {int(k): v for k, v in veri.get("uyari_veritabani", {}).items()}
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
    for sozluk in (milyoner_oyunlari, adam_asmaca_oyunlari, hizli_yaz_oyunlari, aktif_tahminler):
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

KANAL_ESPRILERI = [
    "Kaynıyor ☕",
    "Gülmekten Öldük 💀",
    "Taksi Dönüyor 🚖",
    "Lahana Bahçesi 🥬",
    "Musluk Oturdu 🚰",
    "Boş Yapma Sesleri 🎙️",
    "Dedikodu Kazanı 🍲",
    "Hayat Boş Bisiklet 🚲",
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
        {"soru": "Hangi kıta yüz ölçümü bakımından dünyanın en küçük kıtasıdır?", "secenekler": ["A) Avrupa", "B) Antarktika", "C) Okyanusya (Avustralya)", "D) Güney Amerika"], "cevap": "c"},
        {"soru": "Dünyanın en derin okyanus çukuru olan 'Mariana Çukuru' hangi okyanusta yer alır?", "secenekler": ["A) Atlas", "B) Hint", "C) Pasifik (Büyük Okyanus)", "D) Arktik"], "cevap": "c"},
    ],
    "müzik": [
        {"soru": "Müzik notalarında 'sol anahtarı' portenin kaçıncı çizgisinden başlar?", "secenekler": ["A) 1. Çizgi", "B) 2. Çizgi", "C) 3. Çizgi", "D) 4. Çizgi"], "cevap": "b"},
        {"soru": "Aşağıdaki enstrümanlardan hangisi yaylı çalgılar grubuna girer?", "secenekler": ["A) Flüt", "B) Viyolonsel (Çello)", "C) Klarnet", "D) Trompet"], "cevap": "b"},
        {"soru": "Klasik batı müziğinde 'en yavaş' tempo terimi aşağıdakilerden hangisidir?", "secenekler": ["A) Allegro", "B) Andante", "C) Largo", "D) Presto"], "cevap": "c"},
        {"soru": "Türkiye'de 'Dönence' ve 'Aldırma Gönül' gibi unutulmaz eserlere imza atmış Anadolu Rock grubu hangisidir?", "secenekler": ["A) Duman", "B) Moğollar", "C) MFÖ", "D) Athena"], "cevap": "b"},
        {"soru": "Dünyaca ünlü 'Bohemian Rhapsody' şarkısı hangi efsanevi müzik grubuna aittir?", "secenekler": ["A) The Beatles", "B) Pink Floyd", "C) Queen", "D) Led Zeppelin"], "cevap": "c"},
    ],
    "futbol": [
        {"soru": "Bir futbol maçında kaleci dışında bir oyuncunun elle müdahale etmesi sonucu hakemin verdiği ceza atışı hangisidir?", "secenekler": ["A) Taç", "B) Korner", "C) Penaltı", "D) Endirekt Vuruş"], "cevap": "c"},
        {"soru": "Türkiye A Milli Futbol Takımı, FIFA Dünya Kupası tarihindeki en iyi derecesi olan üçüncülüğü hangi yılda elde etmiştir?", "secenekler": ["A) 1996", "B) 2002", "C) 2008", "D) 2020"], "cevap": "b"},
        {"soru": "Dünyada 'Kral' lakabıyla tanınan ve 3 kez Dünya Kupası kazanan efsanevi Brezilyalı futbolcu kimdir?", "secenekler": ["A) Maradona", "B) Pele", "C) Ronaldinho", "D) Ronaldo"], "cevap": "b"},
        {"soru": "Hangi futbol kulübü UEFA Şampiyonlar Ligi'ni tarihte en çok kazanan takımdır?", "secenekler": ["A) AC Milan", "B) Barcelona", "C) Real Madrid", "D) Bayern Munich"], "cevap": "c"},
        {"soru": "Resmi bir futbol maçında bir takımın sahada en az kaç oyuncusu kalırsa maç tatil edilir?", "secenekler": ["A) 5 oyuncu", "B) 6 oyuncu", "C) 7 oyuncu", "D) 9 oyuncu"], "cevap": "c"},
    ],
    "genel": [
        {"soru": "Güneş sistemindeki en büyük gezegen aşağıdakilerden hangisidir?", "secenekler": ["A) Satürn", "B) Jüpiter", "C) Neptün", "D) Mars"], "cevap": "b"},
        {"soru": "Mona Lisa tablosunu çizen dünyaca ünlü İtalyan sanatçı ve deha kimdir?", "secenekler": ["A) Donatello", "B) Leonardo da Vinci", "C) Michelangelo", "D) Raphael"], "cevap": "b"},
        {"soru": "Nobel Ödülleri hangi ülkede verilmektedir?", "secenekler": ["A) Almanya", "B) İsviçre", "C) İsveç", "D) Fransa"], "cevap": "c"},
        {"soru": "Periyodik tablonun ilk elementi ve evrende en bol bulunan kimyasal element hangisidir?", "secenekler": ["A) Helyum", "B) Oksijen", "C) Hidrojen", "D) Karbon"], "cevap": "c"},
        {"soru": "Dünyanın çevresini ilk kez dolaşan denizci kimdir?", "secenekler": ["A) Vasco da Gama", "B) Kristof Kolomb", "C) Juan Sebastián Elcano", "D) Amerigo Vespucci"], "cevap": "c"},
    ],
    "teknoloji": [
        {"soru": "İnternetin temelini oluşturan ve 'Ağların Ağı' anlamına gelen küresel sistemin kısaltması nedir?", "secenekler": ["A) WWW", "B) HTTP", "C) TCP", "D) LAN"], "cevap": "a"},
        {"soru": "Linux işletim sisteminin maskotu olan sevimli penguenin adı nedir?", "secenekler": ["A) Pingu", "B) Tux", "C) Linuxy", "D) Waddle"], "cevap": "b"},
        {"soru": "Yapay zeka alanında sıkça kullanılan 'ChatGPT' dil modelini geliştiren şirketin adı nedir?", "secenekler": ["A) Google", "B) Microsoft", "C) OpenAI", "D) Apple"], "cevap": "c"},
        {"soru": "Bilgisayarlarda veri depolamak için kullanılan ve elektrik kesildiğinde verileri silinmeyen kalıcı bellek hangisidir?", "secenekler": ["A) RAM", "B) Cache", "C) SSD / Sabit Disk", "D) Register"], "cevap": "c"},
        {"soru": "İlk programlanabilir elektronik bilgisayar olarak kabul edilen ve 1945 yılında geliştirilen devasa cihazın adı nedir?", "secenekler": ["A) ENIAC", "B) UNIVAC", "C) Altair 8800", "D) IBM 5100"], "cevap": "a"},
    ],
}

ODULLER = ["1.000 TL", "10.000 TL", "50.000 TL", "250.000 TL", "1.000.000 TL"]


# --- YARDIMCI FONKSİYON: HOŞ GELDİN VE ROL VERME ---
async def uye_onayla_ve_karsila(member: discord.Member, test_modu: bool = False):
    guild = member.guild
    if not test_modu:
        verilecek_rol_adi = sunucu_autorol.get(guild.id, "Üye")
        rol = discord.utils.get(guild.roles, name=verilecek_rol_adi)
        if not rol:
            rol = discord.utils.get(guild.roles, name="Üye") or discord.utils.get(guild.roles, name="uye")
        if rol:
            try:
                await member.add_roles(rol, reason="Bot kontrol doğrulaması tamamlandı")
            except Exception:
                pass

    log_kanal = discord.utils.get(guild.text_channels, name="mod-log")
    if log_kanal:
        embed = discord.Embed(
            title="✅ Üye Doğrulandı ve Katıldı",
            description=f"**Üye:** {member.mention} ({member.name})\n**Toplam Üye:** {guild.member_count}",
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        try:
            await log_kanal.send(embed=embed)
        except Exception:
            pass

    channel = discord.utils.get(guild.text_channels, name="hosgeldin") or discord.utils.get(guild.text_channels, name="giriş")
    if channel and not test_modu:
        embed = discord.Embed(
            title="🎉 Sunucuya Biri Katıldı!",
            description=f"Aramıza hoş geldin, {member.mention}! Güvenlik doğrulamasını geçtin ve rolün verildi. Seninle beraber **{guild.member_count}** kişi olduk.",
            color=discord.Color.gold(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        try:
            await channel.send(embed=embed)
        except Exception:
            pass


# --- ÖZEL KANALDA BOT KONTROL (CAPTCHA) SİSTEMİ ---
class DogrulamaButonu(discord.ui.Button):
    def __init__(self, etiket: str, dogru_mu: bool):
        super().__init__(
            label=etiket,
            style=discord.ButtonStyle.primary if dogru_mu else discord.ButtonStyle.secondary,
            emoji="🛡️" if dogru_mu else "🤖",
        )
        self.dogru_mu = dogru_mu

    async def callback(self, interaction: discord.Interaction):
        view: DogrulamaView = self.view
        if interaction.user.id != view.member.id:
            await interaction.response.send_message("⛔ Bu doğrulama kanalı sadece ilgili kullanıcıya aittir!", ephemeral=True)
            return

        if self.dogru_mu:
            view.tamamlandi = True
            view.stop()
            for child in view.children:
                child.disabled = True
            await interaction.response.edit_message(
                content=f"✅ **Doğrulama Başarılı!** Hoş geldin {view.member.mention}, rolün tanımlandı. Bu kanal **3 saniye** içinde otomatik silinecek...",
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
                    content="❌ **3 kez yanlış kod seçtin!** Güvenlik nedeniyle kanal kapatılıyor...",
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
                        await view.member.kick(reason="Bot kontrol doğrulamasını geçemedi")
                    except Exception:
                        pass
            else:
                await interaction.response.send_message(
                    f"⚠️ Yanlış kodu seçtin! Yukarıdaki **5 haneli kodu** kontrol edip tekrar dene. *(Kalan hak: **{view.yanlis_hak}**)*",
                    ephemeral=True,
                )


class DogrulamaView(discord.ui.View):
    def __init__(self, member: discord.Member, kanal: discord.TextChannel, dogru_kod: str, test_modu: bool = False):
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
            await self.kanal.send("⏰ **Süre doldu!** Doğrulama yapılmadığı için bu kanal siliniyor...")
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
            f"Merhaba {member.mention}, sunucuya erişebilmek için insan olduğunu doğrulamalısın.\n\n"
            f"🔑 **Senin Doğrulama Kodun:** `{dogru_kod}`\n\n"
            "Aşağıdaki butonlardan **yukarıdaki kod ile aynı olanı** seç. Doğrulama tamamlandığında bu özel kanal otomatik silinecektir.\n"
            "*(Bu kanalı sadece sen ve bot görebilir • Süre: **3 dakika**)*"
        ),
        color=discord.Color.blurple(),
    )
    embed.set_thumbnail(url=member.display_avatar.url)

    view = DogrulamaView(member=member, kanal=kanal, dogru_kod=dogru_kod, test_modu=test_modu)
    await kanal.send(content=member.mention, embed=embed, view=view)
    return kanal


def hedef_sohbet_kanali_bul(guild: discord.Guild):
    if guild.id in refleks_kanallari:
        kanal = guild.get_channel(refleks_kanallari[guild.id])
        if kanal:
            return kanal
    sohbet_kanali = next((c for c in guild.text_channels if "sohbet" in tr_lower(c.name)), None)
    if sohbet_kanali:
        return sohbet_kanali
    for kanal in guild.text_channels:
        if kanal.permissions_for(guild.me).send_messages:
            return kanal
    return None


@bot.event
async def on_ready():
    print(f"Giriş yapıldı! Bot aktif: {bot.user} (v4.4 Optimize + !durum)")
    for dongu in [
        istatistik_guncelle,
        saatlik_soru_gonderici,
        yirmi_dakika_oda_ismi_ve_refleks,
        otomatik_kayit_dongusu,
    ]:
        if not dongu.is_running():
            dongu.start()


@tasks.loop(seconds=60)
async def otomatik_kayit_dongusu():
    veri_kaydet()


@otomatik_kayit_dongusu.before_loop
async def before_otomatik_kayit():
    await bot.wait_until_ready()


# --- GENEL HATA YAKALAYICI ---
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"⚠️ Eksik bilgi girdin! Kullanım için `!yardım` yaz. *(Eksik: `{error.param.name}`)*")
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("⛔ Bu komutu kullanmak için yeterli sunucu yetkin yok!")
    elif isinstance(error, (commands.BotMissingPermissions, commands.CommandInvokeError)) and "Forbidden" in str(error):
        await ctx.send("⚠️ Botun bu işlem için yetkisi yetmiyor! **Sunucu Ayarları → Roller** kısmından botun rolünü en üste alıp **Yönetici** yetkisi ver.")
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send("❌ Kullanıcı bulunamadı! Kişiyi `@etiket` şeklinde seçmelisin.")
    elif isinstance(error, commands.RoleNotFound):
        await ctx.send("❌ Rol bulunamadı! Rolü `@rol` şeklinde etiketlemelisin.")
    elif isinstance(error, commands.ChannelNotFound):
        await ctx.send("❌ Kanal bulunamadı! Kanalı `#kanal` şeklinde etiketlemelisin.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("⚠️ Geçersiz değer girdin (örneğin sayı yerine yazı yazmış olabilirsin).")
    else:
        await ctx.send(f"⚠️ Komut çalışırken bir hata oluştu: `{error}`")


# --- 0. OTOMATİK İSTATİSTİK GÜNCELLEYİCİ LOOP ---
@tasks.loop(minutes=5)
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


# --- 0.1. HER 3 SAATTE BİR BİLGİ SORUSU GÖNDERİCİ ---
@tasks.loop(hours=3)
async def saatlik_soru_gonderici():
    secilen = random.choice(SAATLIK_BILGI_SORULARI)
    for guild_id, kanal_id in list(soru_kanallari.items()):
        guild = bot.get_guild(guild_id)
        if guild:
            kanal = guild.get_channel(kanal_id)
            if kanal:
                aktif_sorular[kanal.id] = secilen["cevap"]
                try:
                    await kanal.send(
                        f"⏰ **3 Saatte Bir Gelen Bilgi Zamanı!**\n🧠 {secilen['soru']}\n*(Doğru cevabı yazarak övgüyü kazan!)*"
                    )
                except Exception:
                    pass


@saatlik_soru_gonderici.before_loop
async def before_saatlik_soru():
    await bot.wait_until_ready()


# --- 0.2. HER 20 DAKİKADA BİR SES ODA İSMİ DEĞİŞTİRME VE REFLEKS OYUNU ---
@tasks.loop(minutes=20)
async def yirmi_dakika_oda_ismi_ve_refleks():
    for guild in bot.guilds:
        en_kalabalik_kanal = None
        max_kisi = 0
        for vc in guild.voice_channels:
            if any(etiket in vc.name for etiket in ["Toplam Üye:", "Kullanıcı:", "Bot Sayısı:", "Oda Oluştur", "Among Us Odası"]):
                continue
            kisi_sayisi = sum(1 for m in vc.members if not m.bot)
            if kisi_sayisi > max_kisi:
                max_kisi = kisi_sayisi
                en_kalabalik_kanal = vc

        if en_kalabalik_kanal and max_kisi > 0:
            onceki_espri = son_kanal_esprisi.get(en_kalabalik_kanal.id)
            musait_espriler = [e for e in KANAL_ESPRILERI if e != onceki_espri] or KANAL_ESPRILERI
            yeni_espri = random.choice(musait_espriler)
            yeni_isim = f"🔥 {max_kisi} Kişi | {yeni_espri}"

            if en_kalabalik_kanal.name != yeni_isim:
                try:
                    await en_kalabalik_kanal.edit(name=yeni_isim)
                    son_ses_durumu[en_kalabalik_kanal.id] = max_kisi
                    son_kanal_esprisi[en_kalabalik_kanal.id] = yeni_espri
                except discord.HTTPException as e:
                    print(f"Ses kanal ismi güncellenemedi: {e}")

        kanal = hedef_sohbet_kanali_bul(guild)
        if kanal and kanal.id not in refleks_oyunlari:
            rastgele_kelime = random.choice(REFLEKS_KELIMELERI)
            refleks_oyunlari[kanal.id] = {
                "baslangic": time.time(),
                "aktif": False,
                "kelime": rastgele_kelime,
            }
            try:
                await kanal.send("⚡ **20 Dakikalık Hızlı Refleks Vakti!**\nHazırlanın... Rastgele bir komut patlayacak!")
            except Exception:
                refleks_oyunlari.pop(kanal.id, None)
                continue

            await asyncio.sleep(random.randint(3, 8))

            if kanal.id in refleks_oyunlari:
                refleks_oyunlari[kanal.id]["aktif"] = True
                refleks_oyunlari[kanal.id]["baslangic"] = time.time()
                try:
                    await kanal.send(f"🚨 **ŞİMDİ YAZ!** Sohbete ilk **`{rastgele_kelime}`** yazan kazanır!")
                except Exception:
                    refleks_oyunlari.pop(kanal.id, None)


@yirmi_dakika_oda_ismi_ve_refleks.before_loop
async def before_yirmi_dakika_oda_ismi():
    await bot.wait_until_ready()


# --- 1. SUNUCUYA KATILIM VE ÖZEL KANAL DOĞRULAMASI ---
@bot.event
async def on_member_join(member):
    if member.bot:
        return

    if member.guild.id in dogrulama_kapali_sunucular:
        await uye_onayla_ve_karsila(member, test_modu=False)
        return

    await ozel_dogrulama_baslat(member, test_modu=False)


# --- 2. FULL KAPSAMLI MODERATÖR LOG SİSTEMİ ---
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
        async for entry in member.guild.audit_logs(limit=1, action=discord.AuditLogAction.kick):
            if entry.target.id == member.id:
                embed = discord.Embed(
                    title="👢 Üye Kicklendi (Atıldı)",
                    description=f"**Atılan:** {member.mention} ({member.name})\n**Atan Yetkili:** {entry.user.mention}\n**Sebep:** {entry.reason or 'Belirtilmedi'}",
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
            async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.ban):
                if entry.target.id == user.id:
                    embed = discord.Embed(
                        title="🔨 Üye Banlandı (Yasaklandı)",
                        description=f"**Yasaklanan:** {user.mention} ({user.name})\n**Yasaklayan Yetkili:** {entry.user.mention}\n**Sebep:** {entry.reason or 'Belirtilmedi'}",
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
        embed = discord.Embed(
            title="🗑️ Mesaj Silindi",
            description=f"**Kanal:** {message.channel.mention}\n**Yazan:** {message.author.mention}\n**İçerik:** `{message.content or 'İçerik yok/Medya'}`",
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
            description=f"**Kanal:** {before.channel.mention}\n**Yazan:** {before.author.mention}\n**Eski Hali:** `{before.content}`\n**Yeni Hali:** `{after.content}`",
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
        embed = discord.Embed(
            title="✍️ Kullanıcı Adı (Nick) Değişti",
            description=f"**Üye:** {after.mention}\n**Eski İsim:** `{before.nick or before.name}`\n**Yeni İsim:** `{after.nick or after.name}`",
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
                async for entry in before.guild.audit_logs(limit=1, action=discord.AuditLogAction.member_role_update):
                    if entry.target.id == after.id:
                        islem_yapan = entry.user.mention
                        break
            except Exception:
                pass

            desc = f"**Üye:** {after.mention}\n**İşlemi Yapan Yetkili:** {islem_yapan}\n"
            if eklenen:
                desc += f"➕ **Eklenen Rol(ler):** {', '.join([r.name for r in eklenen])}\n"
            if silinen:
                desc += f"➖ **Alınan Rol(ler):** {', '.join([r.name for r in silinen])}\n"

            embed = discord.Embed(title="🏷️ Rol Güncellendi", description=desc, color=discord.Color.purple())
            try:
                await log_kanal.send(embed=embed)
            except Exception:
                pass


# --- 3. SES KANALI VE OTOMATİK ODA SİSTEMİ ---
@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return

    log_kanal = discord.utils.get(member.guild.text_channels, name="mod-log")
    if log_kanal:
        try:
            if before.channel is not None and after.channel is None:
                durum_mesaji = f"🔇 **{member.mention}** adlı kullanıcı **{before.channel.name}** ses kanalından ayrıldı."
                await asyncio.sleep(0.5)
                try:
                    async for entry in member.guild.audit_logs(limit=1, action=discord.AuditLogAction.member_move):
                        if entry.target.id == member.id:
                            durum_mesaji = f"🔌 **{member.mention}**, **{entry.user.mention}** tarafından **{before.channel.name}** kanalından atıldı/bağlantısı kesildi!"
                            break
                except Exception:
                    pass
                await log_kanal.send(embed=discord.Embed(title="🔌 Ses Bağlantısı Kesildi", description=durum_mesaji, color=discord.Color.purple()))
            elif before.channel is None and after.channel is not None:
                await log_kanal.send(embed=discord.Embed(title="🔊 Ses Kanalına Girdi", description=f"{member.mention} kullanıcısı **{after.channel.name}** kanalına katıldı.", color=discord.Color.blue()))
            elif before.channel != after.channel and before.channel is not None and after.channel is not None:
                await log_kanal.send(embed=discord.Embed(title="🔀 Ses Kanalı Değiştirdi", description=f"{member.mention} kullanıcısı **{before.channel.name}** kanalından **{after.channel.name}** kanalına geçiş yaptı.", color=discord.Color.gold()))
        except Exception:
            pass

    if before.channel and ("in Odası" in before.channel.name or "Among Us Odası" in before.channel.name):
        if len(before.channel.members) == 0:
            kilitli_odalilar.discard(before.channel.id)
            try:
                await before.channel.delete()
            except Exception:
                pass

    if after.channel and after.channel.name == "➕ Oda Oluştur":
        try:
            yeni_kanal = await member.guild.create_voice_channel(f"🔊 | {member.name}'in Odası", category=after.channel.category)
            await member.move_to(yeni_kanal)
        except Exception:
            pass

    if after.channel and after.channel.name == "➕ Among Us Odası":
        try:
            yeni_kanal = await member.guild.create_voice_channel(f"🚀 | {member.name}'in Among Us Odası", category=after.channel.category, user_limit=12)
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
                ses_xp[member.id] = ses_xp.get(member.id, 0) + (dakika * random.randint(10, 20))
                veri_isaretle()


# --- 4. MESAJ KONTROLÜ, KÜFÜR FİLTRESİ VE OYUNLAR ---
@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    eski_oyunlari_temizle(message.channel.id)
    mesaj_metni = tr_lower(message.content.strip())

    # Refleks Oyunu Kontrolü
    if message.channel.id in refleks_oyunlari:
        oyun = refleks_oyunlari[message.channel.id]
        if oyun["aktif"] and mesaj_metni == oyun["kelime"]:
            gecen_sure = round(time.time() - oyun["baslangic"], 2)
            del refleks_oyunlari[message.channel.id]
            await message.channel.send(
                f"🏆 **Tebrikler {message.author.mention}!** Şimşek gibi çakarak **{gecen_sure} saniyede** doğru kelimeyi yazdın ve kazandın!\n\n🎁 **Ödülün (Günün Esprisi):** {random.choice(ESPRILER)}"
            )
            return

    # Hızlı Yazma Yarışması Kontrolü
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
                f"🏆 Tebrikler {message.author.mention}! Cümleyi en hızlı ve hatasız yazarak yarışı kazandın! **Çok akıllısın maşallah!** 👑✨"
            )
            return

    # Kim Milyoner Olmak İster Kontrolü
    if message.channel.id in milyoner_oyunlari:
        oyun = milyoner_oyunlari[message.channel.id]
        if message.author.id == oyun["oyuncu_id"] and mesaj_metni == "iptal":
            del milyoner_oyunlari[message.channel.id]
            await message.channel.send("🛑 Milyoner yarışması iptal edildi.")
            return
        if mesaj_metni in ["a", "b", "c", "d"] and message.author.id == oyun["oyuncu_id"]:
            oyun["baslangic"] = time.time()
            aktif_soru = oyun["sorular"][oyun["tur"]]
            if mesaj_metni == aktif_soru["cevap"]:
                oyun["tur"] += 1
                if oyun["tur"] >= 5:
                    del milyoner_oyunlari[message.channel.id]
                    await message.channel.send(
                        f"🏆 İNANILMAZ! {message.author.mention} tüm soruları doğru bildi ve **1.000.000 TL** Büyük Ödülü kazandı! **Çok akıllısın maşallah!** 👑✨"
                    )
                else:
                    sonraki_soru = oyun["sorular"][oyun["tur"]]
                    secenekler_metni = "\n".join(sonraki_soru["secenekler"])
                    embed = discord.Embed(
                        title=f"💰 Milyoner Yarışması | Soru {oyun['tur'] + 1} / 5",
                        description=f"✅ **Doğru bildin!** Sıradaki Ödül: **{ODULLER[oyun['tur']]}**\n\n**Soru:** {sonraki_soru['soru']}\n\n{secenekler_metni}\n\n*Cevap vermek için harf yaz (A, B, C, D) | Çıkmak için: `iptal`*",
                        color=discord.Color.gold(),
                    )
                    await message.channel.send(embed=embed)
            else:
                del milyoner_oyunlari[message.channel.id]
                await message.channel.send(
                    f"❌ Yanlış cevap! Yarışmadan elendin. Doğru cevap: **{aktif_soru['cevap'].upper()}** şıkkıydı."
                )
            return

    # Adam Asmaca Kontrolü
    if message.channel.id in adam_asmaca_oyunlari:
        oyun = adam_asmaca_oyunlari[message.channel.id]
        if mesaj_metni == "iptal":
            del adam_asmaca_oyunlari[message.channel.id]
            await message.channel.send(f"🛑 Adam Asmaca iptal edildi. Kelime: **{oyun['kelime'].upper()}**")
            return
        if mesaj_metni == oyun["kelime"]:
            del adam_asmaca_oyunlari[message.channel.id]
            await message.channel.send(
                f"🎉 Tebrikler {message.author.mention}! Kelimeyi tek seferde bildin: **{oyun['kelime'].upper()}**. **Çok akıllısın maşallah!** 👑"
            )
            return
        if len(mesaj_metni) == 1 and mesaj_metni.isalpha():
            oyun["baslangic"] = time.time()
            harf = mesaj_metni
            if harf in oyun["tahminler"]:
                await message.channel.send("⚠️ Bu harfi zaten söyledin!", delete_after=4)
            elif harf in oyun["kelime"]:
                oyun["tahminler"].append(harf)
                gizli_goruntu = " ".join([h if h in oyun["tahminler"] or h == " " else "_" for h in oyun["kelime"]])
                if "_" not in gizli_goruntu:
                    del adam_asmaca_oyunlari[message.channel.id]
                    await message.channel.send(
                        f"🎉 Tebrikler {message.author.mention}! Kelimeyi bildin: **{oyun['kelime'].upper()}**. **Çok akıllısın maşallah!** 👑"
                    )
                else:
                    await message.channel.send(
                        f"✅ Doğru harf! Durum: `{gizli_goruntu}`\nSöylenenler: {', '.join(oyun['tahminler'])}"
                    )
            else:
                oyun["tahminler"].append(harf)
                oyun["can"] -= 1
                if oyun["can"] <= 0:
                    del adam_asmaca_oyunlari[message.channel.id]
                    await message.channel.send(
                        f"💀 Oyunu kaybettin! Doğru kelime: **{oyun['kelime'].upper()}**"
                    )
                else:
                    gizli_goruntu = " ".join([h if h in oyun["tahminler"] or h == " " else "_" for h in oyun["kelime"]])
                    await message.channel.send(
                        f"❌ Yanlış harf! Kalan Can: **{oyun['can']}** ❤️\nDurum: `{gizli_goruntu}`"
                    )

    # 3 Saatlik Bilgi Sorusu Cevap Kontrolü
    if message.channel.id in aktif_sorular:
        if aktif_sorular[message.channel.id] in mesaj_metni:
            del aktif_sorular[message.channel.id]
            await message.channel.send(
                f"🎉 Helal olsun {message.author.mention}, doğru bildin! **Çok akıllısın maşallah!** 👑"
            )

    if mesaj_metni in OTO_CEVAPLAR:
        await message.channel.send(OTO_CEVAPLAR[mesaj_metni])

    if message.mentions:
        for user in message.mentions:
            if user.id in afk_kullanicilar:
                await message.channel.send(f"💤 **{user.name}** şu an uzakta (AFK). Sebep: *{afk_kullanicilar[user.id]}*")

    if message.author.id in afk_kullanicilar and not mesaj_metni.startswith("!afk"):
        del afk_kullanicilar[message.author.id]
        try:
            await message.channel.send(f"👋 Hoş geldin {message.author.mention}, AFK modundan çıktın!", delete_after=5)
        except Exception:
            pass

    if message.channel.id in aktif_tahminler:
        oyun = aktif_tahminler[message.channel.id]
        if mesaj_metni == "iptal":
            gizli_sayi = aktif_tahminler.pop(message.channel.id)["sayi"]
            await message.channel.send(f"🛑 Sayı tahmin oyunu iptal edildi. Tutulan sayı **{gizli_sayi}** idi.")
            return
        try:
            tahmin_sayi = int(message.content.strip())
            gizli_sayi = oyun["sayi"]
            if tahmin_sayi == gizli_sayi:
                del aktif_tahminler[message.channel.id]
                await message.channel.send(
                    f"🎉 Helal olsun {message.author.mention}, doğru tahmin ettin! Sayı **{gizli_sayi}** idi. 🏆"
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


# --- 5. OYUN KOMUTLARI ---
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
    await ctx.send("⚡ **Refleks Oyunu Başladı!** Dikkatli ol, birazdan komut patlayacak...")
    await asyncio.sleep(random.randint(3, 7))

    if ctx.channel.id in refleks_oyunlari:
        refleks_oyunlari[ctx.channel.id]["aktif"] = True
        refleks_oyunlari[ctx.channel.id]["baslangic"] = time.time()
        await ctx.send(f"🚨 **ŞİMDİ YAZ!** Sohbete ilk **`{rastgele_kelime}`** yazan kazanır!")


@bot.command(name="milyoner")
async def milyoner(ctx, kategori: str = None):
    eski_oyunlari_temizle(ctx.channel.id)
    if ctx.channel.id in milyoner_oyunlari:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir Milyoner yarışması var! Bitirmek için `iptal` yaz.")
        return

    kategori = tr_lower(kategori) if kategori else None
    tum_kategoriler = list(MILYONER_VERITABANI.keys())
    secilen_kat = kategori if (kategori and kategori in tum_kategoriler) else random.choice(tum_kategoriler)

    kategori_sorulari = MILYONER_VERITABANI[secilen_kat]
    secilen_tur_sorulari = random.sample(kategori_sorulari, min(5, len(kategori_sorulari)))

    milyoner_oyunlari[ctx.channel.id] = {
        "oyuncu_id": ctx.author.id,
        "sorular": secilen_tur_sorulari,
        "tur": 0,
        "baslangic": time.time(),
    }

    ilk_soru = secilen_tur_sorulari[0]
    secenekler_metni = "\n".join(ilk_soru["secenekler"])
    embed = discord.Embed(
        title=f"💰 Kim Milyoner Olmak İster? ({secilen_kat.upper()})",
        description=f"🎯 Yarışmacı: {ctx.author.mention}\n1. Soru Ödülü: **{ODULLER[0]}**\n\n**Soru:** {ilk_soru['soru']}\n\n{secenekler_metni}\n\n*Cevap için harf yaz (A, B, C, D) | Çıkmak için: `iptal`*",
        color=discord.Color.gold(),
    )
    await ctx.send(embed=embed)


@bot.command(name="adam-asmaca", aliases=["adamasmaca"])
async def adam_asmaca(ctx, kategori: str = None):
    eski_oyunlari_temizle(ctx.channel.id)
    if ctx.channel.id in adam_asmaca_oyunlari:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir Adam Asmaca oyunu var! İptal için `iptal` yaz.")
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

    gizli_goruntu = " ".join(["_" if h != " " else "  " for h in secilen_kelime])
    embed = discord.Embed(
        title=f"🎮 Adam Asmaca Başladı! ({kategori_adi})",
        description=f"Kelimeyi bulmak için tek harf veya kelimenin tamamını yaz!\n\n**Kelime:** `{gizli_goruntu}`\n❤️ **Kalan Can:** 6\n*(İptal etmek için `iptal` yaz)*",
        color=discord.Color.blue(),
    )
    await ctx.send(embed=embed)


@bot.command(name="hizli-yaz", aliases=["hızlı-yaz", "hizliyaz", "hızlıyaz"])
async def hizli_yaz(ctx):
    eski_oyunlari_temizle(ctx.channel.id)
    if ctx.channel.id in hizli_yaz_oyunlari:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir Hızlı Yazma yarışması var! İptal için `iptal` yaz.")
        return

    secilen_cumle = random.choice(HIZLI_YAZ_METINLERI)
    hizli_yaz_oyunlari[ctx.channel.id] = {"cumle": secilen_cumle, "baslangic": time.time()}
    embed = discord.Embed(
        title="⚡ Hızlı Yazma Yarışması Başladı!",
        description=f"Aşağıdaki cümleyi **en hızlı ve hatasız şekilde** yazan kazanır!\n\n> `{secilen_cumle}`",
        color=discord.Color.blurple(),
    )
    await ctx.send(embed=embed)


@bot.command(name="oyun-iptal", aliases=["oyuniptal"])
async def oyun_iptal(ctx):
    cid = ctx.channel.id
    iptal_edilen = []
    for ad, sozluk in [
        ("Refleks", refleks_oyunlari),
        ("Milyoner", milyoner_oyunlari),
        ("Adam Asmaca", adam_asmaca_oyunlari),
        ("Hızlı Yazma", hizli_yaz_oyunlari),
        ("Sayı Tahmin", aktif_tahminler),
    ]:
        if cid in sozluk:
            del sozluk[cid]
            iptal_edilen.append(ad)
    if iptal_edilen:
        await ctx.send(f"🛑 Bu kanaldaki aktif oyun(lar) kapatıldı: **{', '.join(iptal_edilen)}**")
    else:
        await ctx.send("ℹ️ Bu kanalda şu an aktif bir oyun bulunmuyor.")


@bot.command(name="satranç", aliases=["satranc"])
async def satranc(ctx):
    embed = discord.Embed(
        title
