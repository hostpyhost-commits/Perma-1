#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
⚡ ULTRA-LIGHTWEIGHT RENDER NC BOT (24/7 RENDER 512MB COMPATIBLE) ⚡
- 100% ENV Driven (No hardcoded tokens)
- 1 NC every 2 seconds (Continuous Non-Stop Relay)
- Built-in Keep-Alive HTTP Server on Port 10000 (Render + UptimeRobot)
- Daily 6:00 PM IST Zero-Downtime Memory & Storage Purge
- Real-time 512 MB Render RAM Monitor with '! usage' Command
"""

import os
import re
import sys
import html
import json
import hmac
import hashlib
import zlib
import base64
import time
import random
import asyncio
import datetime
import gc
from typing import Set, List, Dict

# 1. Load .env file automatically
def load_env(path=".env"):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip(), v.strip().strip('"').strip("'")
                        if k not in os.environ:
                            os.environ[k] = v
        except Exception:
            pass

load_env()

# 2. Configuration from Environment Variables (No hardcoded tokens)
try:
    OWNER_ID = int(os.environ.get("OWNER_ID", "0").strip() or 0)
except Exception:
    OWNER_ID = 0

_raw_tokens = os.environ.get("BOT_TOKENS", "")
BOT_TOKENS: List[str] = [
    t.strip()
    for t in re.split(r"[,\r\n]+", _raw_tokens)
    if t.strip() and ":" in t and not t.strip().startswith("YOUR_")
]

PORT = int(os.environ.get("PORT", "10000"))
# ⚡ 500% BYPASS: Render automatically provides RENDER_EXTERNAL_URL (e.g. https://my-bot.onrender.com)
RENDER_EXTERNAL_URL = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
BOT_START_TIME = time.time()
active_tasks: Dict[int, asyncio.Event] = {}
active_nc_names: Dict[int, str] = {}
group_meta_cache: Dict[int, Dict[str, str]] = {}
_last_alert_ts: Dict[int, float] = {}
seen_update_ids: Set[int] = set()
TOTAL_NAME_CHANGES = 0
GLOBAL_BOT_IDX = 0
SPEED_MODE = "perma"  # "perma" = Guaranteed <3.3GB/month (Smart 24h Auto-Pacer) | "turbo" = War speed

# 2.0 Hard Persistent Daily Bandwidth Shield + 24-Hour Smart Auto-Pacer
DAILY_SOFT_MB = 105.0  # Smooth 24h target (~3.08 GB/month — eliminates night-time Survival Hold!)
DAILY_SAFE_MB = 110.0  # Hard emergency ceiling (110 MB/day * 30 = 3.3 GB max)
DAILY_BW_FILE = "daily_bw.txt"
ACTIVE_NC_FILE = "active_nc.json"
STATE_CHAT_FILE = "state_chat.txt"
_bw_flush_counter = 0
avg_bytes_per_nc = 850.0  # Auto-adapts in real time to actual UTF-8 title byte size

try:
    STATE_CHAT_ID = int(os.environ.get("STATE_CHAT_ID", "0").strip() or 0)
except Exception:
    STATE_CHAT_ID = 0

if not STATE_CHAT_ID and os.path.exists(STATE_CHAT_FILE):
    try:
        with open(STATE_CHAT_FILE, "r", encoding="utf-8") as _sf:
            _sv = _sf.read().strip()
            if _sv and (_sv.lstrip("-").isdigit()):
                STATE_CHAT_ID = int(_sv)
    except Exception:
        pass

_state_msg_id: int = 0
_state_sync_lock: asyncio.Lock = None
cloud_sync_status: str = "♾️ Cloud ON"
active_task_objs: Dict[int, asyncio.Task] = {}
_http_client_ref: List = [None]
_last_tg_ok_ts: float = time.monotonic()
_client_created_ts: float = time.monotonic()
_watchdog_recycles: int = 0

def get_state_chat_id() -> int:
    return STATE_CHAT_ID if STATE_CHAT_ID else OWNER_ID

def _create_fresh_http_client():
    import httpx
    limits = httpx.Limits(max_keepalive_connections=20, max_connections=50, keepalive_expiry=25.0)
    return httpx.AsyncClient(timeout=15.0, limits=limits, http2=False)

def get_http_client():
    if _http_client_ref[0] is None:
        _http_client_ref[0] = _create_fresh_http_client()
    return _http_client_ref[0]

async def recycle_http_client(reason: str = "Scheduled 6h Recycle"):
    global _client_created_ts
    old_client = _http_client_ref[0]
    new_client = _create_fresh_http_client()
    _http_client_ref[0] = new_client
    _client_created_ts = time.monotonic()
    print(f"♻️ [HTTP Pool Recycled] {reason}")
    if old_client is not None:
        async def _close_later(c):
            await asyncio.sleep(5.0)
            try:
                await c.aclose()
            except Exception:
                pass
        asyncio.create_task(_close_later(old_client))
    return new_client

def load_daily_bw() -> Dict:
    today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    if os.path.exists(DAILY_BW_FILE):
        try:
            with open(DAILY_BW_FILE, "r", encoding="utf-8") as f:
                raw = f.read().strip()
            if "," in raw:
                d_str, b_str = raw.split(",", 1)
                if d_str.strip() == today and b_str.strip().isdigit():
                    return {"date": today, "bytes": int(b_str.strip())}
        except Exception:
            pass
    return {"date": today, "bytes": 0}

daily_bw = load_daily_bw()

def save_daily_bw():
    try:
        with open(DAILY_BW_FILE, "w", encoding="utf-8") as f:
            f.write(f"{daily_bw['date']},{daily_bw['bytes']}\n")
    except Exception:
        pass

def add_wire_bytes(estimated_bytes: int):
    global _bw_flush_counter
    today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    if daily_bw["date"] != today:
        daily_bw["date"] = today
        daily_bw["bytes"] = 0
        save_daily_bw()
    daily_bw["bytes"] += estimated_bytes
    _bw_flush_counter += 1
    if _bw_flush_counter >= 200:
        _bw_flush_counter = 0
        save_daily_bw()

def get_daily_mb() -> float:
    today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    if daily_bw["date"] != today:
        return 0.0
    return round(daily_bw["bytes"] / (1024 * 1024), 2)

def get_smart_pacer_gap():
    """
    24-Hour Smart Auto-Pacer:
    Measures remaining MB and remaining UTC seconds today + live UTF-8 byte cost per rename.
    Spreads speed evenly across all 24 hours so Survival Hold never triggers unexpectedly!
    Returns (global_gap_sec, effective_rps).
    """
    mb = get_daily_mb()
    if mb >= 109.0:
        return 4.0, 0.25

    now_utc = datetime.datetime.utcnow()
    sec_elapsed = now_utc.hour * 3600 + now_utc.minute * 60 + now_utc.second
    sec_remaining = max(60, 86400 - sec_elapsed)

    used_bytes = daily_bw["bytes"] if daily_bw["date"] == now_utc.strftime("%Y-%m-%d") else 0
    target_bytes = int(DAILY_SOFT_MB * 1024 * 1024)
    poll_reserve = int((sec_remaining / 3.0) * 320)
    rem_nc_bytes = max(0, target_bytes - used_bytes - poll_reserve)

    allowed_bps = rem_nc_bytes / float(sec_remaining)
    raw_rps = allowed_bps / max(450.0, avg_bytes_per_nc)
    # Clamp between smooth 0.45 req/s floor and 1.55 req/s ceiling
    rps = max(0.45, min(1.55, raw_rps))
    return round(1.0 / rps, 3), round(rps, 2)

def get_shield_tier() -> str:
    mb = get_daily_mb()
    if mb >= 109.0:
        return "🔒 Survival Hold (0.25/s)"
    _, rps = get_smart_pacer_gap()
    return f"🧠 Auto-Pacer ({rps}/s)"

def get_per_gc_cadence_str() -> str:
    count = max(1, len(active_tasks))
    if SPEED_MODE == "turbo":
        sec = 0.72 if count <= 2 else max(0.85, round(count * 0.35, 1))
    else:
        gap, _ = get_smart_pacer_gap()
        sec = max(0.95, round(count * gap, 1))
    return f"~{sec}s / GC ({count} Live)"

def get_monthly_proj_gb() -> float:
    count = len(active_tasks)
    if count == 0:
        return 0.3
    mb = get_daily_mb()
    if SPEED_MODE == "turbo":
        est_daily_mb = min(350.0, count * 32.0)
    else:
        if mb >= 109.0:
            est_daily_mb = 112.0
        elif count == 1:
            est_daily_mb = 48.0
        elif count <= 3:
            est_daily_mb = 75.0
        else:
            est_daily_mb = DAILY_SOFT_MB  # 24h Smart Auto-Pacer (~105 MB/day = ~3.08 GB/month)
    return round((max(mb, est_daily_mb) * 30.0) / 1024.0, 2)

# 2.1 Lightweight Known Group Tracker (Zero-Storage, < 1 KB)
KNOWN_GROUPS_FILE = "known_groups.txt"
SUDO_USERS_FILE = "sudo_users.txt"

def load_known_groups() -> Set[int]:
    groups: Set[int] = set()
    if os.path.exists(KNOWN_GROUPS_FILE):
        try:
            with open(KNOWN_GROUPS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        groups.add(int(line))
        except Exception:
            pass
    return groups

def save_known_group(chat_id: int):
    global known_groups
    if chat_id not in known_groups:
        known_groups.add(chat_id)
        try:
            with open(KNOWN_GROUPS_FILE, "a", encoding="utf-8") as f:
                f.write(f"{chat_id}\n")
        except Exception:
            pass

known_groups: Set[int] = load_known_groups()

# 2.2 Sudo Users Management (Pure Zero-Storage, In-Memory + Text File)
def load_sudo_users() -> Set[int]:
    sudos: Set[int] = set()
    # From ENV
    raw_sudos = os.environ.get("SUDO_USERS", "")
    for s in re.split(r"[,\s]+", raw_sudos):
        s = s.strip()
        if s.isdigit():
            sudos.add(int(s))
    # From file
    if os.path.exists(SUDO_USERS_FILE):
        try:
            with open(SUDO_USERS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.isdigit():
                        sudos.add(int(line))
        except Exception:
            pass
    return sudos

def save_sudo_users_file():
    global sudo_users
    try:
        with open(SUDO_USERS_FILE, "w", encoding="utf-8") as f:
            for uid in sorted(list(sudo_users)):
                f.write(f"{uid}\n")
    except Exception:
        pass

sudo_users: Set[int] = load_sudo_users()

def is_owner(uid: int) -> bool:
    return bool(OWNER_ID and uid == OWNER_ID)

def is_sudo_or_owner(uid: int) -> bool:
    if not OWNER_ID:
        return True
    return uid == OWNER_ID or uid in sudo_users

# 3. Real Render 512 MB RAM Measurement
def get_ram_mb() -> float:
    try:
        with open("/proc/self/statm", "r") as f:
            return round(int(f.read().split()[1]) * 4096 / (1024 * 1024), 2)
    except Exception:
        try:
            import resource
            return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 2)
        except Exception:
            return 18.2

daily_reset_stats = {
    "last_reset_time": "Aaj shaam 6:00 PM IST ko auto-reset hoga",
    "last_reset_freed": 0,
    "last_ram_after": 0.0,
    "total_resets_done": 0,
}

def get_next_reset_str() -> str:
    now_ist = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
    target = now_ist.replace(hour=18, minute=0, second=0, microsecond=0)
    if now_ist >= target:
        target += datetime.timedelta(days=1)
    diff = target - now_ist
    h, rem = divmod(int(diff.total_seconds()), 3600)
    m = rem // 60
    return f"{target.strftime('%d-%b 18:00 IST')} ({h}h {m}m baaki)"

# 4. Daily 6:00 PM Storage & Cache Flush (Bina Ruke / Zero-Downtime)
def perform_memory_and_storage_purge(reason: str = "Daily 6:00 PM Purge"):
    global seen_update_ids, daily_reset_stats
    ram_before = get_ram_mb()

    # Trim seen updates
    if len(seen_update_ids) > 50:
        seen_update_ids = set(sorted(list(seen_update_ids))[-50:])

    # Clean finished chat events
    dead_chats = [cid for cid, ev in list(active_tasks.items()) if ev.is_set()]
    for cid in dead_chats:
        active_tasks.pop(cid, None)

    # Clean /tmp and __pycache__
    for p in ["/tmp", "__pycache__"]:
        try:
            if os.path.isdir(p):
                for f in os.listdir(p):
                    fp = os.path.join(p, f)
                    if os.path.isfile(fp) and f.startswith(("tmp", "httpx", "py")):
                        os.remove(fp)
        except Exception:
            pass

    collected = gc.collect(2)
    # ⚡ C-LEVEL MEMORY PURGE: Force Linux kernel to reclaim unmapped heap memory immediately
    try:
        import ctypes
        libc = ctypes.CDLL("libc.so.6")
        libc.malloc_trim(0)
    except Exception:
        pass

    ram_after = get_ram_mb()
    now_ist = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%d-%b %H:%M:%S IST")

    daily_reset_stats["last_reset_time"] = now_ist
    daily_reset_stats["last_reset_freed"] = collected
    daily_reset_stats["last_ram_after"] = ram_after
    daily_reset_stats["total_resets_done"] += 1

    print(f"🧹 [{reason}] {now_ist} | Freed: {collected} items | RAM: {ram_after} MB / 512 MB")

daily_report_baseline = {"renames": 0}

async def send_daily_night_report(client, token: str, manual: bool = False):
    """Sends the 10:00 PM IST Daily Night Digest to Owner DM with a 1-tap Control Panel button."""
    if not OWNER_ID or not client or not token:
        return
    renames_today = max(0, TOTAL_NAME_CHANGES - daily_report_baseline["renames"])
    if not manual:
        daily_report_baseline["renames"] = TOTAL_NAME_CHANGES

    ram_used = get_ram_mb()
    pct = round((ram_used / 512.0) * 100, 1)
    uptime_sec = int(time.time() - BOT_START_TIME)
    d_up, rem = divmod(uptime_sec, 86400)
    h_up, rem = divmod(rem, 3600)
    m_up = rem // 60
    up_str = f"{d_up}d {h_up}h {m_up}m" if d_up > 0 else f"{h_up}h {m_up}m"
    now_ist = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%d-%b %I:%M %p IST")

    digest_text = (
        f"▛▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▜\n"
        f"   🌙 𝐃𝐀𝐈𝐋𝐘 𝐍𝐈𝐆𝐇𝐓 𝐑𝐄𝐏𝐎𝐑𝐓\n"
        f"▙▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▟\n"
        f"  🕒 `{now_ist}`\n\n"
        f"───〔 𝐓𝐎𝐃𝐀𝐘'𝐒 𝐒𝐔𝐌𝐌𝐀𝐑𝐘 〕───\n"
        f"  ◈ 𝐓𝐨𝐝𝐚𝐲 𝐃𝐚𝐭𝐚 : `{get_daily_mb()} MB` / `{int(DAILY_SAFE_MB)} MB`\n"
        f"  ◈ 𝟑𝟎𝐝 𝐏𝐫𝐨𝐣   : `~{get_monthly_proj_gb()} GB / 5.0 GB`\n"
        f"  ◈ 𝐒𝐡𝐢𝐞𝐥𝐝     : `{get_shield_tier()}`\n"
        f"  ◈ 𝐑𝐞𝐧𝐚𝐦𝐞𝐬    : `+{renames_today}` today (`{TOTAL_NAME_CHANGES}` total)\n"
        f"  ◈ 𝐀𝐜𝐭𝐢𝐯𝐞 𝐆𝐂𝐬 : `{len(active_tasks)}` / `{len(known_groups)}` Live\n"
        f"  ◈ 𝐑𝐀𝐌 / 𝐔𝐩   : `{ram_used} MB` ({pct}%) | `{up_str}`\n\n"
        f"▚▚ ʜᴏꜱᴛᴇᴅ ʙʏ KYAMAT • 24×7 ᴀᴜᴛᴏ-ᴘɪʟᴏᴛ ▞▞"
    )
    kb = {"inline_keyboard": [[{"text": "🎮 Open Control Panel", "callback_data": "pnl:home"}, {"text": "📊 Full Monitor", "callback_data": "pnl:stats"}]]}
    await send_msg(client, token, OWNER_ID, digest_text, disable_preview=True, reply_markup=kb)

async def daily_memory_cleaner_worker(client=None, primary_token: str = ""):
    last_daily_date = ""
    last_report_date = ""
    while True:
        try:
            await asyncio.sleep(60)
            ist_now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
            today_str = ist_now.strftime("%Y-%m-%d")

            # Daily at 6:00 PM (18:00 IST) — Zero-Downtime RAM Purge
            if ist_now.hour == 18 and last_daily_date != today_str:
                last_daily_date = today_str
                perform_memory_and_storage_purge("Daily 6:00 PM IST Auto-Purge")
            # Daily at 10:00 PM (22:00 IST) — Auto Daily Night Digest to Owner DM
            elif ist_now.hour == 22 and last_report_date != today_str:
                last_report_date = today_str
                if client and primary_token and OWNER_ID:
                    asyncio.create_task(send_daily_night_report(client, primary_token, manual=False))
            # Gentle hourly collect at minute 0
            elif ist_now.minute == 0:
                perform_memory_and_storage_purge("Hourly Memory Sweep")
        except Exception:
            await asyncio.sleep(60)

# 5. Ultra-Stylish Name Generator (Cyber-Gothic Imperial Aesthetic)
DECORATORS = [
    ("◢█◣ ⟨ ", " ⟩ ◢█◣"),
    ("❖═━•〔 ", " 〕•━═❖"),
    ("⚡ 𓊈 ⚔️ ", " ⚔️ 𓊉 ⚡"),
    ("👑 ⟨⟨ ", " ⟩⟩ 👑"),
    ("🔱 ⟦ ", " ⟧ 🔱"),
    ("✦ ━━〔 ", " 〕━━ ✦"),
    ("💀 𓆩 ", " 𓆪 💀"),
    ("🔥 ⟨ ", " ⟩ 🔥"),
    ("🌌 ⟦ ✦ ", " ✦ ⟧ 🌌"),
    ("⚔️ 𓊈 ", " 𓊉 ⚔️"),
    ("⚜️ ═━〔 ", " 〕━═ ⚜️"),
    ("❄️ ⟨⟨ ", " ⟩⟩ ❄️"),
]
SUFFIXES = ["⚡", "👑", "🔱", "💎", "🔥", "⚔️", "🌪️", "✦", "💥", "💫", "🐉", "☄️"]
HEAVY_DECORATORS = [
    ("🔥 ⟨ 👑 ", " ⟩ 🔥"),
    ("🔱 ⟦ 👑 ", " ⟧ 🔱"),
    ("⚡ 𓊈 👑 ", " 𓊉 ⚡"),
    ("👑 ⟨⟨ ", " ⟩⟩ 👑"),
    ("⚔️ 𓊈 👑 ", " 𓊉 ⚔️"),
    ("💀 𓆩 👑 ", " 𓆪 💀"),
    ("⚜️ ⟦ 👑 ", " ⟧ ⚜️"),
    ("🌌 ⟨ 👑 ", " ⟩ 🌌"),
]

# Master 56-Emoji Single-Codepoint Pool (hearts + fire + gems + skulls + cosmic + nature — ALL fonts rotate EVERY emoji!)
ALL_DYNAMIC_EMOJIS = [
    "🩷", "❤", "🧡", "💛", "💚", "🩵", "💙", "💜", "🖤", "🤍", "🤎", "💖", "💝", "💘", "💗", "💓",
    "🩸", "🔥", "⚡", "💀", "👑", "🔱", "💥", "☄", "🌪", "😈", "🐉", "👾", "🎯", "💣", "🦇", "🐍",
    "💠", "💎", "🧿", "🔮", "🌟", "✨", "🦋", "🌸", "🌺", "🌹", "🍀", "🌙", "💫", "🪐", "❄", "🌈",
    "🌝", "🌚", "👽", "👻", "🚀", "🐯", "🦁", "🦅",
]

def _build_dynamic_wall_pack():
    """Generates one of the 6 Heavy Wall styles using ANY fresh emojis from the 56-emoji master pool every NC."""
    style_id = random.randint(1, 6)
    if style_id == 1:
        # Style 1: Single dynamic emoji wall (𒐫𒐫𒐫<E>)
        e = random.choice(ALL_DYNAMIC_EMOJIS)
        return "", f"𒐫𒐫𒐫{e}", ""
    if style_id == 2:
        # Style 2: 6-Emoji multi-color dynamic wall (࿐ 𒀰𒐫...)
        cols = random.sample(ALL_DYNAMIC_EMOJIS, 6)
        unit = "".join(f"𒀰𒐫𒀰𒐫𒀰𒐫{c}" for c in cols)
        return "࿐ ", unit, ""
    if style_id == 3:
        # Style 3: Solid 𒈙 wall with 2 fresh random emojis
        e1, e2 = random.sample(ALL_DYNAMIC_EMOJIS, 2)
        return f"{e1} ", "𒈙", f" {e2}"
    if style_id == 4:
        # Style 4: Dual-alternating dynamic emoji wall (𒐫𒐫𒐫<E1>𒐫𒐫𒐫<E2>)
        e1, e2 = random.sample(ALL_DYNAMIC_EMOJIS, 2)
        return "", f"𒐫𒐫𒐫{e1}𒐫𒐫𒐫{e2}", ""
    if style_id == 5:
        # Style 5: Aesthetic ༊࿐ 𒐫 wall with 2 fresh random emojis
        a1, a2 = random.sample(ALL_DYNAMIC_EMOJIS, 2)
        return f"༊࿐ {a1} ｡˚ ° ", "𒐫", f" {a2}"
    # Style 6: Dynamic ANY-emoji wall + dynamic bracket icon (𒐫𒐫𒐫<E1>... ❮<E2>❯)
    e1, e2 = random.sample(ALL_DYNAMIC_EMOJIS, 2)
    return "", f"𒐫𒐫𒐫{e1}", f" ❮{e2}❯"

def make_stylish_name(base: str, last_cache: List[str]) -> str:
    # Telegram setChatTitle strict limit is 128 characters!
    # If user manually pasted a giant wall (>=70 chars or containing 𒐫/𒈙), keep it intact with 1-emoji rotation.
    if len(base) >= 70 or "𒐫" in base or "𒈙" in base:
        core = base[:125].strip()
        for _ in range(15):
            suf = random.choice(SUFFIXES + ALL_DYNAMIC_EMOJIS)
            styled = (f"{suf} {core}" if random.random() < 0.5 else f"{core} {suf}")[:128].strip()
            if styled != last_cache[0]:
                last_cache[0] = styled
                return styled
        return f"{core} {random.choice(SUFFIXES)}"[:128].strip()

    # Always automatically rotate all 6 Heavy Wall Fonts with fresh dynamic colors & emojis every NC!
    for _ in range(15):
        lead, unit, end_tag = _build_dynamic_wall_pack()
        dec = random.choice(HEAVY_DECORATORS)
        suf = random.choice(SUFFIXES + ALL_DYNAMIC_EMOJIS)
        prefix = f"{dec[0]}{base} {lead}"
        closing = f"{end_tag}{dec[1]} {suf}"
        avail = max(0, 128 - len(prefix) - len(closing))
        wall = (unit * ((avail // max(1, len(unit))) + 2))[:avail]
        styled = f"{prefix}{wall}{closing}"[:128].strip()
        if styled != last_cache[0]:
            last_cache[0] = styled
            return styled
    return f"{base} {random.choice(SUFFIXES)}"[:128].strip()

# 6. Global Token-Bucket Rate Gate & Non-Stop Multi-GC Engine
_rate_lock: asyncio.Lock = None  # Initialized inside running event loop
_next_slot_ts: float = 0.0

async def acquire_global_nc_slot(stop_event: asyncio.Event, last_gc_ts: float):
    global _rate_lock, _next_slot_ts
    if _rate_lock is None:
        _rate_lock = asyncio.Lock()

    if SPEED_MODE == "turbo":
        global_gap = 0.35
        per_gc_floor = 0.72
    else:
        # 🧠 24-Hour Smart Auto-Pacer (smooth speed all day, no sudden Survival Hold!)
        global_gap, _ = get_smart_pacer_gap()
        per_gc_floor = 0.95

    async with _rate_lock:
        now = time.monotonic()
        target_ts = max(now, _next_slot_ts + global_gap, last_gc_ts + per_gc_floor)
        _next_slot_ts = target_ts

    wait_sec = target_ts - time.monotonic()
    if wait_sec > 0:
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=wait_sec)
        except asyncio.TimeoutError:
            pass

async def nc_loop(client, chat_id: int, base: str, stop_event: asyncio.Event):
    global TOTAL_NAME_CHANGES, GLOBAL_BOT_IDX, avg_bytes_per_nc, _last_tg_ok_ts
    last_cache = [""]
    last_gc_ts = 0.0

    # Initial micro-jitter so 15-20 groups interleave smoothly on startup
    await asyncio.sleep(random.uniform(0.05, 0.9))

    while not stop_event.is_set():
        try:
            if not BOT_TOKENS:
                await asyncio.sleep(2.0)
                continue

            # Wait for our shared global token-bucket slot before firing
            await acquire_global_nc_slot(stop_event, last_gc_ts)
            if stop_event.is_set():
                break

            last_gc_ts = time.monotonic()
            new_title = make_stylish_name(base, last_cache)

            # Round-robin rotation across all configured BOT_TOKENS
            GLOBAL_BOT_IDX = (GLOBAL_BOT_IDX + 1) % len(BOT_TOKENS)
            token = BOT_TOKENS[GLOBAL_BOT_IDX]
            retry_delay = 0.0

            live_client = get_http_client()
            try:
                url = f"https://api.telegram.org/bot{token}/setChatTitle"
                raw_body = json.dumps({"chat_id": chat_id, "title": new_title}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                call_bytes = len(raw_body) + 380  # Body + TLS/TCP wire overhead
                add_wire_bytes(call_bytes)
                avg_bytes_per_nc = (avg_bytes_per_nc * 0.95) + (call_bytes * 0.05)
                resp = await live_client.post(
                    url,
                    content=raw_body,
                    headers={"Content-Type": "application/json", "Accept-Encoding": "gzip, deflate", "Connection": "keep-alive"},
                    timeout=3.5
                )
                data = resp.json()
                _last_tg_ok_ts = time.monotonic()
                if data.get("ok"):
                    TOTAL_NAME_CHANGES += 1
                else:
                    # Handle normal group -> supergroup migration automatically
                    mig_id = (data.get("parameters") or {}).get("migrate_to_chat_id")
                    if mig_id:
                        new_gid = int(mig_id)
                        active_tasks.pop(chat_id, None)
                        active_nc_names.pop(chat_id, None)
                        active_task_objs.pop(chat_id, None)
                        save_known_group(new_gid)
                        chat_id = new_gid
                        active_tasks[chat_id] = stop_event
                        active_nc_names[chat_id] = base
                        active_task_objs[chat_id] = asyncio.current_task()
                        asyncio.create_task(sync_cloud_state(live_client, BOT_TOKENS[0]))
                        continue

                    err_desc = (data.get("description") or "").lower()
                    if any(x in err_desc for x in ["rights", "admin", "forbidden", "kicked", "not a member"]):
                        active_tasks.pop(chat_id, None)
                        active_nc_names.pop(chat_id, None)
                        active_task_objs.pop(chat_id, None)
                        stop_event.set()
                        primary_tok = BOT_TOKENS[0]
                        asyncio.create_task(sync_cloud_state(live_client, primary_tok))
                        asyncio.create_task(
                            notify_owner_admin_alert(
                                live_client,
                                primary_tok,
                                chat_id,
                                "🚨 𝐁𝐎𝐓 𝐀𝐃𝐌𝐈𝐍 / 𝐑𝐈𝐆𝐇𝐓𝐒 𝐋𝐎𝐒𝐓",
                                [f"Reason: `{esc_md(data.get('description') or 'Admin rights removed')}`", "NC Status: `Auto-Stopped`"],
                            )
                        )
                        return
                    retry_after = (data.get("parameters") or {}).get("retry_after")
                    if retry_after:
                        retry_delay = float(retry_after)
            except Exception:
                retry_delay = 1.5

            if retry_delay > 0:
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=retry_delay + 0.2)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            break
        except Exception:
            await asyncio.sleep(2.0)

def spawn_nc_task(client, chat_id: int, nc_name: str, stop_ev: asyncio.Event):
    t = asyncio.create_task(nc_loop(client, chat_id, nc_name, stop_ev))
    active_task_objs[chat_id] = t
    return t

# 7. Helper to send messages + Markdown safety + Cloud Auto-Resume + Admin Alerts
def esc_md(text: str) -> str:
    if not text:
        return ""
    for ch in ("_", "*", "`", "["):
        text = text.replace(ch, f"\\{ch}")
    return text

async def send_msg(client, token: str, chat_id: int, text: str, disable_preview: bool = True, reply_markup: dict = None, parse_mode: str = "Markdown"):
    try:
        c = get_http_client()
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode, "disable_web_page_preview": disable_preview}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        resp = await c.post(url, json=payload, timeout=5.0)
        try:
            data = resp.json()
            if not data.get("ok"):
                fallback = {"chat_id": chat_id, "text": text, "disable_web_page_preview": disable_preview}
                if reply_markup:
                    fallback["reply_markup"] = reply_markup
                await c.post(url, json=fallback, timeout=5.0)
        except Exception:
            pass
    except Exception:
        pass

async def edit_msg(client, token: str, chat_id: int, message_id: int, text: str, reply_markup: dict = None, parse_mode: str = "Markdown"):
    try:
        c = get_http_client()
        url = f"https://api.telegram.org/bot{token}/editMessageText"
        payload = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        resp = await c.post(url, json=payload, timeout=5.0)
        try:
            data = resp.json()
            if not data.get("ok") and "not modified" not in (data.get("description") or "").lower():
                fallback = {"chat_id": chat_id, "message_id": message_id, "text": text, "disable_web_page_preview": True}
                if reply_markup:
                    fallback["reply_markup"] = reply_markup
                await c.post(url, json=fallback, timeout=5.0)
        except Exception:
            pass
    except Exception:
        pass

async def answer_callback(client, token: str, callback_id: str, text: str = "", show_alert: bool = False):
    try:
        c = get_http_client()
        url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
        await c.post(url, json={"callback_query_id": callback_id, "text": text, "show_alert": show_alert}, timeout=4.0)
    except Exception:
        pass

def save_local_nc_state():
    try:
        with open(ACTIVE_NC_FILE, "w", encoding="utf-8") as f:
            json.dump({str(k): v for k, v in active_nc_names.items()}, f, ensure_ascii=False)
    except Exception:
        pass

def load_local_nc_state() -> Dict[int, str]:
    res: Dict[int, str] = {}
    if os.path.exists(ACTIVE_NC_FILE):
        try:
            with open(ACTIVE_NC_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in data.items():
                    if str(k).lstrip("-").isdigit() and isinstance(v, str) and v.strip():
                        res[int(k)] = v.strip()
        except Exception:
            pass
    return res

def get_bot_self_id(token: str) -> int:
    try:
        return int(token.split(":", 1)[0].strip())
    except Exception:
        return 0

def _sign_state(token: str, json_blob: str) -> str:
    secret = f"MENTAL_PERMA_LOCK:{token}:{OWNER_ID}".encode("utf-8")
    return hmac.new(secret, json_blob.encode("utf-8"), hashlib.sha256).hexdigest()[:16]

def _verify_and_parse_state(token: str, pinned: dict):
    """
    Strictly verifies a pinned state message:
    1. MUST be sent by THIS exact bot (from.id == bot_self_id) — ignores everyone else's pins!
    2. MUST pass cryptographic HMAC-SHA256 signature bound to THIS bot token + OWNER_ID!
    3. MUST contain only valid group/supergroup IDs (gid < 0) where NC was launched.
    """
    if not isinstance(pinned, dict):
        return 0, None
    bot_id = get_bot_self_id(token)
    sender_id = (pinned.get("from") or {}).get("id")
    if bot_id and sender_id != bot_id:
        return 0, None

    txt = pinned.get("text") or ""
    compressed_mode = "#STATEZ:" in txt
    if not compressed_mode and "#STATE:" not in txt:
        return 0, None

    marker = "#STATEZ:" if compressed_mode else "#STATE:"
    payload_part = txt.split(marker, 1)[1].strip()
    if ":" not in payload_part:
        return 0, None
    sig, raw_data = payload_part.split(":", 1)
    sig = sig.strip()
    raw_data = raw_data.strip()

    expected_sig = _sign_state(token, raw_data)
    if not hmac.compare_digest(sig, expected_sig):
        return 0, None

    try:
        if compressed_mode:
            raw_json = zlib.decompress(base64.b64decode(raw_data.encode("ascii"))).decode("utf-8")
        else:
            raw_json = raw_data
        parsed = json.loads(raw_json)
        if not isinstance(parsed, dict):
            return 0, None
        clean_map: Dict[int, str] = {}
        for k, v in parsed.items():
            if str(k).lstrip("-").isdigit() and isinstance(v, str) and v.strip():
                gid = int(k)
                if gid < 0:  # Strictly group / supergroup IDs only
                    clean_map[gid] = v.strip()
        return int(pinned.get("message_id", 0)), clean_map
    except Exception:
        return 0, None

async def sync_cloud_state(client, token: str):
    """
    Tamper-Proof Zero-DB Cloud Auto-Resume:
    Saves active NC {chat_id: name} locally AND silently updates 1 compressed + signed pinned message
    locked strictly to THIS bot + OWNER_ID. Supports 50+ GCs even with giant 𒐫 lag-text names!
    """
    global _state_msg_id, _state_sync_lock, cloud_sync_status
    save_local_nc_state()
    target_chat = get_state_chat_id()
    if not target_chat:
        cloud_sync_status = "⚠️ Set OWNER_ID"
        return
    if _state_sync_lock is None:
        _state_sync_lock = asyncio.Lock()

    async with _state_sync_lock:
        c = get_http_client()
        try:
            payload_dict = {str(k): v for k, v in active_nc_names.items() if k < 0}
            json_blob = json.dumps(payload_dict, ensure_ascii=False, separators=(",", ":"))
            comp_b64 = base64.b64encode(zlib.compress(json_blob.encode("utf-8"), level=9)).decode("ascii")
            # Ensure Telegram 4096-char limit is never exceeded even with 100+ unique long names
            if len(comp_b64) > 3650:
                trimmed = {}
                for k, v in payload_dict.items():
                    trimmed[k] = v[:128]
                    cand = base64.b64encode(zlib.compress(json.dumps(trimmed, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), level=9)).decode("ascii")
                    if len(cand) > 3550:
                        trimmed.pop(k, None)
                        break
                    comp_b64 = cand

            sig = _sign_state(token, comp_b64)
            bot_id = get_bot_self_id(token)
            msg_text = (
                f"♾️ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 • 𝐀𝐔𝐓𝐎-𝐑𝐄𝐒𝐔𝐌𝐄\n"
                f"🔒 Locked: Bot #{bot_id} | Active GCs: {len(payload_dict)}\n"
                f"#STATEZ:{sig}:{comp_b64}"
            )

            # Discover existing pinned state message ONLY if sent & signed by THIS bot
            if not _state_msg_id:
                try:
                    r_chat = await c.get(f"https://api.telegram.org/bot{token}/getChat", params={"chat_id": target_chat}, timeout=5.0)
                    c_data = r_chat.json()
                    pinned = c_data.get("result", {}).get("pinned_message", {}) if c_data.get("ok") else {}
                    verified_mid, _ = _verify_and_parse_state(token, pinned)
                    if verified_mid:
                        _state_msg_id = verified_mid
                except Exception:
                    pass

            if _state_msg_id:
                r_edit = await c.post(
                    f"https://api.telegram.org/bot{token}/editMessageText",
                    json={"chat_id": target_chat, "message_id": _state_msg_id, "text": msg_text},
                    timeout=5.0,
                )
                ed_data = r_edit.json()
                if ed_data.get("ok") or "not modified" in (ed_data.get("description") or "").lower():
                    # Ensure it stays pinned in case another message was pinned later
                    try:
                        await c.post(
                            f"https://api.telegram.org/bot{token}/pinChatMessage",
                            json={"chat_id": target_chat, "message_id": _state_msg_id, "disable_notification": True},
                            timeout=4.0,
                        )
                    except Exception:
                        pass
                    cloud_sync_status = "♾️ Cloud ON"
                    return
                # Existing message was deleted or uneditable; recreate below
                _state_msg_id = 0

            r_send = await c.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": target_chat, "text": msg_text, "disable_notification": True},
                timeout=5.0,
            )
            sd_data = r_send.json()
            if sd_data.get("ok"):
                _state_msg_id = int(sd_data["result"]["message_id"])
                await c.post(
                    f"https://api.telegram.org/bot{token}/pinChatMessage",
                    json={"chat_id": target_chat, "message_id": _state_msg_id, "disable_notification": True},
                    timeout=5.0,
                )
                cloud_sync_status = "♾️ Cloud ON"
            else:
                desc = (sd_data.get("description") or "").lower()
                if "can't initiate" in desc or "blocked" in desc or "chat not found" in desc:
                    cloud_sync_status = "⚠️ DM /start bhejo!"
                else:
                    cloud_sync_status = "⚠️ Sync Retry..."
        except Exception:
            cloud_sync_status = "⚠️ Sync Retry..."

async def restore_cloud_state(client, token: str) -> Dict[int, str]:
    """Restores ONLY cryptographically verified NC GCs with 5x boot retry so Render restarts NEVER lose GCs."""
    global _state_msg_id, cloud_sync_status
    restored = load_local_nc_state()
    target_chat = get_state_chat_id()
    if not target_chat:
        return restored
    for delay in (0, 2, 4, 6, 10):
        if delay:
            await asyncio.sleep(delay)
        try:
            c = get_http_client()
            r_chat = await c.get(f"https://api.telegram.org/bot{token}/getChat", params={"chat_id": target_chat}, timeout=8.0)
            c_data = r_chat.json()
            if c_data.get("ok"):
                pinned = c_data.get("result", {}).get("pinned_message", {}) or {}
                verified_mid, cloud_map = _verify_and_parse_state(token, pinned)
                if verified_mid and cloud_map is not None:
                    _state_msg_id = verified_mid
                    cloud_sync_status = "♾️ Cloud ON"
                    return cloud_map
                # Chat reachable, no pinned state yet
                return restored
        except Exception:
            continue
    return restored

def _build_jump_link(chat_id: int) -> str:
    s = str(chat_id)
    if s.startswith("-100") and len(s) > 4:
        return f"https://t.me/c/{s[4:]}/1"
    return ""

async def cache_group_meta(client, token: str, chat_id: int, chat_obj: dict = None, force_fetch: bool = False):
    """Caches GC Title & Invite/Public Link while bot is admin so alerts still have the link even if bot is kicked."""
    if not chat_id or chat_id > 0:
        return
    meta = group_meta_cache.setdefault(chat_id, {"title": "", "link": ""})
    if chat_obj:
        if chat_obj.get("title"):
            meta["title"] = str(chat_obj.get("title"))
        if chat_obj.get("username"):
            meta["link"] = f"https://t.me/{chat_obj['username']}"
        if chat_obj.get("invite_link"):
            meta["link"] = str(chat_obj.get("invite_link"))

    if not force_fetch and meta.get("link") and meta.get("title"):
        return

    try:
        resp = await get_http_client().get(f"https://api.telegram.org/bot{token}/getChat", params={"chat_id": chat_id}, timeout=5.0)
        data = resp.json()
        if data.get("ok"):
            res = data.get("result", {})
            if res.get("title"):
                meta["title"] = str(res["title"])
            if res.get("username"):
                meta["link"] = f"https://t.me/{res['username']}"
            elif res.get("invite_link") and not meta.get("link"):
                meta["link"] = str(res["invite_link"])
    except Exception:
        pass

async def notify_owner_admin_alert(client, token: str, chat_id: int, title_banner: str, detail_lines: List[str], actor: dict = None, chat_obj: dict = None):
    """Sends an instant Cyber-HUD V4 Alert with GC Link + Actor Info directly to Owner DM."""
    if not OWNER_ID:
        return
    now = time.monotonic()
    # 30s dedup per chat_id so simultaneous my_chat_member + nc_loop errors don't double-ping
    if now - _last_alert_ts.get(chat_id, 0.0) < 30.0:
        return
    _last_alert_ts[chat_id] = now

    await cache_group_meta(client, token, chat_id, chat_obj=chat_obj, force_fetch=True)
    meta = group_meta_cache.get(chat_id, {})
    gc_title = esc_md(meta.get("title") or (chat_obj.get("title") if chat_obj else "") or f"Group {chat_id}")
    gc_link = meta.get("link") or ""
    jump_link = _build_jump_link(chat_id)

    link_line = gc_link if gc_link else (jump_link if jump_link else "Private GC (Link unavailable)")
    extra_jump = f"\n  ◈ 𝐉𝐮𝐦𝐩    : {jump_link}" if (gc_link and jump_link and gc_link != jump_link) else ""

    actor_str = "Unknown / Telegram System"
    if actor:
        fname = esc_md((actor.get("first_name") or "").strip())
        lname = esc_md((actor.get("last_name") or "").strip())
        full = (f"{fname} {lname}").strip() or "User"
        uname = f" (@{esc_md(actor['username'])})" if actor.get("username") else ""
        aid = actor.get("id", "")
        actor_str = f"{full}{uname} (`{aid}`)"

    now_ist = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%d-%b %I:%M:%S %p IST")
    details_block = "\n".join(f"  ◈ {ln}" for ln in detail_lines)

    alert_msg = (
        f"▛▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▜\n"
        f"   {title_banner}\n"
        f"▙▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▟\n\n"
        f"  ◈ 𝐆𝐂 𝐍𝐚𝐦𝐞 : *{gc_title}*\n"
        f"  ◈ 𝐆𝐂 𝐈𝐃   : `{chat_id}`\n"
        f"  ◈ 𝐆𝐂 𝐋𝐢𝐧𝐤 : {link_line}{extra_jump}\n"
        f"  ◈ 𝐁𝐲 𝐔𝐬𝐞𝐫 : {actor_str}\n"
        f"  ◈ 𝐓𝐢𝐦𝐞    : `{now_ist}`\n\n"
        f"───〔 𝐀𝐋𝐄𝐑𝐓 𝐃𝐄𝐓𝐀𝐈𝐋𝐒 〕───\n"
        f"{details_block}\n\n"
        f"▚▚ KAYAMAT• ᴘᴇʀᴍᴀ ꜱᴇᴄᴜʀɪᴛʏ ᴀʟᴇʀᴛ ▞▞"
    )
    await send_msg(client, token, OWNER_ID, alert_msg, disable_preview=True)
    if STATE_CHAT_ID and STATE_CHAT_ID != OWNER_ID:
        await send_msg(client, token, STATE_CHAT_ID, alert_msg, disable_preview=True)

ADMIN_RIGHT_LABELS = {
    "can_change_info": "Change GC Info (NC Right)",
    "can_delete_messages": "Delete Messages",
    "can_manage_chat": "Manage Chat",
    "can_invite_users": "Invite Users",
    "can_restrict_members": "Ban/Restrict Users",
    "can_pin_messages": "Pin Messages",
    "can_promote_members": "Add Admins",
    "can_manage_video_chats": "Manage Voice Chats",
}

async def handle_my_chat_member(client, token: str, mcm: dict):
    """Detects admin demotion, kick/removal, or admin rights modification in real time and alerts Owner DM."""
    c = mcm.get("chat") or {}
    if c.get("type") not in ("group", "supergroup"):
        return
    cid = c.get("id")
    if not cid:
        return
    save_known_group(cid)

    old_m = mcm.get("old_chat_member") or {}
    new_m = mcm.get("new_chat_member") or {}
    old_st = old_m.get("status", "")
    new_st = new_m.get("status", "")
    actor = mcm.get("from") or {}

    # Cache GC link immediately whenever bot is promoted/active as admin
    if new_st == "administrator":
        asyncio.create_task(cache_group_meta(client, token, cid, chat_obj=c, force_fetch=True))

    # Case 1: Demoted from Admin -> normal member
    if old_st == "administrator" and new_st in ("member", "restricted"):
        was_running = cid in active_tasks
        if was_running:
            active_tasks[cid].set()
            active_tasks.pop(cid, None)
            active_nc_names.pop(cid, None)
            asyncio.create_task(sync_cloud_state(client, token))
        await notify_owner_admin_alert(
            client, token, cid,
            "🚨 𝐁𝐎𝐓 𝐀𝐃𝐌𝐈𝐍 𝐇𝐀𝐓𝐀 𝐃𝐈𝐘𝐀!",
            [
                f"Change : `Administrator ➔ {new_st.upper()}`",
                f"NC Task: `{'Stopped (Admin Lost)' if was_running else 'Idle'}`",
            ],
            actor=actor,
            chat_obj=c,
        )
        return

    # Case 2: Kicked / Banned / Removed from GC
    if new_st in ("left", "kicked") and old_st in ("administrator", "member", "restricted"):
        was_running = cid in active_tasks
        if was_running:
            active_tasks[cid].set()
            active_tasks.pop(cid, None)
            active_nc_names.pop(cid, None)
            asyncio.create_task(sync_cloud_state(client, token))
        await notify_owner_admin_alert(
            client, token, cid,
            "🚨 𝐁𝐎𝐓 𝐆𝐂 𝐒𝐄 𝐑𝐄𝐌𝐎𝐕𝐄 / 𝐊𝐈𝐂𝐊!",
            [
                f"Change : `{old_st.upper()} ➔ {new_st.upper()}`",
                f"NC Task: `{'Stopped (Removed)' if was_running else 'Idle'}`",
            ],
            actor=actor,
            chat_obj=c,
        )
        return

    # Case 3: Admin rights modified while staying Administrator
    if old_st == "administrator" and new_st == "administrator":
        removed_rights = []
        added_rights = []
        for rk, rlabel in ADMIN_RIGHT_LABELS.items():
            ov = bool(old_m.get(rk, False))
            nv = bool(new_m.get(rk, False))
            if ov and not nv:
                removed_rights.append(rlabel)
            elif nv and not ov:
                added_rights.append(rlabel)

        if removed_rights or added_rights:
            lines = []
            if removed_rights:
                lines.append(f"❌ Removed: `{', '.join(removed_rights)}`")
            if added_rights:
                lines.append(f"✅ Added  : `{', '.join(added_rights)}`")
            # If Change GC Info right was revoked, stop NC gracefully
            if not bool(new_m.get("can_change_info", False)) and cid in active_tasks:
                active_tasks[cid].set()
                active_tasks.pop(cid, None)
                active_nc_names.pop(cid, None)
                asyncio.create_task(sync_cloud_state(client, token))
                lines.append("NC Task: `Stopped (Change Info Right Removed)`")
            await notify_owner_admin_alert(
                client, token, cid,
                "⚠️ 𝐁𝐎𝐓 𝐑𝐈𝐆𝐇𝐓𝐒 𝐂𝐇𝐀𝐍𝐆𝐄 𝐇𝐔𝐄!",
                lines,
                actor=actor,
                chat_obj=c,
            )

def build_usage_report_text() -> str:
    ram_used = get_ram_mb()
    total_ram = 512.0
    ram_free = round(max(0.0, total_ram - ram_used), 2)
    pct = round((ram_used / total_ram) * 100, 1)
    filled = min(10, max(1, int(pct / 10)))
    bar = "■" * filled + "□" * (10 - filled)

    uptime_sec = int(time.time() - BOT_START_TIME)
    h, rem = divmod(uptime_sec, 3600)
    m, s = divmod(rem, 60)
    uptime_str = f"{h}h {m}m {s}s"
    resume_target = "Owner DM" if not STATE_CHAT_ID else f"Log {STATE_CHAT_ID}"

    return (
        f"▛▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▜\n"
        f"   📊 KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 𝐌𝐎𝐍𝐈𝐓𝐎𝐑\n"
        f"▙▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▟\n"
        f"  ⚡ ꜱᴛᴀᴛᴜꜱ: `ONLINE • 24/7 PERMA`\n\n"
        f"───〔 𝐑𝐀𝐌 & 𝐒𝐓𝐎𝐑𝐀𝐆𝐄 〕───\n"
        f"  ◈ 𝐔𝐬𝐞𝐝 𝐑𝐀𝐌 : `{ram_used} MB` ({pct}%)\n"
        f"  ◈ 𝐅𝐫𝐞𝐞 𝐑𝐀𝐌 : `{ram_free} MB` ({round(100 - pct, 1)}%)\n"
        f"  ◈ 𝐌𝐞𝐭𝐞𝐫    : `[{bar}]`\n"
        f"  ◈ 𝐃𝐢𝐬𝐤     : `0.0 MB` (Pure RAM)\n\n"
        f"───〔 𝟓𝐆𝐁 𝐁𝐀𝐍𝐃𝐖𝐈𝐃𝐓𝐇 𝐒𝐇𝐈𝐄𝐋𝐃 〕───\n"
        f"  ◈ 𝐓𝐨𝐝𝐚𝐲    : `{get_daily_mb()} MB` / `{int(DAILY_SAFE_MB)} MB Cap`\n"
        f"  ◈ 𝐒𝐡𝐢𝐞𝐥𝐝   : `{get_shield_tier()}`\n"
        f"  ◈ 𝟑𝟎𝐝 𝐏𝐫𝐨𝐣 : `~{get_monthly_proj_gb()} GB / 5.0 GB`\n"
        f"  ◈ 𝐏𝐚𝐜𝐞     : `{get_per_gc_cadence_str()}`\n"
        f"  ◈ 𝐋𝐚𝐬𝐭 𝐏𝐮𝐫𝐠𝐞: `{daily_reset_stats['last_reset_time']}`\n"
        f"  ◈ 𝐍𝐞𝐱𝐭 𝐏𝐮𝐫𝐠𝐞: `{get_next_reset_str()}`\n\n"
        f"───〔 𝐍𝐂 𝐌𝐀𝐓𝐑𝐈𝐗 & 𝐒𝐄𝐂𝐔𝐑𝐈𝐓𝐘 〕───\n"
        f"  ◈ 𝐀𝐜𝐭𝐢𝐯𝐞   : `{len(active_tasks)}` / `{len(known_groups)}` GCs\n"
        f"  ◈ 𝐑𝐞𝐧𝐚𝐦𝐞𝐬  : `{TOTAL_NAME_CHANGES}`\n"
        f"  ◈ 𝐑𝐞𝐬𝐮𝐦𝐞   : `♾️ Signed Cloud ({resume_target})`\n"
        f"  ◈ 𝐃𝐢𝐠𝐞𝐬𝐭   : `🌙 Auto 10:00 PM IST ➔ DM`\n"
        f"  ◈ 𝐀𝐥𝐞𝐫𝐭𝐬   : `🚨 Admin/Rights ➔ Owner DM`\n"
        f"  ◈ 𝐆𝐞𝐚𝐫     : `{SPEED_MODE.upper()}` | 𝐁𝐨𝐭𝐬: `{len(BOT_TOKENS)}`\n"
        f"  ◈ 𝐒𝐮𝐝𝐨𝐬    : `{len(sudo_users)}` | 𝐔𝐩𝐭𝐢𝐦𝐞: `{uptime_str}`\n\n"
        f"▚▚ ʜᴏꜱᴛᴇᴅ ʙʏ KYAMAT • KAYAMAT ᴘᴇʀᴍᴀ ▞▞"
    )

def make_bar(pct: float, width: int = 8) -> str:
    clamped = max(0.0, min(100.0, float(pct)))
    filled = int(round((clamped / 100.0) * width))
    if clamped > 0 and filled == 0:
        filled = 1
    return "▰" * filled + "▱" * (width - filled)

def build_nc_god_menu(chat_id: int):
    is_live = chat_id in active_tasks
    status_line = "🟢 <b>ʀᴜɴɴɪɴɢ ʟɪᴠᴇ</b>" if is_live else "⚪ <b>ꜱᴛᴀɴᴅʙʏ</b>"
    live_target = active_nc_names.get(chat_id, "")
    target_row = f"\n▸ <b>𝐓𝐚𝐫𝐠𝐞𝐭</b> : <code>{html.escape(live_target[:26])}</code>" if is_live and live_target else ""

    gear_tag = "🛡️ PERMA • 24h Safe" if SPEED_MODE == "perma" else "🚀 TURBO • 0.72s War"
    pace_str = html.escape(get_per_gc_cadence_str())
    daily_mb = get_daily_mb()
    data_pct = round((daily_mb / max(1.0, DAILY_SAFE_MB)) * 100.0, 1)
    data_bar = make_bar(data_pct, 8)
    ram_used = get_ram_mb()
    ram_pct = round((ram_used / 512.0) * 100.0, 1)
    ram_bar = make_bar(ram_pct, 8)
    uptime_sec = int(time.time() - BOT_START_TIME)
    h, rem = divmod(uptime_sec, 3600)
    m = rem // 60

    text = (
        f"👑 <b>KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 𝐕𝟒</b>  〔 <code>⚡ GOD HUD</code> 〕\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<blockquote>🔥 <b>𝐋𝐈𝐕𝐄 𝐄𝐍𝐆𝐈𝐍𝐄 𝐓𝐄𝐋𝐄𝐌𝐄𝐓𝐑𝐘</b>\n"
        f"▸ <b>𝐒𝐭𝐚𝐭𝐮𝐬</b> : {status_line}{target_row}\n"
        f"▸ <b>𝐆𝐞𝐚𝐫</b>   : <code>{gear_tag}</code>\n"
        f"▸ <b>𝐏𝐚𝐜𝐞</b>   : <code>{pace_str}</code>  •  <b>𝐆𝐂𝐬</b> : <code>{len(active_tasks)} / {len(known_groups)}</code>\n"
        f"▸ <b>𝐄𝐧𝐠𝐢𝐧𝐞</b> : <code>6 Heavy Walls × 56 Live Emojis</code></blockquote>\n\n"
        f"<blockquote>📊 <b>𝐒𝐘𝐒𝐓𝐄𝐌 𝐆𝐀𝐔𝐆𝐄𝐒</b>\n"
        f"▸ <b>𝐃𝐚𝐭𝐚</b>  : <code>{data_bar}</code> <code>{daily_mb}/{int(DAILY_SAFE_MB)} MB</code> (<code>~{get_monthly_proj_gb()}GB/mo</code>)\n"
        f"▸ <b>𝐑𝐀𝐌</b>   : <code>{ram_bar}</code> <code>{ram_used}/512 MB</code> (<code>{ram_pct}%</code>)\n"
        f"▸ <b>𝐔𝐩𝐭𝐢𝐦𝐞</b>: <code>{h}h {m}m</code>  •  <b>𝐑𝐞𝐬𝐮𝐦𝐞</b>: <code>{html.escape(cloud_sync_status)}</code></blockquote>\n\n"
        f"<blockquote>⚡ <b>𝐂𝐎𝐌𝐌𝐀𝐍𝐃𝐒</b>\n"
        f"▸ <code>/nc &lt;name&gt;</code>\n"
        f"▸ <code>/nc stop</code>\n"
        f"▸ <code>/nc &lt;gc_id&gt; - &lt;name&gt;</code>\n"
        f"▸ <code>/nc &lt;gc_id&gt; - stop</code>\n"
        f"▸ <code>/allgc &lt;name&gt;</code>\n"
        f"▸ <code>/allgc stop</code>\n"
        f"▸ <code>/mode perma</code>\n"
        f"▸ <code>/mode turbo</code>\n"
        f"▸ <code>/panel</code>\n"
        f"▸ <code>/listgc</code>\n"
        f"▸ <code>/report</code>\n"
        f"▸ <code>/setlog</code>\n"
        f"▸ <code>! usage</code></blockquote>\n\n"
        f"❖ ʜᴏꜱᴛᴇᴅ ʙʏ <b>KAYAMATS</b>  •  <i>KAYAMAT ᴘᴇʀᴍᴀ 24×7</i> ❖"
    )

    if is_live:
        gear_btn = {"text": "🚀 Switch Turbo", "callback_data": "ncm:toggle_gear"} if SPEED_MODE == "perma" else {"text": "🛡️ Switch Perma", "callback_data": "ncm:toggle_gear"}
        row1 = [
            {"text": "🛑 Stop Here", "callback_data": "ncm:stop_here"},
            gear_btn,
        ]
    else:
        perma_lbl = "✅ 🛡️ PERMA" if SPEED_MODE == "perma" else "🛡️ PERMA"
        turbo_lbl = "✅ 🚀 TURBO" if SPEED_MODE == "turbo" else "🚀 TURBO"
        row1 = [
            {"text": perma_lbl, "callback_data": "ncm:mode:perma"},
            {"text": turbo_lbl, "callback_data": "ncm:mode:turbo"},
        ]

    kb = {
        "inline_keyboard": [
            row1,
            [
                {"text": f"📋 Active GCs ({len(active_tasks)})", "callback_data": "pnl:gcs"},
                {"text": "🎮 Full Panel", "callback_data": "pnl:home"},
            ],
            [
                {"text": "🔄 Refresh HUD", "callback_data": "ncm:refresh"},
            ],
        ]
    }
    return text, kb

def build_main_panel():
    ram_used = get_ram_mb()
    pct = round((ram_used / 512.0) * 100, 1)
    daily_mb = get_daily_mb()
    data_pct = round((daily_mb / max(1.0, DAILY_SAFE_MB)) * 100.0, 1)
    uptime_sec = int(time.time() - BOT_START_TIME)
    h, rem = divmod(uptime_sec, 3600)
    m = rem // 60
    perma_lbl = "✅ 🛡️ PERMA" if SPEED_MODE == "perma" else "🛡️ PERMA"
    turbo_lbl = "✅ 🚀 TURBO" if SPEED_MODE == "turbo" else "🚀 TURBO"

    text = (
        f"👑 <b>KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 𝐏𝐀𝐍𝐄𝐋</b>  〔 <code>🎮 OWNER</code> 〕\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<blockquote>⚡ <b>𝐂𝐎𝐍𝐓𝐑𝐎𝐋 𝐂𝐎𝐑𝐄</b>\n"
        f"▸ <b>𝐆𝐞𝐚𝐫</b>   : <code>{SPEED_MODE.upper()}</code>  •  <code>{html.escape(get_shield_tier())}</code>\n"
        f"▸ <b>𝐀𝐜𝐭𝐢𝐯𝐞</b> : <code>{len(active_tasks)} / {len(known_groups)} GCs Live</code>\n"
        f"▸ <b>𝐏𝐚𝐜𝐞</b>   : <code>{html.escape(get_per_gc_cadence_str())}</code>\n"
        f"▸ <b>𝐃𝐢𝐠𝐞𝐬𝐭</b> : <code>🌙 10:00 PM IST Auto-Report ON</code></blockquote>\n\n"
        f"<blockquote>📊 <b>𝐋𝐈𝐕𝐄 𝐑𝐄𝐒𝐎𝐔𝐑𝐂𝐄 𝐁𝐀𝐑𝐒</b>\n"
        f"▸ <b>𝐃𝐚𝐭𝐚</b>  : <code>{make_bar(data_pct, 8)}</code> <code>{daily_mb}/{int(DAILY_SAFE_MB)} MB</code> (<code>~{get_monthly_proj_gb()}GB/mo</code>)\n"
        f"▸ <b>𝐑𝐀𝐌</b>   : <code>{make_bar(pct, 8)}</code> <code>{ram_used}/512 MB</code> (<code>{pct}%</code>)\n"
        f"▸ <b>𝐔𝐩𝐭𝐢𝐦𝐞</b>: <code>{h}h {m}m</code>  •  <b>𝐑𝐞𝐬𝐮𝐦𝐞</b>: <code>♾️ Signed Cloud</code></blockquote>\n\n"
        f"❖ ʜᴏꜱᴛᴇᴅ ʙʏ <b>KAYAMATS</b>  •  <i>KAYAMAT ᴘᴇʀᴍᴀ 24×7</i> ❖"
    )
    kb = {
        "inline_keyboard": [
            [
                {"text": perma_lbl, "callback_data": "pnl:mode:perma"},
                {"text": turbo_lbl, "callback_data": "pnl:mode:turbo"},
            ],
            [
                {"text": f"📋 Active GCs ({len(active_tasks)})", "callback_data": "pnl:gcs"},
                {"text": "📊 Live Stats", "callback_data": "pnl:stats"},
            ],
            [
                {"text": "🧹 RAM Purge", "callback_data": "pnl:purge"},
                {"text": "🛑 Stop All GCs", "callback_data": "pnl:stopall_ask"},
            ],
            [
                {"text": "🔄 Refresh Panel", "callback_data": "pnl:home"},
            ],
        ]
    }
    return text, kb

def build_gcs_panel():
    active_ids = list(active_tasks.keys())
    gc_lines = []
    rows = []
    if not active_ids:
        gc_lines.append("⚪ Standby — 0 Active GCs")
    else:
        for idx, gid in enumerate(active_ids[:10], 1):
            meta = group_meta_cache.get(gid, {})
            raw_title = (meta.get("title") or "").strip()
            short_title = (raw_title[:18] + "…") if len(raw_title) > 18 else (raw_title or str(gid))
            nc_name = active_nc_names.get(gid, "NC")
            short_nc = (nc_name[:16] + "…") if len(nc_name) > 16 else nc_name
            gc_lines.append(f"<code>{idx}.</code> <b>{html.escape(short_title)}</b> (<code>{gid}</code>) ▸ <code>{html.escape(short_nc)}</code>")
            rows.append([{"text": f"🛑 Stop • {short_title}", "callback_data": f"pnl:stopgc:{gid}"}])
        if len(active_ids) > 10:
            gc_lines.append(f"<i>+{len(active_ids) - 10} more live GCs</i>")

    text = (
        f"📋 <b>𝐀𝐂𝐓𝐈𝐕𝐄 𝐆𝐂 𝐂𝐎𝐍𝐓𝐑𝐎𝐋</b>  〔 <code>{len(active_ids)} LIVE</code> 〕\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<blockquote>⚡ <b>𝐋𝐈𝐕𝐄 𝐑𝐀𝐃𝐀𝐑</b>\n"
        f"▸ <b>𝐋𝐢𝐯𝐞 𝐍𝐨𝐰</b> : <code>{len(active_ids)} GCs</code>\n"
        f"▸ <b>𝐏𝐚𝐜𝐞</b>     : <code>{html.escape(get_per_gc_cadence_str())}</code></blockquote>\n\n"
        f"<blockquote>" + "\n".join(gc_lines) + "</blockquote>\n\n"
        f"❖ ʜᴏꜱᴛᴇᴅ ʙʏ <b>KAYAMATS</b>  •  <i>KAYAMAT ᴘᴇʀᴍᴀ 24×7</i> ❖"
    )

    rows.append([
        {"text": "⬅️ Back to Panel", "callback_data": "pnl:home"},
        {"text": "🔄 Refresh", "callback_data": "pnl:gcs"},
    ])
    return text, {"inline_keyboard": rows}

async def handle_callback_query(client, token: str, cq: dict):
    """Handles inline keyboard taps for /nc GOD HUD (Owner/Sudo) and /panel (Owner-only)."""
    global SPEED_MODE
    cq_id = cq.get("id", "")
    uid = (cq.get("from") or {}).get("id", 0)
    data = (cq.get("data") or "").strip()
    msg = cq.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    msg_id = msg.get("message_id")

    if not chat_id or not msg_id:
        await answer_callback(client, token, cq_id)
        return

    # ⚡ /nc GOD HUD Direct Controls (Owner + Sudo)
    if data.startswith("ncm:"):
        if not is_sudo_or_owner(uid):
            await answer_callback(client, token, cq_id, "⛔ Owner / Sudo Only!", show_alert=True)
            return

        if data == "ncm:refresh":
            txt, kb = build_nc_god_menu(chat_id)
            await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
            await answer_callback(client, token, cq_id, "🔄 GOD HUD Refreshed!")
            return

        if data == "ncm:stop_here":
            if chat_id in active_tasks:
                active_tasks[chat_id].set()
                active_tasks.pop(chat_id, None)
                active_nc_names.pop(chat_id, None)
                asyncio.create_task(sync_cloud_state(client, token))
                toast = "🛑 NC Stopped Here & Synced!"
            else:
                toast = "ℹ️ Already Standby"
            txt, kb = build_nc_god_menu(chat_id)
            await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
            await answer_callback(client, token, cq_id, toast)
            return

        if data == "ncm:toggle_gear":
            SPEED_MODE = "turbo" if SPEED_MODE == "perma" else "perma"
            toast = "🚀 TURBO War Gear ON!" if SPEED_MODE == "turbo" else "🛡️ PERMA 24h Auto-Pacer ON!"
            txt, kb = build_nc_god_menu(chat_id)
            await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
            await answer_callback(client, token, cq_id, toast)
            return

        if data == "ncm:mode:perma":
            SPEED_MODE = "perma"
            txt, kb = build_nc_god_menu(chat_id)
            await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
            await answer_callback(client, token, cq_id, "🛡️ PERMA 24h Auto-Pacer ON!")
            return

        if data == "ncm:mode:turbo":
            SPEED_MODE = "turbo"
            txt, kb = build_nc_god_menu(chat_id)
            await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
            await answer_callback(client, token, cq_id, "🚀 TURBO War Gear ON!")
            return

    # 👑 Owner-Only Panel Controls
    if not is_owner(uid):
        await answer_callback(client, token, cq_id, "⛔ Owner Only Panel!", show_alert=True)
        return

    if data == "pnl:home":
        txt, kb = build_main_panel()
        await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
        await answer_callback(client, token, cq_id, "🔄 Refreshed")
        return

    if data == "pnl:mode:perma":
        SPEED_MODE = "perma"
        txt, kb = build_main_panel()
        await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
        await answer_callback(client, token, cq_id, "🛡️ PERMA 24h Auto-Pacer ON!")
        return

    if data == "pnl:mode:turbo":
        SPEED_MODE = "turbo"
        txt, kb = build_main_panel()
        await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
        await answer_callback(client, token, cq_id, "🚀 TURBO War Gear ON!")
        return

    if data == "pnl:stats":
        kb = {"inline_keyboard": [[{"text": "🔄 Refresh", "callback_data": "pnl:stats"}, {"text": "⬅️ Back", "callback_data": "pnl:home"}]]}
        await edit_msg(client, token, chat_id, msg_id, build_usage_report_text(), reply_markup=kb)
        await answer_callback(client, token, cq_id, "📊 Live Monitor Updated")
        return

    if data == "pnl:gcs":
        txt, kb = build_gcs_panel()
        await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
        await answer_callback(client, token, cq_id)
        return

    if data.startswith("pnl:stopgc:"):
        raw_gid = data.split("pnl:stopgc:", 1)[1].strip()
        if raw_gid.lstrip("-").isdigit():
            gid = int(raw_gid)
            if gid in active_tasks:
                active_tasks[gid].set()
                active_tasks.pop(gid, None)
                active_nc_names.pop(gid, None)
                asyncio.create_task(sync_cloud_state(client, token))
                await answer_callback(client, token, cq_id, f"🛑 Stopped GC {gid}")
            else:
                await answer_callback(client, token, cq_id, "ℹ️ Already stopped")
        txt, kb = build_gcs_panel()
        await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
        return

    if data == "pnl:purge":
        perform_memory_and_storage_purge("Panel Manual Purge")
        txt, kb = build_main_panel()
        await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
        await answer_callback(client, token, cq_id, f"🧹 RAM Purged! ({get_ram_mb()} MB)")
        return

    if data == "pnl:stopall_ask":
        confirm_txt = (
            f"⚠️ <b>𝐂𝐎𝐍𝐅𝐈𝐑𝐌 𝐒𝐓𝐎𝐏 𝐀𝐋𝐋</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"<blockquote>🛑 Kya aap sach me sabhi <code>{len(active_tasks)}</code> live GCs ko stop karna chahte hain?\n"
            f"▸ Cloud Auto-Resume state bhi clear ho jayega.</blockquote>"
        )
        kb = {
            "inline_keyboard": [[
                {"text": "✅ Yes, Stop All", "callback_data": "pnl:stopall_yes"},
                {"text": "❌ Cancel", "callback_data": "pnl:home"},
            ]]
        }
        await edit_msg(client, token, chat_id, msg_id, confirm_txt, reply_markup=kb, parse_mode="HTML")
        await answer_callback(client, token, cq_id)
        return

    if data == "pnl:stopall_yes":
        stopped = len(active_tasks)
        for cid, ev in list(active_tasks.items()):
            ev.set()
        active_tasks.clear()
        active_nc_names.clear()
        active_task_objs.clear()
        asyncio.create_task(sync_cloud_state(client, token))
        txt, kb = build_main_panel()
        await edit_msg(client, token, chat_id, msg_id, txt, reply_markup=kb, parse_mode="HTML")
        await answer_callback(client, token, cq_id, f"🛑 Stopped {stopped} GCs!")
        return

    await answer_callback(client, token, cq_id)

# 8. Command Handler (! usage, /panel, /report, /allgc, /listgc, /addgc, /nc, /mode, /setlog)
async def handle_update(client, update: dict):
    global SPEED_MODE, STATE_CHAT_ID
    primary_token = BOT_TOKENS[0]

    # 🚨 Instant Real-Time Admin Demote / Kick / Rights Change Detector
    my_chat_member = update.get("my_chat_member")
    if my_chat_member:
        await handle_my_chat_member(client, primary_token, my_chat_member)

    # 🎮 Interactive Inline Panel Button Handler
    callback_query = update.get("callback_query")
    if callback_query:
        await handle_callback_query(client, primary_token, callback_query)
        return

    msg = update.get("message")
    if not msg:
        return

    # 🛡️ ZERO-MEDIA FILTER (Save 100% Inbound Bandwidth & Keep Monthly Data Under 4GB)
    # Discard photos, videos, stickers, voice, audio, documents, animations instantly without downloading
    if any(k in msg for k in ("photo", "video", "sticker", "voice", "audio", "document", "animation", "video_note")):
        return

    chat = msg.get("chat", {})
    chat_id = chat.get("id")
    user_id = msg.get("from", {}).get("id")

    # Automatically register every group/supergroup where a message arrives
    if chat.get("type") in ("group", "supergroup") and chat_id:
        save_known_group(chat_id)
        # Zero-cost metadata cache (title + public link) for instant admin alerts
        _m = group_meta_cache.setdefault(chat_id, {"title": "", "link": ""})
        if chat.get("title"):
            _m["title"] = str(chat.get("title"))
        if chat.get("username"):
            _m["link"] = f"https://t.me/{chat['username']}"

    text = (msg.get("text") or "").strip()
    if not text:
        return

    # Only process bot commands, ignore normal chat conversations to save CPU & RAM
    if not text.startswith(("/", "!", "+")):
        return

    cleaned = text.strip()

    # Public /start and /help command (Anyone can view this)
    if re.match(r"^(!|/|\+)?\s*(start|help|alive|info)\b", cleaned, re.IGNORECASE):
        ram_used = get_ram_mb()
        ram_pct = round((ram_used / 512.0) * 100.0, 1)
        daily_mb = get_daily_mb()
        data_pct = round((daily_mb / max(1.0, DAILY_SAFE_MB)) * 100.0, 1)
        welcome_banner = (
            f"👑 <b>KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 𝐕𝟒</b>  〔 <code>⚡ VIP EDITION</code> 〕\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"<blockquote>⚡ <b>𝐒𝐘𝐒𝐓𝐄𝐌 𝐈𝐃𝐄𝐍𝐓𝐈𝐓𝐘</b>\n"
            f"▸ <b>𝐇𝐨𝐬𝐭𝐞𝐝 𝐁𝐲</b>  : <b>KYAMAT</b>\n"
            f"▸ <b>𝐏𝐨𝐰𝐞𝐫𝐞𝐝 𝐁𝐲</b> : <b>KAYAMAT PERMA BOT</b>\n"
            f"▸ <b>𝐄𝐧𝐠𝐢𝐧𝐞</b>     : <code>6 Heavy Walls × 56 Live Emojis</code>\n"
            f"▸ <b>𝐒𝐡𝐢𝐞𝐥𝐝</b>     : <code>24h Auto-Pacer + Cloud Auto-Resume</code></blockquote>\n\n"
            f"<blockquote>📊 <b>𝐋𝐈𝐕𝐄 𝐏𝐔𝐋𝐒𝐄</b>\n"
            f"▸ <b>𝐃𝐚𝐭𝐚</b> : <code>{make_bar(data_pct, 8)}</code> <code>{daily_mb}/{int(DAILY_SAFE_MB)} MB</code>\n"
            f"▸ <b>𝐑𝐀𝐌</b>  : <code>{make_bar(ram_pct, 8)}</code> <code>{ram_used}/512 MB</code> (<code>{ram_pct}%</code>)</blockquote>\n\n"
            f"<blockquote>⚡ <b>𝐂𝐎𝐌𝐌𝐀𝐍𝐃𝐒</b>\n"
            f"▸ <code>/nc</code>\n"
            f"▸ <code>/nc &lt;name&gt;</code>\n"
            f"▸ <code>/nc stop</code>\n"
            f"▸ <code>/nc &lt;gc_id&gt; - &lt;name&gt;</code>\n"
            f"▸ <code>/nc &lt;gc_id&gt; - stop</code>\n"
            f"▸ <code>/allgc &lt;name&gt;</code>\n"
            f"▸ <code>/allgc stop</code>\n"
            f"▸ <code>/mode perma</code>\n"
            f"▸ <code>/mode turbo</code>\n"
            f"▸ <code>/panel</code>\n"
            f"▸ <code>/listgc</code>\n"
            f"▸ <code>/report</code>\n"
            f"▸ <code>/setlog</code>\n"
            f"▸ <code>! usage</code></blockquote>\n\n"
            f"❖ ʜᴏꜱᴛɪɴɢ ʙʏ <b>𝐌𝐄𝐍𝐓𝐀𝐋𝐒</b>  •  <i>24×7 ɴᴏɴ-ꜱᴛᴏᴘ ʟɪᴠᴇ</i> ❖"
        )
        start_kb = {
            "inline_keyboard": [
                [
                    {"text": "⚡ Open NC HUD", "callback_data": "ncm:refresh"},
                    {"text": "🎮 Owner Panel", "callback_data": "pnl:home"},
                ]
            ]
        }
        await send_msg(client, primary_token, chat_id, welcome_banner, reply_markup=start_kb, parse_mode="HTML")
        return

    # ══════════════════════════════════════════════════
    # 👑 OWNER ONLY COMMANDS (/panel, /report, ! usage, /addsudo, /delsudo, /sudolist, /setlog)
    # ══════════════════════════════════════════════════

    # /panel or /menu - Interactive Owner Control Panel with Clickable Buttons
    if re.match(r"^(!|/|\+)?\s*(panel|menu)\b", cleaned, re.IGNORECASE):
        if not is_owner(user_id):
            return
        txt, kb = build_main_panel()
        await send_msg(client, primary_token, chat_id, txt, reply_markup=kb, parse_mode="HTML")
        return

    # /report - Send Daily Night Digest on demand
    if re.match(r"^(!|/|\+)?\s*(report|digest)\b", cleaned, re.IGNORECASE):
        if not is_owner(user_id):
            return
        await send_daily_night_report(client, primary_token, manual=True)
        if chat_id != OWNER_ID:
            await send_msg(client, primary_token, chat_id, "🌙 *Night Digest aapke Owner DM me bhej diya gaya hai!*")
        return

    # ! usage command (STRICTLY OWNER ONLY)
    if re.match(r"^(!|/|\+)?\s*(usage|ram|memory)\b", cleaned, re.IGNORECASE):
        if not is_owner(user_id):
            return

        if "reset" in cleaned.lower() or "purge" in cleaned.lower():
            perform_memory_and_storage_purge("Manual Reset Command")
            ram = get_ram_mb()
            await send_msg(
                client, primary_token, chat_id,
                f"🧹 *MANUAL MEMORY PURGE DONE!*\n"
                f"• Current RAM: `{ram} MB` / `512 MB`\n"
                f"• Cleaned: `{daily_reset_stats['last_reset_freed']} items`\n"
                f"• All running chats continue without stopping!"
            )
            return

        kb = {"inline_keyboard": [[{"text": "🎮 Open Control Panel", "callback_data": "pnl:home"}, {"text": "🔄 Refresh", "callback_data": "pnl:stats"}]]}
        await send_msg(client, primary_token, chat_id, build_usage_report_text(), reply_markup=kb)
        return

    # /addsudo - Owner adds a user to Sudo list
    if cleaned.lower().startswith(("/addsudo", "!addsudo", "+addsudo")):
        if not is_owner(user_id):
            return
        parts = cleaned.split(maxsplit=1)
        target_str = parts[1].strip() if len(parts) > 1 else ""
        # Check reply message user
        reply_msg = msg.get("reply_to_message")
        target_uid = reply_msg.get("from", {}).get("id") if reply_msg else None
        if not target_uid and target_str.isdigit():
            target_uid = int(target_str)

        if not target_uid:
            await send_msg(client, primary_token, chat_id, "ℹ️ *Usage:* `/addsudo <user_id>` ya kisi user ke msg par reply karke `/addsudo` likhein.")
            return

        sudo_users.add(target_uid)
        save_sudo_users_file()
        await send_msg(
            client, primary_token, chat_id,
            f"✅ ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣\n"
            f"❖═━•〔 𝐒𝐔𝐃𝐎 𝐀𝐃𝐃𝐄𝐃 〕•━═❖\n"
            f"├─▹ 𝐔𝐬𝐞𝐫 𝐈𝐃: `{target_uid}`\n"
            f"├─▹ 𝐏𝐞𝐫𝐦𝐢𝐬𝐬𝐢𝐨𝐧: `Can Start & Stop NC`\n"
            f"╰─▹ 𝐓𝐨𝐭𝐚𝐥 𝐒𝐮𝐝𝐨𝐬: `{len(sudo_users)}`\n"
            f"❖═━•〔 𝐒𝐮𝐝𝐨 𝐀𝐜𝐭𝐢𝐯𝐚𝐭𝐞𝐝 〕•━═❖"
        )
        return

    # /delsudo or /rmsudo - Owner removes a Sudo user
    if cleaned.lower().startswith(("/delsudo", "!delsudo", "/rmsudo", "!rmsudo")):
        if not is_owner(user_id):
            return
        parts = cleaned.split(maxsplit=1)
        target_str = parts[1].strip() if len(parts) > 1 else ""
        reply_msg = msg.get("reply_to_message")
        target_uid = reply_msg.get("from", {}).get("id") if reply_msg else None
        if not target_uid and target_str.isdigit():
            target_uid = int(target_str)

        if not target_uid:
            await send_msg(client, primary_token, chat_id, "ℹ️ *Usage:* `/delsudo <user_id>` ya user ke msg par reply karke `/delsudo` karein.")
            return

        if target_uid in sudo_users:
            sudo_users.remove(target_uid)
            save_sudo_users_file()
            await send_msg(client, primary_token, chat_id, f"🗑️ Sudo removed for user `{target_uid}`. Total sudos: `{len(sudo_users)}`")
        else:
            await send_msg(client, primary_token, chat_id, f"ℹ️ User `{target_uid}` sudo list me nahi hai.")
        return

    # /sudolist - List of all Sudo users
    if cleaned.lower().startswith(("/sudolist", "!sudolist", "/sudos", "!sudos")):
        if not is_owner(user_id):
            return
        lines = [
            f"👑 ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣",
            f"❖═━•〔 𝐒𝐔𝐃𝐎 𝐔𝐒𝐄𝐑𝐒 𝐋𝐈𝐒𝐓 〕•━═❖",
            f"├─▹ 𝐎𝐰𝐧𝐞𝐫: `{OWNER_ID}`",
            f"├─▹ 𝐓𝐨𝐭𝐚𝐥 𝐒𝐮𝐝𝐨𝐬: `{len(sudo_users)}`",
            f"─────────────────────────",
        ]
        if sudo_users:
            for i, su in enumerate(list(sudo_users), 1):
                lines.append(f"├─▹ {i}. `{su}`")
        else:
            lines.append("╰─▹ Koi sudo user add nahi hai.")
        lines.append("❖═━•〔 /addsudo | /delsudo 〕•━═❖")
        await send_msg(client, primary_token, chat_id, "\n".join(lines))
        return

    # /setlog - Owner sets optional backup/alert log group (defaults to Owner DM automatically!)
    if cleaned.lower().startswith(("/setlog", "!setlog", "+setlog")):
        if not is_owner(user_id):
            return
        global _state_msg_id
        parts = cleaned.split(maxsplit=1)
        arg_log = parts[1].strip() if len(parts) > 1 else ""
        if arg_log.lower() in ("reset", "dm", "off", "clear"):
            STATE_CHAT_ID = 0
            _state_msg_id = 0
            try:
                if os.path.exists(STATE_CHAT_FILE):
                    os.remove(STATE_CHAT_FILE)
            except Exception:
                pass
            asyncio.create_task(sync_cloud_state(client, primary_token))
            await send_msg(client, primary_token, chat_id, "✅ *Auto-Resume & Alert Log reset to Owner DM!*")
            return

        new_log_id = chat_id
        if arg_log and arg_log.lstrip("-").isdigit():
            new_log_id = int(arg_log)
        STATE_CHAT_ID = new_log_id
        _state_msg_id = 0
        try:
            with open(STATE_CHAT_FILE, "w", encoding="utf-8") as sf:
                sf.write(f"{STATE_CHAT_ID}\n")
        except Exception:
            pass
        await sync_cloud_state(client, primary_token)
        await send_msg(
            client, primary_token, chat_id,
            f"♾️ *CLOUD AUTO-RESUME & ALERT LOG SET!*\n"
            f"  ◈ Target Chat : `{STATE_CHAT_ID}`\n"
            f"  ◈ Note: Pinned `#STATE:` msg ko unpin/delete mat karein.\n"
            f"  ◈ Reset to DM : `/setlog dm`"
        )
        return

    # ══════════════════════════════════════════════════
    # ⚡ NC GOD-LEVEL MENU COMMAND (Khali /nc bhejne par VIP Quote-Box HUD + Live Bars + Buttons!)
    # ══════════════════════════════════════════════════
    if cleaned.lower() in ("/nc", "!nc", "+nc", "nc"):
        txt, kb = build_nc_god_menu(chat_id)
        await send_msg(client, primary_token, chat_id, txt, reply_markup=kb, parse_mode="HTML")
        return

    # ══════════════════════════════════════════════════
    # ⚡ SUDO + OWNER COMMANDS (/nc <name>, /allgc, /listgc, /addgc, /mode)
    # ══════════════════════════════════════════════════
    if not is_sudo_or_owner(user_id):
        return

    # /mode perma|turbo - Switch between 30-Day 5GB Safe Mode and War Turbo Mode
    if cleaned.lower().startswith(("/mode", "!mode", "+mode")):
        parts = cleaned.split(maxsplit=1)
        m = parts[1].strip().lower() if len(parts) > 1 else ""
        if m in ("perma", "safe", "eco"):
            SPEED_MODE = "perma"
            await send_msg(
                client, primary_token, chat_id,
                "🛡️ *PERMA 30-DAY MODE ACTIVATED!*\n"
                "• 10-20 GCs 24/7 = Strictly under ~3.2 GB / Month!\n"
                "• 5 GB Render limit 30 din tak kabhi cross nahi hogi."
            )
        elif m in ("turbo", "fast", "war"):
            SPEED_MODE = "turbo"
            await send_msg(
                client, primary_token, chat_id,
                "🚀 *TURBO WAR MODE ACTIVATED!*\n"
                "• Max 0.72s-0.85s speed!\n"
                "• ⚠️ Note: 10+ GCs me zyada der chalane par 5GB jaldi khatam ho sakta hai, fight ke baad `/mode perma` karein."
            )
        else:
            await send_msg(
                client, primary_token, chat_id,
                f"⚙️ *Current Mode:* `{SPEED_MODE.upper()}`\n"
                "• `/mode perma` — 30 Days < 5GB Safe\n"
                "• `/mode turbo` — Max Rocket Speed"
            )
        return

    # /allgc or /ncall - Start/Stop in all known groups at once
    if cleaned.lower().startswith(("/allgc", "+allgc", "!allgc", "/ncall", "+ncall", "!ncall")):
        parts = cleaned.split(maxsplit=1)
        arg = parts[1].strip() if len(parts) > 1 else ""

        if arg.lower() in ("stop", "off", "cancel", "kill"):
            stopped = len(active_tasks)
            for cid, ev in list(active_tasks.items()):
                ev.set()
            active_tasks.clear()
            active_nc_names.clear()
            active_task_objs.clear()
            asyncio.create_task(sync_cloud_state(client, primary_token))
            await send_msg(
                client, primary_token, chat_id,
                f"🛑 ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣\n"
                f"❖═━•〔 𝐀𝐋𝐋 𝐆𝐂 𝐒𝐓𝐎𝐏𝐏𝐄𝐃 〕•━═❖\n"
                f"├─▹ 𝐓𝐨𝐭𝐚𝐥 𝐇𝐚𝐥𝐭𝐞𝐝: `{stopped} Groups`\n"
                f"├─▹ 𝐂𝐥𝐨𝐮𝐝 𝐒𝐭𝐚𝐭𝐞 : `Cleared (Auto-Resume Synced)`\n"
                f"╰─▹ 𝐒𝐭𝐚𝐭𝐮𝐬: `All background tasks killed.`\n"
                f"❖═━•〔 𝐄𝐧𝐠𝐢𝐧𝐞 𝐒𝐭𝐚𝐧𝐝𝐛𝐲 〕•━═❖"
            )
            return

        if not arg:
            await send_msg(
                client, primary_token, chat_id,
                f"⚡ ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣\n"
                f"❖═━•〔 𝐀𝐋𝐋 𝐆𝐂 𝐂𝐎𝐍𝐓𝐑𝐎𝐋 〕•━═❖\n"
                f"├─▹ 𝐒𝐭𝐚𝐫𝐭 𝐀𝐥𝐥: `/allgc <name>`\n"
                f"├─▹ 𝐒𝐭𝐨𝐩 𝐀𝐥𝐥:  `/allgc stop`\n"
                f"├─▹ 𝐑𝐞𝐠𝐢𝐬𝐭𝐞𝐫𝐞𝐝: `{len(known_groups)} Groups`\n"
                f"╰─▹ 𝐑𝐮𝐧𝐧𝐢𝐧𝐠:   `{len(active_tasks)} Active`\n"
                f"❖═━•〔 𝐕𝐞𝐫𝐬𝐢𝐨𝐧 4.0 〕•━═❖"
            )
            return

        # Start NC in all known groups
        if not known_groups:
            if chat.get("type") in ("group", "supergroup") and chat_id:
                save_known_group(chat_id)
            else:
                await send_msg(
                    client, primary_token, chat_id,
                    "⚠️ *KOI GROUP DETECT NAHI HUA!*\n\n"
                    "• Bot ko apne groups me Admin banayein ya `/addgc` likhein."
                )
                return

        started = 0
        for gid in list(known_groups):
            if gid in active_tasks:
                active_tasks[gid].set()
            stop_ev = asyncio.Event()
            active_tasks[gid] = stop_ev
            active_nc_names[gid] = arg
            asyncio.create_task(cache_group_meta(client, primary_token, gid))
            spawn_nc_task(client, gid, arg, stop_ev)
            started += 1

        asyncio.create_task(sync_cloud_state(client, primary_token))

        await send_msg(
            client, primary_token, chat_id,
            f"⚡ ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣\n"
            f"❖═━•〔 𝐀𝐋𝐋 𝐆𝐂 𝐋𝐀𝐔𝐍𝐂𝐇𝐄𝐃 〕•━═❖\n"
            f"├─▹ 𝐓𝐚𝐫𝐠𝐞𝐭 : `{arg}`\n"
            f"├─▹ 𝐆𝐫𝐨𝐮𝐩𝐬 : `{started} Groups Started`\n"
            f"├─▹ 𝐏𝐚𝐜𝐞   : `{get_per_gc_cadence_str()}`\n"
            f"├─▹ 𝐑𝐞𝐬𝐮𝐦𝐞 : `♾️ Cloud Auto-Resume Saved`\n"
            f"╰─▹ 𝐆𝐮𝐚𝐫𝐝  : `{get_shield_tier()} (~{get_monthly_proj_gb()}GB/mo)`\n"
            f"❖═━•〔 𝐍𝐨𝐧-𝐒𝐭𝐨𝐩 24/7 〕•━═❖"
        )
        return

    # /listgc - View all registered groups
    if cleaned.lower().startswith(("/listgc", "+listgc", "!listgc")):
        report_lines = [
            f"📋 ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣",
            f"❖═━•〔 𝐑𝐞𝐠𝐢𝐬𝐭𝐞𝐫𝐞𝐝 𝐆𝐫𝐨𝐮𝐩𝐬 〕•━═❖",
            f"├─▹ 𝐓𝐨𝐭𝐚𝐥 𝐊𝐧𝐨𝐰𝐧: `{len(known_groups)}`",
            f"╰─▹ 𝐀𝐜𝐭𝐢𝐯𝐞 𝐍𝐂:   `{len(active_tasks)}`",
            f"─────────────────────────",
        ]
        if known_groups:
            for i, gid in enumerate(list(known_groups)[:15], 1):
                state = "🟢 RUNNING" if gid in active_tasks else "⚪ IDLE"
                report_lines.append(f"├─▹ `{gid}` ⊳ {state}")
            if len(known_groups) > 15:
                report_lines.append(f"╰─▹ ... aur `{len(known_groups) - 15}` more groups.")
        else:
            report_lines.append("╰─▹ Koi group register nahi hai.")
        report_lines.append("❖═━•〔 /allgc <name> 〕•━═❖")
        await send_msg(client, primary_token, chat_id, "\n".join(report_lines))
        return

    # /addgc - Manually register current group
    if cleaned.lower().startswith(("/addgc", "+addgc", "!addgc")):
        if chat.get("type") in ("group", "supergroup") and chat_id:
            save_known_group(chat_id)
            await send_msg(
                client, primary_token, chat_id,
                f"✅ ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣\n"
                f"├─▹ 𝐆𝐫𝐨𝐮𝐩 `{chat_id}` 𝐑𝐞𝐠𝐢𝐬𝐭𝐞𝐫𝐞𝐝!\n"
                f"╰─▹ 𝐓𝐨𝐭𝐚𝐥 𝐊𝐧𝐨𝐰𝐧: `{len(known_groups)} Groups`"
            )
        else:
            await send_msg(client, primary_token, chat_id, "ℹ️ Ye command group me bhejein.")
        return

    # /nc or /nc stop or /nc <group_id> - <name> (Current or Remote Group)
    nc_cmd_match = re.match(r"^(/|\+|!)nc(?:@\w+)?(?:\s+(.*))?$", cleaned, re.IGNORECASE | re.DOTALL)
    if nc_cmd_match:
        arg = (nc_cmd_match.group(2) or "").strip()
        target_cid = chat_id
        nc_name = arg

        # 🎯 Check if user targeted a specific Group ID: e.g. /nc -1001234567890 - test  OR  /nc -1001234567890 test
        remote_match = re.match(r"^(-?\d{6,})\s*(?:[-–—]+\s*)?(.*)$", arg, re.DOTALL)
        if remote_match:
            target_cid = int(remote_match.group(1))
            nc_name = (remote_match.group(2) or "").strip()
            save_known_group(target_cid)

        if nc_name.lower() in ("stop", "off", "cancel", "kill"):
            if target_cid in active_tasks:
                active_tasks[target_cid].set()
                del active_tasks[target_cid]
                active_nc_names.pop(target_cid, None)
                active_task_objs.pop(target_cid, None)
                asyncio.create_task(sync_cloud_state(client, primary_token))
                await send_msg(
                    client, primary_token, chat_id,
                    f"🛑 ◢█◣ ⟨ KAYAMAT• 𝐏𝐄𝐑𝐌𝐀 ⟩ ◢█◣\n"
                    f"  ◈ 𝐆𝐫𝐨𝐮𝐩 : `{target_cid}`\n"
                    f"  ◈ 𝐒𝐭𝐚𝐭𝐮𝐬 : `NC Stopped & Cloud Synced.`"
                )
            else:
                await send_msg(client, primary_token, chat_id, f"ℹ️ Group `{target_cid}` me koi NC nahi chal raha hai.")
            return

        if not nc_name:
            await send_msg(
                client, primary_token, chat_id,
                f"ℹ️ *Remote NC Usage:*\n"
                f"• Start: `/nc {target_cid} - <name>`\n"
                f"• Stop:  `/nc {target_cid} - stop`"
            )
            return

        # Start NC in target group (current or remote Group ID)
        if target_cid in active_tasks:
            active_tasks[target_cid].set()

        stop_ev = asyncio.Event()
        active_tasks[target_cid] = stop_ev
        active_nc_names[target_cid] = nc_name
        asyncio.create_task(cache_group_meta(client, primary_token, target_cid, chat_obj=(chat if target_cid == chat_id else None), force_fetch=True))
        asyncio.create_task(sync_cloud_state(client, primary_token))
        spawn_nc_task(client, target_cid, nc_name, stop_ev)

        is_remote = target_cid != chat_id
        target_label = f"`{target_cid}` (Remote)" if is_remote else f"`{target_cid}` (This GC)"
        stop_hint = f"/nc {target_cid} - stop" if is_remote else "/nc stop"

        await send_msg(
            client, primary_token, chat_id,
            f"▛▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▜\n"
            f"   🚀 𝐍𝐂 𝐄𝐍𝐆𝐈𝐍𝐄 𝐋𝐀𝐔𝐍𝐂𝐇𝐄𝐃 🚀\n"
            f"▙▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▟\n\n"
            f"  ◈ 𝐆𝐫𝐨𝐮𝐩  : {target_label}\n"
            f"  ◈ 𝐓𝐚𝐫𝐠𝐞𝐭 : `{nc_name}`\n"
            f"  ◈ 𝐏𝐚𝐜𝐞   : `{get_per_gc_cadence_str()}`\n"
            f"  ◈ 𝐒𝐡𝐢𝐞𝐥𝐝 : `{get_shield_tier()} (~{get_monthly_proj_gb()}GB/mo)`\n"
            f"  ◈ 𝐑𝐞𝐬𝐮𝐦𝐞 : `♾️ Cloud Auto-Resume ON`\n"
            f"  ◈ 𝐒𝐭𝐨𝐩   : `{stop_hint}`\n\n"
            f"▚▚ ʜᴏꜱᴛᴇᴅ ʙʏ KYAMAT • 24×7 ɴᴏɴ-ꜱᴛᴏᴘ ▞▞"
        )

# 9. Render Keep-Alive & Telegram Webhook HTTP Server (Port 10000, Hardened 5s Socket Timeouts)
async def start_http_and_webhook_server(port: int, client, primary_token: str):
    async def handle_connection(reader, writer):
        try:
            line = await asyncio.wait_for(reader.readline(), timeout=5.0)
            if not line:
                return
            req_line = line.decode("utf-8", errors="ignore").strip()
            method, path, *_ = req_line.split() if req_line else ("GET", "/", "")

            # Read headers with strict timeout & header cap (prevents slowloris/scanner socket leaks!)
            content_length = 0
            for _ in range(40):
                header_line = await asyncio.wait_for(reader.readline(), timeout=5.0)
                if not header_line or header_line == b"\r\n" or header_line == b"\n":
                    break
                header_text = header_line.decode("utf-8", errors="ignore").lower()
                if header_text.startswith("content-length:"):
                    try:
                        content_length = min(65536, int(header_text.split(":", 1)[1].strip()))
                    except Exception:
                        pass

            # If it's the Telegram Webhook push POST /webhook
            if method.upper() == "POST" and "/webhook" in path and content_length > 0:
                body = await asyncio.wait_for(reader.readexactly(content_length), timeout=5.0)
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await asyncio.wait_for(writer.drain(), timeout=3.0)

                try:
                    update_json = json.loads(body.decode("utf-8", errors="ignore"))
                    uid = update_json.get("update_id")
                    if uid and uid not in seen_update_ids:
                        seen_update_ids.add(uid)
                        if len(seen_update_ids) > 100:
                            seen_update_ids.difference_update(sorted(list(seen_update_ids))[:-30])
                        asyncio.create_task(handle_update(get_http_client(), update_json))
                except Exception:
                    pass
                return

            # UptimeRobot / Render health check ping GET/HEAD / -> instant 204 (0 body bytes)
            writer.write(b"HTTP/1.1 204 No Content\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await asyncio.wait_for(writer.drain(), timeout=3.0)
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await asyncio.wait_for(writer.wait_closed(), timeout=2.0)
            except Exception:
                pass

    try:
        server = await asyncio.start_server(handle_connection, "0.0.0.0", port)
        print(f"🌐 Hardened Keep-Alive/Ping Server running on port {port}")
        return server
    except Exception as e:
        print(f"⚠️ Port {port} note: {e}")
        return None

# 9.5 🛡️ IMMORTAL SELF-HEALING WATCHDOG (Fixes 6-7 Day Freeze / Dead Pool / Dead NC Task!)
async def immortal_watchdog_worker(primary_token: str):
    global _watchdog_recycles
    last_cloud_refresh_ts = time.monotonic()
    while True:
        try:
            await asyncio.sleep(30)
            now_m = time.monotonic()

            # 1) Proactive 6-hour HTTP pool rotation (eliminates multi-day socket/TLS/memory decay)
            if (now_m - _client_created_ts) >= 21600:
                await recycle_http_client("Proactive 6h Pool Refresh")

            # 2) Stale Telegram API freeze detector (> 95s without any successful API response)
            if (now_m - _last_tg_ok_ts) > 95:
                _watchdog_recycles += 1
                print(f"🚨 [Watchdog] No Telegram API OK for {int(now_m - _last_tg_ok_ts)}s! Recycling HTTP pool (#{_watchdog_recycles})...")
                await recycle_http_client(f"Stale API Recovery #{_watchdog_recycles}")
                if _watchdog_recycles >= 4:
                    print("🔥 [Watchdog] Network wedged after 4 recycles — forcing clean Render container respawn!")
                    os._exit(1)
            else:
                _watchdog_recycles = 0

            # 3) Auto-respawn any NC task that died unexpectedly while still listed as active
            for gid, nc_name in list(active_nc_names.items()):
                ev = active_tasks.get(gid)
                if ev and not ev.is_set():
                    t_obj = active_task_objs.get(gid)
                    if t_obj is None or t_obj.done():
                        print(f"♻️ [Watchdog] Respawning NC loop for GC {gid}...")
                        spawn_nc_task(get_http_client(), gid, nc_name, ev)

            # 4) Keep #STATEZ: pinned & fresh every 6 hours while GCs are active
            if active_nc_names and (now_m - last_cloud_refresh_ts) >= 21600:
                last_cloud_refresh_ts = now_m
                asyncio.create_task(sync_cloud_state(get_http_client(), primary_token))
        except Exception:
            await asyncio.sleep(30)

# 10. Main Engine (Self-Healing Immortal Poller + Auto-Recycling HTTP/1.1 Pool)
async def main():
    global seen_update_ids, _last_tg_ok_ts

    if not BOT_TOKENS:
        print("❌ ERROR: BOT_TOKENS is empty! Add your tokens in .env or Render Environment.")
        return

    print("🚀 Starting Immortal Ultra-Lightweight NC Bot (30-Day Self-Healing Engine)...")
    print(f"👑 Owner ID: {OWNER_ID or 'Any Admin'}")
    print(f"🤖 Loaded Bots: {len(BOT_TOKENS)}")
    print(f"⏱️ NC Cadence: 24h Smart Auto-Pacer + 6h HTTP Pool Rotation")

    client = get_http_client()
    primary_token = BOT_TOKENS[0]
    offset = 0
    _last_tg_ok_ts = time.monotonic()

    try:
        # Start Daily 6:00 PM RAM Purge + 10:00 PM IST Owner Night Digest worker
        asyncio.create_task(daily_memory_cleaner_worker(client, primary_token))

        # Start 30s Immortal Self-Healing Watchdog (HTTP pool + task respawner + Render recovery)
        asyncio.create_task(immortal_watchdog_worker(primary_token))

        # Start hardened Ping/Webhook HTTP Server on PORT 10000
        await start_http_and_webhook_server(PORT, client, primary_token)

        # 👑 Auto-update bot description & about on host startup
        try:
            desc_text = "⚡ HOSTING BY KAYAMAT ⚡\n👑 Hosted By: KYAMAT\n🚀 24/7 Ultra-Fast NC Engine\n💎 Powered by KARMA Perma"
            short_desc = "⚡ Hosting By KARMA | Hosted By KYAMAT"
            for t in BOT_TOKENS:
                try:
                    c = get_http_client()
                    await c.post(f"https://api.telegram.org/bot{t}/setMyDescription", json={"description": desc_text}, timeout=4.0)
                    await c.post(f"https://api.telegram.org/bot{t}/setMyShortDescription", json={"short_description": short_desc}, timeout=4.0)
                except Exception:
                    pass
            print("📝 Bot description auto-updated to: HOSTING BY KAYAMAT")
        except Exception:
            pass

        # ♾️ ZERO-DB CLOUD AUTO-RESUME ON STARTUP / RENDER RESTART (with 5x boot retry!)
        try:
            restored_map = await restore_cloud_state(client, primary_token)
            if restored_map:
                for gid, nc_name in restored_map.items():
                    save_known_group(gid)
                    stop_ev = asyncio.Event()
                    active_tasks[gid] = stop_ev
                    active_nc_names[gid] = nc_name
                    asyncio.create_task(cache_group_meta(get_http_client(), primary_token, gid, force_fetch=True))
                    spawn_nc_task(get_http_client(), gid, nc_name, stop_ev)
                print(f"♾️ Auto-Resumed {len(restored_map)} GCs from Cloud State!")
                if OWNER_ID:
                    now_ist = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%d-%b %I:%M:%S %p IST")
                    await send_msg(
                        get_http_client(), primary_token, OWNER_ID,
                        f"▛▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▜\n"
                        f"   ♾️ 𝐀𝐔𝐓𝐎-𝐑𝐄𝐒𝐔𝐌𝐄 𝐀𝐂𝐓𝐈𝐕𝐀𝐓𝐄𝐃\n"
                        f"▙▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▟\n\n"
                        f"  ◈ 𝐒𝐭𝐚𝐭𝐮𝐬 : `Bot Restarted & Auto-Resumed!`\n"
                        f"  ◈ 𝐋𝐢𝐯𝐞   : `{len(restored_map)} GCs Restored Automatically`\n"
                        f"  ◈ 𝐏𝐚𝐜𝐞   : `{get_per_gc_cadence_str()}`\n"
                        f"  ◈ 𝐓𝐢𝐦𝐞   : `{now_ist}`\n\n"
                        f"▚▚ ʜᴏꜱᴛᴇᴅ ʙʏ KYAMAT • KAYAMAT ᴘᴇʀᴍᴀ ▞▞"
                    )
        except Exception as e:
            print(f"⚠️ Auto-Resume note: {e}")

        # ⚡ ANTI-SPIN UPDATE ENGINE WITH AUTO-RECOVERY
        print("⚡ NC Bot is ONLINE and actively listening for commands...")
        consec_poll_errors = 0
        while True:
            try:
                c = get_http_client()
                url = f"https://api.telegram.org/bot{primary_token}/getUpdates"
                params = {"offset": offset, "limit": 100, "timeout": 20, "allowed_updates": '["message","my_chat_member","callback_query"]'}
                add_wire_bytes(320)
                resp = await c.get(url, params=params, timeout=28.0)
                data = resp.json()
                if data.get("ok"):
                    _last_tg_ok_ts = time.monotonic()
                    consec_poll_errors = 0
                    for u in data.get("result", []):
                        uid = u["update_id"]
                        offset = uid + 1
                        # Ignore bot's own new_chat_title service spam updates with zero processing
                        msg_obj = u.get("message")
                        if msg_obj and "new_chat_title" in msg_obj and "text" not in msg_obj:
                            continue
                        if uid not in seen_update_ids:
                            seen_update_ids.add(uid)
                            if len(seen_update_ids) > 100:
                                seen_update_ids = set(sorted(list(seen_update_ids))[-30:])
                            asyncio.create_task(handle_update(c, u))
                else:
                    consec_poll_errors += 1
                    err_code = data.get("error_code")
                    if err_code == 409:
                        # Another instance briefly overlapped during Render rolling deploy; wait cleanly
                        await asyncio.sleep(4.0)
                    elif consec_poll_errors >= 4:
                        consec_poll_errors = 0
                        await recycle_http_client("4x getUpdates Error Recovery")
                if len(active_tasks) >= 5:
                    await asyncio.sleep(3.0)
                elif active_tasks:
                    await asyncio.sleep(2.0)
            except Exception:
                consec_poll_errors += 1
                if consec_poll_errors >= 4:
                    consec_poll_errors = 0
                    await recycle_http_client("4x Poll Exception Recovery")
                await asyncio.sleep(2.0)
    finally:
        if _http_client_ref[0] is not None:
            try:
                await _http_client_ref[0].aclose()
            except Exception:
                pass

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBot stopped.")
