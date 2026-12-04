import os
import json
import time
import shutil
import random
import asyncio
import discord
from discord.ext import commands, tasks
from gtts import gTTS
from keep_alive import keep_alive

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

VERI_DOSYASI = "bot_verileri.json"
veri_degisti = False


def tr_lower(metin: str) -> str:
Evet, bunu yapabilir. Bunu gerçekleştirmek için botun ses kanalına bağlanıp metni sese çevirerek (`gTTS`) oynatması ve ardından kanaldan çıkması gerekir.

### 1. `requirements.txt` Güncellemesi
Ses dosyası oynatabilmek ve Türkçe seslendirme yapabilmek için GitHub'daki **`requirements.txt`** dosyana **`gTTS`** ve **`PyNaCl`** kütüphanelerini ekle:

```text
discord.py
flask
gTTS
PyNaCl
