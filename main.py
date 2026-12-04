import os
import re
import json
import time
import random
import asyncio
import traceback

import discord
from discord.ext import commands, tasks
from keep_alive import keep_alive

from icerik import (
    OTO_CEVAPLAR, ESPRILER, KANAL_ESPRILERI, REFLEKS_KELIMELERI, YASAKLI_KELIMELER,
    SAATLIK_BILGI_SORULARI, ASMACA_KATEGORILERI, HIZLI_YAZ_METINLERI,
    MILYONER_VERITABANI, ODULLER,
)

# ───────────────────────── AYARLAR ─────────────────────────
VERI_DOSYASI = "bot_verileri.json"
XP_BEKLEME = 30            # saniye: mesaj başına XP için bekleme süresi
DOGRULAMA_SURESI = 90      # saniye: doğrulama için verilen süre
DOGRULAMA_HAK = 3          # yanlış cevap hakkı
YENI_HESAP_GUN = 7         # bu günden yeni hesaplar mod-log'da uyarıyla gösterilir
REFLEKS_ZAMAN_ASIMI = 120  # saniye: kimse yazmazsa refleks oyunu kapanır
ATLANAN_SES_ETIKETLERI = ("Toplam Üye:", "Kullanıcı:", "Bot Sayısı:", "Oda Oluştur", "Among Us Odası")


def tr_lower(metin: str) -> str:
    return metin.replace("İ", "i").replace("I", "ı").lower()


# ───────────────────────── HAFIZA ─────────────────────────
# Kalıcı (JSON'a kaydedilenler)
user_xp, ses_xp, sunucu_autorol, uyari_veritabani = {}, {}, {}, {}
soru_kanallari, refleks_kanallari, dogrulama_ceza = {}, {}, {}
dm_kapali_kullanicilar, rol_mesaj_sistemi_kapali = set(), set()
dogrulama_kapali, gecici_odalar = set(), set()

KALICI = {
    "user_xp": user_xp, "ses_xp": ses_xp, "sunucu_autorol": sunucu_autorol,
    "uyari_veritabani": uyari_veritabani, "soru_kanallari": soru_kanallari,
    "refleks_kanallari": refleks_kanallari, "dogrulama_ceza": dogrulama_ceza,
    "dm_kapali_kullanicilar": dm_kapali_kullanicilar,
    "rol_mesaj_sistemi_kapali": rol_mesaj_sistemi_kapali,
    "dogrulama_kapali": dogrulama_kapali, "gecici_odalar": gecici_odalar,
}

# Geçici (yeniden başlatınca sıfırlanır)
ses_takip, xp_son_zaman, afk_kullanicilar = {}, {}, {}
aktif_sorular, aktif_tahminler = {}, {}
adam_asmaca_oyunlari, milyoner_oyunlari = {}, {}
hizli_yaz_oyunlari, refleks_oyunlari = {}, {}
son_ses_durumu = {}
dogrulama_oturumlari = {}   # uye_id -> (kanal, view)
_gorevler = set()
veri_degisti = False


def veri_isaretle():
    global veri_degisti
    veri_degisti = True


def veri_kaydet(zorla: bool = False):
    """Atomik kayıt: önce geçici dosyaya yazar, sonra yerine koyar (bozulmayı önler)."""
    global veri_degisti
    if not veri_degisti and not zorla:
        return
    try:
        veri = {
            ad: (list(v) if isinstance(v, set) else {str(a): b for a, b in v.items()})
            for ad, v in KALICI.items()
        }
        gecici = VERI_DOSYASI + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, VERI_DOSYASI)
        veri_degisti = False
    except Exception as e:
        print(f"Veri kaydetme hatası: {e}")


def veri_yukle():
    if not os.path.exists(VERI_DOSYASI):
        return
    try:
        with open(VERI_DOSYASI, "r", encoding="utf-8") as f:
            veri = json.load(f)
        for ad, hedef in KALICI.items():
            ham = veri.get(ad)
            if ham is None:
                continue
            if isinstance(hedef, set):
                hedef.update(int(x) for x in ham)
            else:
                hedef.update({int(a): b for a, b in ham.items()})
    except Exception as e:
        print(f"Veri yükleme hatası: {e}")


veri_yukle()

YASAKLI_RE = re.compile("|".join(re.escape(k) for k in YASAKLI_KELIMELER)) if YASAKLI_KELIMELER else None


# ───────────────────────── YARDIMCILAR ─────────────────────────
def emb(baslik, aciklama, renk=None):
    return discord.Embed(title=baslik, description=aciklama, color=renk or discord.Color.blurple())


def gorev_baslat(coro):
    """Arka plan görevi başlatır ve çöp toplayıcının silmemesi için referansını tutar."""
    t = asyncio.create_task(coro)
    _gorevler.add(t)
    t.add_done_callback(_gorevler.discard)
    return t


async def log_gonder(guild, embed):
    kanal = discord.utils.get(guild.text_channels, name="mod-log")
    if kanal:
        try:
            await kanal.send(embed=embed)
        except discord.HTTPException:
            pass


async def audit_bul(guild, action, hedef_id, bekle=0.5):
    """Son 10 saniye içindeki ilgili denetim kaydını bulur."""
    if not guild.me.guild_permissions.view_audit_log:
        return None
    await asyncio.sleep(bekle)
    try:
        async for e in guild.audit_logs(limit=5, action=action):
            if e.target and e.target.id == hedef_id and (discord.utils.utcnow() - e.created_at).total_seconds() < 10:
                return e
    except discord.HTTPException:
        pass
    return None


async def rol_ver(member) -> bool:
    guild = member.guild
    ad = sunucu_autorol.get(guild.id, "Üye")
    rol = discord.utils.get(guild.roles, name=ad) or discord.utils.get(guild.roles, name="Üye") or discord.utils.get(guild.roles, name="uye")
    if not rol:
        return False
    try:
        await member.add_roles(rol, reason="Otomatik rol")
        return True
    except discord.HTTPException:
        return False


async def hosgeldin_gonder(member):
    kanal = discord.utils.get(member.guild.text_channels, name="hosgeldin") or discord.utils.get(member.guild.text_channels, name="giriş")
    if not kanal:
        return
    e = emb("🎉 Sunucuya Biri Katıldı!",
            f"Aramıza hoş geldin, {member.mention}! Seninle beraber **{member.guild.member_count}** kişi olduk.",
            discord.Color.gold())
    e.set_thumbnail(url=member.display_avatar.url)
    try:
        await kanal.send(embed=e)
    except discord.HTTPException:
        pass


# ───────────────────────── BOT ─────────────────────────
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True


class MegaBot(commands.Bot):
    async def setup_hook(self):
        for dongu in (istatistik_guncelle, saatlik_soru_gonderici, tarama_ve_refleks, otomatik_kayit_dongusu):
            dongu.start()

    async def close(self):
        veri_kaydet(zorla=True)
        await super().close()


bot = MegaBot(
    command_prefix="!", intents=intents, help_command=None,
    allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True),
)


@bot.event
async def on_ready():
    print(f"Giriş yapıldı! Bot aktif: {bot.user} (v3.0)")


@bot.event
async def on_command_error(ctx, error):
    error = getattr(error, "original", error) if isinstance(error, commands.CommandInvokeError) else error
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"⚠️ Eksik bilgi girdin! Kullanım için `!yardım` yaz. *(Eksik: `{error.param.name}`)*")
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("⛔ Bu komutu kullanmak için yeterli sunucu yetkin yok!")
    elif isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"⏳ Biraz bekle! **{error.retry_after:.0f} sn** sonra tekrar dene.", delete_after=5)
    elif isinstance(error, discord.Forbidden):
        await ctx.send("⚠️ Botun bu işlem için yetkisi yetmiyor! **Sunucu Ayarları → Roller** kısmından botun rolünü en üste alıp gerekli yetkileri ver.")
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send("❌ Kullanıcı bulunamadı! Kişiyi `@etiket` şeklinde seçmelisin.")
    elif isinstance(error, commands.RoleNotFound):
        await ctx.send("❌ Rol bulunamadı! Rolü `@rol` şeklinde etiketlemelisin.")
    elif isinstance(error, commands.ChannelNotFound):
        await ctx.send("❌ Kanal bulunamadı! Kanalı `#kanal` şeklinde etiketlemelisin.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("⚠️ Geçersiz değer girdin (örneğin sayı yerine yazı yazmış olabilirsin).")
    elif isinstance(error, commands.CheckFailure):
        return
    else:
        traceback.print_exception(type(error), error, error.__traceback__)
        await ctx.send("⚠️ Komut çalışırken beklenmeyen bir hata oluştu. Yetkililere haber ver.")


# ───────────────────────── ARKA PLAN DÖNGÜLERİ ─────────────────────────
@tasks.loop(seconds=60)
async def otomatik_kayit_dongusu():
    veri_kaydet()


@tasks.loop(minutes=5)
async def istatistik_guncelle():
    for guild in bot.guilds:
        kanallar = [c for c in guild.voice_channels if any(t in c.name for t in ATLANAN_SES_ETIKETLERI[:3])]
        if not kanallar:
            continue
        botlar = sum(1 for m in guild.members if m.bot)
        for c in kanallar:
            if "Toplam Üye:" in c.name:
                hedef = f"📊 Toplam Üye: {guild.member_count}"
            elif "Kullanıcı:" in c.name:
                hedef = f"👤 Kullanıcı: {guild.member_count - botlar}"
            else:
                hedef = f"🤖 Bot Sayısı: {botlar}"
            if c.name != hedef:
                try:
                    await c.edit(name=hedef)
                except discord.HTTPException:
                    pass


@tasks.loop(hours=3)
async def saatlik_soru_gonderici():
    soru, cevap = random.choice(SAATLIK_BILGI_SORULARI)
    for guild_id, kanal_id in list(soru_kanallari.items()):
        guild = bot.get_guild(guild_id)
        kanal = guild.get_channel(kanal_id) if guild else None
        if kanal:
            aktif_sorular[kanal.id] = cevap
            try:
                await kanal.send(f"⏰ **3 Saatte Bir Gelen Bilgi Zamanı!**\n🧠 {soru}\n*(Doğru cevabı yazarak övgüyü kazan!)*")
            except discord.HTTPException:
                pass


async def refleks_baslat(kanal, bekleme=(3, 8), giris="⚡ **Refleks Oyunu Başladı!** Dikkatli ol, birazdan komut patlayacak..."):
    if kanal.id in refleks_oyunlari:
        return False
    kelime = random.choice(REFLEKS_KELIMELERI)
    refleks_oyunlari[kanal.id] = {"baslangic": time.time(), "aktif": False, "kelime": kelime}
    try:
        await kanal.send(giris)
    except discord.HTTPException:
        refleks_oyunlari.pop(kanal.id, None)
        return False
    await asyncio.sleep(random.randint(*bekleme))
    oyun = refleks_oyunlari.get(kanal.id)
    if oyun and oyun["kelime"] == kelime:
        oyun["aktif"] = True
        oyun["baslangic"] = time.time()
        try:
            await kanal.send(f"🚨 **ŞİMDİ YAZ!** Sohbete ilk **`{kelime}`** yazan kazanır!")
        except discord.HTTPException:
            refleks_oyunlari.pop(kanal.id, None)
    return True


@tasks.loop(minutes=10)
async def tarama_ve_refleks():
    simdi = time.time()
    # Süresi dolmuş (kimsenin kazanmadığı) refleks oyunlarını temizle
    for kid in [k for k, o in refleks_oyunlari.items() if simdi - o["baslangic"] > REFLEKS_ZAMAN_ASIMI]:
        refleks_oyunlari.pop(kid, None)

    for guild in bot.guilds:
        en_kalabalik, max_kisi = None, 0
        for vc in guild.voice_channels:
            if any(t in vc.name for t in ATLANAN_SES_ETIKETLERI):
                continue
            kisi = sum(1 for m in vc.members if not m.bot)
            if kisi > max_kisi:
                en_kalabalik, max_kisi = vc, kisi

        if en_kalabalik and (son_ses_durumu.get(en_kalabalik.id) != max_kisi or "|" not in en_kalabalik.name):
            try:
                await en_kalabalik.edit(name=f"🔥 {max_kisi} Kişi | {random.choice(KANAL_ESPRILERI)}")
                son_ses_durumu[en_kalabalik.id] = max_kisi
            except discord.HTTPException as e:
                print(f"Ses kanal ismi değiştirilemedi: {e}")

        kanal = guild.get_channel(refleks_kanallari.get(guild.id, 0)) or next(
            (c for c in guild.text_channels if "sohbet" in tr_lower(c.name)), None)
        if kanal:
            gorev_baslat(refleks_baslat(kanal, giris="⚡ **10 Dakikalık Hızlı Refleks Vakti!**\nHazırlanın... Rastgele bir komut patlayacak!"))


# ───────────────────────── DOĞRULAMA SİSTEMİ ─────────────────────────
def dogrulama_sorusu():
    a, b = random.randint(3, 15), random.randint(2, 9)
    islem = random.choice("+-×")
    if islem == "+":
        dogru = a + b
    elif islem == "-":
        a, b = max(a, b), min(a, b)
        dogru = a - b
    else:
        dogru = a * b
    secenekler = {dogru}
    while len(secenekler) < 4:
        s = dogru + random.choice([-1, 1]) * random.randint(1, 6)
        if s >= 0:
            secenekler.add(s)
    secenekler = list(secenekler)
    random.shuffle(secenekler)
    return f"{a} {islem} {b}", dogru, secenekler


class SecenekButonu(discord.ui.Button):
    def __init__(self, deger):
        super().__init__(label=str(deger), style=discord.ButtonStyle.primary)
        self.deger = deger

    async def callback(self, interaction: discord.Interaction):
        v: "DogrulamaView" = self.view
        if self.deger == v.dogru:
            v.sonuc = True
            v.butonlari_kapat()
            await interaction.response.edit_message(view=v)
            v.stop()
            return
        v.hak -= 1
        self.disabled = True
        if v.hak <= 0:
            v.sonuc = False
            v.butonlari_kapat()
            await interaction.response.edit_message(view=v)
            v.stop()
        else:
            await interaction.response.edit_message(view=v)
            await interaction.followup.send(f"❌ Yanlış cevap! Kalan hak: **{v.hak}**", ephemeral=True)


class DogrulamaView(discord.ui.View):
    def __init__(self, uye, dogru, secenekler):
        super().__init__(timeout=DOGRULAMA_SURESI)
        self.uye, self.dogru, self.hak, self.sonuc = uye, dogru, DOGRULAMA_HAK, None
        for s in secenekler:
            self.add_item(SecenekButonu(s))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.uye.id:
            await interaction.response.send_message("Bu doğrulama sana ait değil.", ephemeral=True)
            return False
        return True

    def butonlari_kapat(self):
        for c in self.children:
            c.disabled = True


async def dogrulama_yap(member: discord.Member):
    """Üyeye özel, sadece üye + bot görebilen geçici bir kanal açar, doğrulamayı yapar, kanalı siler."""
    guild = member.guild
    me = guild.me
    if member.id in dogrulama_oturumlari:
        return
    if not me.guild_permissions.manage_channels:
        await rol_ver(member)
        await hosgeldin_gonder(member)
        return

    temiz = re.sub(r"[^a-z0-9]", "", tr_lower(member.name))[:20] or str(member.id)
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        member: discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True),
        me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True,
                                        manage_channels=True, manage_messages=True),
    }
    try:
        kanal = await guild.create_text_channel(
            f"dogrulama-{temiz}", overwrites=overwrites,
            topic=f"{member} için geçici doğrulama kanalı", reason="Yeni üye doğrulaması")
    except discord.HTTPException:
        await rol_ver(member)
        await hosgeldin_gonder(member)
        return

    baslangic = time.time()
    sonuc = None
    try:
        soru, dogru, secenekler = dogrulama_sorusu()
        view = DogrulamaView(member, dogru, secenekler)
        dogrulama_oturumlari[member.id] = (kanal, view)
        await kanal.send(
            content=member.mention,
            embed=emb(
                "🤖 Robot Kontrolü",
                f"Hoş geldin **{member.name}**! Sunucuya erişmek için aşağıdaki işlemin sonucunu seç.\n\n"
                f"# {soru} = ?\n\n⏱️ Süren: **{DOGRULAMA_SURESI} sn** • ❤️ Hakkın: **{DOGRULAMA_HAK}**",
                discord.Color.blurple()),
            view=view,
        )
        await view.wait()
        sonuc = view.sonuc

        if guild.get_member(member.id) is None:
            return  # üye doğrulama sırasında ayrıldı
        if sonuc:
            await rol_ver(member)
            await kanal.send(embed=emb("✅ Doğrulandı!", "Rolün verildi, kanal birazdan silinecek. İyi eğlenceler!", discord.Color.green()))
        else:
            neden = "süre doldu" if sonuc is None else "hakların bitti"
            await kanal.send(embed=emb("❌ Doğrulama Başarısız", f"Doğrulama başarısız ({neden}).", discord.Color.red()))
        await asyncio.sleep(4)
    except Exception:
        traceback.print_exc()
    finally:
        dogrulama_oturumlari.pop(member.id, None)
        try:
            await kanal.delete(reason="Doğrulama tamamlandı")
        except discord.HTTPException:
            pass

    if guild.get_member(member.id) is None:
        return
    gecen = int(time.time() - baslangic)
    yas = (discord.utils.utcnow() - member.created_at).days
    if sonuc:
        await hosgeldin_gonder(member)
        await log_gonder(guild, emb("✅ Doğrulama Başarılı", f"{member.mention} doğrulandı. ({gecen} sn)\nHesap yaşı: **{yas}** gün", discord.Color.green()))
    else:
        ceza = dogrulama_ceza.get(guild.id, "yok")
        islem = "Rol verilmedi."
        if ceza == "kick" and me.guild_permissions.kick_members and member.top_role < me.top_role:
            try:
                await member.kick(reason="Doğrulamayı geçemedi")
                islem = "Sunucudan atıldı."
            except discord.HTTPException:
                islem = "Atılamadı (yetki yetersiz)."
        await log_gonder(guild, emb("🚫 Doğrulama Başarısız", f"{member.mention} doğrulamayı geçemedi. {islem}\nHesap yaşı: **{yas}** gün", discord.Color.red()))


# ───────────────────────── ÜYE OLAYLARI ─────────────────────────
@bot.event
async def on_member_join(member):
    yas = (discord.utils.utcnow() - member.created_at).days
    uyari = f"\n⚠️ **Yeni hesap!** (yalnızca {yas} günlük)" if yas < YENI_HESAP_GUN else ""
    e = emb("📥 Sunucuya Biri Katıldı",
            f"**Üye:** {member.mention} ({member.name})\n**Toplam Üye:** {member.guild.member_count}{uyari}",
            discord.Color.green())
    e.set_thumbnail(url=member.display_avatar.url)
    await log_gonder(member.guild, e)

    if member.bot or member.guild.id in dogrulama_kapali:
        await rol_ver(member)
        if not member.bot:
            await hosgeldin_gonder(member)
        return
    gorev_baslat(dogrulama_yap(member))


@bot.event
async def on_member_remove(member):
    oturum = dogrulama_oturumlari.get(member.id)
    if oturum and oturum[0].guild.id == member.guild.id:
        oturum[1].stop()  # bekleyen doğrulamayı sonlandır, kanal silinecek

    entry = await audit_bul(member.guild, discord.AuditLogAction.kick, member.id)
    if entry:
        await log_gonder(member.guild, emb(
            "👢 Üye Kicklendi (Atıldı)",
            f"**Atılan:** {member.mention} ({member.name})\n**Atan Yetkili:** {entry.user.mention}\n**Sebep:** {entry.reason or 'Belirtilmedi'}",
            discord.Color.orange()))
    else:
        await log_gonder(member.guild, emb("📤 Sunucudan Ayrıldı", f"**Üye:** {member.mention} ({member.name})", discord.Color.dark_gray()))


@bot.event
async def on_member_ban(guild, user):
    entry = await audit_bul(guild, discord.AuditLogAction.ban, user.id)
    if entry:
        await log_gonder(guild, emb(
            "🔨 Üye Banlandı (Yasaklandı)",
            f"**Yasaklanan:** {user.mention} ({user.name})\n**Yasaklayan Yetkili:** {entry.user.mention}\n**Sebep:** {entry.reason or 'Belirtilmedi'}",
            discord.Color.dark_red()))


@bot.event
async def on_member_unban(guild, user):
    await log_gonder(guild, emb("🔓 Üye Banı Kaldırıldı", f"**Affedilen Üye:** {user.mention} ({user.name})", discord.Color.blue()))


@bot.event
async def on_message_delete(message):
    if message.author.bot or not message.guild:
        return
    await log_gonder(message.guild, emb(
        "🗑️ Mesaj Silindi",
        f"**Kanal:** {message.channel.mention}\n**Yazan:** {message.author.mention}\n**İçerik:** `{message.content or 'İçerik yok/Medya'}`",
        discord.Color.red()).set_footer(text=f"Kullanıcı ID: {message.author.id}"))


@bot.event
async def on_message_edit(before, after):
    if before.author.bot or not before.guild or before.content == after.content:
        return
    await log_gonder(before.guild, emb(
        "✏️ Mesaj Düzenlendi",
        f"**Kanal:** {before.channel.mention}\n**Yazan:** {before.author.mention}\n**Eski Hali:** `{before.content}`\n**Yeni Hali:** `{after.content}`",
        discord.Color.gold()))


@bot.event
async def on_member_update(before, after):
    if before.nick != after.nick:
        await log_gonder(after.guild, emb(
            "✍️ Kullanıcı Adı (Nick) Değişti",
            f"**Üye:** {after.mention}\n**Eski İsim:** `{before.nick or before.name}`\n**Yeni İsim:** `{after.nick or after.name}`",
            discord.Color.blue()))

    eski, yeni = set(before.roles), set(after.roles)
    if eski == yeni:
        return
    eklenen, silinen = yeni - eski, eski - yeni
    entry = await audit_bul(after.guild, discord.AuditLogAction.member_role_update, after.id)
    islem_yapan = entry.user.mention if entry else "Bilinmiyor / Bot"
    desc = f"**Üye:** {after.mention}\n**İşlemi Yapan Yetkili:** {islem_yapan}\n"
    if eklenen:
        desc += f"➕ **Eklenen Rol(ler):** {', '.join(r.name for r in eklenen)}\n"
    if silinen:
        desc += f"➖ **Alınan Rol(ler):** {', '.join(r.name for r in silinen)}\n"
    await log_gonder(after.guild, emb("🏷️ Rol Güncellendi", desc, discord.Color.purple()))


# ───────────────────────── SES SİSTEMİ ─────────────────────────
@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return
    guild = member.guild

    if before.channel != after.channel:
        if before.channel and after.channel:
            log = emb("🔀 Ses Kanalı Değiştirdi", f"{member.mention}: **{before.channel.name}** → **{after.channel.name}**", discord.Color.gold())
        elif after.channel:
            log = emb("🔊 Ses Kanalına Girdi", f"{member.mention} kullanıcısı **{after.channel.name}** kanalına katıldı.", discord.Color.blue())
        else:
            log = emb("🔇 Ses Kanalından Ayrıldı", f"{member.mention} kullanıcısı **{before.channel.name}** kanalından ayrıldı.", discord.Color.purple())
        await log_gonder(guild, log)

    # Boşalan geçici odaları sil
    if before.channel and before.channel.id in gecici_odalar and not before.channel.members:
        gecici_odalar.discard(before.channel.id)
        veri_isaretle()
        try:
            await before.channel.delete()
        except discord.HTTPException:
            pass

    # Otomatik oda oluşturma
    if after.channel and after.channel.name in ("➕ Oda Oluştur", "➕ Among Us Odası"):
        among = "Among Us" in after.channel.name
        ad = f"🚀 | {member.name}'in Among Us Odası" if among else f"🔊 | {member.name}'in Odası"
        try:
            yeni = await guild.create_voice_channel(ad, category=after.channel.category, user_limit=12 if among else None)
            gecici_odalar.add(yeni.id)
            veri_isaretle()
            await member.move_to(yeni)
        except discord.HTTPException:
            pass

    # Ses XP
    simdi = time.time()
    if before.channel is None and after.channel is not None:
        if not after.self_mute and not after.self_deaf:
            ses_takip[member.id] = simdi
    elif before.channel is not None and after.channel is None:
        baslangic = ses_takip.pop(member.id, None)
        if baslangic:
            dakika = int((simdi - baslangic) // 60)
            if dakika > 0:
                ses_xp[member.id] = ses_xp.get(member.id, 0) + dakika * random.randint(10, 20)
                veri_isaretle()


# ───────────────────────── OYUN KONTROLLERİ (on_message içinde) ─────────────────────────
def gizli_kelime(oyun):
    return " ".join(h if h in oyun["tahminler"] or h == " " else "_" for h in oyun["kelime"])


def milyoner_embed(oyun, dogru_mu=False):
    soru, secenekler, _ = oyun["sorular"][oyun["tur"]]
    sik = "\n".join(f"{'ABCD'[i]}) {s}" for i, s in enumerate(secenekler))
    onek = "✅ **Doğru bildin!** " if dogru_mu else ""
    return emb(
        f"💰 Milyoner Yarışması | Soru {oyun['tur'] + 1} / 5",
        f"{onek}Ödül: **{ODULLER[oyun['tur']]}**\n\n**Soru:** {soru}\n\n{sik}\n\n*Cevap için harf yaz (A, B, C, D) | Çıkmak için: `iptal`*",
        discord.Color.gold())


async def refleks_kontrol(message, metin):
    oyun = refleks_oyunlari[message.channel.id]
    if oyun["aktif"] and metin == oyun["kelime"]:
        sure = round(time.time() - oyun["baslangic"], 2)
        del refleks_oyunlari[message.channel.id]
        await message.channel.send(
            f"🏆 **Tebrikler {message.author.mention}!** **{sure} saniyede** doğru kelimeyi yazdın ve kazandın!\n\n🎁 **Ödülün (Günün Esprisi):** {random.choice(ESPRILER)}")
        return True
    return False


async def hizli_yaz_kontrol(message, metin):
    kid = message.channel.id
    if metin == "iptal":
        del hizli_yaz_oyunlari[kid]
        await message.channel.send("🛑 Hızlı yazma yarışması iptal edildi.")
        return True
    if metin == hizli_yaz_oyunlari[kid]:
        del hizli_yaz_oyunlari[kid]
        await message.channel.send(f"🏆 Tebrikler {message.author.mention}! Cümleyi en hızlı ve hatasız yazarak yarışı kazandın! **Çok akıllısın maşallah!** 👑✨")
        return True
    return False


async def milyoner_kontrol(message, metin):
    kid = message.channel.id
    oyun = milyoner_oyunlari[kid]
    if message.author.id != oyun["oyuncu_id"]:
        return False
    if metin == "iptal":
        del milyoner_oyunlari[kid]
        await message.channel.send("🛑 Milyoner yarışması iptal edildi.")
        return True
    if metin not in ("a", "b", "c", "d"):
        return False
    _, _, dogru = oyun["sorular"][oyun["tur"]]
    if metin == dogru:
        oyun["tur"] += 1
        if oyun["tur"] >= len(oyun["sorular"]):
            del milyoner_oyunlari[kid]
            await message.channel.send(f"🏆 İNANILMAZ! {message.author.mention} tüm soruları doğru bildi ve **{ODULLER[-1]}** Büyük Ödülü kazandı! **Çok akıllısın maşallah!** 👑✨")
        else:
            await message.channel.send(embed=milyoner_embed(oyun, dogru_mu=True))
    else:
        del milyoner_oyunlari[kid]
        await message.channel.send(f"❌ Yanlış cevap! Yarışmadan elendin. Doğru cevap: **{dogru.upper()}** şıkkıydı.")
    return True


async def asmaca_kontrol(message, metin):
    kid = message.channel.id
    oyun = adam_asmaca_oyunlari[kid]
    kelime = oyun["kelime"]
    if metin == "iptal":
        del adam_asmaca_oyunlari[kid]
        await message.channel.send(f"🛑 Adam Asmaca iptal edildi. Kelime: **{kelime.upper()}**")
        return True
    if metin == kelime:
        del adam_asmaca_oyunlari[kid]
        await message.channel.send(f"🎉 Tebrikler {message.author.mention}! Kelimeyi tek seferde bildin: **{kelime.upper()}**. **Çok akıllısın maşallah!** 👑")
        return True
    if not (len(metin) == 1 and metin.isalpha()):
        return False
    if metin in oyun["tahminler"]:
        await message.channel.send("⚠️ Bu harfi zaten söyledin!", delete_after=4)
        return True
    oyun["tahminler"].append(metin)
    if metin in kelime:
        if all(h in oyun["tahminler"] or h == " " for h in kelime):
            del adam_asmaca_oyunlari[kid]
            await message.channel.send(f"🎉 Tebrikler {message.author.mention}! Kelimeyi bildin: **{kelime.upper()}**. **Çok akıllısın maşallah!** 👑")
        else:
            await message.channel.send(f"✅ Doğru harf! Durum: `{gizli_kelime(oyun)}`\nSöylenenler: {', '.join(oyun['tahminler'])}")
    else:
        oyun["can"] -= 1
        if oyun["can"] <= 0:
            del adam_asmaca_oyunlari[kid]
            await message.channel.send(f"💀 Oyunu kaybettin! Doğru kelime: **{kelime.upper()}**")
        else:
            await message.channel.send(f"❌ Yanlış harf! Kalan Can: **{oyun['can']}** ❤️\nDurum: `{gizli_kelime(oyun)}`")
    return True


@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    metin = tr_lower(message.content.strip())
    kid = message.channel.id

    # Küfür filtresi
    if YASAKLI_RE and YASAKLI_RE.search(metin):
        try:
            await message.delete()
            await message.channel.send(f"⚠️ {message.author.mention}, bu sunucuda küfür ve hakaretlere izin verilmiyor!", delete_after=5)
            return
        except discord.HTTPException:
            pass

    # Aktif oyunlar (biri mesajı "tükettiyse" devam edilmez)
    if kid in refleks_oyunlari and await refleks_kontrol(message, metin):
        return
    if kid in hizli_yaz_oyunlari and await hizli_yaz_kontrol(message, metin):
        return
    if kid in milyoner_oyunlari and await milyoner_kontrol(message, metin):
        return
    if kid in adam_asmaca_oyunlari and await asmaca_kontrol(message, metin):
        return

    if kid in aktif_sorular and aktif_sorular[kid] in metin:
        del aktif_sorular[kid]
        await message.channel.send(f"🎉 Helal olsun {message.author.mention}, doğru bildin! **Çok akıllısın maşallah!** 👑")

    if kid in aktif_tahminler:
        if metin == "iptal":
            await message.channel.send(f"🛑 Sayı tahmin oyunu iptal edildi. Tutulan sayı **{aktif_tahminler.pop(kid)}** idi.")
            return
        if metin.isdigit():
            tahmin_sayi, gizli = int(metin), aktif_tahminler[kid]
            if tahmin_sayi == gizli:
                del aktif_tahminler[kid]
                await message.channel.send(f"🎉 Helal olsun {message.author.mention}, doğru tahmin ettin! Sayı **{gizli}** idi. 🏆")
            else:
                await message.add_reaction("⬆️" if tahmin_sayi < gizli else "⬇️")

    if metin in OTO_CEVAPLAR:
        await message.channel.send(OTO_CEVAPLAR[metin])

    # AFK sistemi
    for user in message.mentions:
        if user.id in afk_kullanicilar:
            await message.channel.send(f"💤 **{user.name}** şu an uzakta (AFK). Sebep: *{afk_kullanicilar[user.id]}*")
    if message.author.id in afk_kullanicilar and not metin.startswith("!afk"):
        del afk_kullanicilar[message.author.id]
        try:
            await message.channel.send(f"👋 Hoş geldin {message.author.mention}, AFK modundan çıktın!", delete_after=5)
        except discord.HTTPException:
            pass

    # Mesaj XP (bekleme süreli, spam'e karşı)
    simdi = time.time()
    uid = message.author.id
    if simdi - xp_son_zaman.get(uid, 0) >= XP_BEKLEME:
        xp_son_zaman[uid] = simdi
        eski = user_xp.get(uid, 0)
        yeni = eski + random.randint(5, 15)
        user_xp[uid] = yeni
        veri_isaretle()
        if yeni // 100 > eski // 100:
            await message.channel.send(f"🆙 Tebrikler {message.author.mention}, **Seviye {yeni // 100}** oldun!", delete_after=10)

    await bot.process_commands(message)


# ───────────────────────── OYUN KOMUTLARI ─────────────────────────
@bot.command(name="refleks")
async def refleks(ctx):
    if not await refleks_baslat(ctx.channel):
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir refleks yarışı var!")


@bot.command(name="milyoner")
async def milyoner(ctx, kategori: str = None):
    if ctx.channel.id in milyoner_oyunlari:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir Milyoner yarışması var! Bitirmek için `iptal` yaz.")
        return
    kategori = tr_lower(kategori) if kategori else None
    secilen = kategori if kategori in MILYONER_VERITABANI else random.choice(list(MILYONER_VERITABANI))
    sorular = random.sample(MILYONER_VERITABANI[secilen], min(5, len(MILYONER_VERITABANI[secilen])))
    oyun = {"oyuncu_id": ctx.author.id, "sorular": sorular, "tur": 0}
    milyoner_oyunlari[ctx.channel.id] = oyun
    e = milyoner_embed(oyun)
    e.title = f"💰 Kim Milyoner Olmak İster? ({secilen.upper()})"
    e.description = f"🎯 Yarışmacı: {ctx.author.mention}\n" + e.description
    await ctx.send(embed=e)


@bot.command(name="adam-asmaca", aliases=["adamasmaca"])
async def adam_asmaca(ctx, kategori: str = None):
    if ctx.channel.id in adam_asmaca_oyunlari:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir Adam Asmaca oyunu var! İptal için `iptal` yaz.")
        return
    kategori = tr_lower(kategori) if kategori else None
    if kategori not in ASMACA_KATEGORILERI:
        kategori = random.choice(list(ASMACA_KATEGORILERI))
    oyun = {"kelime": random.choice(ASMACA_KATEGORILERI[kategori]), "tahminler": [], "can": 6}
    adam_asmaca_oyunlari[ctx.channel.id] = oyun
    await ctx.send(embed=emb(
        f"🎮 Adam Asmaca Başladı! ({kategori.upper()})",
        f"Kelimeyi bulmak için tek harf veya kelimenin tamamını yaz!\n\n**Kelime:** `{gizli_kelime(oyun)}`\n❤️ **Kalan Can:** 6\n*(İptal etmek için `iptal` yaz)*",
        discord.Color.blue()))


@bot.command(name="hizli-yaz", aliases=["hızlı-yaz", "hizliyaz", "hızlıyaz"])
async def hizli_yaz(ctx):
    if ctx.channel.id in hizli_yaz_oyunlari:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir Hızlı Yazma yarışması var! İptal için `iptal` yaz.")
        return
    cumle = random.choice(HIZLI_YAZ_METINLERI)
    hizli_yaz_oyunlari[ctx.channel.id] = cumle
    await ctx.send(embed=emb("⚡ Hızlı Yazma Yarışması Başladı!",
                             f"Aşağıdaki cümleyi **en hızlı ve hatasız şekilde** yazan kazanır!\n\n> `{cumle}`"))


@bot.command(name="oyun-iptal", aliases=["oyuniptal"])
async def oyun_iptal(ctx):
    iptal = []
    for ad, sozluk in (("Refleks", refleks_oyunlari), ("Milyoner", milyoner_oyunlari), ("Adam Asmaca", adam_asmaca_oyunlari),
                       ("Hızlı Yazma", hizli_yaz_oyunlari), ("Sayı Tahmin", aktif_tahminler), ("Bilgi Sorusu", aktif_sorular)):
        if sozluk.pop(ctx.channel.id, None) is not None:
            iptal.append(ad)
    await ctx.send(f"🛑 Bu kanaldaki aktif oyun(lar) kapatıldı: **{', '.join(iptal)}**" if iptal else "ℹ️ Bu kanalda şu an aktif bir oyun bulunmuyor.")


def link_komutu(ad, aliases, baslik, aciklama, renk, etiket, url):
    @bot.command(name=ad, aliases=aliases)
    async def _komut(ctx):
        view = discord.ui.View()
        view.add_item(discord.ui.Button(label=etiket, url=url, style=discord.ButtonStyle.link))
        await ctx.send(embed=emb(baslik, aciklama, renk), view=view)


link_komutu("satranç", ["satranc"], "♟️ Çevrimiçi Satranç Masası", "Arkadaşlarınla anında satranç oynamak için aşağıdaki butona tıkla!",
            discord.Color.dark_theme(), "♟️ Satranç Oyna (Lichess)", "https://lichess.org/")
link_komutu("gartic", [], "🎨 Gartic Phone Odası", "Arkadaşlarınla eğlenceli çizim oynamak için hemen özel oda kur!",
            discord.Color.orange(), "🎨 Gartic Phone Odası Kur", "https://garticphone.com/tr")


@bot.command(name="tahmin")
async def tahmin(ctx):
    if ctx.channel.id in aktif_tahminler:
        await ctx.send("⚠️ Bu kanalda zaten devam eden bir sayı tahmin oyunu var! (1-100 arası sayı yaz veya `iptal` de)")
        return
    aktif_tahminler[ctx.channel.id] = random.randint(1, 100)
    await ctx.send("🎮 Sayı tahmin oyunu başladı (1-100)! Sohbete sayı yazarak tahmin et.")


@bot.command(name="zar")
async def zar(ctx):
    await ctx.send(f"🎲 Zar: **{random.randint(1, 6)}**")


@bot.command(name="yazıtura", aliases=["yazitura", "yazı-tura", "yazi-tura"])
async def yazitura(ctx):
    await ctx.send(f"🪙 Sonuç: **{random.choice(['Yazı', 'Tura'])}**")


# ───────────────────────── ÜYE & EĞLENCE KOMUTLARI ─────────────────────────
@bot.command(name="ping")
async def ping(ctx):
    await ctx.send(f"🏓 Pong! **{round(bot.latency * 1000)} ms**")


@bot.command(name="seviye")
async def seviye(ctx, member: discord.Member = None):
    member = member or ctx.author
    xp = user_xp.get(member.id, 0)
    await ctx.send(embed=emb(f"⭐ {member.name} Seviye", f"XP: **{xp}** (Seviye: **{xp // 100}**)\nSonraki seviyeye: **{100 - xp % 100}** XP", discord.Color.orange()))


@bot.command(name="ses-seviye", aliases=["sesseviye"])
async def ses_seviye(ctx, member: discord.Member = None):
    member = member or ctx.author
    await ctx.send(embed=emb(f"🔊 {member.name} - Ses Puanı", f"**{ses_xp.get(member.id, 0)}** Puan", discord.Color.blue()))


@bot.command(name="sıralama", aliases=["siralama", "liderlik", "top"])
async def siralama(ctx):
    uyeler = {m.id for m in ctx.guild.members}  # yalnızca bu sunucudakiler
    xp10 = sorted(((u, x) for u, x in user_xp.items() if u in uyeler), key=lambda x: x[1], reverse=True)[:10]
    ses5 = sorted(((u, x) for u, x in ses_xp.items() if u in uyeler), key=lambda x: x[1], reverse=True)[:5]
    mesaj = "\n".join(f"**{i + 1}.** <@{u}> — `{x} XP` (Seviye {x // 100})" for i, (u, x) in enumerate(xp10)) or "Henüz mesaj XP verisi yok."
    ses = "\n".join(f"**{i + 1}.** <@{u}> — `{p} Puan`" for i, (u, p) in enumerate(ses5)) or "Henüz ses puanı verisi yok."
    e = discord.Embed(title="🏆 Sunucu Liderlik Tablosu", color=discord.Color.gold())
    e.add_field(name="💬 En Aktif Yazışanlar (İlk 10)", value=mesaj, inline=False)
    e.add_field(name="🔊 En Aktif Ses Kullanıcıları (İlk 5)", value=ses, inline=False)
    await ctx.send(embed=e)


@bot.command(name="afk")
async def afk(ctx, *, sebep: str = "Belirtilmedi"):
    afk_kullanicilar[ctx.author.id] = sebep
    await ctx.send(f"💤 {ctx.author.mention} AFK moduna geçti. Sebep: *{sebep}*")


@bot.command(name="profil")
async def profil(ctx, member: discord.Member = None):
    member = member or ctx.author
    katilim = member.joined_at.strftime("%d/%m/%Y") if member.joined_at else "Bilinmiyor"
    xp = user_xp.get(member.id, 0)
    e = emb(f"👤 {member.name}", f"**Katılım:** {katilim}\n**Mesaj XP:** {xp} (Seviye {xp // 100})\n**Ses Puanı:** {ses_xp.get(member.id, 0)}", discord.Color.blue())
    e.set_thumbnail(url=member.display_avatar.url)
    await ctx.send(embed=e)


@bot.command(name="kullanıcı-bilgi", aliases=["kullanici-bilgi", "kb"])
async def kullanici_bilgi(ctx, member: discord.Member = None):
    member = member or ctx.author
    katilim = member.joined_at.strftime("%d/%m/%Y") if member.joined_at else "Bilinmiyor"
    await ctx.send(embed=emb(f"🔍 {member.name}",
                             f"**ID:** `{member.id}`\n**Hesap Kuruluş:** {member.created_at.strftime('%d/%m/%Y')}\n**Sunucuya Katılım:** {katilim}",
                             discord.Color.dark_blue()))


@bot.command(name="sunucu-bilgi", aliases=["sunucubilgi", "sb"])
async def sunucu_bilgi(ctx):
    g = ctx.guild
    await ctx.send(embed=emb(f"📊 {g.name}",
                             f"**Sahip:** {g.owner.mention if g.owner else 'Bilinmiyor'}\n**Toplam Üye:** {g.member_count}\n**Metin Kanalı:** {len(g.text_channels)}\n**Ses Kanalı:** {len(g.voice_channels)}",
                             discord.Color.purple()))


@bot.command(name="sayaç", aliases=["sayac"])
async def sayac(ctx, hedef: int = 100):
    uye = ctx.guild.member_count
    await ctx.send(embed=emb("📊 Sunucu Sayaç & Hedef Durumu",
                             f"👥 **Toplam Üye:** {uye}\n🎯 **Hedef Üye:** {hedef}\n⏳ **Hedefe Kalan:** {max(0, hedef - uye)} kişi",
                             discord.Color.teal()))


@bot.command(name="öneri", aliases=["oneri"])
async def oneri(ctx, *, metin: str):
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    kanal = discord.utils.get(ctx.guild.text_channels, name="öneri") or ctx.channel
    e = emb("💡 Yeni Öneri", metin, discord.Color.gold())
    e.set_footer(text=f"Gönderen: {ctx.author.name}")
    gonderilen = await kanal.send(embed=e)
    await gonderilen.add_reaction("👍")
    await gonderilen.add_reaction("👎")


# ───────────────────────── SES ODASI KOMUTLARI ─────────────────────────
@bot.command(name="git")
async def git(ctx, member: discord.Member):
    if not ctx.author.voice or not ctx.author.voice.channel:
        await ctx.send("❌ Önce bir ses kanalına girmelisin!")
        return
    if not member.voice or not member.voice.channel:
        await ctx.send(f"❌ {member.mention} şu an herhangi bir ses kanalında değil!")
        return
    hedef = member.voice.channel
    if ctx.author.voice.channel == hedef:
        await ctx.send(f"⚠️ Zaten {member.mention} ile aynı kanaldasın!")
        return
    if not hedef.permissions_for(ctx.author).connect:
        await ctx.send("⛔ O kanala girme iznin yok!")
        return
    await ctx.author.move_to(hedef)
    await ctx.send(f"✅ Başarıyla {member.mention} kullanıcısının yanına (**{hedef.name}**) ışınlandın!")


@bot.command(name="oda-kapat", aliases=["odakapat"])
async def oda_kapat(ctx):
    if not (ctx.author.voice and ctx.author.voice.channel):
        await ctx.send("❌ Önce bir ses odasına girmelisin!")
        return
    kanal = ctx.author.voice.channel
    await kanal.set_permissions(ctx.author, connect=True)
    await kanal.set_permissions(ctx.guild.default_role, connect=False)
    await ctx.send(f"🔒 **{kanal.name}** odası dışarıdan gelenlere kapatıldı!")


@bot.command(name="oda-aç", aliases=["oda-ac", "odaac"])
async def oda_ac_komut(ctx):
    if not (ctx.author.voice and ctx.author.voice.channel):
        await ctx.send("❌ Önce bir ses odasına girmelisin!")
        return
    kanal = ctx.author.voice.channel
    await kanal.set_permissions(ctx.guild.default_role, connect=True)
    await ctx.send(f"🔓 **{kanal.name}** odası yeniden herkese açıldı!")


# ───────────────────────── DOĞRULAMA YÖNETİMİ ─────────────────────────
@bot.command(name="dogrulama", aliases=["doğrulama"])
@commands.has_permissions(administrator=True)
async def dogrulama_durum(ctx):
    acik = ctx.guild.id not in dogrulama_kapali
    ceza = dogrulama_ceza.get(ctx.guild.id, "yok")
    await ctx.send(embed=emb("🔐 Doğrulama Sistemi",
                             f"**Durum:** {'✅ Açık' if acik else '❌ Kapalı'}\n**Başarısızlık cezası:** `{ceza}`\n\n"
                             "`!dogrulama-ac` / `!dogrulama-kapat`\n`!dogrulama-ceza <kick|yok>`\n`!dogrulama-baslat @üye`",
                             discord.Color.blurple()))


@bot.command(name="dogrulama-ac", aliases=["doğrulama-aç"])
@commands.has_permissions(administrator=True)
async def dogrulama_ac(ctx):
    dogrulama_kapali.discard(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send("✅ Yeni üyeler için doğrulama **açıldı**. Katılan herkese özel, geçici bir doğrulama kanalı açılacak.")


@bot.command(name="dogrulama-kapat", aliases=["doğrulama-kapat"])
@commands.has_permissions(administrator=True)
async def dogrulama_kapat(ctx):
    dogrulama_kapali.add(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send("❌ Doğrulama **kapatıldı**. Yeni üyeler doğrudan otomatik rol alacak.")


@bot.command(name="dogrulama-ceza", aliases=["doğrulama-ceza"])
@commands.has_permissions(administrator=True)
async def dogrulama_ceza_ayarla(ctx, ceza: str):
    ceza = tr_lower(ceza)
    if ceza not in ("kick", "yok"):
        await ctx.send("⚠️ Seçenekler: `kick` (doğrulamayı geçemeyen atılır) veya `yok` (sadece rol verilmez).")
        return
    dogrulama_ceza[ctx.guild.id] = ceza
    veri_kaydet(zorla=True)
    await ctx.send(f"✅ Doğrulamayı geçemeyenlere uygulanacak ceza: **{ceza}**")


@bot.command(name="dogrulama-baslat", aliases=["doğrulama-başlat"])
@commands.has_permissions(administrator=True)
async def dogrulama_baslat(ctx, member: discord.Member):
    if member.bot:
        await ctx.send("❌ Botlar doğrulanamaz.")
        return
    if member.id in dogrulama_oturumlari:
        await ctx.send("⚠️ Bu üyenin zaten devam eden bir doğrulaması var.")
        return
    gorev_baslat(dogrulama_yap(member))
    await ctx.send(f"🔐 {member.mention} için doğrulama kanalı açılıyor...")


# ───────────────────────── YÖNETİM KOMUTLARI ─────────────────────────
@bot.command(name="kurulum")
@commands.has_permissions(administrator=True)
async def kurulum(ctx):
    g = ctx.guild
    ow = {g.default_role: discord.PermissionOverwrite(connect=False, view_channel=True)}
    kategori = await g.create_category("📊 İstatistikler")
    botlar = sum(1 for m in g.members if m.bot)
    await g.create_voice_channel(f"📊 Toplam Üye: {g.member_count}", category=kategori, overwrites=ow)
    await g.create_voice_channel(f"👤 Kullanıcı: {g.member_count - botlar}", category=kategori, overwrites=ow)
    await g.create_voice_channel(f"🤖 Bot Sayısı: {botlar}", category=kategori, overwrites=ow)
    await ctx.send("✅ Sunucu istatistik kanalları başarıyla kuruldu ve sayaçlar aktif edildi!")


@bot.command(name="3saatliksoru")
@commands.has_permissions(administrator=True)
async def saatlik_soru_kanal_ayarla(ctx, kanal: discord.TextChannel):
    soru_kanallari[ctx.guild.id] = kanal.id
    veri_kaydet(zorla=True)
    await ctx.send(f"✅ 3 saatlik bilgi sorularının gönderileceği kanal {kanal.mention} olarak ayarlandı!")


@bot.command(name="refleks-kanal", aliases=["reflekskanal"])
@commands.has_permissions(administrator=True)
async def refleks_kanal_ayarla(ctx, kanal: discord.TextChannel):
    refleks_kanallari[ctx.guild.id] = kanal.id
    veri_kaydet(zorla=True)
    await ctx.send(f"✅ Her 10 dakikada bir otomatik refleks oyununun yapılacağı kanal {kanal.mention} olarak ayarlandı!")


@bot.command(name="rol-mesaj-kapat")
@commands.has_permissions(administrator=True)
async def rol_mesaj_kapat(ctx):
    rol_mesaj_sistemi_kapali.add(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send("❌ Toplu rol mesajı gönderme özelliği bu sunucu için **kapatıldı!**")


@bot.command(name="rol-mesaj-aç", aliases=["rol-mesaj-ac"])
@commands.has_permissions(administrator=True)
async def rol_mesaj_ac(ctx):
    rol_mesaj_sistemi_kapali.discard(ctx.guild.id)
    veri_kaydet(zorla=True)
    await ctx.send("✅ Toplu rol mesajı gönderme özelliği bu sunucu için **tekrar açıldı!**")


@bot.command(name="dm-kapat")
async def dm_kapat(ctx):
    dm_kapali_kullanicilar.add(ctx.author.id)
    veri_kaydet(zorla=True)
    await ctx.send(f"🔒 {ctx.author.mention}, toplu rol mesajları senin için **kapatıldı!**", delete_after=10)


@bot.command(name="dm-aç", aliases=["dm-ac"])
async def dm_ac(ctx):
    dm_kapali_kullanicilar.discard(ctx.author.id)
    veri_kaydet(zorla=True)
    await ctx.send(f"🔓 {ctx.author.mention}, toplu rol mesajları senin için **tekrar açıldı!**", delete_after=10)


@bot.command(name="autorol-ayarla")
@commands.has_permissions(administrator=True)
async def autorol_ayarla(ctx, *, rol_girdisi: str):
    rol = ctx.message.role_mentions[0] if ctx.message.role_mentions else discord.utils.get(ctx.guild.roles, name=rol_girdisi.strip())
    if not rol:
        await ctx.send(f"❌ `{rol_girdisi}` adında bir rol bulunamadı. Rolü `@rol` şeklinde etiketleyerek dene.")
        return
    sunucu_autorol[ctx.guild.id] = rol.name
    veri_kaydet(zorla=True)
    await ctx.send(f"✅ Yeni gelenler için (doğrulamadan sonra) verilecek rol **{rol.name}** olarak güncellendi!")


@bot.command(name="çekiliş", aliases=["cekilis"])
@commands.has_permissions(administrator=True)
async def cekilis(ctx, sure: int, *, odul: str):
    if not 1 <= sure <= 86400:
        await ctx.send("⚠️ Süre 1 ile 86400 saniye arasında olmalıdır! Örnek: `!çekiliş 60 Nitro`")
        return
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    msg = await ctx.send(embed=emb("🎉 ÇEKİLİŞ!", f"Ödül: **{odul}**\nSüre: **{sure} saniye**\nKatılmak için 🎉 emojisine tıkla!", discord.Color.magenta()))
    await msg.add_reaction("🎉")
    await asyncio.sleep(sure)
    try:
        yeni = await ctx.channel.fetch_message(msg.id)
    except discord.HTTPException:
        return
    reaction = discord.utils.get(yeni.reactions, emoji="🎉")
    users = [u async for u in reaction.users() if not u.bot] if reaction else []
    await ctx.send(f"🎊 Tebrikler {random.choice(users).mention}! **{odul}** kazandın!" if users else "❌ Yeterli katılım olmadı.")


@bot.command(name="rol-mesaj")
@commands.has_permissions(administrator=True)
@commands.cooldown(1, 30, commands.BucketType.guild)
async def rol_mesaj(ctx, role: discord.Role, *, mesaj: str):
    if ctx.guild.id in rol_mesaj_sistemi_kapali:
        await ctx.send("❌ Bu sunucuda toplu rol mesajı gönderme özelliği kapatılmıştır! Açmak için `!rol-mesaj-aç` yaz.")
        return
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    basarili = engel = 0
    for member in role.members:
        if member.bot:
            continue
        if member.id in dm_kapali_kullanicilar:
            engel += 1
            continue
        try:
            await member.send(f"📩 **{ctx.guild.name}** duyurusu:\n\n{mesaj}")
            basarili += 1
        except discord.HTTPException:
            pass
        await asyncio.sleep(0.5)  # Discord hız sınırına takılmamak için
    await ctx.send(f"✅ **{basarili}** kişiye özelden mesaj atıldı. (DM'sini kapatan **{engel}** kişiye gönderilmedi).", delete_after=10)


@bot.command(name="uyarı", aliases=["uyari"])
@commands.has_permissions(manage_messages=True)
async def uyari(ctx, member: discord.Member, *, sebep: str = "Belirtilmedi"):
    uyari_veritabani.setdefault(member.id, []).append(sebep)
    veri_kaydet(zorla=True)
    await ctx.send(f"⚠️ {member.mention} uyarıldı. Toplam Uyarı: **{len(uyari_veritabani[member.id])}** | Sebep: *{sebep}*")


@bot.command(name="uyarılar", aliases=["uyarilar"])
@commands.has_permissions(manage_messages=True)
async def uyarilar(ctx, member: discord.Member):
    sebepler = uyari_veritabani.get(member.id, [])
    liste = "\n".join(f"**{i + 1}.** {s}" for i, s in enumerate(sebepler)) or "Temiz, hiç uyarısı yok."
    await ctx.send(embed=emb(f"⚠️ {member.name} Uyarıları", liste, discord.Color.red()))


@bot.command(name="uyarı-sil", aliases=["uyari-sil"])
@commands.has_permissions(manage_messages=True)
async def uyari_sil(ctx, member: discord.Member):
    if uyari_veritabani.get(member.id):
        uyari_veritabani[member.id].pop()
        veri_kaydet(zorla=True)
        await ctx.send(f"✅ {member.name} adlı üyenin son uyarısı silindi.")
    else:
        await ctx.send("❌ Bu üyenin silinecek uyarısı yok.")


@bot.command(name="yavaşmod", aliases=["yavasmod", "yavaş-mod", "yavas-mod"])
@commands.has_permissions(manage_channels=True)
async def yavasmod(ctx, saniye: int):
    if not 0 <= saniye <= 21600:
        await ctx.send("⚠️ Yavaş mod süresi 0 ile 21600 saniye arasında olmalıdır.")
        return
    await ctx.channel.edit(slowmode_delay=saniye)
    await ctx.send("⏱️ Kanaldaki yavaş mod kapatıldı." if saniye == 0 else f"⏱️ Yavaş mod **{saniye} saniye** olarak ayarlandı.")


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
    silinen = await ctx.channel.purge(limit=max(1, min(100, miktar)) + 1)
    await ctx.send(f"🧹 **{max(0, len(silinen) - 1)}** mesaj silindi!", delete_after=5)


def hiyerarsi_uygun(ctx, member) -> bool:
    return not (member == ctx.guild.owner or member.top_role >= ctx.author.top_role or member.top_role >= ctx.guild.me.top_role)


@bot.command(name="kick")
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, sebep: str = "Belirtilmedi"):
    if not hiyerarsi_uygun(ctx, member):
        await ctx.send("⛔ Bu üyeyi atmak için rolünün (ve botun rolünün) ondan yüksek olması gerekir!")
        return
    await member.kick(reason=sebep)
    await ctx.send(f"👢 **{member.name}** sunucudan atıldı. Sebep: *{sebep}*")


@bot.command(name="ban")
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, sebep: str = "Belirtilmedi"):
    if not hiyerarsi_uygun(ctx, member):
        await ctx.send("⛔ Bu üyeyi yasaklamak için rolünün (ve botun rolünün) ondan yüksek olması gerekir!")
        return
    await member.ban(reason=sebep)
    await ctx.send(f"🔨 **{member.name}** sunucudan yasaklandı. Sebep: *{sebep}*")


# ───────────────────────── YARDIM MENÜSÜ ─────────────────────────
@bot.command(name="yardim", aliases=["yardım"])
async def yardim(ctx):
    e = emb("🤖 Ultimate Mega Bot v3.0 - Komut Merkezi",
            "Sunucuyu yönetmek ve eğlenmek için tüm komutlar (Türkçe & İngilizce karakter destekli):", discord.Color.green())
    e.add_field(name="⚡ 1. Oyun & Refleks", inline=False, value=(
        "• `!refleks` • `!hızlı-yaz` • `!milyoner [kategori]` • `!adam-asmaca [kategori]`\n"
        "• `!tahmin` / `!zar` / `!yazıtura` • `!satranç` / `!gartic`\n"
        "• `!oyun-iptal` - Kanaldaki takılı kalan oyunları kapatır"))
    e.add_field(name="👤 2. Üye & Profil", inline=False, value=(
        "• `!seviye` / `!ses-seviye` / `!sıralama` / `!profil`\n"
        "• `!kullanıcı-bilgi` / `!sunucu-bilgi` / `!sayaç` / `!ping`\n"
        "• `!afk <sebep>` • `!öneri <mesaj>` • `!dm-kapat` / `!dm-aç`"))
    e.add_field(name="🚪 3. Ses Odaları", inline=False, value=(
        "• `!git @kullanıcı` • `!oda-kapat` / `!oda-aç`\n"
        "• *'➕ Oda Oluştur' veya '➕ Among Us Odası'na girerek özel oda açabilirsin.*"))
    e.add_field(name="🔐 4. Doğrulama (Yönetici)", inline=False, value=(
        "• `!dogrulama` - Durumu gösterir\n"
        "• `!dogrulama-ac` / `!dogrulama-kapat`\n"
        "• `!dogrulama-ceza <kick|yok>` • `!dogrulama-baslat @üye`"))
    e.add_field(name="🛠️ 5. Yönetim & Yetkili", inline=False, value=(
        "• `!refleks-kanal #kanal` • `!3saatliksoru #kanal` • `!kurulum` • `!autorol-ayarla <@rol>`\n"
        "• `!rol-mesaj <@rol> <mesaj>` • `!rol-mesaj-kapat` / `!rol-mesaj-aç` • `!çekiliş <sn> <ödül>`\n"
        "• `!uyarı` / `!uyarılar` / `!uyarı-sil`\n"
        "• `!yavaşmod <sn>` / `!kilit` / `!aç` / `!kanal-aç` / `!sil` / `!kick` / `!ban`"))
    e.set_footer(text="Ultimate Mega Bot v3.0 • Optimize edilmiş sürüm")
    await ctx.send(embed=e)


if __name__ == "__main__":
    keep_alive()
    bot.run(os.environ["DISCORD_TOKEN"])
