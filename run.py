import aiohttp
import asyncio
import base64
import os
import re
from colorama import Fore, init
from tqdm import tqdm

init(autoreset=True)

# ================== CONFIG ==================
def clear():
    os.system("cls" if os.name == "nt" else "clear")

def banner():
    clear()
    print(Fore.RED + """
               01011010 01000101 01001110 01011010 01000001

_|_|_|_|_|  _|_|_|_|  _|      _|  _|_|_|_|_|    _|_|
      _|    _|        _|_|    _|        _|    _|    _|
    _|      _|_|_|    _|  _|  _|      _|      _|_|_|_|
  _|        _|        _|    _|_|    _|        _|    _|
_|_|_|_|_|  _|_|_|_|  _|      _|  _|_|_|_|_|  _|    _|

   01011010 01000101 01001110 01011010 01000001

           🔥 copy emojis by zenza 🔥
    """)

# ================= User Input =================
banner()
USER_TOKEN = input(Fore.RED + "\n┌──(little𓆩⟡𓆪Enter Token User)\n└─💀) : ").strip()
SOURCE_GUILD_ID = int(input(Fore.RED + "\n┌──(little𓆩⟡𓆪Enter Source Server (Guild ID)\n└─☠️) : ").strip())
TARGET_GUILD_ID = int(input(Fore.RED + "\n┌──(little𓆩⟡𓆪Enter Target Server (Guild ID)\n└─🦴) : ").strip())
SKIP_SAVE = input(Fore.CYAN + "⏩ Skip saving emojis to disk? (y/n): ").strip().lower() == "y"

HEADERS = {"Authorization": USER_TOKEN}
SEM = asyncio.Semaphore(3)

# ================= Safe Request =================
async def fetch(session, url, method="GET", data=None, max_attempts=5):
    async with SEM:
        for attempt in range(1, max_attempts + 1):
            try:
                async with session.request(method, url, headers=HEADERS, json=data) as resp:
                    if resp.status == 429:
                        retry = await resp.json()
                        wait = retry.get("retry_after", 1)
                        wait *= attempt
                        print(Fore.YELLOW + f"⚠️ Rate limited, waiting {wait}s for {url}")
                        await asyncio.sleep(wait)
                        continue
                    if resp.status in [200, 201]:
                        try:
                            return await resp.json()
                        except:
                            return None
                    return None
            except Exception as e:
                print(Fore.RED + f"❌ Request error: {e}")
                await asyncio.sleep(2)
        return None

# ================== Emojis ==================
async def clone_emojis(session):
    # ดึง emoji จาก source server
    emojis = await fetch(session, f"https://discord.com/api/v10/guilds/{SOURCE_GUILD_ID}/emojis")
    if not emojis:
        print(Fore.RED + "❌ No emojis found in source server!")
        return

    # ดึงข้อมูล guild target
    guild_info = await fetch(session, f"https://discord.com/api/v10/guilds/{TARGET_GUILD_ID}")
    if not guild_info:
        print(Fore.RED + "❌ Failed to fetch target server info!")
        return
    emoji_limit = guild_info.get("emoji_limit", 50)
    print(Fore.CYAN + f"🎯 Target server emoji limit: {emoji_limit}")

    # เตรียมโฟลเดอร์เก็บไฟล์
    base_path = None
    if not SKIP_SAVE:
        base_path = input(Fore.CYAN + "📂 Enter folder to save emojis: ").strip()
        static_path = os.path.join(base_path, "static")
        animated_path = os.path.join(base_path, "animated")
        os.makedirs(static_path, exist_ok=True)
        os.makedirs(animated_path, exist_ok=True)

    # นับ emoji ที่มีอยู่แล้วใน target
    target_emojis = await fetch(session, f"https://discord.com/api/v10/guilds/{TARGET_GUILD_ID}/emojis") or []
    used_slots = len(target_emojis)

    success_count = 0
    fail_count = 0

    for emoji in tqdm(emojis, desc="Emojis", colour="red"):
        if used_slots >= emoji_limit:
            print(Fore.YELLOW + f"⚠️ Emoji limit reached ({emoji_limit}), stopping upload!")
            break

        is_animated = emoji.get("animated")
        ext = "gif" if is_animated else "png"
        emoji_url = f"https://cdn.discordapp.com/emojis/{emoji['id']}.{ext}"

        async with SEM:
            async with session.get(emoji_url) as resp:
                if resp.status != 200:
                    print(Fore.RED + f"❌ Failed to download {emoji['name']}")
                    fail_count += 1
                    continue
                img = await resp.read()

        # Save to disk
        if not SKIP_SAVE and base_path:
            safe_name = re.sub(r'[^a-zA-Z0-9_]', '_', emoji["name"])
            folder = animated_path if is_animated else static_path
            file_path = os.path.join(folder, f"{safe_name}.{ext}")
            with open(file_path, "wb") as f:
                f.write(img)

        # Upload to target server (handle name conflict)
        b64 = base64.b64encode(img).decode()
        name = emoji["name"]
        attempt = 1
        result = None
        while attempt <= 3:  # ลองเปลี่ยนชื่อไม่เกิน 3 ครั้ง
            data = {"name": name, "image": f"data:image/{ext};base64,{b64}"}
            result = await fetch(session, f"https://discord.com/api/v10/guilds/{TARGET_GUILD_ID}/emojis", method="POST", data=data)
            if result:
                break
            name = f"{emoji['name']}_{attempt}"
            attempt += 1

        if result:
            success_count += 1
            used_slots += 1
        else:
            print(Fore.RED + f"❌ Failed to upload {emoji['name']}")
            fail_count += 1

    # Final summary
    print(Fore.GREEN + f"\n✅ Successfully cloned {success_count} emojis!")
    if fail_count > 0:
        print(Fore.RED + f"❌ Failed {fail_count} emojis!")

# ================== Main ==================
async def main():
    async with aiohttp.ClientSession() as session:
        await clone_emojis(session)

asyncio.run(main())
