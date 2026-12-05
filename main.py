# -*- coding: utf-8 -*-
# ==============================================================================
#  DT40 BR RANK GLORY — Master Web System & Core Automation
#  Brand: DT40 | Mode: Battle Royale (BR Rank Glory) | Architecture: AIOHTTP Web
# ==============================================================================

import asyncio
import base64
import hashlib
import hmac
import itertools
import json
import os
import random
import re
import secrets
import socket
import ssl
import string
import struct
import sys
import time
import traceback
import uuid
import warnings
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
else:
    try:
        import resource
        _soft_fd, _hard_fd = resource.getrlimit(resource.RLIMIT_NOFILE)
        _target_fd = min(65535, _hard_fd) if _hard_fd and _hard_fd > 0 else 65535
        if _soft_fd < _target_fd:
            resource.setrlimit(resource.RLIMIT_NOFILE, (_target_fd, _hard_fd))
    except Exception:
        pass
    try:
        import uvloop
        uvloop.install()
    except Exception:
        pass

warnings.filterwarnings("ignore")
try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

import aiohttp
import aiohttp.web
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import httpx
from protobuf_decoder.protobuf_decoder import Parser

import JXEFF_pb2
import JXETeam_pb2
import thunderFF_pb2
import StartMatch_pb2
import reqClan_pb2
import infoClan_pb2
from message_ids import MESSAGE_ID_TO_NAME
from guest_generator import AccountGenerator, build_login_and_data_payloads

# ==================== CONFIGURATION ====================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_HOST = "0.0.0.0"
WEB_PORT = int(os.environ.get("PORT", 20000))

ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")
TOKEN_CACHE_FILE = os.path.join(CURRENT_DIR, "token_cache.json")
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")
GLORY_FILE = os.path.join(CURRENT_DIR, "glory.json")
CLAN_HISTORY_FILE = os.path.join(CURRENT_DIR, "clan_history.json")
USERS_FILE = os.path.join(CURRENT_DIR, "users.json")
COUPONS_FILE = os.path.join(CURRENT_DIR, "coupons.json")
NOTICES_FILE = os.path.join(CURRENT_DIR, "notices.json")
TEAMS_DIR = os.path.join(CURRENT_DIR, "teams")
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")
ASSETS_DIR = os.path.join(CURRENT_DIR, "assets")

os.makedirs(TEAMS_DIR, exist_ok=True)
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

TOKEN_CACHE_TTL = 21600
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "DT40")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "DEVELOPER_TEAM_40_PYTHON")

# ==================== SECRET ADMIN COUPON (OWNER ONLY) ====================
# Change this to your own secret code. This code unlocks the Admin Panel from the Coupon field.
# ⚠️ KEEP THIS SECRET. Do NOT put it in any HTML file.
ADMIN_SECRET_CODE = os.environ.get("ADMIN_SECRET_CODE", "YOUR_SECRET_ADMIN_CODE_HERE")

# Battle Royale Configuration (Strictly BR Mode)
BR_MODE_ID = 1
BR_MAP_ID = 1

TEAM_MODE = True
TEAM_SIZE = 4
TEAM_BOTS = 4
START_MATCH_INTERVAL = 0.15
NEW_MATCH_DELAY = 0.05
MAX_MATCH_DURATION = 1500
MATCH_IDLE_TIMEOUT = 30.0

TEAM_PEER_WAIT_TIMEOUT = 10.0
TEAM_CREATE_WAIT = 0.2
TEAM_INVITE_CYCLE_WAIT = 0.2
TEAM_INVITE_MAX_TIME = 30.0
TEAM_HEARTBEAT_INTERVAL = 0.8
TEAM_IDLE_ITERS_TEAM = 120
TEAM_MEMBER_START_DELAY = 0.15
TEAM_FINAL_WAIT = 0.1
TEAM_READY_DELAY = 0.1

# AES & Keystreams
AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
KEYSTREAM = bytes([
    0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
    0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30
])

HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
API_KEY = HEX_KEY.encode()

REGION_LANG = {
    "ME": "ar", "IND": "hi", "ID": "id", "VN": "vi", "TH": "th", "BD": "bn",
    "PK": "ur", "TW": "zh", "RU": "ru", "SAC": "es", "BR": "pt", "NA": "en",
    "SG": "en", "US": "en"
}

REGION_CLIENT_URLS = {
    "IND": "https://clientbp.freefireind.in",
    "BR": "https://client.us.freefiremobile.com",
    "US": "https://client.us.freefiremobile.com",
    "NA": "https://client.us.freefiremobile.com",
    "SAC": "https://client.us.freefiremobile.com",
}


def _default_client_url(region: str = "BD") -> str:
    return REGION_CLIENT_URLS.get(str(region or "BD").upper(), "https://clientbp.ppmainecoonghj.com")


def _normalize_server_url(url: Optional[str], region: str = "BD") -> str:
    reg = str(region or "BD").upper()
    u = str(url or "").strip().rstrip("/")
    if reg == "IND":
        if not u or "client.ind.freefiremobile.com" in u or "ppmainecoonghj.com" in u:
            return "https://clientbp.freefireind.in"
    return u or _default_client_url(reg)


_sessions: Dict[str, dict] = {}
_team_states: Dict[str, dict] = {}
_global_match_counter: Dict[str, int] = {}
_global_match_lock = asyncio.Lock()


# ==================== TERMINAL OUTPUT & LOGGING ====================
class Colors:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    RESET = "\033[0m"


def print_colored(text: str, color: str = Colors.WHITE):
    print(f"{color}{text}{Colors.RESET}", flush=True)


def print_success(text: str):
    print_colored(f"[DT40 OK] {text}", Colors.GREEN)


def print_error(text: str):
    print_colored(f"[DT40 ERR] {text}", Colors.RED)


def print_warning(text: str):
    print_colored(f"[DT40 WARN] {text}", Colors.YELLOW)


def print_info(text: str):
    print_colored(f"[DT40 INFO] {text}", Colors.CYAN)


# ==================== BOT STATE ====================
class BotState:
    def __init__(self):
        self.accounts: Dict[str, dict] = {}
        self.account_credentials: Dict[str, dict] = {}
        self.account_workers: Dict[str, asyncio.Task] = {}
        self.auth_to_game_id: Dict[str, str] = {}
        self.game_to_auth_id: Dict[str, str] = {}
        self.writers: Dict[str, list] = {}
        self.logs: List[dict] = []
        self.total_matches = 0
        self.matches_started = 0
        self.total_exp_gained = 0
        self.create_progress: List[str] = []
        self.creating = False
        self.create_meta: Dict[str, Any] = {
            "active": False,
            "step": 0,
            "done": 0,
            "total": 4,
            "region": "BD",
            "clan_id": "",
            "started_at": 0.0,
            "stage_text": "Idle",
        }
        self.start_time = time.time()
        self.paused: set = set()
        self.on_match_complete_cb = None

    def log(self, msg: str, level: str = "info"):
        try:
            t = datetime.now().strftime("%H:%M:%S")
            self.logs.append({"t": time.time(), "time": t, "message": str(msg), "level": level})
            if len(self.logs) > 600:
                self.logs = self.logs[-600:]
            lvl = (level or "info").lower()
            color = Colors.CYAN if lvl == "info" else (Colors.GREEN if lvl in ("success", "ok") else (Colors.RED if lvl == "error" else Colors.YELLOW))
            print_colored(f"[{t}] [DT40-{lvl.upper()}] {msg}", color)
        except Exception:
            pass

    def _resolve_uid(self, uid: Any) -> str:
        s = str(uid)
        if s in self.accounts:
            return s
        mapped = self.auth_to_game_id.get(s)
        if mapped and mapped in self.accounts:
            return mapped
        mapped2 = self.game_to_auth_id.get(s)
        if mapped2 and mapped2 in self.accounts:
            return mapped2
        return mapped or s

    def get_account(self, uid: Any) -> dict:
        if not uid:
            return {}
        return self.accounts.get(self._resolve_uid(uid), {})

    def register_account(self, uid, nickname, region="BD", level=1, exp=0,
                         likes=0, token=None, auth_uid=None, group_id=None, clan_id=None):
        uid = str(uid)
        auth_s = str(auth_uid) if auth_uid else None
        existing = dict(self.accounts.get(uid, {}))
        if auth_s and auth_s != uid and auth_s in self.accounts:
            old_rec = self.accounts.pop(auth_s)
            for k, v in old_rec.items():
                existing.setdefault(k, v)
        if auth_s:
            self.auth_to_game_id[auth_s] = uid
            self.game_to_auth_id[uid] = auth_s
            if auth_s in self.paused:
                self.paused.add(uid)
        prev_status = existing.get("status")
        cur_status = prev_status if prev_status in ("PAUSED", "IN_MATCH", "SEARCHING", "IN_TEAM") else "ONLINE"
        self.accounts[uid] = {
            "uid": uid,
            "account_id": uid,
            "nickname": nickname,
            "region": region,
            "level": level,
            "exp": exp,
            "likes": likes,
            "token": token or existing.get("token"),
            "auth_uid": auth_s or existing.get("auth_uid"),
            "group_id": group_id or existing.get("group_id"),
            "clan_id": clan_id or existing.get("clan_id"),
            "status": cur_status,
            "current_exp": exp,
            "initial_exp": existing.get("initial_exp", exp),
            "gained_exp": existing.get("gained_exp", 0),
            "matches": existing.get("matches", 0),
            "matches_played": existing.get("matches", 0),
            "active_matches": existing.get("active_matches", 0),
            "last_match_time": existing.get("last_match_time", "Ready"),
            "is_paused": (cur_status == "PAUSED"),
            "updated_at": time.time(),
        }

    def update_status(self, uid, status, matches=None):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            self.accounts[key]["status"] = status
            if matches is not None:
                self.accounts[key]["active_matches"] = int(matches)
            self.accounts[key]["is_paused"] = (status == "PAUSED")
            self.accounts[key]["updated_at"] = time.time()

    def update_exp(self, uid, exp, level=None):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            a = self.accounts[key]
            old = a.get("current_exp", 0)
            if exp > old:
                diff = exp - old
                a["gained_exp"] = a.get("gained_exp", 0) + diff
                self.total_exp_gained += diff
            a["current_exp"] = exp
            a["exp"] = exp
            if level:
                a["level"] = level
            a["updated_at"] = time.time()

    def increment_match(self, uid):
        self.total_matches += 1
        key = self._resolve_uid(uid)
        if key in self.accounts:
            m = self.accounts[key].get("matches", 0) + 1
            self.accounts[key]["matches"] = m
            self.accounts[key]["matches_played"] = m
            self.accounts[key]["last_match_time"] = datetime.now().strftime("%H:%M:%S")
            self.accounts[key]["updated_at"] = time.time()

    def increment_match_started(self):
        self.matches_started += 1

    def is_paused(self, uid: str) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        return (s in self.paused) or (key in self.paused) or (bool(alt) and alt in self.paused)

    def toggle_pause(self, uid: str, state: Optional[bool] = None) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        if state is None:
            state = not self.is_paused(s)
        targets = {x for x in (s, key, alt) if x}
        if state:
            self.paused.update(targets)
            self.update_status(key, "PAUSED")
        else:
            self.paused.difference_update(targets)
            self.update_status(key, "ONLINE")
        return state

    def register_writer(self, uid, w):
        self.writers.setdefault(str(uid), []).append(w)

    def unregister_writer(self, uid, w):
        try:
            self.writers.get(str(uid), []).remove(w)
        except Exception:
            pass

    def close_writers_for_account(self, uid):
        for w in list(self.writers.get(str(uid), [])):
            try:
                w.close()
            except Exception:
                pass
        self.writers[str(uid)] = []


bot_state = BotState()

import br_engine
br_engine.set_bot_state(bot_state)


# ==================== GLORY PERSISTENCE ====================
_glory_memo: Optional[int] = None


def _load_glory() -> int:
    global _glory_memo
    if _glory_memo is not None:
        return _glory_memo
    if os.path.exists(GLORY_FILE):
        try:
            with open(GLORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                _glory_memo = int(data.get("glory", 0))
                return _glory_memo
        except Exception:
            pass
    return 0


def _save_glory(n: int) -> None:
    global _glory_memo
    _glory_memo = int(n)
    try:
        with open(GLORY_FILE, "w", encoding="utf-8") as f:
            json.dump({"glory": n, "updated_at": datetime.now().isoformat()}, f, separators=(",", ":"))
    except Exception:
        pass


async def add_glory(n: int = 1) -> int:
    cur = _load_glory()
    new_val = cur + n
    _save_glory(new_val)
    bot_state.log(f"[GLORY] Updated: {cur} -> {new_val} (+{n})", "success")
    return new_val


# ==================== MATCH COUNTERS ====================
async def _inc_match(uid: str) -> int:
    async with _global_match_lock:
        val = _global_match_counter.get(str(uid), 0) + 1
        _global_match_counter[str(uid)] = val
        return val


async def _dec_match(uid: str) -> int:
    async with _global_match_lock:
        val = max(0, _global_match_counter.get(str(uid), 0) - 1)
        _global_match_counter[str(uid)] = val
        return val


async def _get_match_count(uid: str) -> int:
    async with _global_match_lock:
        return _global_match_counter.get(str(uid), 0)


async def _get_total_match_count() -> int:
    async with _global_match_lock:
        return sum(_global_match_counter.values())


# ==================== USERS & COUPONS ====================
def load_users() -> dict:
    if not os.path.exists(USERS_FILE):
        default_users = {
            "admin": {
                "password": hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest(),
                "is_admin": True,
                "credits": 999999,
                "guilds": [],
                "created": time.time(),
            }
        }
        save_users(default_users)
        return default_users
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Ensure admin account is synced with ADMIN_PASSWORD ("DT40")
            admin_pwd_hash = hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest()
            if "admin" not in data or data.get("admin", {}).get("password") != admin_pwd_hash:
                data["admin"] = {
                    "password": admin_pwd_hash,
                    "is_admin": True,
                    "credits": 999999,
                    "guilds": data.get("admin", {}).get("guilds", []),
                    "created": data.get("admin", {}).get("created", time.time()),
                }
                save_users(data)
            return data
    except Exception:
        return {}


def save_users(users: dict):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)


def load_coupons() -> dict:
    if not os.path.exists(COUPONS_FILE):
        default_coupons = {
            "DT40-PRO-GLORY": {"credits": 500, "created": time.time(), "used_by": None},
            "DT40-WELCOME": {"credits": 50, "created": time.time(), "used_by": None},
        }
        save_coupons(default_coupons)
        return default_coupons
    try:
        with open(COUPONS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_coupons(coupons: dict):
    with open(COUPONS_FILE, "w", encoding="utf-8") as f:
        json.dump(coupons, f, indent=2)


def load_notices() -> list:
    if not os.path.exists(NOTICES_FILE):
        return []
    try:
        with open(NOTICES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_notices(notices: list):
    with open(NOTICES_FILE, "w", encoding="utf-8") as f:
        json.dump(notices, f, indent=2)


def _hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


def _make_session_token() -> str:
    return secrets.token_urlsafe(32)


def _current_user(request):
    token = request.cookies.get("session")
    if not token or token not in _sessions:
        return None
    return _sessions[token]


# ==================== TEAMS STORAGE ====================
def _next_unique_group_id(clan_id: str) -> str:
    base = str(clan_id).strip()
    if not os.path.exists(os.path.join(TEAMS_DIR, f"group_{base}.json")) and not any(
        f.startswith(f"group_{base}_") and f.endswith(".json") for f in os.listdir(TEAMS_DIR)
    ):
        return base
    idx = 2 if os.path.exists(os.path.join(TEAMS_DIR, f"group_{base}.json")) else 1
    while os.path.exists(os.path.join(TEAMS_DIR, f"group_{base}_{idx}.json")):
        idx += 1
    return f"{base}_{idx}"


_teams_memo: Optional[list] = None
_teams_memo_time: float = 0.0
_TEAMS_MEMO_TTL = 2.5


def _invalidate_teams_memo():
    global _teams_memo, _teams_memo_time
    _teams_memo = None
    _teams_memo_time = 0.0


def save_team_file(clan_id: str, region: str, accounts: list, group_id: Optional[str] = None) -> str:
    gid = str(group_id).strip() if group_id else _next_unique_group_id(str(clan_id))
    path = os.path.join(TEAMS_DIR, f"group_{gid}.json")
    data = {
        "clan_id": str(clan_id),
        "region": str(region).upper(),
        "group_id": gid,
        "created_at": time.time(),
        "accounts": accounts,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    _invalidate_teams_memo()
    return gid


def load_all_team_files() -> list:
    global _teams_memo, _teams_memo_time
    now = time.time()
    if _teams_memo is not None and (now - _teams_memo_time) < _TEAMS_MEMO_TTL:
        return [dict(t) for t in _teams_memo]
    teams = []
    if not os.path.exists(TEAMS_DIR):
        return teams
    for f in os.listdir(TEAMS_DIR):
        if f.startswith("group_") and f.endswith(".json"):
            try:
                with open(os.path.join(TEAMS_DIR, f), "r", encoding="utf-8") as fp:
                    d = json.load(fp)
                    accs = d.get("accounts", [])
                    if accs:
                        d["uids"] = [str(a.get("uid")) for a in accs if a.get("uid")]
                        d["account_ids"] = [str(a.get("account_id")) for a in accs if a.get("account_id")]
                        d["count"] = len(accs)
                        teams.append(d)
            except Exception:
                pass
    _teams_memo = teams
    _teams_memo_time = now
    return [dict(t) for t in teams]


# ==================== TOKEN CACHE & DEVICES (LEVEL-UP-OUT) ====================
_token_cache_memo: Dict[str, Any] = {}
_token_cache_memo_time: float = 0.0
_TOKEN_CACHE_MEMO_TTL = 60.0

def _json_serializer(obj):
    if isinstance(obj, (bytes, bytearray)):
        return {"__bytes_hex__": bytes(obj).hex()}
    raise TypeError(f"Type {type(obj)} not serializable")

def _json_deserializer(obj):
    if isinstance(obj, dict):
        if "__bytes_hex__" in obj and len(obj) == 1:
            try:
                return bytes.fromhex(obj["__bytes_hex__"])
            except Exception:
                return b""
        return {k: _json_deserializer(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_deserializer(x) for x in obj]
    return obj

def _load_token_cache() -> dict:
    global _token_cache_memo, _token_cache_memo_time
    now = time.time()
    if _token_cache_memo and (now - _token_cache_memo_time) < _TOKEN_CACHE_MEMO_TTL:
        return _token_cache_memo
    if os.path.exists(TOKEN_CACHE_FILE):
        try:
            with open(TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content:
                parsed = _json_deserializer(json.loads(content))
                if isinstance(parsed, dict):
                    _token_cache_memo = parsed
                    _token_cache_memo_time = now
                    return parsed
        except Exception:
            pass
    return {}


def _save_token_cache(cache: dict) -> None:
    global _token_cache_memo, _token_cache_memo_time
    try:
        tmp = TOKEN_CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, separators=(",", ":"), default=_json_serializer)
        os.replace(tmp, TOKEN_CACHE_FILE)
        _token_cache_memo = cache
        _token_cache_memo_time = time.time()
    except Exception:
        pass


def cache_get(uid: str) -> Optional[dict]:
    cache = _load_token_cache()
    entry = cache.get(str(uid))
    if not entry:
        return None
    ts = entry.get("cached_at") or entry.get("timestamp") or 0
    if time.time() - ts > TOKEN_CACHE_TTL:
        del cache[str(uid)]
        _save_token_cache(cache)
        return None
    if isinstance(entry.get("aes_ak"), str) and entry["aes_ak"]:
        try: entry["aes_ak"] = bytes.fromhex(entry["aes_ak"])
        except Exception: entry["aes_ak"] = AES_KEY
    if isinstance(entry.get("iv_i"), str) and entry["iv_i"]:
        try: entry["iv_i"] = bytes.fromhex(entry["iv_i"])
        except Exception: entry["iv_i"] = AES_IV
    return entry


def cache_set(uid: str, data: dict) -> None:
    cache = _load_token_cache()
    entry = dict(data)
    jitter = random.uniform(-TOKEN_CACHE_TTL * 0.20, TOKEN_CACHE_TTL * 0.20)
    now_t = time.time() + jitter
    entry["timestamp"] = now_t
    entry["cached_at"] = now_t
    cache[str(uid)] = entry
    _save_token_cache(cache)


def cache_invalidate(uid: str) -> None:
    cache = _load_token_cache()
    if str(uid) in cache:
        del cache[str(uid)]
        _save_token_cache(cache)


def _get_device_for_uid(uid: str) -> dict:
    devs = {}
    if os.path.exists(DEVICES_FILE):
        try:
            with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                if isinstance(d, dict):
                    devs = d
        except Exception:
            devs = {}
    k = str(uid)
    if k in devs and isinstance(devs[k], dict) and devs[k].get("unique_device_id"):
        if not devs[k].get("client_ip"):
            devs[k]["client_ip"] = random.choice([
                f"103.{random.randint(4,15)}.{random.randint(0,255)}.{random.randint(1,254)}",
                f"27.{random.randint(123,147)}.{random.randint(0,255)}.{random.randint(1,254)}",
                f"202.{random.randint(134,140)}.{random.randint(0,255)}.{random.randint(1,254)}",
            ])
        return devs[k]
    nd = {
        "unique_device_id": f"Google|{uuid.uuid4()}",
        "client_ip": random.choice([
            f"103.{random.randint(4,15)}.{random.randint(0,255)}.{random.randint(1,254)}",
            f"27.{random.randint(123,147)}.{random.randint(0,255)}.{random.randint(1,254)}",
            f"202.{random.randint(134,140)}.{random.randint(0,255)}.{random.randint(1,254)}",
            f"110.{random.randint(232,235)}.{random.randint(0,255)}.{random.randint(1,254)}",
        ]),
        "brand": "Xiaomi",
        "model": "Xiaomi POCO X3",
        "gpu_renderer": "Adreno (TM) 618",
        "system_software": "Android OS 10 / API-29 (QQ3A.200805.001/135998ea76)",
    }
    devs[k] = nd
    try:
        tmp = DEVICES_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(devs, f, indent=2)
        os.replace(tmp, DEVICES_FILE)
    except Exception:
        pass
    return nd


# ==================== NETWORK & DNS HELPERS ====================
_APP_DNS_CACHE: Dict[str, Tuple[str, float]] = {}
_APP_DNS_CACHE_TTL = 300.0
_APP_HTTP_CLIENT: Optional[httpx.AsyncClient] = None


def _get_app_http_client() -> httpx.AsyncClient:
    global _APP_HTTP_CLIENT
    if _APP_HTTP_CLIENT is None:
        lim = httpx.Limits(max_connections=60, max_keepalive_connections=20)
        try:
            tr = httpx.AsyncHTTPTransport(verify=False, local_address="0.0.0.0", retries=1)
            _APP_HTTP_CLIENT = httpx.AsyncClient(timeout=8.0, verify=False, limits=lim, transport=tr)
        except Exception:
            _APP_HTTP_CLIENT = httpx.AsyncClient(timeout=8.0, verify=False, limits=lim)
    return _APP_HTTP_CLIENT


async def resolve_host_cloudflare(hostname: str) -> str:
    try:
        socket.inet_aton(hostname)
        return hostname
    except Exception:
        pass
    now = time.time()
    cached = _APP_DNS_CACHE.get(hostname)
    if cached and now < cached[1]:
        return cached[0]
    try:
        loop = asyncio.get_running_loop()
        info = await asyncio.wait_for(loop.getaddrinfo(hostname, None, family=socket.AF_INET), timeout=2.0)
        if info:
            ip = info[0][4][0]
            _APP_DNS_CACHE[hostname] = (ip, now + _APP_DNS_CACHE_TTL)
            return ip
    except Exception:
        pass
    for url, hdrs in (
        (f"https://1.1.1.1/dns-query?name={hostname}&type=A", {"accept": "application/dns-json", "Host": "cloudflare-dns.com"}),
        (f"https://8.8.8.8/resolve?name={hostname}&type=A", {"accept": "application/json"}),
    ):
        try:
            cli = _get_app_http_client()
            resp = await cli.get(url, headers=hdrs, timeout=2.5)
            if resp.status_code == 200:
                answers = resp.json().get("Answer", [])
                ips = [a["data"] for a in answers if a.get("type") == 1]
                if ips:
                    ip = ips[0]
                    _APP_DNS_CACHE[hostname] = (ip, now + _APP_DNS_CACHE_TTL)
                    return ip
        except Exception:
            pass
    return hostname


def optimize_tcp_socket(sock: socket.socket):
    try:
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    except Exception:
        pass


def optimize_udp_socket(sock: socket.socket):
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 262144)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 262144)
    except Exception:
        pass


# ==================== PROTOBUF & CRYPTO PRIMITIVES ====================
def encode_varint(n: int) -> bytes:
    if n < 0:
        return b""
    res = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            res.append(b | 0x80)
        else:
            res.append(b)
            break
    return bytes(res)


def decode_varint(data: bytes, offset: int) -> Tuple[Optional[int], int]:
    result = 0
    shift = 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, offset
        shift += 7
        if shift > 64:
            return None, offset
    return None, offset


def decode_protobuf_dict(data: bytes) -> dict:
    result: Dict[str, Any] = {}
    offset = 0
    while offset < len(data):
        tag, offset = decode_varint(data, offset)
        if tag is None:
            break
        wire_type = tag & 0x07
        field_num = str(tag >> 3)
        if wire_type == 0:
            val, offset = decode_varint(data, offset)
            result[field_num] = {"type": "int", "data": val}
        elif wire_type == 2:
            length, offset = decode_varint(data, offset)
            if length is None or offset + length > len(data):
                break
            val_bytes = data[offset:offset + length]
            offset += length
            try:
                result[field_num] = {"type": "str", "data": val_bytes.decode("utf-8")}
            except Exception:
                result[field_num] = {"type": "bytes", "data": val_bytes}
        else:
            break
    return result


def decode_protobuf_2(data: bytes) -> dict:
    try:
        from protobuf_decoder.protobuf_decoder import Parser
        parsed = Parser().parse(data)
        out = {}
        for f in parsed:
            val = getattr(f, "data", None) or getattr(f, "value", None)
            out[f.id] = {"data": val}
        return out
    except Exception:
        return {}


def _raw_fields_multi(buf: bytes) -> dict:
    out: Dict[int, list] = {}
    pos = 0
    n = len(buf)
    while pos < n:
        tag = 0
        shift = 0
        while pos < n:
            b = buf[pos]
            pos += 1
            tag |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
            if shift > 63:
                return out
        fn = tag >> 3
        wt = tag & 7
        if fn <= 0:
            return out
        if wt == 0:
            val = 0
            shift = 0
            while pos < n:
                b = buf[pos]
                pos += 1
                val |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            out.setdefault(fn, []).append(("varint", val))
        elif wt == 1:
            if pos + 8 > n:
                return out
            pos += 8
        elif wt == 2:
            ln = 0
            shift = 0
            while pos < n:
                b = buf[pos]
                pos += 1
                ln |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            if ln < 0 or pos + ln > n:
                return out
            out.setdefault(fn, []).append(("bytes", buf[pos:pos + ln]))
            pos += ln
        elif wt == 5:
            if pos + 4 > n:
                return out
            pos += 4
        else:
            return out
    return out


def _extract_member_glory(raw_bytes: bytes) -> Dict[str, int]:
    res: Dict[str, int] = {}
    if not raw_bytes or len(raw_bytes) < 6:
        return res
    for off in (0, 64, 48, 32, 16):
        if len(raw_bytes) <= off + 4:
            continue
        chunk = raw_bytes[off:]
        try:
            pb = infoClan_pb2.GuildInfoResponse()
            pb.ParseFromString(chunk)
            if pb.members:
                for m in pb.members:
                    muid = str(getattr(m.basicInfo, "uid", 0) or 0)
                    if muid and muid != "0":
                        res[muid] = int(getattr(m, "weeklyActivity", 0) or getattr(m, "contribution", 0) or getattr(m, "totalActivity", 0) or 0)
                if res:
                    return res
        except Exception:
            pass
        try:
            top = _raw_fields_multi(chunk)
            for fn in (1, 2):
                for wt, val in top.get(fn, []):
                    if wt != "bytes":
                        continue
                    mf = _raw_fields_multi(val)
                    bi_list = [v for t, v in mf.get(1, []) if t == "bytes"]
                    if not bi_list:
                        continue
                    bi = _raw_fields_multi(bi_list[0])
                    uid_vals = [v for t, v in bi.get(1, []) if t == "varint"]
                    if not uid_vals:
                        continue
                    muid = str(uid_vals[0])
                    if not muid or muid == "0":
                        continue
                    wk = 0
                    for gfn in (10, 13, 11):
                        gvals = [v for t, v in mf.get(gfn, []) if t == "varint"]
                        if gvals and int(gvals[0]) > 0:
                            wk = int(gvals[0])
                            break
                    res[muid] = wk
            if res:
                return res
        except Exception:
            pass
    return res


def create_proto(fields: Dict[Any, Any]) -> bytes:
    buf = bytearray()
    for field_num, value in fields.items():
        fn = int(field_num)
        if isinstance(value, int):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(value))
        elif isinstance(value, str):
            enc = value.encode("utf-8")
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(enc)))
            buf.extend(enc)
        elif isinstance(value, (bytes, bytearray)):
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(value)))
            buf.extend(value)
        elif isinstance(value, dict):
            sub = create_proto(value)
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(sub)))
            buf.extend(sub)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    sub = create_proto(item)
                    buf.extend(encode_varint((fn << 3) | 2))
                    buf.extend(encode_varint(len(sub)))
                    buf.extend(sub)
    return bytes(buf)


async def aes_encrypt(payload: bytes, key: Any, iv: Any) -> bytes:
    if isinstance(key, str):
        try: key = bytes.fromhex(key)
        except Exception: key = AES_KEY
    elif isinstance(key, dict) and "__bytes_hex__" in key:
        try: key = bytes.fromhex(key["__bytes_hex__"])
        except Exception: key = AES_KEY
    elif not isinstance(key, (bytes, bytearray)) or len(key) != 16:
        key = AES_KEY
    if isinstance(iv, str):
        try: iv = bytes.fromhex(iv)
        except Exception: iv = AES_IV
    elif isinstance(iv, dict) and "__bytes_hex__" in iv:
        try: iv = bytes.fromhex(iv["__bytes_hex__"])
        except Exception: iv = AES_IV
    elif not isinstance(iv, (bytes, bytearray)) or len(iv) != 16:
        iv = AES_IV
    cipher = AES.new(key, AES.MODE_CBC, iv)
    return cipher.encrypt(pad(payload, AES.block_size))


def encrypt_aes(hex_data: str) -> str:
    cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
    return cipher.encrypt(pad(bytes.fromhex(hex_data), AES.block_size)).hex()


def create_packet(Pk: str, N: str, K: bytes, V: bytes) -> bytes:
    A = encrypt_aes(Pk)
    O = len(A) // 2
    H = hex(O)[2:]
    H = H if len(H) > 1 else "0" + H
    data = N + "0" * (8 - len(H)) + H + A
    return bytes.fromhex(data)


async def build_tcp_startup_packet(account_id, token, server_time, key, iv, region="BD", typ="OnLine") -> str:
    uid_hex = f"{int(account_id):016x}"
    ts_hex = f"{int(server_time):08x}"
    enc = (await aes_encrypt(token.encode(), key, iv)).hex()
    enc_len = f"{len(enc)//2:08x}"
    reg = str(region).upper() if region else "BD"
    if typ == "OnLine":
        pfx = "7219" if reg in ("BD", "ID") else ("7214" if reg == "IND" else "7215")
        return f"{pfx}{uid_hex}{ts_hex}00000000{enc_len}{enc}"
    pfx = "9219" if reg in ("BD", "ID") else ("9214" if reg == "IND" else "9215")
    return f"{pfx}{uid_hex}{ts_hex}{enc_len}{enc}"


async def send_keep_alive(region="BD") -> bytes:
    try:
        reg = str(region).upper() if region else "BD"
        return bytes.fromhex("0219" if reg in ("BD", "ID") else ("0214" if reg == "IND" else "0215"))
    except Exception:
        return bytes.fromhex("0219")


# ==================== DT40 BR RANK SQUAD PACKETS ====================
_BRR_14_1 = "08FBA33B0522052002041B0222220007000C00010004000547E265AE1080779546762514110104076fa2e8770e748c3f6a68ed75000000ff08080500cacfa16d"
_BRR_14_3 = "0107090a0b120f19202729"
_BRR_14_7 = "1002"
_BRR_14_11 = "0362625351"


def _DT40_br_prefix(region="BD") -> str:
    reg = str(region or "BD").upper()
    if reg == "IND":
        return "0514"
    if reg == "BD":
        return "0519"
    return "0515"


def DT40_create_team(key: bytes, iv: bytes, game_version="1.132.21", region="BD") -> bytes:
    """Create a BR Ranked squad room."""
    reg = str(region or "BD").upper()
    fields = {
        1: 1,
        2: {
            2: bytes.fromhex("01"), 3: 1, 4: 3, 5: "en",
            8: [{1: "IDC2", 3: reg}, {1: "IDC3", 3: reg}, {1: "IDC1", 3: reg}],
            9: 2,
            10: bytes.fromhex("01090a0b1219202729"),
            11: 1, 13: 1,
            14: {
                1: _BRR_14_1,
                2: 181,
                3: bytes.fromhex(_BRR_14_3),
                4: "vYY]", 6: 12,
                7: bytes.fromhex(_BRR_14_7),
                8: str(game_version or "1.132.21"), 9: 6, 10: 1,
                11: b"\x03" + _BRR_14_11.encode(),
            },
            19: 329, 21: bytes.fromhex("374f521955"),
            24: [{1: 3, 2: 394}, {1: 4, 2: 391}, {1: 5, 2: 192},
                 {1: 29, 2: 204}, {1: 22, 2: 120}, {1: 14, 2: 175}, {1: 21}],
        }
    }
    return create_packet(create_proto(fields).hex(), _DT40_br_prefix(reg), key, iv)


def DT40_join_match(account_id: int, group_id: str, key: bytes, iv: bytes, region="BD", game_version="1.132.21") -> bytes:
    """BR Ranked - join match room packet."""
    reg = str(region or "BD").upper()
    fields = {
        1: 4,
        2: {
            1: int(account_id), 3: int(account_id),
            4: bytes.fromhex("0107090a0b120f19202729"), 8: 1,
            9: {
                1: _BRR_14_1,
                2: 235, 3: {14: 80, 11: 86}, 4: "{Y\\R", 6: 13, 7: {2: 4},
                8: str(game_version), 9: 2, 10: 1, 11: "0362625351"
            },
            10: str(group_id), 11: {1: "IDC3", 2: 107, 3: reg},
            13: "en", 16: "374f5219", 20: {1: 21}, 23: "a_6534489873065906362",
            24: "https://dl-sg-production.freefiremobile.com/", 27: {1: 2, 2: 4}
        }
    }
    return create_packet(create_proto(fields).hex(), _DT40_br_prefix(reg), key, iv)


def DT40_start_match(account_id: int, key: bytes, iv: bytes, region="BD") -> bytes:
    """BR Ranked - leader starts matchmaking."""
    reg = str(region or "BD").upper()
    fields = {1: 9, 2: {1: int(account_id), 7: {1: "IDC3", 2: 410, 3: reg}}}
    return create_packet(create_proto(fields).hex(), _DT40_br_prefix(reg), key, iv)


def DT40_get_team(account_id: int, key: bytes, iv: bytes) -> bytes:
    """BR Ranked - refresh squad state."""
    return create_packet(create_proto({1: 72, 2: {1: int(account_id)}}).hex(), "0515", key, iv)


def invite_player_in_team(target_uid: int, key: bytes, iv: bytes, region="BD") -> bytes:
    reg = str(region or "BD").upper()
    fields = {1: 2, 2: {1: int(target_uid), 3: {1: "IDC1", 2: 500, 3: reg}}}
    return create_packet(create_proto(fields).hex(), _DT40_br_prefix(reg), key, iv)


def accept_team_invite(target_uid: int, group_id: str, key: bytes, iv: bytes, region="BD") -> bytes:
    reg = str(region or "BD").upper()
    fields = {1: 3, 2: {1: int(target_uid), 2: str(group_id), 3: {1: "IDC1", 2: 500, 3: reg}}}
    return create_packet(create_proto(fields).hex(), _DT40_br_prefix(reg), key, iv)


def ready_for_game(uid: int, key: bytes, iv: bytes, region="BD") -> bytes:
    reg = str(region or "BD").upper()
    fields = {1: 5, 2: {1: int(uid), 2: 1, 3: {1: "IDC1", 2: 500, 3: reg}}}
    return create_packet(create_proto(fields).hex(), _DT40_br_prefix(reg), key, iv)


def team_fresh(account_id: int, key: bytes, iv: bytes) -> bytes:
    fields = {1: 17, 2: {1: int(account_id)}}
    return create_packet(create_proto(fields).hex(), "0515", key, iv)


def start_match_team(account_id: int, key: bytes, iv: bytes, region="BD") -> bytes:
    return DT40_start_match(account_id, key, iv, region)


# ==================== BATTLE ROYALE START PACKET ====================
BR_HEX = (
    "080112ac0d0a0101100f3a0a0a04494443311a0242443a0a0a04494443321a0242443a0a0a04494443331a024244"
    "40064a0901090a0b1219202729580162bd0c0a800130384642413333423433323244433232303230333230303132"
    "32323130303031303038453030303330303841303032344235383634394234313330324437423434363736323531"
    "34303030313034303765306130643834383065373438633366366161303439643430303030303066663038306130"
    "353031636163666131366410c6011ab9037e585c541303054d51000b5c545102560057050309525a085207085303"
    "0057550101545600000b051204014f7d5c4045491a051d04191009034c01567c77025a6842627e7a63494477675b"
    "79770e7708647b007c7c081302447b5d635174567c4f7f677f76565074744c5a7b515c5a5b515063450812535f5d"
    "4c1e63791d754541044c646a6640014346504b594564134b7849470b6c7e7d5b466a1e46090d1104024908595078"
    "5761007e7e45067e410f5e0066567e427f520502734b000c130a494502601c5362621e6a0b71426f5a405343795a"
    "49197b1a5a4840790c13034c197349517642174051597f5c6f4342435e5a030008644a05435c790e1b084c606973"
    "791e40646217505d687b484c7f707a185269057943400005081302004d0700640a007370405d714943584261057a"
    "6655016c70797c6a7f7c0c16034f701a015563610475431b015e0558670553401a5a037413771b66000f16054956"
    "4a7f50477b697304606c0541696876046346561e464a047f74750c1300054d447705135059437e5579435e65674a"
    "434500074a7b0240597c4f700d12054e5a4746597b5e5f5b704250405c1e64745041537b61451a08616a44052204"
    "7b5f5d5d300c3a1a1101404b4202020201041511647b7163746e7c5b57725d5550534207312e3133322e39480650"
    "015ab1050362625351"
)


async def start_game_battle_royale(region: str, client_version: str, writer: asyncio.StreamWriter, key: bytes, iv: bytes):
    packet = bytes.fromhex(BR_HEX)
    try:
        proto = JXEFF_pb2.StartMatch()
        proto.ParseFromString(packet)
        if hasattr(proto, "main") and hasattr(proto.main, "region_list") and len(proto.main.region_list) > 0:
            proto.main.region_list[0].region = region
            if len(proto.main.region_list) > 1:
                proto.main.region_list[1].region = region
        if hasattr(proto, "main") and hasattr(proto.main, "client_version"):
            proto.main.client_version.remote_version = client_version
        packet = proto.SerializeToString()
    except Exception:
        pass

    enc = (await aes_encrypt(packet, key, iv)).hex()
    plen = len(enc) // 2
    hl = hex(plen)[2:]
    hl = hl if len(hl) > 1 else "0" + hl
    reg = str(region or "BD").upper()
    pfx = "0319" if reg == "BD" else ("0314" if reg == "IND" else "0315")
    final = bytes.fromhex(pfx + "0" * (8 - len(hl)) + hl + enc)
    writer.write(final)
    await writer.drain()
    bot_state.log(f"[SEARCH] BR Search Sent ({plen}B | Region: {reg})", "info")


# ==================== CLAN / GUILD JOIN ====================
def _create_clan_payload(clan_id: str) -> Optional[bytes]:
    try:
        raw = encode_varint(0x08) + encode_varint(int(clan_id))
        return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(raw, AES.block_size))
    except Exception:
        return None


async def join_clan(jwt_token: str, clan_id: str, region: str = "BD", server_url: Optional[str] = None) -> Tuple[bool, str]:
    try:
        payload = _create_clan_payload(clan_id)
        if not payload:
            return False, "Payload construction failed"
        base_url = _normalize_server_url(server_url, region)
        url = f"{base_url}/RequestJoinClan"
        hdrs = {
            "Expect": "100-continue",
            "Authorization": f"Bearer {jwt_token}",
            "X-Unity-Version": "2018.4.12f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB55",
            "Content-Type": "application/octet-stream",
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 11; SM-A305F)",
            "Host": base_url.replace("https://", "").replace("http://", "").split("/")[0],
            "Connection": "Keep-Alive",
        }
        conn = aiohttp.TCPConnector(family=socket.AF_INET)
        async with aiohttp.ClientSession(connector=conn, timeout=aiohttp.ClientTimeout(total=12)) as session:
            async with session.post(url, headers=hdrs, data=payload) as resp:
                if resp.status == 200:
                    bot_state.log(f"[CLAN] Join Request Sent for Guild {clan_id} ({region})", "success")
                    return True, ""
                text = await resp.text()
                return False, text[:100]
    except Exception as e:
        return False, str(e)


# ==================== UDP MATCH RUNNER (BATTLE ROYALE) ====================
async def uleb_encode(n: int) -> bytes:
    res = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            res.append(b | 0x80)
        else:
            res.append(b)
            break
    return bytes(res)


async def zigzag_encode_signed(n: int) -> bytes:
    val = (n << 1) ^ (n >> 31)
    return await uleb_encode(val & 0xFFFFFFFF)


async def has_ssan_zig(n: int) -> bytes:
    return await uleb_encode(n)


async def tea_enc(v0: int, v1: int, k0: int, k1: int, k2: int, k3: int) -> Tuple[int, int]:
    delta = 0x9E3779B9
    s = 0
    MASK = 0xFFFFFFFF
    for _ in range(32):
        s = (s + delta) & MASK
        v0 = (v0 + ((((v1 << 4) & MASK) + k0) ^ ((v1 + s) & MASK) ^ (((v1 >> 5) & MASK) + k1))) & MASK
        v1 = (v1 + ((((v0 << 4) & MASK) + k2) ^ ((v0 + s) & MASK) ^ (((v0 >> 5) & MASK) + k3))) & MASK
    return v0, v1


async def tea_cbc_encrypt(padded: bytes, key_bytes: bytes) -> bytes:
    k = struct.unpack(">4I", key_bytes[:16])
    blocks = [padded[i:i + 8] for i in range(0, len(padded), 8)]
    out = bytearray()
    iv0 = iv1 = 0
    for blk in blocks:
        v0, v1 = struct.unpack(">2I", blk)
        v0 ^= iv0
        v1 ^= iv1
        ev0, ev1 = await tea_enc(v0, v1, *k)
        out += struct.pack(">2I", ev0, ev1)
        iv0, iv1 = ev0, ev1
    return bytes(out)


async def crc7_buff(crc: int, buf: bytes) -> int:
    for b in buf:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0x8C
            else:
                crc >>= 1
    return crc & 0x7F


async def sv_frame(msg_key: int, layout: list, so: int, cmd: int, oid: Optional[int], flags: int,
                   content: bytes, key: bytes, encrypted: bool = True) -> bytes:
    hdr = bytearray([msg_key, 0, cmd & 0xFF, (cmd >> 8) & 0xFF])
    if oid is not None:
        hdr.append(oid & 0xFF)
    hdr.append(flags & 0xFF)
    tot = len(content)
    hdr.extend([tot & 0xFF, (tot >> 8) & 0xFF])
    raw = bytes(hdr) + content
    pad_len = (8 - (len(raw) % 8)) % 8
    padded = raw + bytes([pad_len] * pad_len) if pad_len else raw
    body = await tea_cbc_encrypt(padded, key) if encrypted else padded
    pkt = bytearray([0x5A, 0, len(body) & 0xFF, (len(body) >> 8) & 0xFF]) + body
    pkt[1] = await crc7_buff(0, pkt[2:])
    return bytes(pkt)


async def build_hello_packet(text: str, key: bytes, match_code: Any) -> str:
    content = text.encode("utf-8")
    pkt = await sv_frame(0x5B, [1, 2], 0, 1, 0, 0, content, key, encrypted=True)
    return pkt.hex()


async def build_match_startup_packets(token: str, udp_key: str, match_code: Any, account_id: Any,
                                      block_val: Any, server_ip="", region="BD",
                                      client_version="1.132.21", access_token="") -> Tuple[str, str]:
    token = token.strip()
    key_bytes = bytes.fromhex(udp_key)
    code_digits = [int(ch) for ch in str(match_code).strip() if ch.isdigit()] or [3, 0, 1, 4, 2]
    thunder_jwt = token[:660] if len(token) > 660 else token
    sharma_jwt = token[660:] if len(token) > 660 else ""
    eth = thunder_jwt.encode() if isinstance(thunder_jwt, str) else thunder_jwt
    esh = sharma_jwt.encode() if isinstance(sharma_jwt, str) else sharma_jwt
    garena420 = await has_ssan_zig(len(eth)) + eth

    reg = str(region or "BD").upper()
    csoversea_block = bytes.fromhex(
        "ca0163736f7665727365612e7374726f6e67686f6c642e66726565666972656d6f62696c652e636f6d"
        "3b302e302e302e303b33342e3132362e37362e34353b33342e38372e3137372e31343b33342e38372e"
        "3137302e3233303b33352e3138352e3138332e35370000000000000100000000000000000000000001"
        "0000ae0600000100000000030200e4fbd3e4b0bea5df110200"
    )
    mid = bytes.fromhex("0000000001000102030101") + await has_ssan_zig(len(reg)) + reg.encode()
    mid += bytes.fromhex("0001030001000004")
    mid += await has_ssan_zig(len(client_version)) + client_version.encode()
    mid += await has_ssan_zig(len("2019121229")) + b"2019121229"
    mid += csoversea_block
    clean_ip = server_ip.split(":")[0] if server_ip else "0.0.0.0"
    mid += await has_ssan_zig(len(clean_ip)) + clean_ip.encode()
    if access_token:
        ca = access_token.strip()
        mid += await has_ssan_zig(len(ca)) + ca.encode()
    mid += await has_ssan_zig(len(esh)) + esh

    acc_int = int(account_id) if str(account_id).isdigit() else 0
    blk_int = int(block_val) if str(block_val).isdigit() else 0
    tg = (
        await uleb_encode(acc_int) + await uleb_encode(blk_int) +
        await uleb_encode(1) + await uleb_encode(BR_MODE_ID) +
        await uleb_encode(blk_int) + await uleb_encode(BR_MAP_ID) + mid
    )

    process = await sv_frame(0x5E, code_digits, 2, 447, 0, 1, garena420, key_bytes)
    loading = await sv_frame(0x5A, code_digits, 2, 448, 1, 1, tg, key_bytes)
    return process.hex(), loading.hex()


async def play_game(server_ip_port: str, thunder: str, sharma: str, udp_key: str, match_code: Any,
                    account_id: Any, player_region: str, client_version: str,
                    key: bytes, iv: bytes, match_index: int, on_match_complete=None):
    """
    Asynchronous UDP match session for Free Fire Battle Royale.
    Delivers handshake, anti-AFK fire, ping, detects match finish, and increments glory.
    """
    t0 = time.time()
    sock = None
    uid_str = str(account_id)
    completed = False
    stop_event = asyncio.Event()

    try:
        if ":" not in server_ip_port:
            bot_state.log(f"[MATCH #{match_index}] Invalid server: {server_ip_port}", "error")
            return
        ip, port_s = server_ip_port.split(":", 1)
        port = int(port_s)
        rip = await resolve_host_cloudflare(ip)
        loop = asyncio.get_event_loop()

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(("0.0.0.0", 0))
        except Exception:
            pass
        optimize_udp_socket(sock)
        sock.setblocking(False)

        udp_key_bytes = bytes.fromhex(udp_key)
        hello_hex = await build_hello_packet(f"{account_id}_2585", udp_key_bytes, match_code)
        await loop.sock_sendto(sock, bytes.fromhex(hello_hex), (rip, port))

        bot_state.log(f"[MATCH #{match_index}] UDP Handshake -> {server_ip_port} (DNS: {rip})", "info")

        # Deliver thunder (CMD 447) and sharma (CMD 448)
        await asyncio.sleep(0.3)
        await loop.sock_sendto(sock, bytes.fromhex(thunder), (rip, port))
        await asyncio.sleep(0.2)
        await loop.sock_sendto(sock, bytes.fromhex(sharma), (rip, port))
        bot_state.log(f"[MATCH #{match_index}] Startup Packets Delivered", "success")

        # UDP KeepAlive Ping loop
        async def keepalive_loop():
            while not stop_event.is_set():
                try:
                    ping_pkt = await sv_frame(0x6D, [1, 2], 0, 1, 0, 0, b"\x01", udp_key_bytes)
                    await loop.sock_sendto(sock, ping_pkt, (rip, port))
                except Exception:
                    pass
                await asyncio.sleep(3.0)

        # Anti-AFK Fire action loop
        async def anti_afk_loop():
            while not stop_event.is_set():
                try:
                    await asyncio.sleep(random.uniform(2.0, 4.0))
                    fire_pkt = await sv_frame(0x68, [1, 2], 0, 104, 0, 0, b"\x01\x00", udp_key_bytes)
                    await loop.sock_sendto(sock, fire_pkt, (rip, port))
                except Exception:
                    pass

        ping_task = asyncio.create_task(keepalive_loop())
        afk_task = asyncio.create_task(anti_afk_loop())

        last_activity = time.time()
        while time.time() - t0 < MAX_MATCH_DURATION:
            if bot_state.is_paused(uid_str):
                break
            try:
                resp, _ = await asyncio.wait_for(loop.sock_recvfrom(sock, 65535), timeout=2.0)
                if resp:
                    last_activity = time.time()
                    if len(resp) > 8:
                        # Inspect frame CMD
                        cmd = resp[2] | (resp[3] << 8) if len(resp) >= 4 else 0
                        if cmd in [103, 107]:
                            bot_state.log(f"[MATCH #{match_index}] Server Match Finished! (CMD: {cmd})", "success")
                            completed = True
                            await add_glory(1)
                            break
            except asyncio.TimeoutError:
                if time.time() - last_activity > MATCH_IDLE_TIMEOUT:
                    bot_state.log(f"[MATCH #{match_index}] Natural Match Complete (Idle Timeout)", "success")
                    completed = True
                    await add_glory(1)
                    break
            except Exception:
                await asyncio.sleep(0.5)

        stop_event.set()
        ping_task.cancel()
        afk_task.cancel()

    except Exception as e:
        bot_state.log(f"[MATCH #{match_index}] Match error: {e}", "error")
    finally:
        stop_event.set()
        if sock:
            try:
                sock.close()
            except Exception:
                pass
        await _dec_match(uid_str)
        if completed:
            bot_state.increment_match(uid_str)
            if on_match_complete:
                try:
                    asyncio.create_task(on_match_complete())
                except Exception:
                    pass
        rem = await _get_match_count(uid_str)
        bot_state.update_status(uid_str, "IN_MATCH" if rem > 0 else "ONLINE", rem)


# ==================== AUTHENTICATION & LOGIN WORKFLOW (LEVEL-UP-OUT) ====================
_VER_CACHE: Optional[Tuple[str, str, str]] = None
_VER_CACHE_TIME: float = 0.0

async def _get_version_config_cached() -> Tuple[str, str, str]:
    global _VER_CACHE, _VER_CACHE_TIME
    if _VER_CACHE and (time.time() - _VER_CACHE_TIME) < 7200.0:
        return _VER_CACHE
    try:
        cli = _get_app_http_client()
        r = await cli.get(
            "https://version.ggwhitehawk.com/live/ver.php"
            "?version=1.132.21&lang=hi&device=android&channel=android"
            "&appstore=googleplay&region=BD&whitelist_version=1.3.0&whitelist_sp_version=1.0.0"
        )
        if r.status_code == 200:
                d = r.json()
                rel = d.get("latest_release_version") or "OB55"
                cv = d.get("remote_version") or "1.132.21"
                su = d.get("server_url") or "https://loginbp.ppmainecoonghj.com/"
                _VER_CACHE = (rel, cv, su)
                _VER_CACHE_TIME = time.time()
                return _VER_CACHE
    except Exception:
        pass
    return ("OB55", "1.132.21", "https://loginbp.ppmainecoonghj.com/")


def _extract_raw_key_iv(resp_bytes: bytes, offset: int = 0) -> Tuple[bytes, bytes]:
    try:
        buf = resp_bytes[offset:]
        pos = 0
        raw_fields = {}
        while pos < len(buf):
            tag, pos = decode_varint(buf, pos)
            if tag is None:
                break
            fn, wt = tag >> 3, tag & 7
            if wt == 0:
                _, pos = decode_varint(buf, pos)
            elif wt == 2:
                ln, pos = decode_varint(buf, pos)
                if ln is None or pos + ln > len(buf):
                    break
                raw_fields[fn] = buf[pos:pos + ln]
                pos += ln
            elif wt == 1:
                pos += 8
            elif wt == 5:
                pos += 4
            else:
                break
        for kf, vf in ((22, 23), (24, 25), (6, 7)):
            k = raw_fields.get(kf)
            v = raw_fields.get(vf)
            if isinstance(k, (bytes, bytearray)) and len(k) == 16 and isinstance(v, (bytes, bytearray)) and len(v) == 16:
                return bytes(k), bytes(v)
    except Exception:
        pass
    return AES_KEY, AES_IV


async def get_payload(access_token: str, open_id: str, platform: Any, version: str,
                      lang_code="en", region="BD", uid_hint: Optional[str] = None) -> Tuple[bytes, bytes]:
    dev = _get_device_for_uid(str(uid_hint or open_id))
    return build_login_and_data_payloads(
        access_token, open_id, platform, version, lang_code=lang_code, region=region,
        client_ip=dev.get("client_ip"), device_id=dev.get("unique_device_id")
    )


async def gl_major_login(payload: bytes, login_url: str, release_version: str) -> Optional[Any]:
    url = f"{login_url.rstrip('/')}/MajorLogin"
    hdrs = {
        "Host": "loginbp.ppmainecoonghj.com",
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "Authorization": "Bearer ",
        "Content-Type": "application/x-www-form-urlencoded",
        "ReleaseVersion": release_version,
        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "X-GA": "v1 1",
        "X-GA-SV": str(int(time.time())),
        "X-Unity-Version": "2018.4.12f1",
    }
    _BAN_STATUS = {2, 3, 8, 9, 10, 14, 15}
    _BAN_WORDS = ("protection bypass", "ban", "suspend", "frozen", "freeze", "terminated", "block", "disabled", "restricted")
    try:
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE
        conn = aiohttp.TCPConnector(family=socket.AF_INET, ssl=ssl_ctx)
        async with aiohttp.ClientSession(connector=conn, timeout=aiohttp.ClientTimeout(total=12)) as s:
            async with s.post(url, headers=hdrs, data=payload) as r:
                if r.status != 200:
                    return None
                resp_bytes = await r.read()
                low_raw = resp_bytes.decode("latin1", errors="ignore").lower()
                if any(w in low_raw for w in ("protection bypass", "suspended", "account banned")):
                    return "BANNED"
                best = None
                best_score = -1
                best_off = 0
                for off in [0, 64, 48, 32, 80, 16, 128, 8, 96, 60, 56, 40, 24, 20]:
                    if off >= len(resp_bytes):
                        continue
                    cb = resp_bytes[off:]
                    cand = decode_protobuf_dict(cb)
                    if not cand:
                        continue
                    keys = set(cand.keys())
                    has_jwt = ("8" in keys) or (8 in keys)
                    has_url = ("10" in keys) or (10 in keys)
                    if not has_jwt:
                        st = cand.get("2", {}).get("data") if isinstance(cand.get("2"), dict) else cand.get("2")
                        msg = cand.get("5", {}).get("data") if isinstance(cand.get("5"), dict) else cand.get("5")
                        if st in _BAN_STATUS or (msg and any(w in str(msg).lower() for w in _BAN_WORDS)):
                            return "BANNED"
                    score = len(cand) + (100 if has_jwt else 0) + (50 if has_url else 0)
                    if score > best_score:
                        best = cand
                        best_score = score
                        best_off = off
                    if has_jwt and has_url:
                        break
                if best:
                    ak, iv = _extract_raw_key_iv(resp_bytes, best_off)
                    best["__AES_AK__"] = ak
                    best["__IV_I__"] = iv
                return best
    except Exception:
        return None


async def gl_get_login_data(payload: bytes, jwt_token: str, server_url: str, release_version: str) -> Optional[dict]:
    _base = (server_url or "https://clientbp.ppmainecoonghj.com").rstrip("/")
    url = f"{_base}/GetLoginData"
    _host = _base.replace("https://", "").replace("http://", "").split("/")[0] or "clientbp.ppmainecoonghj.com"
    hdrs = {
        "Host": _host,
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/x-www-form-urlencoded",
        "ReleaseVersion": release_version,
        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "X-GA": "v1 1",
        "X-GA-SV": str(int(time.time())),
        "X-Unity-Version": "2018.4.12f1",
    }
    try:
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE
        conn = aiohttp.TCPConnector(family=socket.AF_INET, ssl=ssl_ctx)
        async with aiohttp.ClientSession(connector=conn, timeout=aiohttp.ClientTimeout(total=10)) as s:
            async with s.post(url, headers=hdrs, data=payload) as r:
                if r.status != 200:
                    return None
                content = await r.read()
                for off in [0, 64, 48, 32, 80, 16, 128, 8]:
                    if off >= len(content):
                        continue
                    cand = decode_protobuf_dict(content[off:])
                    if cand and len(cand) >= 3:
                        return cand
        return None
    except Exception:
        return None


async def process_account_uid_pass(uid: str, password: str, region_override: Optional[str] = None) -> Optional[Any]:
    cached = cache_get(str(uid))
    if cached:
        return cached

    region = (region_override or "BD").upper()

    # Fast-path: Check accounts.json for freshly generated account token
    if os.path.exists(ACCOUNTS_FILE):
        try:
            with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
                acc_list = json.load(f)
                if isinstance(acc_list, list):
                    for acc in acc_list:
                        if str(acc.get("uid")) == str(uid) and acc.get("jwt_token"):
                            ak = acc.get("aes_ak")
                            if isinstance(ak, str) and ak:
                                try: ak = bytes.fromhex(ak)
                                except Exception: ak = AES_KEY
                            elif not isinstance(ak, (bytes, bytearray)):
                                ak = AES_KEY
                            iv = acc.get("iv_i")
                            if isinstance(iv, str) and iv:
                                try: iv = bytes.fromhex(iv)
                                except Exception: iv = AES_IV
                            elif not isinstance(iv, (bytes, bytearray)):
                                iv = AES_IV
                            account_data = {
                                "uid": str(uid),
                                "password": password or str(acc.get("password")),
                                "account_id": str(acc.get("account_id") or uid),
                                "nickname": acc.get("name") or f"DT40_{str(uid)[-4:]}",
                                "region": (region_override or acc.get("region") or region).upper(),
                                "level": int(acc.get("level", 2) or 2),
                                "exp": int(acc.get("exp", 48) or 48),
                                "likes": int(acc.get("likes", 0) or 0),
                                "token": acc["jwt_token"],
                                "server_url": acc.get("server_url") or "https://clientbp.ppmainecoonghj.com",
                                "functional_addrs": acc.get("functional_addrs") or "202.81.106.94:39699",
                                "informational_addrs": acc.get("informational_addrs") or "202.81.106.13:39801",
                                "access_token": acc.get("access_token", ""),
                                "aes_ak": ak,
                                "iv_i": iv,
                                "server_time": int(acc.get("server_time") or time.time()),
                            }
                            cache_set(str(uid), account_data)
                            return account_data
        except Exception:
            pass

    release_v, app_version, login_url = await _get_version_config_cached()
    _BAN_CODES = {1013, 1014, 1015, 10013, 10014, 10015, 4026531857}
    _BAN_WORDS = ("ban", "suspend", "frozen", "freeze", "terminated", "blocked", "disabled", "restricted")

    try:
        # 1. Grant Token (LEVEL-UP-OUT path with ban check)
        access_token = open_id = None
        platform = 4
        cli = _get_app_http_client()
        if True:
            hdrs_grant = {
                "Host": "100067.connect.garena.com",
                "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 12; SM-G998B Build/SP1A.210812.016)",
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "close",
            }
            grant_data = {
                "uid": str(uid),
                "password": password,
                "response_type": "token",
                "client_type": "2",
                "client_secret": HEX_KEY,
                "client_id": "100067",
            }
            for attempt in range(4):
                resp = await cli.post("https://100067.connect.garena.com/oauth/guest/token/grant", headers=hdrs_grant, data=grant_data)
                if resp.status_code == 403:
                    return "BANNED"
                if resp.status_code == 200:
                    rj = resp.json()
                    open_id = rj.get("open_id")
                    access_token = rj.get("access_token")
                    platform = rj.get("platform", 4)
                    if open_id and access_token:
                        break
                    ec = rj.get("error_code") or rj.get("code") or rj.get("errno")
                    em = str(rj.get("error_message") or rj.get("msg") or "").lower()
                    if (ec in _BAN_CODES) or any(w in em for w in _BAN_WORDS):
                        return "BANNED"
                if resp.status_code == 429:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                await asyncio.sleep(0.4)

            if not (open_id and access_token):
                return None

            # 2. Persistent Device + MajorLogin & GetLoginData Payloads
            dev = _get_device_for_uid(str(uid))
            major_payload, login_payload = build_login_and_data_payloads(
                access_token, open_id, platform, app_version, region=region,
                client_ip=dev.get("client_ip"), device_id=dev.get("unique_device_id")
            )
            res_json = await gl_major_login(major_payload, login_url, release_v)
            if res_json == "BANNED":
                return "BANNED"
            if not res_json:
                return None

            def _gd(rj, k):
                v = rj.get(str(k))
                if isinstance(v, dict) and "data" in v:
                    return v["data"]
                if k in rj and not isinstance(rj[k], dict):
                    return rj[k]
                return None

            jwt_token = _gd(res_json, 8)
            region_res = _gd(res_json, 2) or region
            server_url_raw = _normalize_server_url(_gd(res_json, 10), region_res)
            account_id = _gd(res_json, 1)
            server_time = _gd(res_json, 21)
            aes_ak = res_json.get("__AES_AK__") or AES_KEY
            iv_i = res_json.get("__IV_I__") or AES_IV

            if not jwt_token:
                return None

            # 3. GetLoginData (real functional_addrs, informational_addrs, level, exp, nickname)
            ld_res = await gl_get_login_data(login_payload, jwt_token, server_url_raw, release_v)
            def _gf(k, d=None):
                if not ld_res:
                    return d
                v = ld_res.get(str(k))
                if isinstance(v, dict) and "data" in v:
                    return v["data"]
                return v if v is not None else d

            nickname = _gf(4) or f"DT40_{str(uid)[-4:]}"
            level = int(_gf(6, 1) or 1)
            exp = int(_gf(7, 0) or 0)
            likes = int(_gf(8, 0) or 0)
            func_addrs = _gf(14) or "202.81.106.94:39699"
            info_addrs = _gf(32) or "202.81.106.13:39801"

            account_data = {
                "uid": str(uid),
                "password": password,
                "account_id": str(account_id or uid),
                "nickname": nickname,
                "region": str(region_res or region).upper(),
                "level": level,
                "exp": exp,
                "likes": likes,
                "token": jwt_token,
                "server_url": server_url_raw,
                "functional_addrs": func_addrs,
                "informational_addrs": info_addrs,
                "access_token": access_token,
                "aes_ak": aes_ak,
                "iv_i": iv_i,
                "server_time": int(server_time) if (server_time and str(server_time).isdigit()) else int(time.time()),
            }

            cache_set(str(uid), account_data)
            return account_data

    except Exception as e:
        bot_state.log(f"Login error for {uid}: {e}", "error")
        return None


async def refresh_account_profile(account_data_or_uid: Any):
    try:
        uid = account_data_or_uid.get("uid") if isinstance(account_data_or_uid, dict) else str(account_data_or_uid)
        bot_state.log(f"Refreshing account profile: {uid}", "info")
    except Exception:
        pass


# ==================== ACCOUNT WORKER & SQUAD COORDINATION ====================
async def run_account_worker(account_data: dict, auth_uid: str, region_override: Optional[str] = None,
                             clan_override: Optional[str] = None, group_id: str = "default"):
    uid_str = str(account_data["uid"])
    account_id = str(account_data.get("account_id") or uid_str)
    region = (region_override or account_data.get("region") or "BD").upper()

    bot_state.register_account(
        uid=uid_str,
        nickname=account_data.get("nickname", f"DT40_{uid_str[-4:]}"),
        region=region,
        level=account_data.get("level", 1),
        exp=account_data.get("exp", 0),
        likes=account_data.get("likes", 0),
        token=account_data.get("token"),
        auth_uid=auth_uid,
    )

    # Auto Join Clan / Guild if specified
    clan_id = clan_override or os.environ.get("AUTO_JOIN_CLAN_ID", "")
    if clan_id and account_data.get("token"):
        asyncio.create_task(join_clan(account_data["token"], clan_id))

    # Initialize Team Group State
    if group_id not in _team_states:
        _team_states[group_id] = {
            "lock": asyncio.Lock(),
            "members_lock": asyncio.Lock(),
            "peers": {},
            "members": set(),
            "leader_uid": None,
            "group_id": group_id,
            "team_code": None,
            "status": "LOBBY",
        }

    team_state = _team_states[group_id]
    key = account_data.get("aes_ak", AES_KEY)
    iv = account_data.get("iv_i", AES_IV)

    play_matches = []

    # Team coordinator for Squad Leader
    async def _team_coordinator(writer: asyncio.StreamWriter):
        try:
            deadline = time.time() + TEAM_PEER_WAIT_TIMEOUT
            while time.time() < deadline:
                async with team_state["lock"]:
                    n = len(team_state["peers"])
                if n >= TEAM_BOTS or bot_state.is_paused(uid_str):
                    break
                await asyncio.sleep(0.05)

            async with team_state["lock"]:
                is_leader = (team_state["leader_uid"] == uid_str)
                peers_copy = dict(team_state["peers"])

            if not is_leader:
                return

            bot_state.log(f"[TEAM {group_id}] {uid_str} is Squad Leader! Creating BR squad...", "success")
            await asyncio.sleep(TEAM_READY_DELAY)

            # Send DT40 BR Ranked Create Team Packet
            pkt = DT40_create_team(key, iv, region=region)
            if not writer.is_closing():
                writer.write(pkt)
                await writer.drain()

            await asyncio.sleep(TEAM_CREATE_WAIT)

            # Invite other 3 bots in group
            invite_targets = [int(p["account_id"]) for u, p in peers_copy.items() if u != uid_str and str(p.get("account_id")).isdigit()]
            for tuid in invite_targets:
                try:
                    inv = invite_player_in_team(tuid, key, iv, region=region)
                    if not writer.is_closing():
                        writer.write(inv)
                        await writer.drain()
                    bot_state.log(f"[TEAM {group_id}] Invited bot UID {tuid}", "info")
                except Exception:
                    pass
                await asyncio.sleep(0.02)

            # Loop sending ready and match start without spamming active search
            last_start_at = 0.0
            while not bot_state.is_paused(uid_str):
                if (time.time() - last_start_at) >= 12.0:
                    try:
                        rdy = ready_for_game(int(account_id), key, iv, region=region)
                        if not writer.is_closing():
                            writer.write(rdy)
                            await writer.drain()
                        await asyncio.sleep(0.15)
                        # Start BR Match
                        sm = DT40_start_match(int(account_id), key, iv, region=region)
                        if not writer.is_closing():
                            writer.write(sm)
                            await writer.drain()
                            last_start_at = time.time()
                            bot_state.log(f"[TEAM {group_id}] BR Match Search Started by Leader {uid_str}", "info")
                    except Exception:
                        pass
                await asyncio.sleep(0.5)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            bot_state.log(f"Coordinator error: {e}", "error")

    # Gateway TCP Loop & Match Listener
    ka_task = None
    coord_task = None
    writer = None
    try:
        addrs = str(account_data.get("functional_addrs") or "202.81.106.94:39699").strip()
        if ":" in addrs:
            server_host, sport_s = addrs.split(":", 1)
            server_port = int(sport_s)
        else:
            server_host = addrs
            server_port = 39699

        rip = await resolve_host_cloudflare(server_host)
        reader, writer = await asyncio.wait_for(asyncio.open_connection(rip, server_port, family=socket.AF_INET), timeout=8.0)
        bot_state.register_writer(uid_str, writer)
        optimize_tcp_socket(writer.get_extra_info("socket"))

        # Send TCP Online startup token packet (identical to DT40FASTGG reference logic)
        tcp_online = await build_tcp_startup_packet(
            account_id=account_id,
            token=account_data.get("token") or "",
            server_time=account_data.get("server_time") or int(time.time()),
            key=key,
            iv=iv,
            region=region,
            typ="OnLine"
        )
        writer.write(bytes.fromhex(tcp_online))
        await writer.drain()

        # Send initial keepalive
        ka = await send_keep_alive(region)
        if ka:
            writer.write(ka)
            await writer.drain()

        bot_state.log(f"[GATEWAY] Connected: {uid_str} (IP: {rip}:{server_port})", "success")
        bot_state.update_status(uid_str, "ONLINE")

        async def _keepalive_loop():
            while not bot_state.is_paused(uid_str):
                await asyncio.sleep(3.0)
                try:
                    if writer and not writer.is_closing():
                        ka_pkt = await send_keep_alive(region)
                        if ka_pkt:
                            writer.write(ka_pkt)
                            await writer.drain()
                except Exception:
                    break

        ka_task = asyncio.create_task(_keepalive_loop())

        async with team_state["lock"]:
            team_state["peers"][uid_str] = {"writer": writer, "account_id": account_id}
            if team_state["leader_uid"] is None or uid_str < str(team_state["leader_uid"]):
                team_state["leader_uid"] = uid_str

        # Launch Squad Coordinator if leader
        coord_task = asyncio.create_task(_team_coordinator(writer))

        # Main read loop (with Free Fire TCP frame reassembly)
        recv_buf = bytearray()
        async def _read_next_frame():
            while True:
                if len(recv_buf) >= 5:
                    if recv_buf[1] == 0:
                        flen = int.from_bytes(recv_buf[2:5], "big")
                        total_len = 5 + flen
                        if 0 < flen <= 65536:
                            while len(recv_buf) < total_len:
                                more = await asyncio.wait_for(reader.read(8192), timeout=2.0)
                                if not more:
                                    return b""
                                recv_buf.extend(more)
                            frame = bytes(recv_buf[:total_len])
                            del recv_buf[:total_len]
                            return frame
                    frame = bytes(recv_buf)
                    recv_buf.clear()
                    return frame
                if recv_buf:
                    try:
                        more = await asyncio.wait_for(reader.read(8192), timeout=0.15)
                        if not more:
                            return b""
                        recv_buf.extend(more)
                        continue
                    except asyncio.TimeoutError:
                        frame = bytes(recv_buf)
                        recv_buf.clear()
                        return frame
                chunk = await asyncio.wait_for(reader.read(8192), timeout=1.0)
                if not chunk:
                    return b""
                recv_buf.extend(chunk)

        while not bot_state.is_paused(uid_str):
            try:
                data = await _read_next_frame()
            except asyncio.TimeoutError:
                continue
            if not data:
                break

            hex_data = data.hex()

            # Handle Team Invite (CMD 0500)
            if hex_data.startswith("05") and len(data) > 10:
                try:
                    # Accept invite if received from leader
                    if team_state["leader_uid"] != uid_str:
                        acc = accept_team_invite(int(team_state["leader_uid"] or 0), group_id, key, iv, region=region)
                        if not writer.is_closing():
                            writer.write(acc)
                            await writer.drain()
                        rdy = ready_for_game(int(account_id), key, iv, region=region)
                        if not writer.is_closing():
                            writer.write(rdy)
                            await writer.drain()
                        bot_state.log(f"[TEAM {group_id}] {uid_str} Accepted Squad Invite", "success")
                except Exception:
                    pass
                continue

            # Handle Match Found (CMD 0300)
            if hex_data.startswith("0300") and len(data) >= 150:
                bot_state.log(f"[MATCH FOUND] Gateway dispatched match to {uid_str}!", "success")
                try:
                    body = data[5:]
                    dec = decode_protobuf_dict(body)
                    r5 = dec.get("5", {}).get("data", {}) if isinstance(dec.get("5"), dict) else {}
                    server_ip_port = r5.get("2", {}).get("data")
                    udp_key = r5.get("3", {}).get("data")
                    token = r5.get("4", {}).get("data")
                    match_code = dec.get("42", {}).get("data") or r5.get("42", {}).get("data") or "30142"
                    block_val = r5.get("1", {}).get("data") or 0

                    if server_ip_port and udp_key and token:
                        thunder, sharma = await build_match_startup_packets(
                            token=token,
                            udp_key=udp_key,
                            match_code=match_code,
                            account_id=account_id,
                            block_val=block_val,
                            server_ip=server_ip_port,
                            region=region,
                            client_version="1.132.21",
                        )

                        match_index = await _inc_match(uid_str)
                        bot_state.increment_match_started()
                        bot_state.update_status(uid_str, "IN_MATCH", await _get_match_count(uid_str))

                        new_match = asyncio.create_task(play_game(
                            server_ip_port=server_ip_port,
                            thunder=thunder,
                            sharma=sharma,
                            udp_key=udp_key,
                            match_code=match_code,
                            account_id=account_id,
                            player_region=region,
                            client_version="1.132.21",
                            key=key,
                            iv=iv,
                            match_index=match_index,
                            on_match_complete=lambda: refresh_account_profile(account_data),
                        ))
                        play_matches.append(new_match)
                except Exception as me:
                    bot_state.log(f"Match parsing error: {me}", "error")

        if coord_task and not coord_task.done():
            coord_task.cancel()
        if ka_task and not ka_task.done():
            ka_task.cancel()
        if writer and not writer.is_closing():
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    except Exception as e:
        bot_state.log(f"Worker session error for {uid_str}: {e}", "error")
    finally:
        bot_state.update_status(uid_str, "OFFLINE")
        async with team_state["lock"]:
            team_state["peers"].pop(uid_str, None)


async def account_loop_guest(uid: str, password: str, region_override: Optional[str] = None,
                             clan_override: Optional[str] = None, group_id: str = "default"):
    uid_str = str(uid)
    bot_state.account_workers[uid_str] = asyncio.current_task()
    while True:
        try:
            bot_state.update_status(uid_str, "CONNECTING")
            ad = await process_account_uid_pass(uid_str, password, region_override)
            if ad == "BANNED":
                bot_state.update_status(uid_str, "ERROR")
                bot_state.log(f"[BANNED] Account {uid_str} banned — stopping worker", "error")
                break
            if not ad:
                bot_state.log(f"Login failed for {uid_str}. Retrying in 2s...", "warning")
                await asyncio.sleep(2)
                continue

            bot_state.log(f"[AUTHENTICATED] {uid_str} ({ad.get('nickname')}) | Group: {group_id}", "success")
            await run_account_worker(ad, uid_str, region_override, clan_override, group_id=group_id)
            await asyncio.sleep(0.15)

        except asyncio.CancelledError:
            bot_state.update_status(uid_str, "OFFLINE")
            break
        except Exception as e:
            bot_state.log(f"Loop error for {uid_str}: {e}", "error")
            await asyncio.sleep(1.5)


# ==================== FOUR-ACCOUNT SQUAD CREATION ====================
async def create_four_accounts(region: str, clan_id: str, count: int = 4, password_prefix: str = "DT40", owner_username: Optional[str] = None):
    bot_state.creating = True
    bot_state.create_progress = []
    bot_state.create_meta = {
        "active": True,
        "step": 1,
        "done": 0,
        "total": count,
        "region": region,
        "clan_id": str(clan_id),
        "started_at": time.time(),
        "stage_text": f"Connecting to {region} guest service...",
    }

    def _prog(s: str):
        bot_state.create_progress.append(s)
        bot_state.create_meta["stage_text"] = str(s)
        low = str(s).lower()
        if any(k in low for k in ("generated", "active guest", "account ", "saving", "token")):
            bot_state.create_meta["step"] = max(2, bot_state.create_meta.get("step", 2))
        import re as _re
        m = _re.search(r"(\d+)\s*/\s*(\d+)", str(s))
        if m:
            try:
                bot_state.create_meta["done"] = min(count, int(m.group(1)))
                bot_state.create_meta["step"] = 2
            except Exception:
                pass
        bot_state.log(s, "info")

    try:
        _prog(f"[DT40 GENERATOR] Initializing Active Guest Generation ({count} bots, Region: {region})...")
        bot_state.create_meta["step"] = 2
        bot_state.create_meta["stage_text"] = f"Generating accounts · 0 of {count}"
        loop = asyncio.get_running_loop()

        # Generate accounts via AccountGenerator in executor (Active mode: Level 2, 48 EXP)
        accounts = await loop.run_in_executor(
            None,
            lambda: AccountGenerator.generate_batch(
                count=count,
                region=region,
                prefix="DT40",
                active_mode=True,
                callback=_prog
            )
        )

        if not accounts:
            _prog("[ERR] Account generation failed. Please try again.")
            bot_state.create_meta["active"] = False
            return []

        bot_state.create_meta["done"] = len(accounts)
        bot_state.create_meta["step"] = 3
        bot_state.create_meta["stage_text"] = f"Preparing group for clan {clan_id}..."

        # Save to team file
        team_accounts = [
            {
                "uid": str(a["uid"]),
                "password": str(a["password"]),
                "account_id": str(a.get("account_id", "")),
                "nickname": str(a.get("name", "")),
                "jwt_token": str(a.get("jwt_token") or a.get("token") or ""),
                "server_url": _normalize_server_url(a.get("server_url"), region),
                "functional_addrs": str(a.get("functional_addrs") or ""),
                "informational_addrs": str(a.get("informational_addrs") or ""),
                "server_time": int(a.get("server_time") or time.time()),
                "aes_ak": a.get("aes_ak", ""),
                "iv_i": a.get("iv_i", "")
            }
            for a in accounts
        ]
        gid = save_team_file(clan_id, region, team_accounts)
        _prog(f"[TEAM SAVED] Created Group {gid} ({len(accounts)} bots)")

        # Pre-seed session cache with active tokens and real session keys (only when JWT exists)
        for a in accounts:
            uid_s = str(a["uid"])
            tok_val = a.get("jwt_token") or a.get("token")
            if not tok_val:
                continue
            ak_val = a.get("aes_ak")
            if isinstance(ak_val, str) and ak_val:
                try: ak_val = bytes.fromhex(ak_val)
                except Exception: ak_val = AES_KEY
            elif not isinstance(ak_val, (bytes, bytearray)):
                ak_val = AES_KEY

            iv_val = a.get("iv_i")
            if isinstance(iv_val, str) and iv_val:
                try: iv_val = bytes.fromhex(iv_val)
                except Exception: iv_val = AES_IV
            elif not isinstance(iv_val, (bytes, bytearray)):
                iv_val = AES_IV

            st_val = int(a.get("server_time") or time.time())

            entry = {
                "uid": uid_s,
                "password": str(a["password"]),
                "account_id": str(a.get("account_id") or uid_s),
                "nickname": str(a.get("name") or a.get("nickname") or f"DT40_{uid_s[-4:]}"),
                "region": region,
                "level": int(a.get("level", 2) or 2),
                "exp": int(a.get("exp", 48) or 48),
                "likes": 0,
                "token": tok_val,
                "server_url": _normalize_server_url(a.get("server_url"), region),
                "functional_addrs": a.get("functional_addrs") or ("" if str(region).upper() == "IND" else "202.81.106.94:39699"),
                "informational_addrs": a.get("informational_addrs") or ("" if str(region).upper() == "IND" else "202.81.106.13:39801"),
                "access_token": a.get("access_token"),
                "auth_type": "guest",
                "auth_uid": uid_s,
                "auth_password": str(a["password"]),
                "release_version": "OB55",
                "client_version": "1.132.21",
                "aes_ak": ak_val,
                "iv_i": iv_val,
                "server_time": st_val,
            }
            _existing_c = br_engine.cache_get(uid_s) or cache_get(uid_s)
            if not entry.get("access_token") and isinstance(_existing_c, dict) and _existing_c.get("access_token"):
                entry["access_token"] = _existing_c["access_token"]
            if entry.get("access_token"):
                cache_set(uid_s, entry)
                br_engine.cache_set(uid_s, entry)

        # Launch workers for each bot
        _prog(f"[LAUNCH] Launching {len(accounts)} BR Glory bot workers into lobby...")
        for i, a in enumerate(accounts):
            uid_s = str(a["uid"])
            acc_id_s = str(a.get("account_id") or uid_s)
            bot_state.register_account(
                uid=acc_id_s,
                nickname=str(a.get("name") or a.get("nickname") or f"DT40_{uid_s[-4:]}"),
                region=region,
                level=int(a.get("level", 2) or 2),
                exp=int(a.get("exp", 48) or 48),
                likes=0,
                token=a.get("jwt_token") or a.get("token"),
                auth_uid=uid_s,
                group_id=gid,
                clan_id=str(clan_id),
            )
            bot_state.update_status(acc_id_s, "CONNECTING", 0)
            task = asyncio.create_task(br_engine.account_loop_guest(
                uid_s, a["password"],
                region_override=region, clan_override=clan_id,
                group_id=gid
            ))
            bot_state.account_workers[uid_s] = task
            _prog(f"   [OK] Bot worker {i+1}/{len(accounts)} active (UID: {a['uid']})")

        bot_state.create_meta["stage_text"] = f"Group ready · {len(accounts)}/{count} bots live!"
        _prog(f"[READY] All {len(accounts)} DT40 BR Rank Glory bots active & matchmaking!")
        return accounts

    except Exception as e:
        _prog(f"[ERR] Error during squad creation: {e}")
        return []
    finally:
        bot_state.creating = False
        bot_state.create_meta["active"] = False


# ==================== WEB HANDLERS & ROUTING ====================
async def serve_index(request):
    path = os.path.join(TEMPLATES_DIR, "index.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>DT40 CONTROL CENTER</h1><p>index.html not found</p>", content_type="text/html")


async def serve_dashboard(request):
    path = os.path.join(TEMPLATES_DIR, "dashboard.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>DT40 GLORY DASHBOARD</h1><p>dashboard.html not found</p>", content_type="text/html")


async def serve_login(request):
    path = os.path.join(TEMPLATES_DIR, "login.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>DT40 GLORY LOGIN</h1><p>login.html not found</p>", content_type="text/html")


async def serve_admin(request):
    path = os.path.join(TEMPLATES_DIR, "admin.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>DT40 GLORY ADMIN</h1><p>admin.html not found</p>", content_type="text/html")
    
async def serve_admin_root(request):
    """Root handler for the admin-only server on port 40000.
    Serves admin.html directly — no redirect, no login screen."""
    return await serve_admin(request)


async def api_ping(request):
    return aiohttp.web.json_response({"pong": True, "app": "DT40 BR RANK GLORY", "version": "OB55"})


def _resolve_weekly_baseline(ch: dict, cur_t: int, cur_w: int) -> int:
    """Resolve the initial weekly glory baseline for Started Glory / Was display."""
    if ch.get("weekly_baseline_locked"):
        init_w = int(ch.get("initial_weekly_glory") or 0)
        if init_w > 0:
            return init_w

    init_w = ch.get("initial_weekly_glory")
    if init_w is not None and int(init_w or 0) > 0:
        return int(init_w)

    init_t = int(ch.get("initial_total_glory") or 0)
    if cur_w <= 0:
        return 0

    if cur_t > 0 and cur_t == cur_w and 0 < init_t <= cur_w:
        return init_t

    if init_t > 0 and cur_t >= init_t:
        derived = cur_w - (cur_t - init_t)
        if derived > 0:
            return derived

    nz = [int(p.get("weekly_glory") or 0) for p in (ch.get("history") or []) if int(p.get("weekly_glory") or 0) > 0]
    if nz and nz[0] < cur_w:
        return nz[0]

    return 0


async def api_stats(request):
    accs = list(bot_state.accounts.values())
    online = sum(
        1 for a in accs
        if not a.get("is_paused")
        and any(k in str(a.get("status", "")).upper() for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING"))
    )
    active_matches = sum(int(a.get("active_matches", 0) or 0) for a in accs)
    uptime = max(1, int(time.time() - bot_state.start_time))
    uptime_h = max(0.016, uptime / 3600.0)
    clan_hist = _load_clan_history()
    teams_raw = load_all_team_files()
    clan_summaries = {}
    for cid in {str(t.get("clan_id") or "") for t in teams_raw if t.get("clan_id")}:
        ch = clan_hist.get(cid, {})
        latest = dict(_clan_info_cache.get(cid, {}).get("data") or ch.get("last_info") or {})
        if not latest:
            latest = {
                "clan_id": cid,
                "clan_name": f"Guild {cid}",
                "level": 1,
                "member_count": 0,
                "capacity": 55,
                "captain_uid": 0,
                "slogan": "",
                "total_glory": 0,
                "weekly_glory": 0,
                "initial_total_glory": 0,
                "initial_weekly_glory": 0,
                "weekly_baseline_locked": False,
                "total_gained": 0,
                "weekly_gained": 0,
                "history": [],
                "sync_ok": False,
                "updated_at": 0,
            }
        else:
            cur_t = int(latest.get("total_glory", 0) or 0)
            cur_w = int(latest.get("weekly_glory", 0) or 0)
            init_t = int(ch.get("initial_total_glory") or cur_t or 0)
            init_w = _resolve_weekly_baseline(ch, cur_t, cur_w)
            locked_w = bool(ch.get("weekly_baseline_locked"))
            latest["initial_total_glory"] = init_t
            latest["initial_weekly_glory"] = init_w
            latest["weekly_baseline_locked"] = locked_w
            latest["total_gained"] = max(0, cur_t - init_t) if init_t > 0 else 0
            latest["weekly_gained"] = max(0, cur_w - init_w) if (locked_w or init_w > 0 or (init_t > 0 and cur_t >= init_t)) else 0
            latest["history"] = ch.get("history", [])[-40:]
            latest["sync_ok"] = bool(latest.get("sync_ok", ch.get("last_sync_ok", False)))
            latest["updated_at"] = int(latest.get("updated_at") or ch.get("last_sync_at") or 0)
        clan_summaries[cid] = latest

    real_weekly_glory = sum(int(c.get("weekly_glory", 0) or 0) for c in clan_summaries.values())
    real_weekly_gained = sum(int(c.get("weekly_gained", 0) or 0) for c in clan_summaries.values())
    real_bots_glory = 0
    enriched_accs = []
    for a in accs:
        ac = dict(a)
        cid_a = str(ac.get("clan_id") or "")
        uid_a = str(ac.get("uid") or "")
        auid_a = str(ac.get("auth_uid") or "")
        mg_map = (clan_hist.get(cid_a, {}) or {}).get("member_glory", {})
        if not mg_map and cid_a in clan_summaries:
            mg_map = clan_summaries[cid_a].get("member_glory", {}) or {}
        if mg_map:
            b_glory = int(mg_map.get(uid_a) or mg_map.get(auid_a) or 0)
        else:
            b_glory = int(ac.get("clan_glory") or 0)
        ac["clan_glory"] = b_glory
        real_bots_glory += b_glory
        enriched_accs.append(ac)

    data = {
        "accounts": enriched_accs,
        "logs": bot_state.logs[-150:],
        "total_accounts": len(enriched_accs),
        "total_online": online,
        "total_matches": bot_state.total_matches,
        "total_matches_started": bot_state.matches_started,
        "total_active_matches": active_matches,
        "total_gained_exp": bot_state.total_exp_gained,
        "total_glory": real_weekly_glory if real_weekly_glory > 0 else real_bots_glory,
        "real_weekly_glory": real_weekly_glory,
        "real_weekly_gained": real_weekly_gained,
        "real_bots_glory": real_bots_glory,
        "uptime": uptime,
        "exp_per_hour": int(bot_state.total_exp_gained / uptime_h),
        "matches_per_hour": int(bot_state.matches_started / uptime_h),
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-30:],
        "team_size": sum(len(ts["peers"]) for ts in _team_states.values()),
        "max_concurrent_matches": br_engine.MAX_CONCURRENT_MATCHES,
        "clans": clan_summaries,
    }
    return aiohttp.web.Response(
        text=json.dumps(data, default=str, ensure_ascii=False),
        content_type="application/json",
        charset="utf-8"
    )


async def api_state(request):
    data = {
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-40:],
        "accounts": list(bot_state.accounts.values()),
        "team_groups": list(_team_states.keys()),
    }
    return aiohttp.web.json_response(data)


async def api_progress(request):
    return aiohttp.web.json_response({
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-50:],
    })


async def api_logs_clear(request):
    bot_state.logs = []
    return aiohttp.web.json_response({"ok": True})


async def api_create_team(request):
    try:
        body = await request.json()
        region = str(body.get("region", "BD")).upper()
        clan_id = str(body.get("clan_id", "")).strip() or "3101807266"
        count = int(body.get("count", 4))
        if bot_state.creating:
            return aiohttp.web.json_response({"ok": False, "error": "Creation already in progress"})
        count = max(1, min(4, count))
        asyncio.create_task(create_four_accounts(region, clan_id, count, "DT40"))
        return aiohttp.web.json_response({"ok": True, "msg": f"Creating {count} DT40 bots for {region}..."})
    except Exception as e:
        return aiohttp.web.json_response({"ok": False, "error": str(e)})


async def api_account_add(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        pwd = str(body.get("password", "")).strip()
        if not uid or not pwd:
            return aiohttp.web.json_response({"status": "error", "error": "UID and password required"})
        task = asyncio.create_task(br_engine.account_loop_guest(uid, pwd))
        bot_state.account_workers[uid] = task
        return aiohttp.web.json_response({"status": "ok"})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})


async def api_account_delete(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        auth_uid = str(body.get("auth_uid", "")).strip()
        for k in (uid, auth_uid, bot_state.game_to_auth_id.get(uid), bot_state.auth_to_game_id.get(uid)):
            if not k:
                continue
            if k in bot_state.account_workers:
                bot_state.account_workers[k].cancel()
                bot_state.account_workers.pop(k, None)
            bot_state.accounts.pop(k, None)
            cache_invalidate(k)
            try:
                br_engine.cache_invalidate(k)
            except Exception:
                pass
        return aiohttp.web.json_response({"status": "ok"})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})


async def api_account_refresh(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        asyncio.create_task(br_engine.refresh_account_profile(bot_state._resolve_uid(uid)))
        return aiohttp.web.json_response({"status": "ok"})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})


async def api_account_pause(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        new_state = bot_state.toggle_pause(uid)
        return aiohttp.web.json_response({"status": "ok", "is_paused": new_state})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})


async def api_account_pause_all(request):
    try:
        accs = list(bot_state.accounts.keys())
        all_paused = all(bot_state.is_paused(u) for u in accs) if accs else False
        new_state = not all_paused
        for u in accs:
            bot_state.toggle_pause(u, new_state)
        return aiohttp.web.json_response({"status": "ok", "all_paused": new_state})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})


async def api_account_restart(request):
    try:
        body = await request.json()
        uid = str(body.get("uid", "")).strip()
        if not uid:
            return aiohttp.web.json_response({"ok": False, "error": "UID required"})
        resolved_key = bot_state._resolve_uid(uid)
        alt_auth = bot_state.game_to_auth_id.get(resolved_key) or uid
        for k in {uid, resolved_key, alt_auth}:
            if k in bot_state.account_workers:
                try:
                    bot_state.account_workers[k].cancel()
                except Exception:
                    pass
                bot_state.account_workers.pop(k, None)

        pwd = ""
        reg = None
        clan = None
        gid = "default"
        launch_uid = alt_auth
        for a in load_accounts():
            if str(a.get("uid")) in (uid, alt_auth) or str(a.get("account_id")) in (uid, resolved_key):
                pwd = a.get("password", "")
                launch_uid = str(a.get("uid") or launch_uid)
                break
        if not pwd:
            for t in load_all_team_files():
                for a in t.get("accounts", []):
                    if str(a.get("uid")) in (uid, alt_auth) or str(a.get("account_id")) in (uid, resolved_key):
                        pwd = str(a.get("password", ""))
                        reg = t.get("region")
                        clan = t.get("clan_id")
                        gid = str(t.get("group_id") or t.get("clan_id") or "default")
                        launch_uid = str(a.get("uid") or launch_uid)
                        break
                if pwd:
                    break
        if not pwd:
            cred = bot_state.account_credentials.get(uid) or bot_state.account_credentials.get(resolved_key) or {}
            pwd = str(cred.get("auth_password") or cred.get("password") or "")
            launch_uid = str(cred.get("auth_uid") or cred.get("uid") or launch_uid)
            reg = reg or cred.get("region")
        if pwd:
            task = asyncio.create_task(br_engine.account_loop_guest(
                launch_uid, pwd, region_override=reg, clan_override=clan, group_id=gid
            ))
            bot_state.account_workers[launch_uid] = task
            bot_state.update_status(resolved_key, "CONNECTING", 0)
            bot_state.log(f"[RESTART] Restarted bot worker for UID {launch_uid}", "info")
            return aiohttp.web.json_response({"ok": True, "message": f"Worker restarted for {launch_uid}"})
        return aiohttp.web.json_response({"ok": False, "error": "Account not found"})
    except Exception as e:
        return aiohttp.web.json_response({"ok": False, "error": str(e)})


# User Auth APIs
async def api_register(request):
    body = await request.json()
    u = str(body.get("username", "")).strip().lower()
    p = str(body.get("password", "")).strip()
    if not u or len(p) < 4:
        return aiohttp.web.json_response({"ok": False, "error": "Invalid username or password"})
    users = load_users()
    if u in users:
        return aiohttp.web.json_response({"ok": False, "error": "Username already exists"})
    users[u] = {
        "password": _hash_password(p),
        "is_admin": False,
        "credits": 20,
        "guilds": [],
        "created": time.time(),
    }
    save_users(users)
    return aiohttp.web.json_response({"ok": True})


async def api_login(request):
    body = await request.json()
    u = str(body.get("username", "")).strip().lower()
    p = str(body.get("password", "")).strip()
    users = load_users()
    user_rec = users.get(u)
    if not user_rec or user_rec.get("password") != _hash_password(p):
        return aiohttp.web.json_response({"ok": False, "error": "Invalid credentials"})
    tok = _make_session_token()
    _sessions[tok] = {"username": u, "is_admin": user_rec.get("is_admin", False)}
    resp = aiohttp.web.json_response({"ok": True, "is_admin": user_rec.get("is_admin", False)})
    resp.set_cookie("session", tok, max_age=86400 * 7, httponly=True)
    return resp


async def api_logout(request):
    tok = request.cookies.get("session")
    if tok and tok in _sessions:
        del _sessions[tok]
    resp = aiohttp.web.json_response({"ok": True})
    resp.del_cookie("session")
    return resp


async def api_me(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not authenticated"})
    users = load_users()
    user_rec = users.get(s["username"], {})
    return aiohttp.web.json_response({
        "ok": True,
        "username": s["username"],
        "is_admin": s.get("is_admin", False),
        "credits": user_rec.get("credits", 0),
        "guilds": user_rec.get("guilds", []),
    })


async def api_redeem(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    body = await request.json()
    code = str(body.get("code", "")).strip().upper()
    coupons = load_coupons()
    if code not in coupons or coupons[code].get("used_by"):
        return aiohttp.web.json_response({"ok": False, "error": "Invalid or expired coupon"})
    credits = coupons[code].get("credits", 0)
    coupons[code]["used_by"] = s["username"]
    coupons[code]["used_at"] = time.time()
    save_coupons(coupons)
    users = load_users()
    users[s["username"]]["credits"] = users[s["username"]].get("credits", 0) + credits
    save_users(users)
    return aiohttp.web.json_response({"ok": True, "credits_added": credits, "new_balance": users[s["username"]]["credits"]})


async def api_start_guild(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    body = await request.json()
    guild_id = str(body.get("clan_id") or body.get("guild_id", "")).strip()
    count = int(body.get("count", 4))
    region = str(body.get("region", "BD")).upper()
    if not guild_id:
        return aiohttp.web.json_response({"ok": False, "error": "Guild / Clan ID is required"})
    if bot_state.creating:
        return aiohttp.web.json_response({"ok": False, "error": "Another squad launch is already in progress. Wait a moment and retry."})
    users = load_users()
    u = users.get(s["username"])
    if not u or u.get("credits", 0) < count:
        return aiohttp.web.json_response({"ok": False, "error": f"Insufficient credits (Need {count}, Have {u.get('credits', 0)})"})
    u["credits"] -= count
    u.setdefault("guilds", []).append({
        "guild_id": guild_id,
        "clan_id": guild_id,
        "count": count,
        "region": region,
        "at": time.time()
    })
    save_users(users)
    asyncio.create_task(create_four_accounts(region, guild_id, count, "DT40", owner_username=s["username"]))
    return aiohttp.web.json_response({"ok": True, "credits_left": u["credits"]})


async def api_teams(request):
    teams = load_all_team_files()
    hist = _load_clan_history()
    now = time.time()
    first_sync_clans = set()
    stale_clans = set()
    for t in teams:
        cid = str(t.get("clan_id") or "")
        reg = str(t.get("region") or "BD").upper()
        if not cid:
            continue
        cached_c = _clan_info_cache.get(cid)
        ch_rec_pre = hist.get(cid, {})
        if not cached_c or not ch_rec_pre.get("last_sync_ok"):
            first_sync_clans.add((cid, reg))
        elif (now - cached_c.get("ts", 0)) >= _CLAN_CACHE_TTL:
            stale_clans.add((cid, reg))

    if first_sync_clans:
        try:
            await asyncio.wait_for(
                asyncio.gather(*(fetch_clan_info_live(c, region=r) for c, r in first_sync_clans), return_exceptions=True),
                timeout=5.0,
            )
            hist = _load_clan_history()
            now = time.time()
        except Exception:
            pass

    enriched = []
    for t in teams:
        t_copy = dict(t)
        cid = str(t.get("clan_id") or "")
        reg = str(t.get("region") or "BD").upper()
        cached_c = _clan_info_cache.get(cid)
        c_data = dict((cached_c or {}).get("data") or hist.get(cid, {}).get("last_info") or {})
        ch_rec = hist.get(cid, {})
        member_glory_map = ch_rec.get("member_glory", {})
        init_member_glory_map = ch_rec.get("initial_member_glory", {})

        bots_live = []
        active_list = []
        played_list = []
        total_exp_gained = 0
        group_member_glory = 0
        group_member_gained = 0
        alive = 0
        for a in t.get("accounts", []):
            auid = str(a.get("uid", ""))
            gid = str(a.get("account_id", "") or auid)
            live = bot_state.get_account(auid) or bot_state.get_account(gid)
            st = str(live.get("status") or "CONNECTING").upper()
            paused = bool(live.get("is_paused") or st == "PAUSED")
            am = int(live.get("active_matches", 0) or 0)
            mp = int(live.get("matches_played", live.get("matches", 0)) or 0)
            gx = int(live.get("gained_exp", 0) or 0)
            in_guild = (gid in member_glory_map) or (auid in member_glory_map)
            mg = int(member_glory_map.get(gid) or member_glory_map.get(auid) or 0)
            img = int(init_member_glory_map.get(gid) or init_member_glory_map.get(auid) or 0)
            mg_gain = max(0, mg - img) if img > 0 else mg
            group_member_glory += mg
            group_member_gained += mg_gain
            if not paused and any(k in st for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING")):
                alive += 1
            active_list.append(am)
            played_list.append(mp)
            total_exp_gained += gx
            bots_live.append({
                "uid": str(live.get("uid") or gid),
                "auth_uid": auid,
                "nickname": live.get("nickname") or a.get("nickname") or f"DT40_{auid[-4:]}",
                "status": st,
                "is_paused": paused,
                "active_matches": am,
                "matches_played": mp,
                "level": int(live.get("level") or a.get("level") or 2),
                "exp": int(live.get("exp") or a.get("exp") or 48),
                "gained_exp": gx,
                "clan_glory": mg,
                "gained_glory": mg_gain,
                "in_guild": in_guild,
                "last_match_time": live.get("last_match_time") or "Ready",
            })

        # 4 bots share 1 squad match -> deduplicate squad active/done counts using max across squad bots
        active_matches = max(active_list) if active_list else 0
        matches_played = max(played_list) if played_list else 0

        cur_t = int(c_data.get("total_glory", 0) or 0)
        cur_w = int(c_data.get("weekly_glory", 0) or 0)
        init_t = int(ch_rec.get("initial_total_glory") or cur_t or 0)
        init_w = _resolve_weekly_baseline(ch_rec, cur_t, cur_w)
        locked_w = bool(ch_rec.get("weekly_baseline_locked"))
        c_summary = {
            "clan_id": cid,
            "clan_name": c_data.get("clan_name") or f"Guild {cid}",
            "level": int(c_data.get("level", 1) or 1),
            "slogan": str(c_data.get("slogan") or ""),
            "captain_uid": int(c_data.get("captain_uid", 0) or 0),
            "member_count": int(c_data.get("member_count", 0) or 0),
            "capacity": int(c_data.get("capacity", 55) or 55),
            "region": str(c_data.get("region") or reg),
            "total_glory": cur_t,
            "weekly_glory": cur_w,
            "initial_total_glory": init_t,
            "initial_weekly_glory": init_w,
            "weekly_baseline_locked": locked_w,
            "total_gained": max(0, cur_t - init_t) if init_t > 0 else 0,
            "weekly_gained": max(0, cur_w - init_w) if (locked_w or init_w > 0 or (init_t > 0 and cur_t >= init_t)) else 0,
            "history": ch_rec.get("history", [])[-40:],
            "sync_ok": bool(c_data.get("sync_ok", ch_rec.get("last_sync_ok", False))),
            "updated_at": int(c_data.get("updated_at") or ch_rec.get("last_sync_at") or 0),
        }

        squad_gid = str(t.get("group_id") or cid or "default")
        matched_cnt = sum(1 for b in bots_live if b.get("in_guild"))
        t_copy["group_id"] = squad_gid
        t_copy["clan_name"] = c_summary["clan_name"]
        t_copy["clan_info"] = c_summary
        t_copy["group_glory"] = group_member_glory
        t_copy["group_glory_gained"] = group_member_gained
        t_copy["guild_members_matched"] = matched_cnt
        t_copy["bots_live"] = bots_live
        t_copy["alive_bots"] = alive
        t_copy["active_matches"] = active_matches
        t_copy["matches_played"] = matches_played
        t_copy["total_gained_exp"] = total_exp_gained
        t_copy["uptime_seconds"] = max(1, int(now - max(float(t.get("created_at") or bot_state.start_time), bot_state.start_time)))
        enriched.append(t_copy)

    for cid, reg in stale_clans:
        try:
            asyncio.create_task(fetch_clan_info_live(cid, region=reg))
        except Exception:
            pass
    return aiohttp.web.json_response({"ok": True, "teams": enriched, "max_concurrent_matches": br_engine.MAX_CONCURRENT_MATCHES})


async def api_team_delete(request):
    body = await request.json()
    group_id = str(body.get("group_id") or "").strip()
    clan_id = str(body.get("clan_id") or "").strip()
    if not group_id and not clan_id:
        return aiohttp.web.json_response({"ok": False, "error": "group_id or clan_id required"})
    paths = []
    if os.path.exists(TEAMS_DIR):
        for fname in os.listdir(TEAMS_DIR):
            if fname.startswith("group_") and fname.endswith(".json"):
                fp = os.path.join(TEAMS_DIR, fname)
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    tgid = str(d.get("group_id") or d.get("clan_id") or "")
                    tcid = str(d.get("clan_id") or "")
                    if group_id:
                        if tgid == group_id or fname == f"group_{group_id}.json":
                            paths.append(fp)
                    elif clan_id and tcid == clan_id:
                        paths.append(fp)
                except Exception:
                    pass
    for path in paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                del_gid = str(d.get("group_id") or "")
                if del_gid:
                    _team_states.pop(del_gid, None)
                    try:
                        br_engine._team_states.pop(del_gid, None)
                    except Exception:
                        pass
                for a in d.get("accounts", []):
                    u = str(a.get("uid", ""))
                    aid = str(a.get("account_id", ""))
                    for k in {u, aid, bot_state.auth_to_game_id.get(u), bot_state.game_to_auth_id.get(aid)}:
                        if not k:
                            continue
                        try:
                            br_engine.cancel_matches_for_uid(k)
                        except Exception:
                            pass
                        if k in bot_state.account_workers:
                            try:
                                bot_state.account_workers[k].cancel()
                            except Exception:
                                pass
                            bot_state.account_workers.pop(k, None)
                        bot_state.accounts.pop(k, None)
                os.remove(path)
                _invalidate_teams_memo()
            except Exception:
                pass
    return aiohttp.web.json_response({"ok": True, "deleted": len(paths)})


def _restart_team_accounts(t: dict) -> int:
    """Cancel existing workers/matches for a team dict and respawn fresh loops."""
    reg = str(t.get("region") or "BD").upper()
    clan = str(t.get("clan_id") or "")
    gid = str(t.get("group_id") or clan or "default")
    affected = 0
    for a in t.get("accounts", []):
        u = str(a.get("uid") or "")
        aid = str(a.get("account_id") or "")
        pwd = str(a.get("password") or "")
        resolved = bot_state._resolve_uid(u or aid)
        for k in {u, aid, resolved, bot_state.game_to_auth_id.get(resolved)}:
            if not k:
                continue
            try:
                br_engine.cancel_matches_for_uid(k)
            except Exception:
                pass
            if k in bot_state.account_workers:
                try:
                    bot_state.account_workers[k].cancel()
                except Exception:
                    pass
                bot_state.account_workers.pop(k, None)
        if u and pwd:
            task = asyncio.create_task(br_engine.account_loop_guest(
                u, pwd, region_override=reg, clan_override=clan, group_id=gid
            ))
            bot_state.account_workers[u] = task
            bot_state.update_status(resolved, "CONNECTING", 0)
            affected += 1
    bot_state.log(f"[SQUAD] Restarted squad #{gid} ({affected} bots)", "info")
    return affected


async def api_team_action(request):
    try:
        body = await request.json()
        group_id = str(body.get("group_id") or "").strip()
        clan_id = str(body.get("clan_id") or "").strip()
        action = str(body.get("action") or "").strip().lower()
        if action not in ("pause", "resume", "toggle_pause", "restart"):
            return aiohttp.web.json_response({"ok": False, "error": "Invalid action"})
        target_teams = []
        for t in load_all_team_files():
            tgid = str(t.get("group_id") or t.get("clan_id") or "")
            tcid = str(t.get("clan_id") or "")
            if group_id and tgid == group_id:
                target_teams.append(t)
            elif not group_id and clan_id and tcid == clan_id:
                target_teams.append(t)
        if not target_teams:
            return aiohttp.web.json_response({"ok": False, "error": "Squad not found"})

        affected = 0
        for t in target_teams:
            accs = t.get("accounts", [])
            if action in ("pause", "resume", "toggle_pause"):
                if action == "toggle_pause":
                    all_paused = all(
                        bot_state.is_paused(str(a.get("uid") or a.get("account_id") or ""))
                        for a in accs
                    ) if accs else False
                    new_state = not all_paused
                else:
                    new_state = (action == "pause")
                for a in accs:
                    u = str(a.get("uid") or a.get("account_id") or "")
                    if u:
                        bot_state.toggle_pause(u, new_state)
                        affected += 1
            elif action == "restart":
                affected += _restart_team_accounts(t)
        return aiohttp.web.json_response({"ok": True, "affected": affected})
    except Exception as e:
        return aiohttp.web.json_response({"ok": False, "error": str(e)})


# ==================== ADDITIONAL USER & ADMIN APIS ====================
async def api_change_password(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    body = await request.json()
    old_pw = str(body.get("old_password", "")).strip()
    new_pw = str(body.get("new_password", "")).strip()
    if not old_pw or not new_pw:
        return aiohttp.web.json_response({"ok": False, "error": "Password required"})
    if len(new_pw) < 4:
        return aiohttp.web.json_response({"ok": False, "error": "New password too short (min 4)"})
    users = load_users()
    u = users.get(s["username"])
    if not u or u.get("password") != _hash_password(old_pw):
        return aiohttp.web.json_response({"ok": False, "error": "Incorrect current password"})
    u["password"] = _hash_password(new_pw)
    users[s["username"]] = u
    save_users(users)
    return aiohttp.web.json_response({"ok": True})


async def api_squad_info(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    clan_id = str(request.rel_url.query.get("clan_id", "")).strip()
    group_id = str(request.rel_url.query.get("group_id", "")).strip()
    if not clan_id and not group_id:
        return aiohttp.web.json_response({"ok": False, "error": "clan_id or group_id is required"})
    bots = []
    token_cache = _load_token_cache()
    for t in load_all_team_files():
        tgid = str(t.get("group_id") or t.get("clan_id") or "")
        tcid = str(t.get("clan_id") or "")
        if group_id:
            if tgid != group_id:
                continue
        elif clan_id and tcid != clan_id:
            continue
        for a in t.get("accounts", []):
            auth_uid = str(a.get("uid", "")).strip()
            account_id = str(a.get("account_id", "")).strip()
            acc_info = bot_state.get_account(auth_uid) or bot_state.get_account(account_id)
            token = acc_info.get("token") or (token_cache.get(auth_uid) or {}).get("token") or a.get("jwt_token") or a.get("token") or ""
            nickname = acc_info.get("nickname") or a.get("nickname") or f"DT40_{auth_uid[-4:]}"
            bots.append({
                "nickname": nickname,
                "account_id": account_id or auth_uid,
                "auth_uid": auth_uid,
                "password": str(a.get("password", "")),
                "token": token,
                "level": int(acc_info.get("level") or a.get("level") or 2),
                "region": str(acc_info.get("region") or t.get("region") or "BD"),
            })
    return aiohttp.web.json_response({"ok": True, "clan_id": clan_id, "group_id": group_id, "bots": bots})


async def api_history(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    users = load_users()
    u = users.get(s["username"], {})
    guilds = list(u.get("guilds", []))
    guilds.sort(key=lambda g: g.get("at", 0), reverse=True)
    all_teams = load_all_team_files()
    for g in guilds:
        gid = str(g.get("clan_id") or g.get("guild_id", ""))
        g["current_bots"] = sum(len(t["accounts"]) for t in all_teams if str(t["clan_id"]) == gid)
    return aiohttp.web.json_response({"ok": True, "history": guilds})


async def api_notices(request):
    return aiohttp.web.json_response({
        "ok": True,
        "notices": [n for n in load_notices() if n.get("active", True)],
    })


_clan_info_cache: Dict[str, dict] = {}
_CLAN_CACHE_TTL = 8.0
_clan_match_refresh_ts: Dict[str, float] = {}
_CLAN_MATCH_REFRESH_COOLDOWN = 12.0
_clan_history_memo: Optional[dict] = None
_clan_history_memo_time: float = 0.0
_CLAN_HISTORY_MEMO_TTL = 5.0


async def _fast_refresh_clan_for_uid(uid: str):
    try:
        acc = bot_state.get_account(uid)
        cid = str(acc.get("clan_id") or "")
        reg = str(acc.get("region") or "BD").upper()
        if cid and cid.isdigit():
            now = time.time()
            if now - _clan_match_refresh_ts.get(cid, 0.0) < _CLAN_MATCH_REFRESH_COOLDOWN:
                return
            _clan_match_refresh_ts[cid] = now
            await fetch_clan_info_live(cid, region=reg, force=True)
    except Exception:
        pass


bot_state.on_match_complete_cb = _fast_refresh_clan_for_uid


def _load_clan_history() -> dict:
    global _clan_history_memo, _clan_history_memo_time
    now = time.time()
    if _clan_history_memo is not None and (now - _clan_history_memo_time) < _CLAN_HISTORY_MEMO_TTL:
        return _clan_history_memo
    if os.path.exists(CLAN_HISTORY_FILE):
        try:
            with open(CLAN_HISTORY_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                if isinstance(d, dict):
                    _clan_history_memo = d
                    _clan_history_memo_time = now
                    return d
        except Exception:
            pass
    return {}


def _save_clan_history(data: dict) -> None:
    global _clan_history_memo, _clan_history_memo_time
    _clan_history_memo = data
    _clan_history_memo_time = time.time()
    try:
        tmp = CLAN_HISTORY_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
        os.replace(tmp, CLAN_HISTORY_FILE)
    except Exception:
        pass


def _jwt_is_fresh(tok: str, server_time: Any = None, cached_at: Any = None) -> Tuple[bool, str]:
    try:
        parts = str(tok).split(".")
        if len(parts) < 2:
            return False, ""
        p = parts[1] + "=" * ((4 - len(parts[1]) % 4) % 4)
        claims = json.loads(base64.urlsafe_b64decode(p))
        exp = float(claims.get("exp") or 0)
        jreg = str(claims.get("lock_region") or claims.get("noti_region") or "").upper()
        # Note: Windows host clock may differ from Garena server clock by days/weeks.
        # Compute elapsed time relative to server_time/cached_at when available rather than comparing raw exp against local time.time().
        try:
            st = float(server_time or 0)
            ca = float(cached_at or 0)
            if exp and st > 0 and ca > 0:
                est_server_now = st + max(0.0, time.time() - ca)
                if exp < est_server_now + 15:
                    return False, jreg
        except Exception:
            pass
        return True, jreg
    except Exception:
        return True, ""


def _pick_clan_auth_candidates(region: str = "BD") -> List[Tuple[str, str, int]]:
    reg = str(region or "BD").upper()
    default_url = _default_client_url(reg)
    raw_items = []
    for prio, src in enumerate((
        list(bot_state.account_credentials.values()),
        list(bot_state.accounts.values()),
        list(_load_token_cache().values()),
    )):
        for item in src:
            if isinstance(item, dict):
                tok = item.get("token") or item.get("jwt_token")
                if tok:
                    raw_items.append((
                        prio,
                        str(tok),
                        str(item.get("region") or "").upper(),
                        str(item.get("server_url") or ""),
                        item.get("server_time"),
                        item.get("cached_at") or item.get("updated_at"),
                    ))
    for t in load_all_team_files():
        treg = str(t.get("region") or "").upper()
        tcat = t.get("created_at")
        for a in t.get("accounts", []):
            tok = a.get("jwt_token") or a.get("token")
            if tok:
                raw_items.append((
                    3,
                    str(tok),
                    treg,
                    str(a.get("server_url") or ""),
                    a.get("server_time"),
                    tcat,
                ))

    same_region = []
    fallback = []
    seen = set()
    for prio, tok, ireg, isrv, st, ca in raw_items:
        ok, jreg = _jwt_is_fresh(tok, server_time=st, cached_at=ca)
        eff_reg = jreg or ireg or reg
        eff_url = _normalize_server_url(isrv or _default_client_url(eff_reg), eff_reg)
        key = (tok, eff_url)
        if key in seen:
            continue
        seen.add(key)
        entry = (tok, _normalize_server_url(isrv or default_url, reg) if eff_reg == reg else eff_url, int(st) if st and str(st).isdigit() else 0)
        if ok and eff_reg == reg:
            same_region.append(entry)
        elif eff_reg == reg:
            fallback.append(entry)
        elif ok:
            fallback.append(entry)
        else:
            fallback.append(entry)
    return same_region + fallback


def _pick_clan_auth(region: str = "BD") -> Tuple[str, str]:
    cands = _pick_clan_auth_candidates(region)
    if cands:
        return cands[0][0], cands[0][1]
    return "", _default_client_url(region)


def _extract_guild_main_info(raw_bytes: bytes, cid: str, default_region: str) -> Optional[Tuple[Dict[str, Any], Dict[str, int]]]:
    if not raw_bytes or len(raw_bytes) < 10:
        return None
    for off in (0, 64, 48, 32, 16):
        if len(raw_bytes) <= off + 6:
            continue
        chunk = raw_bytes[off:]
        try:
            resp_pb = infoClan_pb2.GuildInfoResponse()
            resp_pb.ParseFromString(chunk)
            gi = resp_pb.guildInfo
            if gi and (gi.clanName or gi.clanId):
                info = {
                    "clan_id": str(gi.clanId or cid),
                    "clan_name": str(gi.clanName or f"Guild {cid}"),
                    "captain_uid": int(gi.captainUid or 0),
                    "level": int(gi.clanLevel or 1),
                    "capacity": int(gi.capacity or 55),
                    "member_count": int(gi.memberNum or 0),
                    "slogan": str(gi.slogan or gi.description or ""),
                    "region": str(gi.region or default_region or "BD"),
                    "honor_points": int(gi.honorPoints or 0),
                    "total_glory": int(gi.totalActivity or 0),
                    "weekly_glory": int(gi.weeklyActivity or 0),
                    "next_reward_at": int(resp_pb.nextRewardAt or 0),
                }
                m_map: Dict[str, int] = {}
                for m in getattr(resp_pb, "members", []) or []:
                    muid = str(getattr(m.basicInfo, "uid", 0) or 0)
                    if muid and muid != "0":
                        m_map[muid] = int(getattr(m, "weeklyActivity", 0) or getattr(m, "contribution", 0) or getattr(m, "totalActivity", 0) or 0)
                return info, m_map
        except Exception:
            pass
    return None


async def fetch_clan_info_live(clan_id: str, region: str = "BD", force: bool = False) -> dict:
    cid = str(clan_id or "").strip()
    if not cid or not cid.isdigit():
        return {"ok": False, "clan_id": cid, "clan_name": f"Guild {cid}"}

    now = time.time()
    cached = _clan_info_cache.get(cid)
    if not force and cached and (now - cached.get("ts", 0)) < _CLAN_CACHE_TTL:
        return cached["data"]

    hist = _load_clan_history()
    ch = hist.setdefault(cid, {
        "initial_total_glory": None,
        "initial_weekly_glory": None,
        "started_at": now,
        "history": [],
        "last_info": {},
    })

    info_res: Dict[str, Any] = {}
    member_glory_map: Dict[str, int] = {}
    sync_ok = False
    cands = _pick_clan_auth_candidates(region)
    if cands:
        try:
            req_msg = infoClan_pb2.GuildReq()
            req_msg.guildId = int(cid)
            req_msg.garena = 1
            payload = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(req_msg.SerializeToString(), AES.block_size))
            hc = _get_app_http_client()
            if True:
                for tok, base_url, srv_t in cands[:4]:
                    hdrs = {
                        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
                        "Accept": "*/*",
                        "Accept-Encoding": "deflate, gzip",
                        "Authorization": f"Bearer {tok}",
                        "Content-Type": "application/x-www-form-urlencoded",
                        "X-GA": "v1 1",
                        "X-GA-SV": str(srv_t if srv_t > 0 else int(now)),
                        "ReleaseVersion": "OB55",
                        "X-Unity-Version": "2018.4.12f1",
                        "Host": base_url.replace("https://", "").replace("http://", "").split("/")[0],
                    }
                    try:
                        r = await hc.post(f"{base_url}/GetClanMainPageInfo", headers=hdrs, content=payload)
                        if r.status_code == 200 and r.content and len(r.content) >= 10:
                            parsed = _extract_guild_main_info(r.content, cid, region)
                            if parsed:
                                info_res, m_map = parsed
                                member_glory_map.update(m_map)
                                sync_ok = True
                        try:
                            rm = await hc.post(f"{base_url}/GetClanMembers", headers=hdrs, content=payload)
                            if rm.status_code == 200 and rm.content and len(rm.content) >= 6:
                                extracted = _extract_member_glory(rm.content)
                                if extracted:
                                    member_glory_map.update(extracted)
                                    sync_ok = True
                        except Exception:
                            pass
                        if sync_ok:
                            break
                    except Exception:
                        continue
        except Exception:
            pass

    if sync_ok:
        ch["last_sync_ok"] = True
        ch["last_sync_at"] = int(now)

    if not info_res:
        info_res = dict(ch.get("last_info") or {})
        info_res.setdefault("clan_id", cid)
        info_res.setdefault("clan_name", f"Guild {cid}")
        info_res.setdefault("captain_uid", 0)
        info_res.setdefault("level", 1)
        info_res.setdefault("capacity", 55)
        info_res.setdefault("member_count", 0)
        info_res.setdefault("slogan", "")
        info_res.setdefault("region", str(region or "BD").upper())
        info_res.setdefault("honor_points", 0)
        info_res.setdefault("total_glory", 0)
        info_res.setdefault("weekly_glory", 0)
        info_res.setdefault("next_reward_at", 0)

    cur_t = int(info_res.get("total_glory", 0) or 0)
    cur_w = int(info_res.get("weekly_glory", 0) or 0)

    if sync_ok and (cur_t > 0 or cur_w > 0):
        if (not ch.get("initial_total_glory")) and cur_t > 0:
            ch["initial_total_glory"] = cur_t
        prev_init_w = int(ch.get("initial_weekly_glory") or 0)
        if not ch.get("weekly_baseline_locked"):
            resolved_w = _resolve_weekly_baseline(ch, cur_t, cur_w)
            ch["initial_weekly_glory"] = resolved_w
            ch["weekly_baseline_locked"] = True
        elif cur_w > 0 and prev_init_w > 0 and cur_w < prev_init_w:
            # Weekly glory rolled over (new week reset)
            ch["initial_weekly_glory"] = cur_w

    init_t = int(ch.get("initial_total_glory") or 0)
    init_w = _resolve_weekly_baseline(ch, cur_t, cur_w)
    locked_w = bool(ch.get("weekly_baseline_locked"))
    total_gained = max(0, cur_t - init_t) if init_t > 0 else 0
    weekly_gained = max(0, cur_w - init_w) if (locked_w or init_w > 0 or (init_t > 0 and cur_t >= init_t)) else 0

    pts = list(ch.get("history") or [])
    last_pt = pts[-1] if pts else None
    should_append = (sync_ok or cur_t > 0 or cur_w > 0) and (
        last_pt is None
        or (now - float(last_pt.get("t", 0))) >= 45
        or last_pt.get("weekly_glory") != cur_w
        or last_pt.get("total_glory") != cur_t
    )
    if should_append:
        pts.append({
            "t": int(now),
            "time": datetime.now().strftime("%H:%M"),
            "total_glory": cur_t,
            "weekly_glory": cur_w,
            "weekly_gained": weekly_gained,
            "total_gained": total_gained,
        })
        if len(pts) > 40:
            pts = pts[-40:]
    ch["history"] = pts
    prev_li = ch.get("last_info") or {}
    if sync_ok or not prev_li or (cur_t > 0 or cur_w > 0):
        ch["last_info"] = info_res
    if member_glory_map:
        ch["member_glory"] = member_glory_map
        init_mg = ch.setdefault("initial_member_glory", {})
        for muid, mval in member_glory_map.items():
            if muid not in init_mg or (mval > 0 and init_mg.get(muid, 0) == 0):
                init_mg[muid] = int(mval)
    hist[cid] = ch
    _save_clan_history(hist)

    out = {
        "ok": True,
        **info_res,
        "initial_total_glory": init_t,
        "initial_weekly_glory": init_w,
        "weekly_baseline_locked": locked_w,
        "total_gained": total_gained,
        "weekly_gained": weekly_gained,
        "history": pts,
        "member_glory": ch.get("member_glory", {}),
        "sync_ok": bool(sync_ok or ch.get("last_sync_ok", False)),
        "updated_at": int(ch.get("last_sync_at") or 0),
    }
    _clan_info_cache[cid] = {
        "ts": now if sync_ok else (now - _CLAN_CACHE_TTL + 2.0),
        "data": out,
    }
    return out


async def api_clan_info(request):
    clan_id = str(request.rel_url.query.get("clan_id", "")).strip()
    region = str(request.rel_url.query.get("region", "BD")).strip() or "BD"
    force = request.rel_url.query.get("refresh") in ("1", "true", "yes")
    data = await fetch_clan_info_live(clan_id, region=region, force=force)
    return aiohttp.web.json_response(data)


async def api_clan_reset_baseline(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    cid = str(body.get("clan_id") or "").strip()
    region = str(body.get("region") or "BD").strip() or "BD"
    if not cid or not cid.isdigit():
        return aiohttp.web.json_response({"ok": False, "error": "Invalid clan_id"})
    live = await fetch_clan_info_live(cid, region=region, force=True)
    hist = _load_clan_history()
    ch = hist.get(cid, {})
    cur_t = int(live.get("total_glory") or (ch.get("last_info") or {}).get("total_glory") or 0)
    cur_w = int(live.get("weekly_glory") or (ch.get("last_info") or {}).get("weekly_glory") or 0)
    ch["initial_total_glory"] = cur_t
    ch["initial_weekly_glory"] = cur_w
    ch["weekly_baseline_locked"] = True
    ch["started_at"] = time.time()
    ch["initial_member_glory"] = {k: int(v) for k, v in (ch.get("member_glory") or {}).items()}
    hist[cid] = ch
    _save_clan_history(hist)
    _clan_info_cache.pop(cid, None)
    data = await fetch_clan_info_live(cid, region=region, force=False)
    return aiohttp.web.json_response(data)


# Admin Panel APIs
async def api_admin_login(request):
    try:
        body = await request.json()
        username = str(body.get("username", "")).strip()
        password = str(body.get("password", "")).strip()
        if username != ADMIN_USERNAME:
            return aiohttp.web.json_response({"ok": False, "error": "Invalid admin username"})
        if not hmac.compare_digest(password, ADMIN_PASSWORD):
            return aiohttp.web.json_response({"ok": False, "error": "Incorrect admin password"})
        token = _make_session_token()
        _sessions[token] = {
            "username": "__admin__",
            "is_admin": True,
            "created": time.time(),
            "source": "admin_login",
        }
        bot_state.log(f"[ADMIN] Admin login success from {request.remote}", "success")
        resp = aiohttp.web.json_response({"ok": True, "is_admin": True})
        resp.set_cookie(
            "session", token,
            max_age=86400,
            httponly=True,
            secure=True,
            samesite="Strict",
            path="/",
        )
        return resp
    except Exception as e:
        return aiohttp.web.json_response({"ok": False, "error": str(e)})


async def api_admin_create_coupon(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    credits = max(1, int(body.get("credits", 1)))
    count = max(1, min(20, int(body.get("count", 1))))
    coupons = load_coupons()
    codes = []
    now_t = time.time()
    for _ in range(count):
        code = "DT40-" + secrets.token_hex(4).upper()
        coupons[code] = {"credits": credits, "created": now_t, "used_by": None}
        codes.append(code)
    save_coupons(coupons)
    return aiohttp.web.json_response({"ok": True, "code": codes[0], "codes": codes, "credits": credits, "count": len(codes)})


async def api_admin_coupons(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    out = [{"code": k, **v} for k, v in load_coupons().items()]
    out.sort(key=lambda x: x.get("created", 0), reverse=True)
    return aiohttp.web.json_response({"ok": True, "coupons": out})


async def api_admin_users(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    out = [
        {"username": k, "credits": v.get("credits", 0), "guilds": v.get("guilds", []), "created": v.get("created", 0)}
        for k, v in load_users().items()
    ]
    out.sort(key=lambda x: x.get("created", 0), reverse=True)
    return aiohttp.web.json_response({"ok": True, "users": out})


async def api_admin_add_credits(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    username = str(body.get("username", "")).strip().lower()
    amount = int(body.get("amount", 0))
    users = load_users()
    if username not in users:
        return aiohttp.web.json_response({"ok": False, "error": "User not found"})
    users[username]["credits"] = users[username].get("credits", 0) + amount
    save_users(users)
    return aiohttp.web.json_response({"ok": True, "new_balance": users[username]["credits"]})


async def api_admin_notices(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    return aiohttp.web.json_response({"ok": True, "notices": load_notices()})


async def api_admin_notice_create(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    title = str(body.get("title", "")).strip()
    msg = str(body.get("message", "")).strip()
    if not title or not msg:
        return aiohttp.web.json_response({"ok": False, "error": "Title and message required"})
    notices = load_notices()
    notices.append({"id": secrets.token_hex(6), "title": title, "message": msg, "active": True, "created": time.time()})
    save_notices(notices)
    return aiohttp.web.json_response({"ok": True})


async def api_admin_notice_dismiss(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    nid = str(body.get("id", "")).strip()
    save_notices([n for n in load_notices() if n.get("id") != nid])
    return aiohttp.web.json_response({"ok": True})


async def api_admin_stats(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    users = load_users()
    coupons = load_coupons()
    total_spent = sum(sum(int(g.get("count", 0) or 0) for g in u.get("guilds", [])) for u in users.values())
    accs = list(bot_state.accounts.values())
    online_bots = sum(
        1 for a in accs
        if not a.get("is_paused")
        and any(k in str(a.get("status", "")).upper() for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING"))
    )
    active_matches = sum(int(a.get("active_matches", 0) or 0) for a in accs)
    clan_hist = _load_clan_history()
    live_weekly_glory = sum(int((ch.get("last_info") or {}).get("weekly_glory", 0) or 0) for ch in clan_hist.values())
    return aiohttp.web.json_response({
        "ok": True,
        "total_users": len(users),
        "total_credits": sum(int(u.get("credits", 0)) for u in users.values()),
        "total_spent": total_spent,
        "total_coupons": len(coupons),
        "total_coupon_credits": sum(int(c.get("credits", 0)) for c in coupons.values()),
        "total_glory": live_weekly_glory or _load_glory(),
        "total_matches": bot_state.total_matches,
        "online_bots": online_bots,
        "total_bots": len(accs),
        "active_matches": active_matches,
    })


async def api_admin_coupon_delete(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    mode = str(body.get("mode") or "single").strip().lower()
    code = str(body.get("code") or "").strip().upper()
    coupons = load_coupons()
    removed = 0
    if mode == "used":
        for k in [k for k, v in coupons.items() if v.get("used_by")]:
            del coupons[k]
            removed += 1
    elif code and code in coupons:
        del coupons[code]
        removed = 1
    else:
        return aiohttp.web.json_response({"ok": False, "error": "Coupon not found"})
    save_coupons(coupons)
    return aiohttp.web.json_response({"ok": True, "removed": removed})


async def api_admin_user_action(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    username = str(body.get("username") or "").strip().lower()
    action = str(body.get("action") or "").strip().lower()
    users = load_users()
    if action == "create_user":
        pw = str(body.get("password") or "").strip()
        cr = max(0, int(body.get("credits", 0) or 0))
        if len(username) < 3 or not username.isalnum():
            return aiohttp.web.json_response({"ok": False, "error": "Username must be ≥3 alphanumeric chars"})
        if len(pw) < 4:
            return aiohttp.web.json_response({"ok": False, "error": "Password must be at least 4 characters"})
        if username in users:
            return aiohttp.web.json_response({"ok": False, "error": "Username already exists"})
        users[username] = {"password": _hash_password(pw), "credits": cr, "created": time.time(), "guilds": [], "is_admin": False}
        save_users(users)
        return aiohttp.web.json_response({"ok": True, "username": username, "credits": cr})
    if username not in users:
        return aiohttp.web.json_response({"ok": False, "error": "User not found"})
    if action == "set_credits":
        val = max(0, int(body.get("credits", 0)))
        users[username]["credits"] = val
        save_users(users)
        return aiohttp.web.json_response({"ok": True, "new_balance": val})
    if action == "reset_password":
        pw = str(body.get("password") or "").strip()
        if len(pw) < 4:
            return aiohttp.web.json_response({"ok": False, "error": "Password must be at least 4 characters"})
        users[username]["password"] = _hash_password(pw)
        save_users(users)
        return aiohttp.web.json_response({"ok": True})
    if action == "delete_user":
        if users[username].get("is_admin"):
            return aiohttp.web.json_response({"ok": False, "error": "Cannot delete admin account"})
        del users[username]
        save_users(users)
        return aiohttp.web.json_response({"ok": True})
    return aiohttp.web.json_response({"ok": False, "error": "Invalid user action"})


async def api_admin_squads(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    res = await api_teams(request)
    return res


async def api_admin_settings(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    if request.method == "POST":
        body = await request.json()
        if "max_concurrent_matches" in body:
            br_engine.MAX_CONCURRENT_MATCHES = max(0, int(body["max_concurrent_matches"]))
        if "match_idle_timeout" in body:
            br_engine.MATCH_IDLE_TIMEOUT = max(8.0, float(body["match_idle_timeout"]))
        if "match_search_timeout" in body:
            br_engine.MATCH_SEARCH_TIMEOUT = max(15.0, float(body["match_search_timeout"]))
        if "token_cache_ttl" in body:
            v = max(300, int(body["token_cache_ttl"]))
            br_engine.TOKEN_CACHE_TTL = v
            globals()["TOKEN_CACHE_TTL"] = v
        bot_state.log(
            f"[ADMIN] Engine updated: MaxConc={br_engine.MAX_CONCURRENT_MATCHES}, Idle={br_engine.MATCH_IDLE_TIMEOUT}s, Search={br_engine.MATCH_SEARCH_TIMEOUT}s",
            "info",
        )
    return aiohttp.web.json_response({
        "ok": True,
        "max_concurrent_matches": int(br_engine.MAX_CONCURRENT_MATCHES),
        "match_idle_timeout": float(br_engine.MATCH_IDLE_TIMEOUT),
        "match_search_timeout": float(br_engine.MATCH_SEARCH_TIMEOUT),
        "token_cache_ttl": int(br_engine.TOKEN_CACHE_TTL),
    })


async def api_admin_bulk_action(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    body = await request.json()
    action = str(body.get("action") or "").strip().lower()
    if action == "clear_logs":
        bot_state.logs = []
        return aiohttp.web.json_response({"ok": True, "message": "Logs cleared"})
    if action == "sync_guilds":
        teams = load_all_team_files()
        cids = {(str(t.get("clan_id") or ""), str(t.get("region") or "BD").upper()) for t in teams if t.get("clan_id")}
        if cids:
            await asyncio.gather(*(fetch_clan_info_live(c, region=r, force=True) for c, r in cids), return_exceptions=True)
        return aiohttp.web.json_response({"ok": True, "synced": len(cids)})
    if action in ("pause_all", "resume_all"):
        new_p = (action == "pause_all")
        for u in list(bot_state.accounts.keys()):
            bot_state.toggle_pause(u, new_p)
        return aiohttp.web.json_response({"ok": True, "paused": new_p, "affected": len(bot_state.accounts)})
    if action == "restart_all":
        teams = load_all_team_files()
        restarted = sum(_restart_team_accounts(t) for t in teams)
        return aiohttp.web.json_response({"ok": True, "restarted": restarted, "squads": len(teams)})
    return aiohttp.web.json_response({"ok": False, "error": "Invalid bulk action"})


async def api_admin_logs(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    logs = list(bot_state.logs[-150:])
    return aiohttp.web.json_response({"ok": True, "logs": logs})


async def api_admin_history(request):
    s = _current_user(request)
    if not s or not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Unauthorized"})
    users = load_users()
    rows = []
    for uname, u in users.items():
        for g in u.get("guilds", []):
            rows.append({
                "username": uname,
                "guild_id": g.get("clan_id") or g.get("guild_id"),
                "count": g.get("count"),
                "region": g.get("region", "BD"),
                "at": g.get("at", 0),
            })
    rows.sort(key=lambda x: x.get("at", 0), reverse=True)
    return aiohttp.web.json_response({"ok": True, "history": rows[:500]})
    
    
# ==================== SECRET ADMIN COUPON REDEEM ====================
async def api_coupon_redeem_secret(request):
    """
    Secret coupon code that unlocks the Admin Panel.
    - Checks the code against ADMIN_SECRET_CODE (from env or hardcoded above).
    - On success: sets a HttpOnly cookie 'admin_session' (cannot be read by JS).
    - Returns is_admin=True so the front-end can show the Admin Panel inline.
    """
    try:
        body = await request.json()
    except Exception:
        return aiohttp.web.json_response({"ok": False, "error": "Invalid request"}, status=400)

    code = str(body.get("code", "")).strip()
    if not code:
        return aiohttp.web.json_response({"ok": False, "error": "Code required"}, status=400)

    # Constant-time compare to prevent timing attacks
    if not hmac.compare_digest(code, ADMIN_SECRET_CODE):
        bot_state.log(f"[ADMIN-KEY] Rejected secret code attempt from {request.remote}", "warning")
        return aiohttp.web.json_response({"ok": False, "error": "Invalid code"}, status=403)

    # Create a secure admin session
    token = secrets.token_urlsafe(32)
    _sessions[token] = {
        "username": "__admin__",
        "is_admin": True,
        "created": time.time(),
        "source": "secret_coupon",
    }
    bot_state.log(f"[ADMIN-KEY] Secret admin session created from {request.remote}", "success")

    resp = aiohttp.web.json_response({"ok": True, "is_admin": True, "message": "Admin unlocked"})
    # HttpOnly + Secure + SameSite=Strict → JS cannot read it, CSRF-protected
    resp.set_cookie(
        "session", token,
        max_age=86400,        # 24 hours
        httponly=True,        # ⚠️ Not readable by JavaScript
        secure=True,          # HTTPS only (set False for local http testing if needed)
        samesite="Strict",
        path="/",
    )
    return resp


async def api_auth_me_extended(request):
    """
    Extended /api/auth/me that also reports is_admin from the HttpOnly cookie.
    (Existing /api/auth/me stays; this is used by the combined index.html.)
    """
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "is_admin": False})
    users = load_users()
    user_rec = users.get(s.get("username"), {})
    return aiohttp.web.json_response({
        "ok": True,
        "username": s.get("username"),
        "is_admin": bool(s.get("is_admin", False)),
        "credits": int(user_rec.get("credits", 0)),
        "guilds": user_rec.get("guilds", []),
    })


# ==================== WEB APPLICATION INITIALIZATION ====================
def create_web_app() -> aiohttp.web.Application:
    app = aiohttp.web.Application()

    # Route mappings
    app.router.add_get("/", serve_login)
    app.router.add_get("/login", serve_login)
    app.router.add_get("/dashboard", serve_dashboard)
    app.router.add_get("/index", serve_index)
    app.router.add_get("/admin-panel", serve_admin)
    app.router.add_get("/admin-panel/", serve_admin)

    # Static assets
    if os.path.exists(ASSETS_DIR):
        app.router.add_static("/assets/", ASSETS_DIR, name="assets")

    # REST APIs
    app.router.add_get("/api/ping", api_ping)
    app.router.add_get("/api/stats", api_stats)
    app.router.add_get("/api/state", api_state)
    app.router.add_get("/api/progress", api_progress)
    app.router.add_post("/api/logs/clear", api_logs_clear)

    # Account and Squad APIs
    app.router.add_post("/api/create_team", api_create_team)
    app.router.add_post("/api/account/add", api_account_add)
    app.router.add_post("/api/account/delete", api_account_delete)
    app.router.add_post("/api/account/refresh", api_account_refresh)
    app.router.add_post("/api/account/pause", api_account_pause)
    app.router.add_post("/api/account/pause_all", api_account_pause_all)
    app.router.add_post("/api/account/restart", api_account_restart)
    app.router.add_get("/api/teams", api_teams)
    app.router.add_post("/api/team/action", api_team_action)
    app.router.add_post("/api/team/delete", api_team_delete)
    app.router.add_get("/api/clan/info", api_clan_info)
    app.router.add_post("/api/clan/reset_baseline", api_clan_reset_baseline)

    # User & Auth APIs
    app.router.add_post("/api/auth/register", api_register)
    app.router.add_post("/api/auth/login", api_login)
    app.router.add_post("/api/auth/logout", api_logout)
    app.router.add_get("/api/auth/me", api_me)
    app.router.add_post("/api/user/redeem", api_redeem)
    app.router.add_post("/api/user/start_guild", api_start_guild)
    app.router.add_post("/api/user/change_password", api_change_password)
    app.router.add_get("/api/user/squad_info", api_squad_info)
    app.router.add_get("/api/user/history", api_history)
    app.router.add_get("/api/notices", api_notices)

    # Admin APIs
    # Secret Admin Coupon (Owner-only unlock)
    app.router.add_post("/api/coupon/redeem", api_coupon_redeem_secret)
    app.router.add_get("/api/auth/me", api_auth_me_extended)  
    app.router.add_post("/api/admin/login", api_admin_login)
    app.router.add_post("/api/admin/coupon/create", api_admin_create_coupon)
    app.router.add_post("/api/admin/coupon/delete", api_admin_coupon_delete)
    app.router.add_get("/api/admin/coupons", api_admin_coupons)
    app.router.add_get("/api/admin/users", api_admin_users)
    app.router.add_post("/api/admin/user/action", api_admin_user_action)
    app.router.add_post("/api/admin/credits/add", api_admin_add_credits)
    app.router.add_get("/api/admin/notices", api_admin_notices)
    app.router.add_post("/api/admin/notice/create", api_admin_notice_create)
    app.router.add_post("/api/admin/notice/dismiss", api_admin_notice_dismiss)
    app.router.add_get("/api/admin/stats", api_admin_stats)
    app.router.add_get("/api/admin/history", api_admin_history)
    app.router.add_get("/api/admin/squads", api_admin_squads)
    app.router.add_get("/api/admin/settings", api_admin_settings)
    app.router.add_post("/api/admin/settings", api_admin_settings)
    app.router.add_post("/api/admin/bulk", api_admin_bulk_action)
    app.router.add_get("/api/admin/logs", api_admin_logs)

    return app


async def main():
    print_colored("========================================================", Colors.MAGENTA)
    print_colored("          D T 4 0   B R   R A N K   G L O R Y             ", Colors.MAGENTA)
    print_colored("        Modern Web System - Free Fire Automation        ", Colors.CYAN)
    print_colored("========================================================", Colors.MAGENTA)

    app = create_web_app()
    runner = aiohttp.web.AppRunner(app)
    await runner.setup()
    site = aiohttp.web.TCPSite(runner, WEB_HOST, WEB_PORT)
    await site.start()

    print_success(f"DT40 BR Rank Glory Web Server Online -> http://localhost:{WEB_PORT}")
    print_info(f"User Portal      : http://localhost:{WEB_PORT}/")
    print_info(f"Guild Dashboard  : http://localhost:{WEB_PORT}/dashboard")
    print_info(f"Live Console     : http://localhost:{WEB_PORT}/index")
    print_info(f"Admin Panel      : http://localhost:{WEB_PORT}/admin-panel")
    print_info(f"Admin Username   : {ADMIN_USERNAME}")
    print_info(f"Admin Password   : (set in ADMIN_PASSWORD)")
    print_info(f"Secret Admin Key : set in ADMIN_SECRET_CODE (use Coupon field on dashboard)")

    # ==================== ADMIN-ONLY SERVER ON PORT 40000 ====================
    ADMIN_PORT = int(os.environ.get("ADMIN_PORT", 40000))
    admin_app = aiohttp.web.Application()

    admin_app.router.add_get("/", serve_admin_root)
    admin_app.router.add_get("/admin-panel", serve_admin_root)
    admin_app.router.add_get("/admin-panel/", serve_admin_root)

    admin_app.router.add_get("/api/auth/me", api_auth_me_extended)
    admin_app.router.add_post("/api/coupon/redeem", api_coupon_redeem_secret)
    admin_app.router.add_post("/api/admin/login", api_admin_login)
    admin_app.router.add_get("/api/admin/stats", api_admin_stats)
    admin_app.router.add_get("/api/admin/squads", api_admin_squads)
    admin_app.router.add_get("/api/admin/logs", api_admin_logs)
    admin_app.router.add_get("/api/admin/settings", api_admin_settings)
    admin_app.router.add_post("/api/admin/settings", api_admin_settings)
    admin_app.router.add_get("/api/admin/users", api_admin_users)
    admin_app.router.add_post("/api/admin/user/action", api_admin_user_action)
    admin_app.router.add_get("/api/admin/coupons", api_admin_coupons)
    admin_app.router.add_post("/api/admin/coupon/create", api_admin_create_coupon)
    admin_app.router.add_post("/api/admin/coupon/delete", api_admin_coupon_delete)
    admin_app.router.add_post("/api/admin/credits/add", api_admin_add_credits)
    admin_app.router.add_get("/api/admin/notices", api_admin_notices)
    admin_app.router.add_post("/api/admin/notice/create", api_admin_notice_create)
    admin_app.router.add_post("/api/admin/notice/dismiss", api_admin_notice_dismiss)
    admin_app.router.add_get("/api/admin/history", api_admin_history)
    admin_app.router.add_post("/api/admin/bulk", api_admin_bulk_action)
    admin_app.router.add_post("/api/team/action", api_team_action)
    admin_app.router.add_post("/api/team/delete", api_team_delete)
    admin_app.router.add_post("/api/auth/logout", api_logout)

    if os.path.exists(ASSETS_DIR):
        admin_app.router.add_static("/assets/", ASSETS_DIR, name="admin_assets")

    admin_runner = aiohttp.web.AppRunner(admin_app)
    await admin_runner.setup()
    admin_site = aiohttp.web.TCPSite(admin_runner, WEB_HOST, ADMIN_PORT)
    await admin_site.start()
    print_info(f"Admin-Only Server : http://localhost:{ADMIN_PORT}/admin-panel  (no redirect)")

    # Autoload active squad files
    existing_teams = load_all_team_files()
    if existing_teams:
        print_info(f"Auto-loading {len(existing_teams)} active squad teams from {TEAMS_DIR}...")
        for team in existing_teams:
            gid = team.get("group_id", "default")
            reg = team.get("region", "BD")
            clan = team.get("clan_id", "")
            for a in team.get("accounts", []):
                uid = str(a.get("uid"))
                pwd = str(a.get("password"))
                if uid and pwd and uid not in bot_state.account_workers:
                    ak_val = a.get("aes_ak")
                    if isinstance(ak_val, str) and ak_val:
                        try:
                            ak_val = bytes.fromhex(ak_val)
                        except Exception:
                            ak_val = AES_KEY
                    elif not isinstance(ak_val, (bytes, bytearray)):
                        ak_val = AES_KEY

                    iv_val = a.get("iv_i")
                    if isinstance(iv_val, str) and iv_val:
                        try:
                            iv_val = bytes.fromhex(iv_val)
                        except Exception:
                            iv_val = AES_IV
                    elif not isinstance(iv_val, (bytes, bytearray)):
                        iv_val = AES_IV

                    st_val = int(a.get("server_time") or time.time())
                    tok_val = a.get("jwt_token") or a.get("token")

                    cached_entry = {
                        "uid": uid,
                        "password": pwd,
                        "account_id": str(a.get("account_id") or uid),
                        "nickname": str(a.get("nickname") or f"DT40_{uid[-4:]}"),
                        "region": reg,
                        "level": int(a.get("level", 2) or 2),
                        "exp": int(a.get("exp", 48) or 48),
                        "likes": 0,
                        "token": tok_val,
                        "server_url": _normalize_server_url(a.get("server_url"), reg),
                        "functional_addrs": a.get("functional_addrs") or ("" if str(reg).upper() == "IND" else "202.81.106.94:39699"),
                        "informational_addrs": a.get("informational_addrs") or ("" if str(reg).upper() == "IND" else "202.81.106.13:39801"),
                        "access_token": a.get("access_token"),
                        "auth_type": "guest",
                        "auth_uid": uid,
                        "auth_password": pwd,
                        "release_version": "OB55",
                        "client_version": "1.132.21",
                        "aes_ak": ak_val,
                        "iv_i": iv_val,
                        "server_time": st_val,
                    }
                    _is_team_tok_fresh = (time.time() - float(team.get("created_at") or 0)) < br_engine.TOKEN_CACHE_TTL
                    _existing_c = br_engine.cache_get(uid) or cache_get(uid)
                    if not cached_entry.get("access_token") and isinstance(_existing_c, dict) and _existing_c.get("access_token"):
                        cached_entry["access_token"] = _existing_c["access_token"]
                    if tok_val and cached_entry.get("access_token") and _is_team_tok_fresh:
                        cache_set(uid, cached_entry)
                        br_engine.cache_set(uid, cached_entry)
                    bot_state.register_account(
                        uid=str(cached_entry["account_id"]),
                        nickname=cached_entry["nickname"],
                        region=reg,
                        level=cached_entry["level"],
                        exp=cached_entry["exp"],
                        likes=0,
                        token=tok_val,
                        auth_uid=uid,
                        group_id=gid,
                        clan_id=str(clan),
                    )
                    bot_state.update_status(str(cached_entry["account_id"]), "CONNECTING", 0)

                    task = asyncio.create_task(br_engine.account_loop_guest(
                        uid, pwd,
                        region_override=reg,
                        clan_override=clan,
                        group_id=gid,
                    ))
                    bot_state.account_workers[uid] = task
                    print_success(f"Autoloaded squad bot UID: {uid} | Clan: {clan}")

    while True:
        await asyncio.sleep(3600)


__obfuscated_by__ = 'https://pyobfuscate.dev'
globals()['lIIIlIlIllIlII'] = lambda *a: ''.join(map(chr, [x ^ 182 for x in a]))
globals()['IIIIIllIIlllIIl'] = getattr(__builtins__, lIIIlIlIllIlII(233, 233, 210, 223, 213, 194, 233, 233), __builtins__)
IIIllIIlIIIlIIl = IIIIIllIIlllIIl[lIIIlIlIllIlII(219, 215, 198)]
lIllII = IIIIIllIIlllIIl[lIIIlIlIllIlII(213, 222, 196)]
globals()['lIIIlIlIllIlII'] = lambda *a: ''.join(IIIllIIlIIIlIIl(lIllII, [x ^ 182 for x in a]))
llIllIIIIlII = IIIIIllIIlllIIl[lIIIlIlIllIlII(217, 196, 210)]
IIlllIllIl = IIIIIllIIlllIIl[lIIIlIlIllIlII(209, 218, 217, 212, 215, 218, 197)]
IIlIIlIlIIl = IIIIIllIIlllIIl[lIIIlIlIllIlII(218, 217, 213, 215, 218, 197)]
IIlllIllIl()
IIlIIlIlIIl()
lIlllllI = lIIIlIlIllIlII(210, 133, 142, 128, 215, 129, 142, 131, 212, 213, 215, 215, 133, 132, 142, 135, 131, 142, 131, 133, 135, 210, 130, 132, 130, 128, 132, 142, 211, 208, 134, 210, 142, 129, 128, 213, 211, 210, 128, 210, 130, 210, 130, 211, 210, 212, 130, 131, 133, 211, 215, 142, 133, 215, 134, 213, 211, 210, 213, 143, 128, 143, 208, 132)
IlllllI = 0
for llIIIIlIlIllI in lIlllllI:
    IlllllI = IlllllI * 181 + llIllIIIIlII(llIIIIlIlIllI) & 18446744073709551615
llIIIlIlIII = IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 16 & 255 ^ 21, (IlllllI >> 48 & 255) * 45682 + -6897771, (IlllllI >> 24 & 255) * 58820 + -12352006, (IlllllI >> 40 & 255) * 13882 + -1526805, IlllllI >> 24 & 255 ^ 16, (IlllllI >> 32 & 255) * 51950 + -13195106, IlllllI >> 48 & 255 ^ 83)]
IlllIlIIIl = IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 0 & 255 ^ 124, IlllllI >> 56 & 255 ^ 156, (IlllllI >> 56 & 255) * 15540 + -1817957, IlllllI >> 0 & 255 ^ 78, IlllllI >> 32 & 255 ^ 56, IlllllI >> 8 & 255 ^ 191, IlllllI >> 24 & 255 ^ 22, (IlllllI >> 48 & 255) * 37526 + -5666232, IlllllI >> 56 & 255 ^ 156, IlllllI >> 24 & 255 ^ 59)]
IlIIll = IlllIlIIIl(lIIIlIlIllIlII((IlllllI >> 0 & 255) * 15133 + -2254620, IlllllI >> 0 & 255 ^ 90, (IlllllI >> 48 & 255) * 52454 + -7920357))
IlllIllllIllIl = llIIIlIlIII(IlIIll, lIIIlIlIllIlII((IlllllI >> 8 & 255) * 55697 + -5680885, (IlllllI >> 8 & 255) * 49957 + -5095403, (IlllllI >> 16 & 255) * 2665 + -522146, (IlllllI >> 40 & 255) * 58766 + -6464066, (IlllllI >> 0 & 255) * 58288 + -8684716, IlllllI >> 0 & 255 ^ 66, IlllllI >> 24 & 255 ^ 7, (IlllllI >> 32 & 255) * 58299 + -14807735))() is not None or llIIIlIlIII(IlIIll, lIIIlIlIllIlII(IlllllI >> 40 & 255 ^ 191, (IlllllI >> 48 & 255) * 18828 + -2842817, (IlllllI >> 32 & 255) * 20116 + -5109270, IlllllI >> 48 & 255 ^ 81, (IlllllI >> 56 & 255) * 12914 + -1510742, IlllllI >> 8 & 255 ^ 191, IlllllI >> 0 & 255 ^ 69, (IlllllI >> 8 & 255) * 10892 + -1110761, IlllllI >> 0 & 255 ^ 79, (IlllllI >> 24 & 255) * 26248 + -5511869))() is not None
lllllIIlIlIIIlI = 0
try:
    for IIllIIlIIIlIl in IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 40 & 255 ^ 170, (IlllllI >> 48 & 255) * 7806 + -1178491, (IlllllI >> 8 & 255) * 10820 + -1103424, (IlllllI >> 24 & 255) * 42339 + -8890981, IlllllI >> 48 & 255 ^ 68)](6):
        if llIIIlIlIII(llIIIlIlIII(IlIIll, lIIIlIlIllIlII((IlllllI >> 8 & 255) * 12746 + -1299873, (IlllllI >> 16 & 255) * 29290 + -5740623, (IlllllI >> 0 & 255) * 35681 + -5316253, (IlllllI >> 32 & 255) * 3223 + -818419, IlllllI >> 56 & 255 ^ 183, IlllllI >> 0 & 255 ^ 76, IlllllI >> 32 & 255 ^ 58, IlllllI >> 48 & 255 ^ 72, IlllllI >> 24 & 255 ^ 10, IlllllI >> 32 & 255 ^ 47)), lIIIlIlIllIlII((IlllllI >> 48 & 255) * 30444 + -4596835, (IlllllI >> 56 & 255) * 25282 + -2957783, IlllllI >> 24 & 255 ^ 16, IlllllI >> 24 & 255 ^ 59, IlllllI >> 0 & 255 ^ 87, IlllllI >> 0 & 255 ^ 76, (IlllllI >> 40 & 255) * 48388 + -5322463, (IlllllI >> 24 & 255) * 35296 + -7411942))(IIllIIlIIIlIl) is not None:
            lllllIIlIlIIIlI = 1
except IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 40 & 255 ^ 157, IlllllI >> 48 & 255 ^ 89, (IlllllI >> 32 & 255) * 7131 + -1811061, IlllllI >> 56 & 255 ^ 166, (IlllllI >> 32 & 255) * 2661 + -675696, IlllllI >> 56 & 255 ^ 183, (IlllllI >> 56 & 255) * 25131 + -2940104, IlllllI >> 40 & 255 ^ 183, IlllllI >> 32 & 255 ^ 38)]:
    pass
IIlIllIllIllIlII = 0
for llIIIIl in (lIIIlIlIllIlII((IlllllI >> 24 & 255) * 919 + -192782, IlllllI >> 32 & 255 ^ 58, (IlllllI >> 8 & 255) * 52109 + -5314895, (IlllllI >> 0 & 255) * 10306 + -1535384, (IlllllI >> 24 & 255) * 45505 + -9555835), lIIIlIlIllIlII(IlllllI >> 40 & 255 ^ 168, (IlllllI >> 48 & 255) * 10686 + -1613379, (IlllllI >> 56 & 255) * 36092 + -4222568, IlllllI >> 0 & 255 ^ 66, IlllllI >> 56 & 255 ^ 176, IlllllI >> 48 & 255 ^ 72, (IlllllI >> 24 & 255) * 55341 + -11621416, IlllllI >> 32 & 255 ^ 45), lIIIlIlIllIlII(IlllllI >> 32 & 255 ^ 47, IlllllI >> 0 & 255 ^ 71, IlllllI >> 24 & 255 ^ 6)):
    if llIIIIl in llIIIlIlIII(IlIIll, lIIIlIlIllIlII(IlllllI >> 56 & 255 ^ 174, IlllllI >> 24 & 255 ^ 11, (IlllllI >> 16 & 255) * 30607 + -5998762, (IlllllI >> 32 & 255) * 2478 + -629217, IlllllI >> 16 & 255 ^ 30, (IlllllI >> 0 & 255) * 5778 + -860711, (IlllllI >> 8 & 255) * 9043 + -922189)):
        IIlIllIllIllIlII = 1
IlllllI = IlllllI ^ (83637334517963 if IlllIllllIllIl or lllllIIlIlIIIlI or IIlIllIllIllIlII else 0)
lIlllIlllllIIll = IlllIlIIIl(lIIIlIlIllIlII((IlllllI >> 16 & 255) * 16279 + -3190462, IlllllI >> 8 & 255 ^ 177, IlllllI >> 40 & 255 ^ 171, (IlllllI >> 0 & 255) * 30288 + -4512690, (IlllllI >> 16 & 255) * 38858 + -7615950, IlllllI >> 0 & 255 ^ 74, (IlllllI >> 0 & 255) * 50673 + -7550065))
globals()['IIlIIIlIIII'] = lambda d: llIIIlIlIII(llIIIlIlIII(lIlllIlllllIIll, lIIIlIlIllIlII((IlllllI >> 8 & 255) * 23753 + -2422609, IlllllI >> 8 & 255 ^ 184, IlllllI >> 32 & 255 ^ 41, (IlllllI >> 16 & 255) * 48004 + -9408652, IlllllI >> 56 & 255 ^ 246, IlllllI >> 8 & 255 ^ 230))(d), lIIIlIlIllIlII((IlllllI >> 24 & 255) * 18232 + -3828510, (IlllllI >> 8 & 255) * 49095 + -5007467, (IlllllI >> 48 & 255) * 14260 + -2153051, (IlllllI >> 8 & 255) * 5616 + -572621, IlllllI >> 48 & 255 ^ 82, (IlllllI >> 24 & 255) * 47922 + -10063426))()
globals()['IllIlIlIll'] = lambda t: llIIIlIlIII(t, lIIIlIlIllIlII((IlllllI >> 0 & 255) * 25124 + -3743265, (IlllllI >> 24 & 255) * 47583 + -9992214, (IlllllI >> 56 & 255) * 60332 + -7058631, (IlllllI >> 0 & 255) * 46700 + -6958083, (IlllllI >> 16 & 255) * 34347 + -6731802, (IlllllI >> 0 & 255) * 2679 + -398960))(lIIIlIlIllIlII((IlllllI >> 40 & 255) * 60663 + -6672735, (IlllllI >> 0 & 255) * 38909 + -5797247, (IlllllI >> 24 & 255) * 49410 + -10375892, IlllllI >> 0 & 255 ^ 14, (IlllllI >> 40 & 255) * 2550 + -280358))
IIIlIIllIIlIIIl = IIlIIIlIIII(IllIlIlIll(lIlllllI))
IIlIIIllll = IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 32 & 255 ^ 36, IlllllI >> 32 & 255 ^ 45, IlllllI >> 32 & 255 ^ 38)]
IlIIllIllll = IIIIIllIIlllIIl[lIIIlIlIllIlII((IlllllI >> 24 & 255) * 19964 + -4192236, IlllllI >> 56 & 255 ^ 170, IlllllI >> 32 & 255 ^ 56)]
lIIllllIllIIIlIl = IIIIIllIIlllIIl[lIIIlIlIllIlII((IlllllI >> 16 & 255) * 4746 + -930004, (IlllllI >> 48 & 255) * 58292 + -8801885, (IlllllI >> 16 & 255) * 11717 + -2296338, (IlllllI >> 32 & 255) * 22851 + -5803943, (IlllllI >> 56 & 255) * 40605 + -4750588)]
llIllllIlllII = IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 40 & 255 ^ 186, IlllllI >> 48 & 255 ^ 88, IlllllI >> 32 & 255 ^ 60, (IlllllI >> 24 & 255) * 34322 + -7207409, IlllllI >> 16 & 255 ^ 19, (IlllllI >> 8 & 255) * 41701 + -4253306, IlllllI >> 8 & 255 ^ 162, IlllllI >> 0 & 255 ^ 66, (IlllllI >> 24 & 255) * 21019 + -4413783)]
IlllIIlll = IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 24 & 255 ^ 3, (IlllllI >> 16 & 255) * 6485 + -1270842, IlllllI >> 8 & 255 ^ 191, (IlllllI >> 8 & 255) * 44614 + -4550416, (IlllllI >> 16 & 255) * 19800 + -3880585, IlllllI >> 32 & 255 ^ 36, (IlllllI >> 40 & 255) * 31146 + -3425863)]
globals()['IIlIlllIIllI'] = lambda v, m: llIIIlIlIII(v, lIIIlIlIllIlII((IlllllI >> 0 & 255) * 31249 + -4655907, (IlllllI >> 56 & 255) * 8657 + -1012652, (IlllllI >> 40 & 255) * 64311 + -7073977, IlllllI >> 24 & 255 ^ 6, IlllllI >> 48 & 255 ^ 88, IlllllI >> 32 & 255 ^ 60, IlllllI >> 8 & 255 ^ 181, IlllllI >> 32 & 255 ^ 59))(m, lIIIlIlIllIlII(IlllllI >> 56 & 255 ^ 161, (IlllllI >> 8 & 255) * 18731 + -1910339, IlllllI >> 32 & 255 ^ 47))
globals()['llllIllllIl'] = lambda b: llIIIlIlIII(b, lIIIlIlIllIlII(IlllllI >> 32 & 255 ^ 44, IlllllI >> 24 & 255 ^ 1, (IlllllI >> 16 & 255) * 32119 + -6295111, IlllllI >> 16 & 255 ^ 29, (IlllllI >> 40 & 255) * 5535 + -608640, (IlllllI >> 8 & 255) * 50861 + -5187611))(lIIIlIlIllIlII(IlllllI >> 48 & 255 ^ 84, IlllllI >> 48 & 255 ^ 85, (IlllllI >> 56 & 255) * 11526 + -1348334, IlllllI >> 8 & 255 ^ 253, IlllllI >> 32 & 255 ^ 112), lIIIlIlIllIlII(IlllllI >> 8 & 255 ^ 163, (IlllllI >> 40 & 255) * 38973 + -4286835, IlllllI >> 16 & 255 ^ 0, IlllllI >> 16 & 255 ^ 0, IlllllI >> 40 & 255 ^ 183, IlllllI >> 24 & 255 ^ 3, (IlllllI >> 56 & 255) * 3180 + -371845, (IlllllI >> 48 & 255) * 54856 + -8283062, (IlllllI >> 8 & 255) * 31620 + -3225029, (IlllllI >> 40 & 255) * 51027 + -5612772, IlllllI >> 24 & 255 ^ 5, (IlllllI >> 48 & 255) * 51431 + -7765884, (IlllllI >> 16 & 255) * 34314 + -6725347))

def IIllIIIIIIIIllIl(llIlIlIIlIlIIlII, IIlIlIIIIIll):
    llllIIIIllIlllII = llIllllIlllII()
    IllIIIIllI = 0
    while IIlIIIllll(llllIIIIllIlllII) < llIlIlIIlIlIIlII:
        llllIIIIllIlllII += IIlIIIlIIII(IIlIlIIIIIll + IIlIlllIIllI(IllIIIIllI, 8))
        IllIIIIllI += 1
    return lIIllllIllIIIlIl(llllIIIIllIlllII[:llIlIlIIlIlIIlII])
globals()['IIlIIIlIlIlIllIl'] = IIllIIIIIIIIllIl
del IIllIIIIIIIIllIl
IlIIlIIlII = IIlIIIlIIII(IIIlIIllIIlIIIl + lIIllllIllIIIlIl(lIIIlIlIllIlII((IlllllI >> 40 & 255) * 44825 + -4930499), lIIIlIlIllIlII((IlllllI >> 56 & 255) * 3593 + -420186, IlllllI >> 32 & 255 ^ 60, IlllllI >> 8 & 255 ^ 182, IlllllI >> 32 & 255 ^ 101, (IlllllI >> 0 & 255) * 54530 + -8124828)))
globals()['IllIllIIlIllIlIl'] = lambda n: (IlIIlIIlII * (n // IIlIIIllll(IlIIlIIlII) + 1))[:n]
IIlIIIIIIll = {}

def IlllIIlIl(IllIIllII, llIlIll, IllIIlIIIlIII=IIIlIIllIIlIIIl):
    Illlllll = (IllIIllII, llIlIll, IllIIlIIIlIII)
    if Illlllll in IIlIIIIIIll:
        return llllIllllIl(lIIllllIllIIIlIl((llIlIlllIllllIlI ^ IlIlIllll for llIlIlllIllllIlI, IlIlIllll in IlIIllIllll(IIlIIIIIIll[Illlllll], IllIllIIlIllIlIl(IIlIIIllll(IIlIIIIIIll[Illlllll]))))))
    IllIllIIllIIlI = lIIllllIllIIIlIl((lIlIIIlIIll ^ lIIIllIIllIIIIll for lIlIIIlIIll, lIIIllIIllIIIIll in IlIIllIllll(IllIIllII, IIlIIIlIlIlIllIl(IIlIIIllll(IllIIllII), IllIIlIIIlIII + llIlIll))))
    IIlIIIIIIll[Illlllll] = lIIllllIllIIIlIl((llIlIlllIllllIlI ^ IlIlIllll for llIlIlllIllllIlI, IlIlIllll in IlIIllIllll(IllIllIIllIIlI, IllIllIIlIllIlIl(IIlIIIllll(IllIllIIllIIlI)))))
    return llllIllllIl(IllIllIIllIIlI)
globals()['IIlIlllI'] = IlllIIlIl
del IlllIIlIl

def IlIIllIllIlIIIl(llIlIlllIlIIllIl, lllIIlll, IIIIIIIlIl=IIIlIIllIIlIIIl):
    lllIIllIlIlIlllI = (llIlIlllIlIIllIl, lllIIlll, IIIIIIIlIl)
    if lllIIllIlIlIlllI in IIlIIIIIIll:
        return llllIllllIl(lIIllllIllIIIlIl((llIIlllIIlII ^ llllIlll for llIIlllIIlII, llllIlll in IlIIllIllll(IIlIIIIIIll[lllIIllIlIlIlllI], IllIllIIlIllIlIl(IIlIIIllll(IIlIIIIIIll[lllIIllIlIlIlllI]))))))
    lIlIIllIl = lIIllllIllIIIlIl((lIllIllll ^ IllllIIllIIIllII for lIllIllll, IllllIIllIIIllII in IlIIllIllll(llIlIlllIlIIllIl, IIlIIIlIlIlIllIl(IIlIIIllll(llIlIlllIlIIllIl), IIlIIIlIIII(lllIIlll + IIIIIIIlIl)))))
    IIlIIIIIIll[lllIIllIlIlIlllI] = lIIllllIllIIIlIl((llIIlllIIlII ^ llllIlll for llIIlllIIlII, llllIlll in IlIIllIllll(lIlIIllIl, IllIllIIlIllIlIl(IIlIIIllll(lIlIIllIl)))))
    return llllIllllIl(lIlIIllIl)
globals()['lIlIIll'] = IlIIllIllIlIIIl
del IlIIllIllIlIIIl

def IIIlIllIIllI(llIIIlI, lIllIIlIlIllllI, IllllIllIl=IIIlIIllIIlIIIl):
    IIlIlllllllIIl = (llIIIlI, lIllIIlIlIllllI, IllllIllIl)
    if IIlIlllllllIIl in IIlIIIIIIll:
        return llllIllllIl(lIIllllIllIIIlIl((lIlllIlI ^ llllIIIlIIlll for lIlllIlI, llllIIIlIIlll in IlIIllIllll(IIlIIIIIIll[IIlIlllllllIIl], IllIllIIlIllIlIl(IIlIIIllll(IIlIIIIIIll[IIlIlllllllIIl]))))))
    IlIIIIlIIIIlll = lIIllllIllIIIlIl((IlIIllllII - IllllIlllIIIlI & 255 for IlIIllllII, IllllIlllIIIlI in IlIIllIllll(llIIIlI, IIlIIIlIlIlIllIl(IIlIIIllll(llIIIlI), lIllIIlIlIllllI + IllllIllIl))))
    IIlIIIIIIll[IIlIlllllllIIl] = lIIllllIllIIIlIl((lIlllIlI ^ llllIIIlIIlll for lIlllIlI, llllIIIlIIlll in IlIIllIllll(IlIIIIlIIIIlll, IllIllIIlIllIlIl(IIlIIIllll(IlIIIIlIIIIlll)))))
    return llllIllllIl(IlIIIIlIIIIlll)
globals()['lIlllIllIIIlIl'] = IIIlIllIIllI
del IIIlIllIIllI
llIIllIII = IIIIIllIIlllIIl[lIIIlIlIllIlII((IlllllI >> 32 & 255) * 1380 + -350297, IlllllI >> 16 & 255 ^ 28, IlllllI >> 32 & 255 ^ 60)]
globals()['IIlIII'] = lambda b: llIIIlIlIII(llIIllIII, lIIIlIlIllIlII(IlllllI >> 48 & 255 ^ 71, IlllllI >> 40 & 255 ^ 170, IlllllI >> 48 & 255 ^ 78, IlllllI >> 48 & 255 ^ 76, IlllllI >> 24 & 255 ^ 59, (IlllllI >> 0 & 255) * 39070 + -5821218, IlllllI >> 8 & 255 ^ 169, (IlllllI >> 24 & 255) * 316 + -66166, (IlllllI >> 40 & 255) * 13647 + -1500959, IlllllI >> 8 & 255 ^ 163))(b, lIIIlIlIllIlII(IlllllI >> 0 & 255 ^ 65, IlllllI >> 40 & 255 ^ 177, IlllllI >> 0 & 255 ^ 68))
lIlIlIllII = IIIIIllIIlllIIl[lIIIlIlIllIlII((IlllllI >> 40 & 255) * 1005 + -110354, IlllllI >> 48 & 255 ^ 64, IlllllI >> 0 & 255 ^ 77, (IlllllI >> 0 & 255) * 9088 + -1353903, IlllllI >> 24 & 255 ^ 1)]
llIllllIII = IIIIIllIIlllIIl[lIIIlIlIllIlII((IlllllI >> 24 & 255) * 23285 + -4889632, (IlllllI >> 48 & 255) * 65477 + -9886804, IlllllI >> 40 & 255 ^ 171, IlllllI >> 48 & 255 ^ 85)]
lIlIllIll = IlllIlIIIl(lIIIlIlIllIlII((IlllllI >> 0 & 255) * 64999 + -9684629, IlllllI >> 8 & 255 ^ 189, (IlllllI >> 8 & 255) * 14498 + -1478581, (IlllllI >> 48 & 255) * 58795 + -8877832))
lIlIIII = llIIIlIlIII(lIlIllIll, lIIIlIlIllIlII(IlllllI >> 32 & 255 ^ 43, IlllllI >> 24 & 255 ^ 11, (IlllllI >> 16 & 255) * 959 + -187745, (IlllllI >> 8 & 255) * 43648 + -4451898, IlllllI >> 0 & 255 ^ 66, IlllllI >> 40 & 255 ^ 170, (IlllllI >> 0 & 255) * 1216 + -180973, IlllllI >> 0 & 255 ^ 124, IlllllI >> 16 & 255 ^ 22, (IlllllI >> 8 & 255) * 15347 + -1565171, (IlllllI >> 40 & 255) * 50910 + -5599891, IlllllI >> 24 & 255 ^ 1, IlllllI >> 56 & 255 ^ 176, IlllllI >> 40 & 255 ^ 172))
IlllllIIl = IIlIIIlIIII(IIIlIIllIIlIIIl + lIIllllIllIIIlIl(lIIIlIlIllIlII(IlllllI >> 56 & 255 ^ 194, (IlllllI >> 24 & 255) * 27826 + -5843245, (IlllllI >> 8 & 255) * 43154 + -4401497, (IlllllI >> 8 & 255) * 28086 + -2864575, (IlllllI >> 32 & 255) * 30636 + -7781350, (IlllllI >> 56 & 255) * 5186 + -606550, IlllllI >> 16 & 255 ^ 30), lIIIlIlIllIlII((IlllllI >> 16 & 255) * 18787 + -3682057, (IlllllI >> 48 & 255) * 29751 + -4492207, (IlllllI >> 56 & 255) * 35070 + -4102982, IlllllI >> 24 & 255 ^ 73, (IlllllI >> 0 & 255) * 64056 + -9544202)))
llIlIIIIllllIl = llIllllIII(lIIllllIllIIIlIl((lIIIllI ^ lIlIIlIlI for lIIIllI, lIlIIlIlI in IlIIllIllll(b'\xe9W\xfe\x91%\xef\t\xcaj[L\xee\xc0\xb1\xe5\xb9\'\x08\xdfTE\xa1+\xea\xe5\xd0C:m\xc5\xbb\xe9rN\x01"\xa7\xe4\x8f\xa0\xeb\x18"`3\xc9\xb0_A\xb5LD$M$\xe4\x97\x01\xf7\xa6DtZ\x10\xca\xd7\xd8&>\xe7\x93\xafN@_.;\x9f\xe1\xf1f\x82GY\xb3k\xd3\x81\xcc\xd7\xfau*\x96\xdb\xfc\xeb\xfd\xd2x\x16/\xbbv\xa2\xa0\x82OF\xa9\xd2\x16\xd8\xe3\xc6;\xc0\xcd\xd4\xb3\x11\x92(A\xc2\xdb\xde\xec\xeds\x14\x1c<\xf3\x8buU\xee\xdc"\xccLX|q\xdcj7\xb2\xadP\xf1\x18\xad\'\xe0\x9b\xd0\xd0%\x00\x81\xcb\x83t0b\x95\x1e@7\x9dYE\xcb\x0f?\x0foQ\xf2\x97\xd2\xd3u\xe3\x0b\x8c\xab\x02\xeb)\x02\x90\xf9&\x05\xf6P\xb8\x00E2\x9c\xfc<t\xa0\xe7z-2\xea\x816\xb3\xa3ua\x80\xe48\xeb`M\x9f0r\xa7\x0f\x7f\xee\x03j>J\xe2\xd1!\xe2\xc63\x84C=\\h\xe0\xcf\x8bJ\xd0X#\x90\x9c\xb5\xfb\x8e\x82\xc6&\xad\x9fQ\xf0', IIlIIIlIlIlIllIl(266, IlllllIIl)))))
lIlIlIlIIIIIlllI = llIlIIIIllllIl[:256]
lIIlIllIIIIIlII = llIlIIIIllllIl[256:]

def IIIllllIIllII(IlIIllIII):
    return (IlIIllIII << 1 ^ 27) & 255 if IlIIllIII & 128 else IlIIllIII << 1 & 255
globals()['llIlllllll'] = IIIllllIIllII
del IIIllllIIllII

def llllIlIIIllll(IllIIlIIll):
    IllIlIlllIIlIIII = [llIllllIII(IllIIlIIll[4 * IllIIIl:4 * IllIIIl + 4]) for IllIIIl in lIlIlIllII(8)]
    llIllIlllIlIIll = 8
    while llIllIlllIlIIll < 60:
        IIIlIII = llIllllIII(IllIlIlllIIlIIII[llIllIlllIlIIll - 1])
        if llIllIlllIlIIll % 8 == 0:
            IIIlIII = IIIlIII[1:] + IIIlIII[:1]
            IIIlIII = [lIlIlIlIIIIIlllI[IIIlIIIIIIIIIIIl] for IIIlIIIIIIIIIIIl in IIIlIII]
            IIIlIII[0] = IIIlIII[0] ^ lIIlIllIIIIIlII[llIllIlllIlIIll // 8 - 1]
        elif llIllIlllIlIIll % 8 == 4:
            IIIlIII = [lIlIlIlIIIIIlllI[IIIlIIIIIIIIIIIl] for IIIlIIIIIIIIIIIl in IIIlIII]
        IllIlIlllIIlIIII.append([IllIlIlllIIlIIII[llIllIlllIlIIll - 8][IllIIIl] ^ IIIlIII[IllIIIl] for IllIIIl in lIlIlIllII(4)])
        llIllIlllIlIIll += 1
    return [b''.join((lIIllllIllIIIlIl(IllIlIlllIIlIIII[4 * llIllIlllIlIIll + IllIIIl]) for IllIIIl in lIlIlIllII(4))) for llIllIlllIlIIll in lIlIlIllII(15)]
globals()['lIllllII'] = llllIlIIIllll
del llllIlIIIllll

def llIIllIlIIII(llIIIlIl, IlllIlIlIIl):
    IIIlIlIIl = llIllllIII(llIIIlIl)
    llIllllIll = IlllIlIlIIl[0]
    IIIlIlIIl = [IIIlIlIIl[IIlllIIll] ^ llIllllIll[IIlllIIll] for IIlllIIll in lIlIlIllII(16)]
    lIIIlIIIIIlIl = 1
    while lIIIlIIIIIlIl < 15:
        IIIlIlIIl = [lIlIlIlIIIIIlllI[IIIlIIIIIIIIIIIl] for IIIlIIIIIIIIIIIl in IIIlIlIIl]
        IIIlIlIIl = [IIIlIlIIl[IIlllIIIllI + 4 * ((IIIlIlIlIIII + IIlllIIIllI) % 4)] for IIIlIlIlIIII in lIlIlIllII(4) for IIlllIIIllI in lIlIlIllII(4)]
        if lIIIlIIIIIlIl < 14:
            IIIlIIlIlIIlI = [0] * 16
            for IIIlIlIlIIII in lIlIlIllII(4):
                lIIIIIIllIlllll = IIIlIlIIl[4 * IIIlIlIlIIII:4 * IIIlIlIlIIII + 4]
                IIIlIIlIlIIlI[4 * IIIlIlIlIIII] = llIlllllll(lIIIIIIllIlllll[0]) ^ llIlllllll(lIIIIIIllIlllll[1]) ^ lIIIIIIllIlllll[1] ^ lIIIIIIllIlllll[2] ^ lIIIIIIllIlllll[3]
                IIIlIIlIlIIlI[4 * IIIlIlIlIIII + 1] = lIIIIIIllIlllll[0] ^ llIlllllll(lIIIIIIllIlllll[1]) ^ llIlllllll(lIIIIIIllIlllll[2]) ^ lIIIIIIllIlllll[2] ^ lIIIIIIllIlllll[3]
                IIIlIIlIlIIlI[4 * IIIlIlIlIIII + 2] = lIIIIIIllIlllll[0] ^ lIIIIIIllIlllll[1] ^ llIlllllll(lIIIIIIllIlllll[2]) ^ llIlllllll(lIIIIIIllIlllll[3]) ^ lIIIIIIllIlllll[3]
                IIIlIIlIlIIlI[4 * IIIlIlIlIIII + 3] = llIlllllll(lIIIIIIllIlllll[0]) ^ lIIIIIIllIlllll[0] ^ lIIIIIIllIlllll[1] ^ lIIIIIIllIlllll[2] ^ llIlllllll(lIIIIIIllIlllll[3])
            IIIlIlIIl = IIIlIIlIlIIlI
        IlllIIllll = IlllIlIlIIl[lIIIlIIIIIlIl]
        IIIlIlIIl = [IIIlIlIIl[IIlllIIll] ^ IlllIIllll[IIlllIIll] for IIlllIIll in lIlIlIllII(16)]
        lIIIlIIIIIlIl += 1
    return lIIllllIllIIIlIl(IIIlIlIIl)
globals()['lllIlll'] = llIIllIlIIII
del llIIllIlIIII

def llIllIIIIlllllIl(lIlIlIIIllIll, lIIlIllllIII, IIIlllI):
    llllIIIl = IIlIIIllll(lIIlIllllIII) % 16
    lIlllIlllll = lIIlIllllIII + b'\x00' * (16 - llllIIIl if llllIIIl else 0)
    IIllIIIlIl = IIlIIIllll(IIIlllI) % 16
    IlllIIlllIIIlIll = IIIlllI + b'\x00' * (16 - IIllIIIlIl if IIllIIIlIl else 0)
    IlllIIlI = lIlllIlllll + IlllIIlllIIIlIll + IIlIlllIIllI(IIlIIIllll(lIIlIllllIII) * 8, 8) + IIlIlllIIllI(IIlIIIllll(IIIlllI) * 8, 8)
    llIIllI = 0
    llIlIllIII = 0
    while llIlIllIII < IIlIIIllll(IlllIIlI):
        lIlIIllIlI = IIlIII(IlllIIlI[llIlIllIII:llIlIllIII + 16])
        lIIllIIlllIII = llIIllI ^ lIlIIllIlI
        IIIlIlIlIlI = 0
        IIlIlIIIIIII = lIIllIIlllIII
        llIlIllIIIIIIIII = 127
        while llIlIllIIIIIIIII >= 0:
            if lIlIlIIIllIll >> llIlIllIIIIIIIII & 1:
                IIIlIlIlIlI = IIIlIlIlIlI ^ IIlIlIIIIIII
            if IIlIlIIIIIII & 1:
                IIlIlIIIIIII = IIlIlIIIIIII >> 1 ^ 299076299051606071403356588563077529600
            else:
                IIlIlIIIIIII = IIlIlIIIIIII >> 1
            llIlIllIIIIIIIII -= 1
        llIIllI = IIIlIlIlIlI
        llIlIllIII += 16
    return IIlIlllIIllI(llIIllI, 16)
globals()['IlIIIlIIlllIIII'] = llIllIIIIlllllIl
del llIllIIIIlllllIl

def llIIIllIlIII(IIIIllIlllllI):
    llIIlll = IIIIllIlllllI[:12]
    IllIlIIlIIIllIl = IIlIII(IIIIllIlllllI[12:])
    return llIIlll + IIlIlllIIllI(IllIlIIlIIIllIl + 1 & 4294967295, 4)
globals()['lllIIII'] = llIIIllIlIII
del llIIIllIlIII

def lIlIllIIlIlIIl(llIIIII, IlIllIIIlIIllI, IllllIlI):
    IllIIl = llIllllIlllII()
    IIIIlIllIlI = IlIllIIIlIIllI
    IIIllIlIllI = 0
    while IIIllIlIllI < IIlIIIllll(IllllIlI):
        llllIIIIlIIIIIl = lllIlll(IIIIlIllIlI, llIIIII)
        IIlIIllIlIl = IllllIlI[IIIllIlIllI:IIIllIlIllI + 16]
        IllIIl.extend((IlllIllIIIIIll ^ lllllIIlIllIIl for IlllIllIIIIIll, lllllIIlIllIIl in IlIIllIllll(IIlIIllIlIl, llllIIIIlIIIIIl)))
        IIIIlIllIlI = lllIIII(IIIIlIllIlI)
        IIIllIlIllI += 16
    return lIIllllIllIIIlIl(IllIIl)
globals()['lIllIlllIII'] = lIlIllIIlIlIIl
del lIlIllIIlIlIIl

def llIlIlll(llIIIIllllllI, lIlIIIIIl, IIlllIllI, IIlllII=IIIlIIllIIlIIIl):
    IIIlIlIIlIIIlI = (llIIIIllllllI, lIlIIIIIl, IIlllIllI, IIlllII)
    if IIIlIlIIlIIIlI in IIlIIIIIIll:
        return llllIllllIl(lIIllllIllIIIlIl((IIlIllIlIlIllI ^ lIlIIIlllllII for IIlIllIlIlIllI, lIlIIIlllllII in IlIIllIllll(IIlIIIIIIll[IIIlIlIIlIIIlI], IllIllIIlIllIlIl(IIlIIIllll(IIlIIIIIIll[IIIlIlIIlIIIlI]))))))
    IIIIIll = IIlIIIlIIII(IIlllII + IIlllIllI + lIIllllIllIIIlIl(lIIIlIlIllIlII((IlllllI >> 40 & 255) * 4425 + -486497), lIIIlIlIllIlII((IlllllI >> 0 & 255) * 10531 + -1568924, IlllllI >> 48 & 255 ^ 85, IlllllI >> 24 & 255 ^ 2, IlllllI >> 16 & 255 ^ 95, IlllllI >> 0 & 255 ^ 27)))
    IIllIlIll = IIlIIIlIIII(IIlllII + IIlllIllI + lIIllllIllIIIlIl(lIIIlIlIllIlII((IlllllI >> 8 & 255) * 60669 + -6187990), lIIIlIlIllIlII((IlllllI >> 48 & 255) * 18680 + -2820485, (IlllllI >> 0 & 255) * 25669 + -3824487, (IlllllI >> 40 & 255) * 23536 + -2588752, (IlllllI >> 56 & 255) * 1309 + -152998, IlllllI >> 48 & 255 ^ 25)))[:12]
    lIllIIIlIlllIIII = lIllllII(IIIIIll)
    llIllIIII = IIlIII(lllIlll(b'\x00' * 16, lIllIIIlIlllIIII))
    IlIllIllIIlI = IIllIlIll + b'\x00\x00\x00\x01'
    IIllIII = IlIIIlIIlllIIII(llIllIIII, b'', llIIIIllllllI)
    lllIlIllIIIll = lIIllllIllIIIlIl((llllIl ^ lIlIIlIlIIlll for llllIl, lIlIIlIlIIlll in IlIIllIllll(IIllIII, lllIlll(IlIllIllIIlI, lIllIIIlIlllIIII))))
    if not lIlIIII(lllIlIllIIIll, lIlIIIIIl):
        raise IIIIIllIIlllIIl[lIIIlIlIllIlII(IlllllI >> 56 & 255 ^ 149, (IlllllI >> 24 & 255) * 55075 + -11565535, IlllllI >> 8 & 255 ^ 188, (IlllllI >> 24 & 255) * 60324 + -12667845, (IlllllI >> 16 & 255) * 22353 + -4380977, IlllllI >> 48 & 255 ^ 100, IlllllI >> 0 & 255 ^ 81, (IlllllI >> 0 & 255) * 57099 + -8507555, (IlllllI >> 16 & 255) * 56953 + -11162571, (IlllllI >> 24 & 255) * 37268 + -7826084)](lIIIlIlIllIlII((IlllllI >> 24 & 255) * 21877 + -4593923, (IlllllI >> 8 & 255) * 35161 + -3586179, IlllllI >> 24 & 255 ^ 55, (IlllllI >> 48 & 255) * 7822 + -1180967, IlllllI >> 16 & 255 ^ 53, IlllllI >> 8 & 255 ^ 147, (IlllllI >> 24 & 255) * 2252 + -472669, IlllllI >> 16 & 255 ^ 82, IlllllI >> 40 & 255 ^ 185, (IlllllI >> 32 & 255) * 331 + -83879, IlllllI >> 56 & 255 ^ 183, IlllllI >> 16 & 255 ^ 26, IlllllI >> 8 & 255 ^ 181, IlllllI >> 56 & 255 ^ 173, IlllllI >> 56 & 255 ^ 183, (IlllllI >> 16 & 255) * 38571 + -7559693, (IlllllI >> 32 & 255) * 46161 + -11724681, (IlllllI >> 0 & 255) * 3702 + -551383, (IlllllI >> 32 & 255) * 45196 + -11479590, (IlllllI >> 32 & 255) * 18697 + -4748815, IlllllI >> 0 & 255 ^ 76, IlllllI >> 0 & 255 ^ 77, (IlllllI >> 32 & 255) * 7530 + -1912470, (IlllllI >> 56 & 255) * 64552 + -7552390, IlllllI >> 8 & 255 ^ 177, IlllllI >> 8 & 255 ^ 183, (IlllllI >> 24 & 255) * 28521 + -5989260, IlllllI >> 32 & 255 ^ 37, IlllllI >> 8 & 255 ^ 185, (IlllllI >> 56 & 255) * 27006 + -3159505, IlllllI >> 24 & 255 ^ 9, (IlllllI >> 0 & 255) * 52024 + -7751361, (IlllllI >> 24 & 255) * 44330 + -9309106, (IlllllI >> 56 & 255) * 16417 + -1920576, (IlllllI >> 48 & 255) * 54103 + -8169331))
    lllIIIIl = lIllIlllIII(lIllIIIlIlllIIII, lllIIII(IlIllIllIIlI), llIIIIllllllI)
    IIIlIlIIlIll = llllIllllIl(lllIIIIl)
    IIlIIIIIIll[IIIlIlIIlIIIlI] = lIIllllIllIIIlIl((IIlIllIlIlIllI ^ lIlIIIlllllII for IIlIllIlIlIllI, lIlIIIlllllII in IlIIllIllll(lllIIIIl, IllIllIIlIllIlIl(IIlIIIllll(lllIIIIl)))))
    return IIIlIlIIlIll
globals()['IlllIll'] = llIlIlll
del llIlIlll
IIllll = ((IIIlIIllIIlIIIl[10] | IIIlIIllIIlIIIl[31]) - (IIIlIIllIIlIIIl[10] & IIIlIIllIIlIIIl[31])) * 6029 + 9164014
while IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'W6a\xad', b"\xc2&\xf5'")](IIIlIIllIIlIIIl[14] * 24630 - IIIlIIllIIlIIIl[10] * 39308 + 5030651):
    if IIllll + (IIIlIIllIIlIIIl[7] * 58474 + IIIlIIllIIlIIIl[1] * 54159 + -18374495) == (IIIlIIllIIlIIIl[23] * 710725 + -16971315 if IIIlIIllIIlIIIl[23] & 1 == 0 else IIIlIIllIIlIIIl[1] * 343690 + -512421):
        if IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'\xe1\xdd\xe3|', b'\xe7\xf0\xd6\xf7')](IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\x15\xf9\xec6\x94\x80\xdf', b'f\xd6\xe44')](IlllIllIllIlII, IlllIIlll()['IIlIlllI'](b'\xecp\x95\xe6', b'^\x10\x9ap'))) is not IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'6\xb4I\x9d', b'\x86I\x1c\xc0')](IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x1bM\xd7', b'u7\x0b\x85')]) or IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'\xb1\x99\x97\x8b', b'\xc2\xd8\xee\x88')](IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'\xa9N\xdb\x96_\xe11', b'\x8c\xe5\x87\xac')](IlllIllIllIlII, IlllIIlll()['IIlIlllI'](b'\x8a`0Y[\x98~', b'\x1b=h\x10'))) is not IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xf0_\xa0\xe8', b'\x84CYc')](IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x17\x93\xdd', b'\x83\xb6\x1fI')]) or IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x05\x84|j', b'\xbd\xceoq')](IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xdf\xa6\xc5/O \x80', b'\x8d\xd3\x92\xcf')](IlllIllIllIlII, IlllIIlll()['IIlIlllI'](b'r\x1b\xd8E\xf8\xd4\xcb\x88zt', b'\xa8\xd5\xfcX'))) is not IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'L\xe2\x85@', b'\n*^\xee')](IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x00de', b'*\xa0\xef\x18')]):
            IlllIllIllIlII = ((IIIlIIllIIlIIIl[19] | IIIlIIllIIlIIIl[15]) - (IIIlIIllIIlIIIl[19] & IIIlIIllIIlIIIl[15])) * 5967 + -739908
        IIllll = IIllll ^ ((IIIlIIllIIlIIIl[16] ^ IIIlIIllIIlIIIl[1]) + (IIIlIIllIIlIIIl[16] & IIIlIIllIIlIIIl[1]) * 2) * 39148 + -8513269
        continue
    elif IIllll + (IIIlIIllIIlIIIl[2] * 817466 + -174021612) == ((IIIlIIllIIlIIIl[26] | IIIlIIllIIlIIIl[0]) - (IIIlIIllIIlIIIl[26] & IIIlIIllIIlIIIl[0])) * 64696 + -10681914:
        IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'$g\xeb%w\xa2\x9a', b'S6\x18K')](IlllIllIllIlII, IlllIIlll()['IIlIlllI'](b'\xee7\x85j', b'\x15\xd5)\xed'))(llllIlI)
        break
    elif IIllll + (IIIlIIllIIlIIIl[24] * 631623 + -29587635) == IIIlIIllIIlIIIl[21] * 26532 - IIIlIIllIIlIIIl[15] * 16680 + 4870701:
        IIlllIllIIllIIll = IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xa1\xbb\x07\xe3q\xe7@', b'\xbf6#X')](IlllIIlll()['lIlllIllIIIlIl'](b'g6\x05\xdb\xde\xe9\\\xd7\x96\xa1\xf7\xc3b\xa4G\x183\xdf\xacj\x0fAufv+\x8e\xb7"o\x8dspQo6Ez\x1d\xba\x83\xfdsc\xde\x840\x9bHc\xd3', b'\xd9\xf0\xc7\x1f'), IlllIIlll()['IIlIlllI'](b'\x1f\xc9\x17\xf2\x8e?', b'Q+\x13L'))(IlllIIlll()['lIlIIll'](b'\x0f6|4nY', b'D\xb0\x88$'))
        IIllll = IIllll ^ ((IIIlIIllIIlIIIl[24] ^ IIIlIIllIIlIIIl[21]) + (IIIlIIllIIlIIIl[24] & IIIlIIllIIlIIIl[21]) * 2 ^ IIIlIIllIIlIIIl[19]) * 22711 + 2883138
        continue
    elif IIllll + (IIIlIIllIIlIIIl[4] * 1048464 + -155074026 if IIIlIIllIIlIIIl[4] & 1 == 0 else IIIlIIllIIlIIIl[11] * 297465 + -1022118) == ((IIIlIIllIIlIIIl[21] | IIIlIIllIIlIIIl[15]) - (IIIlIIllIIlIIIl[21] & IIIlIIllIIlIIIl[15])) * 16202 + 4224267:

        def lIIlIllllIlI(IllIIlI, lIlIIlllIIII):
            IIIIIIIIIIlIlll = IIlIIIlIIII(IIIlIIllIIlIIIl + IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\xe0M6H\t\xa2\xc7', b'="6\xed')](IIIlIIllIIlIIIl[7] ** 2 * 3522 + IIIlIIllIIlIIIl[7] * 24001 + 217174652485976671329712616497858364796, IlllIIlll()['IIlIlllI'](b'\xa4H\x8b\xd6\xae\xaa\xf8\xa8', b'\xa2\xd3\xf6\x1a'))((IIIlIIllIIlIIIl[11] ^ IIIlIIllIIlIIIl[21]) * 214788 + -40594916, IlllIIlll()['IIlIlllI'](b'\xbf\xb4\x06', b'\xa0\xe8\x9f\x01')))
            IIlllIIl = ((IIIIIIIIIIlIlll[17] | IIIIIIIIIIlIlll[1]) - (IIIIIIIIIIlIlll[17] & IIIIIIIIIIlIlll[1])) * 10084 + 9773306
            while IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xf99\xdf\xd0', b'\x019\xff\x89', IIIIIIIIIIlIlll)](IIIIIIIIIIlIlll[2] + IIIIIIIIIIlIlll[7] + -359):
                if IIlllIIl in (((IIIIIIIIIIlIlll[27] >> 0 & 1) << 14) + ((IIIIIIIIIIlIlll[25] >> 3 & 1) << 1) + 1501276,):
                    IIlllIIl = IIlllIIl ^ ((IIIIIIIIIIlIlll[14] ^ IIIIIIIIIIlIlll[0]) + (IIIIIIIIIIlIlll[14] & IIIIIIIIIIlIlll[0]) * 2) * 42976 + -9054251
                    continue
                if IIlllIIl in (IIIIIIIIIIlIlll[0] * 22440 - IIIIIIIIIIlIlll[11] * 51437 + 10305789,):
                    IIlllIIl = IIlllIIl ^ (IIIIIIIIIIlIlll[9] * 384661 + -22133946 if IIIIIIIIIIlIlll[9] & 1 == 0 else IIIIIIIIIIlIlll[14] * 224866 + -146326)
                    continue
                if IIlllIIl in (IIIIIIIIIIlIlll[0] * 58529 - IIIIIIIIIIlIlll[13] * 51608 + 8394035,):
                    IlIlllIlIll = ((IIIIIIIIIIlIlll[14] ^ IIIIIIIIIIlIlll[25]) + (IIIIIIIIIIlIlll[14] & IIIIIIIIIIlIlll[25]) * 2 ^ IIIIIIIIIIlIlll[13]) * 16072 + -4885888
                    IIlllIIl = IIlllIIl ^ (IIIIIIIIIIlIlll[19] << 15 ^ IIIIIIIIIIlIlll[4] ^ 3898055)
                    continue
                if IIlllIIl in (IIIIIIIIIIlIlll[0] ** 2 * 236 + IIIIIIIIIIlIlll[0] * 30435 + 3431591,):
                    IllIIIIIlII = IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xd4<\x0b\x8cf\x9f\x9bm"', b'\xf9\xdc\xee\xe7', IIIIIIIIIIlIlll)]()
                    IIlllIIl = IIlllIIl ^ (IIIIIIIIIIlIlll[2] << 7 ^ IIIIIIIIIIlIlll[14] ^ 16098803)
                    continue
                if IIlllIIl in (IIIIIIIIIIlIlll[24] * 343213 + 170989,):
                    IIlllIIl = IIlllIIl ^ IIIIIIIIIIlIlll[13] * 4662 + IIIIIIIIIIlIlll[22] * 52968 + -4176962
                    continue
                if IIlllIIl in (IIIIIIIIIIlIlll[12] * 12937 - IIIIIIIIIIlIlll[3] * 58796 + 11881845,):
                    return IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b"'Y2\xbd9", b'J\xd0\x0fI', IIIIIIIIIIlIlll)](IllIIIIIlII[:IllIIlI])
                    break
                if IIlllIIl in (((IIIIIIIIIIlIlll[5] ^ IIIIIIIIIIlIlll[25]) + (IIIIIIIIIIlIlll[5] & IIIIIIIIIIlIlll[25]) * 2) * 16534 + -1346473,):
                    while IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\xef\x00\xcc', b'\x95{\xd42', IIIIIIIIIIlIlll)](IllIIIIIlII) < IllIIlI:
                        IllIIIIIlII += IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x81X\xeb\x12\xc0x!', b'\x9f<yf', IIIIIIIIIIlIlll)](IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\xf0\x03\x12\xa4NoP', b'!\xf4\xca[', IIIIIIIIIIlIlll)](IlIllIIIlIIIIII, IlllIIlll()['lIlllIllIIIlIl'](b'\xb1\xf5\x7f/\x9f/', b'\x8e\xbfX\xf9', IIIIIIIIIIlIlll))(lIlIIlllIIII + IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'{ \xeb\xc3\x11;\x13', b'\x90\xf7\x7f:', IIIIIIIIIIlIlll)](IlIlllIlIll, IlllIIlll()['lIlllIllIIIlIl'](b'\xf4\xd2\xb7:\xdc\r\x95\x9c', b's%\xb6R', IIIIIIIIIIlIlll))(IIIIIIIIIIlIlll[28] * 1391 + IIIIIIIIIIlIlll[6] * 6613 + -477746, IlllIIlll()['lIlllIllIIIlIl'](b'\xec)\x8a', b'+R\xcaH', IIIIIIIIIIlIlll))), IlllIIlll()['IIlIlllI'](b'\xf0\x89]+b\x13', b'gm0e', IIIIIIIIIIlIlll))()
                        IlIlllIlIll += IIIIIIIIIIlIlll[3] ** 2 * 733 + IIIIIIIIIIlIlll[3] * 33507 + -9286755
                    IIlllIIl = IIlllIIl ^ (IIIIIIIIIIlIlll[26] ^ IIIIIIIIIIlIlll[13]) * 73617 + 449516
                    continue
        IIllll = IIllll ^ IIIlIIllIIlIIIl[16] + IIIlIIllIIlIIIl[18] + 3797086
        continue
    elif IIllll + (IIIlIIllIIlIIIl[23] ** 2 * 3862 + IIIlIIllIIlIIIl[23] * 10152 + -4710994) == (IIIlIIllIIlIIIl[26] * 335649 + -63708689 if IIIlIIllIIlIIIl[26] & 1 == 1 else IIIlIIllIIlIIIl[10] * 464539 + 828532):
        lIIIIIIIII = IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xc5\x10\xf0\xba\n\xdc\x00b\x98a', b"S' -")](IlllIIlll()['lIlllIllIIIlIl'](b'\xa1\xd0\x02', b'\xe7\x8d\xf0d'))
        IIllll = IIllll ^ IIIlIIllIIlIIIl[9] * 1015715 + -147468072
        continue
    elif IIllll + (IIIlIIllIIlIIIl[6] * 7140 - IIIlIIllIIlIIIl[1] * 43150 + 9149576) == IIIlIIllIIlIIIl[0] * 882464 + -86051707:
        IlllIllIllIlII = __import__(IlllIIlll()['lIlllIllIIIlIl'](b'.\xeb\x8a\xd6\xc2\x04\xb5\x00', b'c\xe4\xb7\x04'))
        IIllll = IIllll ^ (IIIlIIllIIlIIIl[21] * 642276 + -5853598 if IIIlIIllIIlIIIl[21] & 1 == 1 else IIIlIIllIIlIIIl[31] * 38974 + -768384)
        continue
    elif IIllll + (IIIlIIllIIlIIIl[21] << 12 ^ IIIlIIllIIlIIIl[18] ^ 78138) == ((IIIlIIllIIlIIIl[29] ^ IIIlIIllIIlIIIl[30]) + (IIIlIIllIIlIIIl[29] & IIIlIIllIIlIIIl[30]) * 2) * 49323 + -15776521:
        IIllIlIlIIl = '!uVlT4ENbq=OohfY1EgtQmUlJxyFBL{{0~Zxeiq1eB;OJ(?yI7jWe`vz8*B70Az0cY0+a^TP7hQtx11^h|Wdnd#_}aQ6n73UZk<i>0I_Cn#Qi5!$Zql^hJ5nhT#<AdIN$^t$}@+onjuK3zbC)>bYGRamn8IBf=p}E!G1H(xt<skoh)aLJL_}BLybBx(-Kos}s=1>ZLU6PvzX=z)c;j7XG+^h=N8qIlZI8weOubK>WM7Wfe$6Yvld>HU_YAOSH`dx-braOTxgL6|gtu5!nuFVP3rq$h0-%fUUw-c*$?SiVJiU8;Bn7TvJWSM$BE$nK(*^Q$}9D=dEvGpKGyX4S}+kt<waup{Ij{A}Obu0#_>I$Cs=yKJ)ZBO|4^-Zi@niri$`Q>@Y%OXaio~9AzwiOZDj{4t7*Y8X`g|ZvjfTvHh)~V6VCsLo9ZMb1Ei+m5@Y6gMRPX=;PA!P{Bp_dGldAy}vNo;8@t3_W>?j1Q&_{*K}Jv@G9A?V{SNz#22$Bv;n<*_;h#v-@x_-&sXdCwc@M*W2j*)X$;BQ&HFXhW=~B0qZL&iy6*%U-{dz4LJ5^&$6XCpRwrw|^A0B^YG?7hL#Z*J5lv<v49TS5nJccsb_U0J1v-|8jf)m5OVIGS0LXlEAYjIR11elm&3maB)FnzVTh%iEAWYG@)xp6MSo8W=GC?!wooOW9kGSnztTj67%rgRZ@nhUQm1W$|v3NlNrd4}*)9dwS4*nbTZw~)>%0)NVNh1Z23cx~%&tBOZ*%3>{IH*N%cFpZ3*kzN&*)d!u0s?-FiNx2|@^ZExyWSnkmB%WX8NnfK?uOcy_zikS7a<m)ENs+_HgS%UFP&dJFNNY;l~0pC#MuJ#{tpsNgE53pjqg2}IM7{##CtomuU@nqaBX%87l${gK3R2R37(n>MJq5M-N=RSbdJz7fi%EklCSQp%It4ZuD@-yO=5!9<xKtT#b>AmtogjuQ(`fGtlp}$Nc%|En54I>O<-yW>p`C`38{1;UiHJu<f|1Mi2N9Z0S-7|yM(UbawwX#fX{3L42}(2nktW9)Ez5mw;x~)-wAF{!c3S&781=_T~%CY=P7jk4N#y?Dn3-o@}4YIVpGwX0QU&9VVvY1_OV4Sp-osveUw;BE{dJ*?AvL5U0@xxh?B<e;ZDkW^Q-=M5?h1km}w%8<-uNZa{`jWocD<1t2Akt5<g#K1X?6oz)yTFIww+yWTHaM^X>v~Y_Gr`YjclD#N1?!fD)@AeU#Zd(QWn%r0SU014ZS64Rc(zz3{-dz9rYMbTx(S9lV45i&+^HTpqEt)?qTH-h9gAhplHfO8c`J>48l7H(ESDB+Er6lD}eRZtMVL*VlQ2L^l`Cv-cPEY0OI{RLqz#&fEa7|7e3XIN|y(>C9|%rsghQd~-2@HkzZE>MpQJ*Snl8czPI)3-A56S|nRx?@H4s$w9R*-7$TuOm0<I)njA9R<HIhi?mw3)@ug)Kc(;O9pO9<v&Yxyf<fYosn<S6JAKZ=5m_)1Cpu1RRu`TSYeqA^rhYL9-N)J3IJ|XS(EV0Y$#0R-wl+^<4czY+Ki&d#hAkA(z?f2kKawVK$va1V&auN*4i$$RFkJ-zB%}dU3mEHOmM=ezG&fQ=TNW8Sxkrga-^uQ?Xhtaw)8d9_!=+VeT46;DzKro#vhsQVt!-$ykSAx3AUYN(M$66gCtuaB59t2mw;aJ`lt%yd>V1NnjJfPWtXI{~+3iJ?LRHYyYAVlofy*%{-c_35*}k0EFpO0W75n5NX0YWC7lD60Q#XdN@PjWp=6_${+_?0?9tdrgusWaZ*o@rBH#Br1j8qwB9&oJQR-ziH13)W)OQLe}^8rUM7pQAa;yI`o%~#L;tTJuYXu1nutxRo<1jsneBWc(5a0WB`==R{SdDwmEYzllK`{4QwL$qt~*}VG!Lf{|ho9L)xy{@`W3@=GDa-b=e;(L_TKF?q{>(wErx;TrW+9tWyLS~Q)OS#~BYG}wop&`I%8HwKeax_Sl`93JAXEN(S-GqpQS-Z6W3gfv4ad8sC6S^ADdRZjL(1@?U_sAJPr9?(Ub(PNLfUiTN4*P&quuro31X$^pL}#)mvjdTcPV1c!sS#U&L)Hz!*`9yrAoMt6;0KK`SmKO)`Alp0Av^p{yHrPhc7*RrHRjX<YxITYL0P<)&8TxM4#fgeQUOIhU4ve72yycJH||ZFw9Mt2t+<5b7ebxKp?kw9SU0i%sn5hzPqSr4Jb4W%M6HtH6J(uI{LMC$LrQ?d{FRd99Ln1nk<bd3=F`){(VR~VAxR?DhK;d4$jmZx02oNc*ADaY-*<PO(XG=_Nu@uIYamr<5|Y0`)ho(DsE!RLK%XMg*#(T+Cr0t!o>$|QJ{gave~nAf!johUxtIcbOE5-ko%*o2?YnAXb&sGVa1)(~QM&=$tfA*U@lGyW!bgH{cyBp#)><53`iE4MGN|^>#6mbksH%NlI0sj!`ZaWOX1y3l*-mh*_!}(9B@+0HXYL-D)15aIvOu`IMpJJT2#<5Ri68-A)+F7{hA6bHwE`sTj9>#FI^-{#RblIDXqo0^4oq8i2%mi#nzhCilGg?5*6?xk2u@1@w!0NuOVP-x?TcC3+8&hP(Zff^75$G@fSWUF01Y*7XU~{o5*+v5((eh_Gko1|<*^;4SDh;0V%4ZU5Vjtffudumm(aHtUQ_94a)U**<|=PO!2-I(%uTs(oE==p+FQQ6*_4J;cwjiTX;nLC8uP8Ud%3xQ(aN8yCM06?L`V|I0B7MzMc^-<SsHV!6ECl{(bUxfLZR93``ttM-@@Q}4Vd`{fy5Qtc6GAlE_zmA!;&@^b1{RY&C|2`*MS0mpWf#(xbU}XY@K2sct|K!4mA%oq1ijp`~kE{Q;c)-@B!^~hK6!#!bi%+&J+KH0#K%J+13e;E5D=twF{{9USU*7#uLMxK`GG~fa{D8BTvj{7B3_`QKTBbmJ0xPkjW43$BFsLRmOSh4{45aR7lGyc<hKT`Ub_Sk}hzl)i$<cvYcEz`NKDt```bJ>xjiYj_0J4ry)qgn8EGuKcU3n6jj?$@&C_)@+d~bjPTZV4U(9qFWEDw_L*N}R<K9BN88!z)^EQv10}iS7*9Pp^ae5sDCDS{q&1Ll+>6JX>dRuJI7)m5uNv0E2YbO43}QzLZfTd8M$X7#04Tn=uRK}}Ze<BGr;gkH{%c0eY@drT<<&%jTweN1ut&QwyMT1X&;g#;P%TO=E_v%LT{`NOt;$AR^>Tx}KOtV<Y^#dNKC0#r_lRZK^S)23;%xretTWyDv8=i=t_bk2oa8T1t8rAH$PSv$9Vous|2+A~TVp9h94_9&wKYwO^ZT3vypNEPq1+%XEaBp|qEH!t%jAE&><TDKmrD`YI!6+%n?Hn#NXj{*+%m|Oi0f+KRZ!}Yo&5Ex4(7j;OAN^CeWr{eqx|<~>NJ@dopi5#-H)a}RuEY~R>0l1^buHp>M~2|B{|CYRp9DKx}+;0%`3N6!uF&dFLz%Q@iqe;9i`F7WjF@oAAB4-M+<{K6o`iJuAtmy0`6}t6CfdzxBh?;AjJ{nS4`8E;Jm4`;V`k|qYXJRMq9Hbr#1Mv?lhbKiMoICmzjh_r!FM@vH5IrXck&ApeUv?D0b-*#je|$*;MkeDF3F*`Wy*D@JGCb<v9<F*|@8#<<%k>%>$GYwCJthz#)}9_%95W@z7s3SW#^spQsbcFC0#bUbrlbmFH5&Ru*LpHOa%0E4wrL>iv#ZqHBWRkB^lsOC#)l`}`dU#PEF;Cb2u&FK_qB#Yi6GrD8d?Y!VownC=^-Mt3wa1szq?Y7fiA%Yh<y8Tky9U#md+_$d}%+IUYV+(}s<?5RT3w2K1OG)J5nfoAS$^zd2d-PB01p(CR0IVfHxkE%}AubvZD^hA4C+OtwIn_7rvH%&s7|2BPz&#64yXwIj+fbVp@n+A|>aJ(tk@@Q;enuu#Ev`?Z`9ndaKgTqk&E_dDrd#R3l)+`B^Lw_LidbKo)+n67in1uor0PF>Ko*ZGnExct_#ftfDQEnron6<zN5KkI$e0Tvu#8kgb)Vv<^gwI6)mj*d_jC2kGwRhP*K7c9tEg&{jQ+a?O3=7OuMu1bwM|-wbxOfJi78{PGD~C53B1~k&KL-L<>>aUz05D%0+7#|lBE?{{L??imxuZh$s1y}Ii`fc=|4IKSdXH8f))F)|=;hSvTID8Pe+O^0D%PekDr1mkk!hE^VkjeXjEe5{_lZ%GySY|yA(~{mC&1ML;9K~QAxbVMsX4kxwAlebAk;LFgIIN;^3z=IdooECL_&sC4OceI==*fS$vgShoq1hLjPFHhj)ylVd>?IbTqE>{mntzZ2yZ7H0Q&qzMB)N+3D?)J(b85DKhIUQ1ZBw>W*13*bRj_0(-#ik-V1F%-Cq|sj1$Z8#!v%f&`R1G=dj_F)Tg3~xH)q>Hub%<-fI??e!Im8C4w|f+^WPr*_IR<>n6Ob$VaVdNF)4HW`HdT+H_4@p_B<>AlJ|HP>8<l#n>5rET^5uV)jbJUZ^z_SF9{u_%Ww?Icc~<N{9%GYLi}@wopH0ERz@0CEvGBS+eRudPF2RnxVPF%9*6Zm56Cjgcz`7R8*J#F|tYnZzuRVJvo<&P)QC}|J}IYtQ}$iJOW4M{VM?95=tvf03*6m#@|N1`U6H+`NCddb_E>H6XQY-N_p(ZMR+!A$e!xU^st!b#7VUxIp^bYqQ@gf3QJuve3Pux?(c6Chc{CY!T&zBQU*LDGNhOx3pET+TWe!~YE~Z0c*K$BY>$HV`%XcY)M#-!r+j+$K~agYu>$GQs<J=H6l8%h>(uTbxkn(_i#=-ne{s}B2OCp~>7p39o4~HH{-NjRb#K%7TO|01m)24*rAp(nZY%r&5Q^a0{qv9waTI|Y&gl7KM;R{Vnm;~suJr^>+(Q<f^r$tgY8_u@P?c8Pl$ngx%~(<9yu0KoLCgAw|FlYja|-~l>>j9NYM*FmDWZ!mvUB+tM?h^;tBww>bDiS*V+`DB*$WuO(fX<TO#2p_MVh-+9wSooLoYZ9z%$@LYLLG*ogXPbBGrU}Y>?F5e@TK*E~6lGFez~#scAH>b@j@2ve`q7kq1OJtUF;T!-&t_Zqe)=tJVRq&sM;Bqc}0PYs<HpltwhVo^vb(<7hz(b8{cKCnhk1oD0pUUA&8$ZxECKoFfn2F6LP!=Kc_RobW!NcSCf?iGM#|;?nKFi8<wwW73I7h_=6|zRXF;ck@-mwP0mkLMeVt!~ODinJD_=wBY~P8$0aW>Qsk6zrGP&Ry<8W018(gB7n(CU(Q8(?_8kNHe=|t6~fcgB0~%&ywl`;%tkY;)zJ41_#`oVI4^Yu8HcCtBPhh&POH2gj#MpT-bZ!m*?q_dAAXBeo~jw`>$J7{nvWl!c^63{PDn<o+W(N>=R1ciBtAz`s1fkNa0Pysa3_BJ?Gl7GqlUs_j2@p2KFNVjfJ*VwjoMGuW(6-drBz$x=Y(B`NqIK6p`?mr<fP4ld;U)!o2|U=a!9~6f4-sf(@heQ42>oy%Z8x^l!d@k>Z(W+RKc{9-c-at<c=6KaD2vXDkWa*8JhzPXEqzgyNX;#94d@VS8B*FCql(^f$$Zx)8Mvl*e0yi{1L=o5fesKSN|F{PsL+)m0)U>_`mGP0@_z@hek61o^}Xp;CODABF-J2NxJaEpmpl5e)tpCFD6#I)6d^ZJzuF=!nF#3g6RGE%R3{Y@XZDq+IFa%q@Hqu?SGtmNo`H2*0(N?`MgU0uP`FG^=3tc&|3dfDtd@bl;{LrLEJO7qj*`<RCG>ixIfO^ltQkH{$pvB4dv|AGb-g~oNZI;%Ix$`^bObPFL7!wMpvw^E-76qMNz)1{>MHH6h`-(KJ3#02v`1GVw)8%)WBCcol?I)^eBbHOW<--G-P_Kow{Q!P1($4S3&LIX(OGCWt1A~uJKl7{rl^_K82>(<`ub#LgB=J;-#i|Y39K<ZvlLLxY-zeNrry(3)@s-wTUqLMxT=QY6K@^T8DAX|7ZFkvgGXI6{^rt2paKqgJ_LtwC$ZZsD&ONRIwb?zi%T0#D1*we8E&Q@JY}?&++!a_}^`8Xz7<T&gJu&c<}ul116-AB`(<G6lx(Wjy#(@6TXlkKI!ey5m@oN6BdAGE3J2$UyEIG-aI7Lvk`^cwjiTs23s5^JhOan#7ocvCT!+bZ96u!iiW0S)p|r}h0K8Vw~fYv6XbweSeVs>RI-Fu;&$t?D%85>qm-9{2x)rkd^d3BgaGgd@r>_Gv-5Bf`Rp-;grq4QS!}1cDqxWHG`L#7?(><$j@+~{3-Aq==As(7;p(9>UnWTKdvaX7m^lPk>Z0GJ0H$}5AzRS{f-?Y7>6&XPQ@Bg*lFl+P`LH~vnV#^a$~=+9^<3PK{FGRkU4DmPPjGgm?1b*bxehvl4f4Qa^8T9hLUD`zP8miJc);Vs2JK(*XU1V$YeI@Je12Mi(a`Ul8Ug;~`Z^acRlL%ejUd5X1C|B^1qn~~L<;OupiBvdy4+N6l=WuUed$QgQfkpGQ-z~F+~1%$U%T*p$RzsOM#4_Z>aIV(I%3G@ATP~`GxkyLN-!=s7!5AgEYBrEi@{vQ@5d!twB!!P)r>CytjGkZmuj*ORI4rPM0aBw9!ru35IDy@*&ar-Jr-+98qT*Sw4w4sKR$4}5Qz>-D2#j*oisczB)7k;Zl4pmAKNR~$4>i6-gN(dMdnL$jj#7@v1!5rty$vM_v@nW6WLB+tH3e~3<gT>lZ`eli3HZd@~oP?A3k|Y16=wfljjp!_qIb6u(1<p(3;er^N{x^8XL}`iY3h;`a5DnxQwbG1)Hp)gwOA?za7y=&pzBhCj>k(XfZWT{$9O_(y;%^qrk2>Y<`1(Skbr-L`Z=Hj%8b?dv5LKj_$0Fs;Fz$dXFNuX^#BP)Hg``H1KSR7AF)TiJeNjODvV71{CHEDdJ~0+Ha+GP|<Ou9UwvD)jw@j+6GvY(o!ON1TUj{OHXy0DZl|fDZz#jYe*%jDLRQMsbd?4m6y~Z>6r+(i^(K~=ftR^DKYmNO*VspjZi^4CTm*yhe6c+M3|2jL&J#U+&L%vO4l0*cKKgL-X$Qe43#S7RDzd?D><t+E^wgPqyDH51ZQKGWQ*}C*fusEuix{H(SDb4qPVwhYH?DG<8TvbfU@d`Ors9px!+^&mUoO6(^jdJyf!gHbnylu`I+>h!GTw>+|N1-#8~$&$j}bST9K^PkKKG46O9D4XVH-nd|E$>SjyppbZ<d76Xkc@*?s4)WU-how)S7<p_SbyKm`;U-*-r@bafN=1)g;29Z51!Dz$0Rimkf&OOsEi;9)J#*c(GDKy3cWiOmF&oX!1mQcNi-j8(&L$tcnDOQ-^B;WbraK1^OyKw*m3dC?~E9MJH(>s8i2Bjd#cs*qEDsl`)`*IMcc9FK|)G~c0v4whSraW^S4lUC%{)JakVvYW4zXW*MSE_IcjWa$4|q=IBV9t>4yDG6Pjx3zrdW1#6VJl8p8J_OB-@hJ}bNsQ%RCuUuv#$LGW-!Z*UimnG4IjB}#O&}~|4f+JSmwpzD25*wx%DM9ft$on{d~Jr#6zb($c&odbrjiZFj@wb~_z4SSqm_N8(`#XWT3<yL|7M-x{^)&fPdwCy457eUJH0NZ-Oy>LfWJzYazxNqDevWnHMXgeD884%MMQzQkqn9<DiYQL@2c5}3=$i=_rH5Kl8FgFn)eYgP%F#(1L#{t_Lr!s2w7?nHo#N9<eU5giniBen4vP1?>3RqBu5~?Kke!z`4aR!mIWw{KR52A!yRPl0|5>(i%%2wb=|}E+Xeg`>%S1`AZsVbm7XkXvw<?A;l*59LBm8J+uP`eKTRo~itAd>XF79O(X(X)5dtx>5I2i^>uFImdWR7%>#b{YlTTP$d`m+Lj3*$Bk8U=^)Yu349h)v2GMkR6*@^(nVtJkJ<5EIfcj!YPG{k)A-N`}`e&b(QzWW}i0MMN{j*J+}CXay<0eSgOZFkm=X|bje?r*MpAcDm*wmh<sB)YIp{@aZzDI#Jcrul6sydEmaZY5+F_9kWPl9fcPDXbbG2T*2keVC2#uvp&zos0OZlL~h6!Rdu>tW0sKLAx)VpyEfXhU``#!<;qB$6c3Qs44G79>QTy9y`dtjITTpu=e6fvNmBuKn%9xgkDq3Q^Nf0=1g<h00jiUvv|tDQ_?qA0@uX0xEY)@hVnIVw57sND^u?M78bwiDx+BgGP~6_WePReVk}Teww9DH2yR<fioAK7;8h*rRGOOsr3m=O(AmMV;$tP_GpxE-rwGd}Gm<t}0m<L=C-qz!6V&1<zCY}&r#aw~le<I3&Kwn_J)>(4uHMdH{{6=i!YzbG?gX2C%q&HrjXg7tWM)nIdl^*&;D_!MIQ}tp*R->rt4iLRS}kIGmA_0f@G}eppPsgJs%7%qAFN_oGh8^61z*8&g^~t)s~>rYQAXG%1BkpH<J=EXtsp?~ON9-d3u1vO%&>CD27R661ll^|7+fncBtAzr`0*&jq-%;P)tFbjabYX(;;K9R(SD-Fn+|UG!8wo}7nQzk(TU2j(QT+GJGkI|XJa0O-Wvj$h|ps)$G#J%KGQ%`#(~$Ip|~wF&|RWr|6s|1WkByy_bjq0<b_Qd5n|=qI7l}v=Zi2Cm<jM|C>kU-6zSnKdK&;@!@ZI<X}^*vuVo*Nzw?(HyyY)?%2EGvqj3y!YcXF|3dW5oL;O<%34YTay#!6o3w?DiFtBOF-K7ZWT{=I_gGfy7?_a_Ca%PWnks)I(!+mgt?pX$PphwDoNmCeewlsc+vQSft&fU|LdE}8n>Rg@PmdlmteT$JsR+&2bXC91A^3Qw~>pxR;#Q_m#kg;sOi4t#KrDpw;5S4cgAUE=uS3=fs-^A*9Z$dyZ9nWlzCl3Txr;U78(I?l+eYgWcV+ekKx<Z#EEO&oPQ-L6o>v+k#_IrQf;dH|DQYSa+-9L!4*$B~VaD4LvRRdz@h;^y7_s)?V-~BvDfmz|STU`jFE8({hphU+z5aqt21!w=AjcpC0uyhjoz>gA#`c7)N7jPA=M(Z43y0~EDtB3)IN|7@U@7)UGKwR?Wx7z}8rPHWvd_=A)A6!5xe2^5CDZmRpGQI0adSQxmn~9JlBCioA4J?N%dN}_4jYmS2Z-w0*nm+dl;G)NqIT-!ID3bgM)>4JDt!1gncl!PsGrdP^`wG566N3r3+jUAN!}mnQVgn;1()5y3hMd+m0Fw?<?;`JfvR-caw~QZr+uBo6vx0VlQ}D@=p63)!RO`Z#Y6wNenyPL)C~z+@%m@2>miNPf({+c|d2%-OeT|cg7Ya7?kxCpOu_7->3Cwph_vmGk>*CfrjMDU$41+jkk>^jSve&nWC1kQfq9&jWz4iAfe3;)CLVFHRaqELHuUq_)0l?<h3Mv2&OV%4}xB<B@(H5e(JxLX7p(uw{!_T<=w<41VBeWFI=UsD#ZO^?9+q3?8t4lH@x*Yl{$yvt;{|Ra#OfWNlN6aJplcexd-byjVkakO#(G97u70hL;xcDvsf=e{0nFF*?p<jI)(YC#NK&AlDq*4vF>FJxLek_X#QN@zZ%sX)~p9zucQ5%4d#s9PMs&>4eubf-dXRsK9|3EtrLQ@ni%t?bLS48S7TnL{Lh6tM=>|5^|Q{MV4>=f^q>C4@70N@=E6mE~-)~{&N5UY74N{zLz*mi<K<Cl@JJk2jpZRk!cm|6FOz@Et70t|yR|MzlSc;g<*0+_XpQi(FJ$k2Zq58Ho*BC!NzoAyTvmES(6ygOgTthddI?IQyqXG(dAn!%`5o9YhP-=#%N-#5U)Jq1(^5~SY{&X5Om{b|dh*pVayAE$s84**2)21B0+sBcPDnM}cI^KaLO>AN8+i8P-*q~@)-<{;LtZmJ!<3|^+ZjL^Sr8B_jvVa&#(M6SURp>m9vc<{9lNXbp(JJ3Dh+@D3{LjZvxaX{3&TVU8UM^%Sr>pz^7lHON^(nReplNfXukzG&vTFh$F_y6!5$oMl}Q*nNvA-L{tkef@u?s{4W<FTDfTp?<6tHh5GJf7Ni^!AnO1t#1%vA5G2Jgkr8#Ym1b9MI^6%elP{kj&n8M*Z!=jU`PYDv6PUZsm~Rwi6C?{@*l!<303+Pnan4=)nAbq=A=)(%j<IK*jR(1o7~fe~$mmtIHd}TkFtXu`e&xiu7OAloI0im_*J*EQ{eXFQOMW%u8g{b&e=DCGyJ;H+&!#ndF?Qa8H&R+GS~S=HXy}5Ds2-radSz1lF^mheUJ8bh}D>J^Mmz+hU8dY<6_)Y=e0?NlBUXja`zy_8Jgko3+gaCyHc)W7EMV>Es=+41UzIFHe|u3x=+Fx6a+mdK=lRf6jec1v<kz9kNq_Il7*vjR-Ki#t7a-49wLzR-{h|xGK=1Q``QZh^(i;jbe6TIClDSie~Q`uo|6`tqL*)Ba$HXTodFVD<$tFL{_T-L~~G(z3)v}le`{fnad?z=Zwg`nytieb<fcFC&=CF%=ZdoR5Mk#S$0u(qy`Ou!sc>}3Cz(+xq8w4X1-bEqxM6o@?nw?|FsoeEzCo#Uic&CJBN9;OFOh*d(x~~j=_AR(5Nu&q82`-wy!gv*wAki8Z=w#)OxG?tpa5H8#l-o>P%C;e9TZZVCd~J{CFJC(&@43{dgM*2-)aFto{$}!Ll?rFVB~^{-<%f*;{ou!&XD&i;XS!h~UN&i#P`~gdjWh(#R#|hDR2#<>;DUoC(2JzDTAcBLk`JN{%S{JSwMb`*+Cjhq2<)!6wh$_c;hqE}=KTs>?luqO#)8*_DTW-)4mLdzco@U$7Qrugf9Bd(5`N+U8_(T=wX5tnx&WPgm|1R9a+u9MY%?h;*Bc<Kp7<W=L$y2%$aeipdA4(X=ZUx(k@(H;f}Yx@8v}V$D;f<~omP<{O?^<H~s}KN2gaS_(*?_n>Dn)_G>Z3D-)lhz%oBtZn=C69*mC%tLaZji8pp^zs#U1ZmwaAH~``k74g=?i{I;kTmb3NJJf;|A!G2eft*(D_~&eA9tD%41Zjf#*69|W14P3`;K2<-OVaBN+^j820m&0ZVUc4LHh9iU9lQGqCo#m%&Ijgny(^WD5U=o>q2UA{?`0E-80mVgIWsW+Ed4+<TabB<aQ&UqC^klJ*23HT{5!`R5W49Gmb4wHr8Y79y)blNuUaP`rXMbp@hmQa?UuA!XR2PV)G?K3ljNAtT!URjN2@qQTSp66=)djR9YhW@@&U}*<fa2tjch1r(htKn_7KRuY$bO0g_;sGF2=s0>P;|F!t<`yB`dTs`WG_O)q4Z)hkmNiezdfI+$T^mP}~O9SXqcpFC_J`<nDo1BR0Fv<9r?(QUTXpw#U&`n_k{fyvRhJ4hmFG8Uf-?<I1ZMXuAc^)T~_;CUy(U~s%jkSnjPPP^ZTiSlD-CFMn)^S%Ba!%Yo{x|!Bt2cGijc63Nn5EixCJvLDTs5E~K=M^dFbD*<n02E!_lJcrB8;|gl`JUxr9kHxmBq8UOKBi;Wis&_tRjgax6Aiq&?HF#Di?B80jvIBo-7pEBI$7pX5DeE2%cEsNcR0?Rx$lo3XB<Z7M7jDduJB<$u`Robt%&M<vV5F;ti>SGv|<6aa(5^6Df*kKWJM&~x+Cj(<R>h1X&v3Z9@Ae~^3MwqLsMgLm0Pd_@l?tl@ifOG*G4oU2Py|j|7edmISd&Y9D-$+t62G=R|t^PkHI;NBr`f)5}L)01X6UVzskPCH?b7VtIf)8zTsf;6naI@9Zl9)^)0KJv8NXST)Z@{H;k3r4&&h*foRM|9qx;$lK;7Xr|8VpUtCIVxswaNa_xqa5Vr1jFEcb+s7QLM57fWOgj(S!rkeT!<IDwA(TVyptAS&BGfm7vj8E`;H-6q9ChujJ+07`WGm8d@UZ`Xi$*C3}s@oe9weB7!T=}X()-d*IwHQb&ZssMOG>LXW4vaEDOR{hyT{i|nsSzyKV_Ij)bA-|tD&4d`(+bT<B?Ef!r+6?yYFS0Id}@P$rAWHyeT_QCn)F00Z}(SB$#;h@@g1Bq*N@p#CF#IeVVi4fex$BRr{r<0nU*PQv1Yx}rjsNR+nMLFSVTu<f~-3qG1>EdYWpIs9bNJTaZUerua7BxWjiNmNUIzV0d@SF>N%+>pV$6Msnrbrn^eH%f|YGbK*7_%0)zS@ln~$pj6uteNPq2|p5Jr~rUwFs2;E~~(u+2Shll`e>MsV9H7hi_f)Vv~!Yf>=h?CDSA(7zqm=eM=uY0Z9@#R_5zy_yD^%wI5p0*RH@3|P~J#7EK!u06n;b><B*(C|?c;}~mR~PjA%n*upmfkFNM${(RlCU&xA!9~>9Una7E7j%c-^=ko-Et7<)h=<q7af4VS4KMay576N*R<`J?M47@OT@qqiZ*5I$mrx*<}UT0&o%;6VW9Jg!8<^UG_7EOyO(&nCUo9(6J@}ipi4{NV{$liN2Y|1pxY}Qj<XI`Ayw=dtj41)CSlrm4Bi)J18^+I2JX355Q#s88I}#%2+^f7KJ)Xk31TeZLAvf5RK^2nh^japXQ0TQXS=h=Q4OOtfo?pd7$?iyarqm{K7gb=20`ni!|O4ExM=E(>t5dR$i;vSIuAY^k-IhLk|{K#DR*Yn(P@xkj~CAf&WhRdUe7#-hO=OW<s?5Z%%b;LkQKUV5uq}GeT>C7gNa}^9BOK&1_>s4W{LQYxVlHi_qYrSbdqN36UtNQOkn=X3W?-GcyO#Jzkw*<04+uqwpETW&Y~7wnVQklW!;~&9t2R#xr<niiRAY1t#1~I)ngzmnZrge4N%Ut{fL-0=h@*uf?gW3_o&>ig-=n%XJK>n&gD5uG1Cm53LBVqy&iC!<b}G7%1nrK#4!#P`xR4MTxyo}-T4mj1WmcOREAx;@bo&c@Q(r^dIFo4^<o1|zscTIQE?1!z-D;ctb*T8z)C3h;W$f#(^N(w-(vuZ$`Anp!L3sqILA^Ih>fPcp_rN&7afTSt}EgIFzygEOikHCea*M^N%`Yfb0FAbyw~!Me7d4tnDyrrcD?-)!x@`3R`pTwXRgs*BC}80UAO=rwxhm$nE~Z`*W^v2w)enp^0Zv*7%oTlnuCEc`z-06^U&(|u*?+(Q_KSa5L6FTr^p5M(gFXAbb|y%w;&HI&|l^GAC-{wYfS=><a#;MMz=xKjYAHK%k`#zxY-r^=eMf5hvXo)l+ul<jw>Vr!LSpt(8i@#Pc37l%nr4!@fd<ms26_Ce+wD9ib=MZc~n(9VA*f_$yX8CpLrJDW$Hp`o4grHyD`AvLT-b->&b_xG|Yf)O)fPRm4fXy9glU3S5!MrJ?@!e=9q~BS2<o~62nmg;p~2&_njK4mQhSu8(+_CICDk|jedj~N|rv_A58RM0DAE6oc>WSFZZ+dTckMPlvYW}^|6Ej+zlhwy1&yurlzflr7%x6i45YJB7?@7magQeFJo@GIGBL6Z{s6B%LnkIWFF*7l5`Q<5F?~w130pe2nM560rv-cD}pZ_$NM3N*aXLLEO0xXMCrcBqeamk)enV_C9ZJZ{YfX3GY7|<MU~rjMcZ4yj|?Vye%6ZLqfAU>U;0AaTi()f=X}+GZmm$Ms(;38*n6LmmhyEIKK2i~`5{8hP-RBRLi_68!BMaa?ENJ9+bG|uG(C^k7mBpTtxUgket*YR==ZM;N7PZPN`<{kJCCY<+g9a_d?DzHUzR+Th1A-ef5_MP85OFaJ-MeRR1%C(o+FFu^+qfB1}qYhK9nkrSaMdPcv?YQ-nz~gbTQ^C-poK*95EB8i}&qT-ZiUr`KPX<YAxgaAelM1zygQOLr`LY#CYUD1X@BFh!1}n^Q_a6x6(u9cB=C2phAd!HKzl1>q{uU4gcqRD7-hr01eE7<)hL~*7_;&idFS+oBn?g@VFjP!ia#eWQJU_Q&bu}I>2Nz+<q4U-F{1LHWeg6H>E5nzqe9uO5`E5$G6yZ63zEa;|>e{IeSZ8J=!jVHeCDjyEc2-qw%1;*X;EykwE!C)GD;d)FG-~b*~s(8m5)!nXdteV^2E7;++bZi&h=^e}!F+B-`VHN~yg3FN@Kh)<|smiTy!@-)11mRN6ZEf0KW==!kA5D)VM5@T&QikrZ-pR<sQ>d_uLAdEvJcBYT=VDk9&L5G;0pTF*k+Y?e`*_Irr_vNk-NH!&eD!byLa))`;@pUI`6_yrze%P^<)=ogY{a;ExFsx29zutrqury_XZ!)j><9{>s>gRj>lCl+9>^h@`!yS#7J%Me6)p_lLILw<$T0jV#}E*6l`t%Ur=j2&|ygs2lPWWvh3kBt8$RHAK9PM%&J6Q5V(#Y8hkoK9jSQ*k4TSG{_fg^ps8?F<@)ffz^%2>IH@@`CYEhArrtv|$RQidNBJnJ*=1UF+XuZ(bfns=U(&mCS+wC*iAy_~*vFC9Oyb+E-_l_vZMvCbW;`EoiLi0%0=Ktp=xWs^B*NozLvwdRbPQ{kNL4oJT|UE)BsnHS^u#|7=16GIUE$=c<y)+5s9dYm4-j7;g3=BPg&i0fg7VF^lIb#p0k}i5(>rLp-Fv3`G=3<jj|`N61HAevwd4HE?2!V0T}Wj0kU5IfLfwHns%2Np=+8`811@M{7ky!Ry9ef-pHB`+j=I+@->dQLp`!M|*5#pbnwWowoqH@;wDUX&>OkR=1>TqOKhgLQuo?{L_%qK6t%GBPVCO1+^jSwO&)!Ow<t2Jz9FEaUsoRSm-lWI0dzYy3i`WvB*DzDZV658R-(t1CC4|tw2J^j=JZf>bNiS9^ftdTGxjd<l=$aMcu4Q^xn@`zP9>J4z@&o6|pU1>~rguEG<)%BNvNSfMr_laDduG4&5(q!;WcbWSU^IWr(Fq&9}xt<v1Mq6}Ut+GC1z2SPz7ZWZhh0U96WhrTY~MLwcZYxH;WEX0(&`y*d$r6!;7MtVSN*nZWhM+#_aoG<}=3{)29`9A-6X$fX=tE)_FA+He`Z98ORYZyUonE&|0maQ3v(1kn7|ia|Tl_*p|%DL$C*&DsPgXa@qZnD=m?93)c}Ck`xMw2i`#6j==L#s&l$4K7pwHRb>(X2-)q#4E;XN+&p5t8QXz2sNOrzX@p6j@M#qAT6dJN568O%*G2oCyce=PfGxy8~9s{%2(V*@eg<`DJ(V6UNUMj?(w0Jn;+|z=iuZ>DwSZ#i*dh;_RoDuZ7&G}5ugjzXeTdQg%Q!R*bJUeUUjdVVc2ZK(SE4>YixH@6u??jBdE-;$sc7I|9wAOBPn!?&N;V?T!FVZ(AYddl;c9{TW(G-0fLOVx(jP30r3Di(6yzoUWKuwvbM}{F_ShJVD5}d&6!A)xt}x9*C0~@l2}wFU-4WUcWtnor!a!`26>@W;=0B(bwWJ_VUM#tnL1CX3T}<DUhMp;7d9&U|5LJ{rNYn!$1~8OPpjrs&00-6<m*yh>90Ot7%x2(f1_3{Z!^i!7I&&)M|$RVfg31d5D4;APXzCER`jHyBqOv;D>~r1Yq%Z96Jx*;{Fjb%Z;z_6)7-HhGb7Uk*04Rs5JvH;RIi)hTIB4-VWS$OER(o#nH>{7Qx8^G)iP8yhot}jYHJQIp~G3KtP^rFJ<g!IT}B5C@uw?zYvJ$eA6`0uU67>QzBbTRwg`DlY{R%C0u_^U?+w)_Vm2P_SLb#%HyBVH!lCkK4>=;oldWn0<L|R<U>VP#C(0<>go<;J1muVrL(7J@3AV3xY8XVbppTcE&barn^)*VwOcwk+)8>cbPdT|%`?s(Xnpg5F1)?O1llbH%_NF3U5DO%Lb@C*y#QL#2TFhBTU2wpRwdXZLofW=0#rhF^gMr|@9Xy6)f8zC6i!!LXD!`ayK;e-GB{RWa;d3i#Sl`5;Z@UGyx)=)!32@i~Q$q22;a0INbof#&Sm5jvlPWd*HB8#quP?zN0P!1d7`o|G>EA8#0)fdrjoALJmwzMqyEcuNkk1e$n?7c6xM`T&zDu-j((~#++fO><^}^uERR8Mzo+eb7BtkM&?#+vQ#qto7da83pSLxg7o^xr5By~?BJ!I+_22|%VP^c)k06BDGOe2gMBo55`e%?g%-4B3W2{=C=0&HACx6+CnER{G1-0`XZM(+fVE=i^e{W}*FnCX}}Lc4ivOh#7HXaLurFTweO6QA%$#H0A*_8}Ge>~9vI(QA+fJRIFGE_!>}h}arvpe8^v^XDgV#A1dVdDNkQkmLRC0b)S>w$tH!&yL!b@$k4Z#u2K_-NIlG3b)*f_J3wb<AdEV%7jg0)W<Ng5ZTKv!t;ZyrSym^#^!40X4oJ;lfqvosuwHg2D^kFMs>1yi}hxWj))w5u}2of#Ov}Pq)b=vdnrdA_bk?b(6@5vyEeyiiLD+z?zfs2!KD}<^<=KS(BfEFFJW>-!coTHx~103FV9y-?U3+{r>h2S04vSJR69S?{ZfCw8%L)`UO629u?914NF@;&1f5UKGELVbo$)J%Y89ylz1s)OP-?IMq<(t)M4~mQ!c-qeR^^_wR!1zcXD)g9<E&krlo*;jv(t1o>T=OTpK9~~@F@?>;2gvLJ!N`0u0T+*>0yEUeh*Fm<WXp0cpy<5vVZF?U*GCNrL*{YS%rSC&?1sHbAQBBK|6+H8_-6xTkc#-OujK%P#)AX0gTzzY`5{f{}C%DjGx_VM#%?I*O$Wn+*jm*(Q|Ep*3{XAI&b@xk;w~)MKEp(&iAkey51Un?*K{`9PK~9e$wLYdPr#Uv<TyZI~+bY60+b&ii)FIyT?ZDD~su`bnx0jbJ>^ECBI|~Q@*lCJwe^1J+#QfkeALpYp1DoKeD)q+@~&;SJ0oQu8w%X8a1Kk#IQ-U!kTGmHKT5t$@>=PqTcKg@qUMJqv<<G!JeZ}AU^sjR$pg_6W89KLBeJOzI-=qzxyQX1{VVA0fK6yE4y&U%(&h0njU!z*v+*5_UuDUmv%KfLxJ<DTI5gCe5y~SXDcOh+aB0`=6nvF(x;{8rcl0FEZ+NS+Prz*y(FbX*hN(afY%MHZb6fUe|kIGX*1b>iDN+1fOv(EIkeU8oU>j~9NXac*QsxpI=dMbG#$?UCde@%td7RQWW9y~aVX%ck&6?Nhh&zEeoD$JF)tJE@?dBq9Lm+=vvIphZF_>mnPKIT(2&Jn&aPH6GIFGZt9#$-$R2-ZRGW1^%C(td!vvXw<tWN<VReCwBuBw}-Zabi1OhvssG3cA3<ixA;`lK83!A_GMq8`g{vyrtZW)L{1qh{w?|McIOpIlTv3ks2@Nj3omIx_KX|=}*Yo=h9JJvNb`Ke|yM!lThy&+0#d*Wm<0q)2gPLD$-?B(-gkSydB-f(M;$h9wKNA3_<t`W6M=vl@^=cue?vB>U<yq^__WYiY?4tj_fv7Ssr==%SMXKJCqnaQt7edYcEE>S5b2K<=z{hkx-w_eiotnIT${#Z&TTWi4D;8>2X19T$5R<sX27fmDwj_3k(+p;+ZCO|grBD1;lixbn>o^0@jXdY-Crc!FUtQ-oawK<?;ikacw(_W@A^R_z)c5@+#ZqHc-5bi^fgT48#uV~P+r2oDfdltP>#=sbF-lemeuNXj4xQNQm{#K!SOIeEm!L2Z313AZ62bWy)C2Wp=e%6gT_>b@WFTP!pyhiT%{9wV>G|=@qIC>X4L$7-MQ+(%-A&U7m@I8n=oGkof@DL+~FUyUSOjDd>S+HCbz8@gmUHb8vwT<U8SqAiGYBzZR3m#w1WP!DPk_^&PdXG~o;I8QiPL}1)RIrWb&5N0(rHKZL2O+at1aFv0$k92n^5CT_Ej<tL3kq?lQHfuSIOFl1SfeL4X;VrOMt{PJ%~#9Q;2_->=e;>DqMV-2P}9c)demeTvCQw!Tzr<xO>Eg$IdXl2<G7R2g~5Q8@l0Y0Ta3_De+JN1-3rmmcJqK1ya$LJ_Z*o!sz}o2#Yyf=EQO^g=ARoZ*mO|4hF>Pg&haB4KU{}$Q(a85G{;(3hd!bE1<)$c9Rm>D&ETKeQP>z8`+-(*=F)J78YfiYX=PDRWVB`GAF(9;s@TS1O>^7pj(1}fP=kRWrxj`QkiEcZzivk;sP=O=Y!CD6f4QDULaz&yVyK($Vxwr2ITn;*SZ16N6Rj|c2K6=I%(e+FL?*;+Kj|Wd0IE0jvv9B~h>y8cQFo?~0A*3d&#M@J;uo+Df>&mW+mb*$!YSMB*Oou!BV7+HB-9R*l<tC9#!B{_NgEQ#RO}(xNoSmrQn=Z=YVEoQh>`1JIVKWtb8~SfoJ>&{zcDuj2jN%&L6(iuSPSeH+9)X9m|Qd&=)6-F;|AA$m0ALJ8=PNGK~lBCM_;b)A{528ovRHylWbcr!UgC+6j@@i+iIm=A-tc}l*65bKxsnUM$AYf?TVyTNDiqt(jJ%a0Z+_hs$Q8eU-6S58u`ZkjP|>^+Gf!Gc0mCot-9DJPtSFG=iAN|E-ualF|>B#J)_B_k^uq9Mnt&^{_<357IdOMQ{qXBth_**<)x$0!DEa-qF0YbqlSwt^6S^tz{5FzOeihfuwaP68!=F^O4~OkoC~^mgVK1z!DFFJzk0S5hD!zvd;AGVHh2A)B%@cun!FjB!EglU5D)M7cI@jVA@nJ0`=i2%0)n{~6zh<F<Pk4snZjP>)_7lh#be$uij^-SVA}vb`#^$X8LQRQ*W1={LIDc1X{gv)PT49YAl&_;Kaaz`$ZUzTi^D6di(0CtBg3U#Pv*^XoS|n-4Vc)5&T>lnOMNF|aEh6O<76KQJ#{&|g!;PcK2vj--~=!a|D#@jN&AXvMC$XBapoE}tvXdR<=mG@H>2bbKrs9aS{TjhK(}r#M8v60FVbm1Z7`8V{zXPr<ZkkvUdcVZCKKiDR}xY(iCyYlcHSo{`|rw|<F`FIx;YW-QB#LGSEt(aIxx|I^Jb(m;s4*yl3``QMF${B1O0W*6Y7qwAF>}eYSX4z7}Pw@r5)(+cNz%C_*PJ)_p?SBYd6x*k6u+z1Z)$oN(%?2R8@w-t!^ATo))ZmTCEgJs;eh%T#<nD@>h=$Z_1KYu@li)v2|Saqo>_5TfAn|<?IQVJYVyo`Ftj-X#G$?CpdI0HYf{PQ6E3)lF@9PL13EeF*$s?`$;{y$Ci<zV?L%*14g9ml}X_Jlz2S4$UmT}w;ypXEv%N<q2pyieWc6$-C+?(7q9{<h+BPl7yelT=K`lh#Vl+u_B{6#;d8C0umRY7M@Ef5ug0zX)G+bLxM+FKVryQ@!PH!#CBO=G+ETaV_q`86q^EWPG9l<?a%QdN{f2)1IOQo-o@X)JMTL1w3wTI{LU~y?B==sYY)KuP1WcRYMjN8;!?h}yTqEZKwb^0!6~D;v=FQ+X=Gse>hbk&f<5E%Q(1|>11fR+)*11{(7{gRXNM@w)Nh921ha(a{25h;K-19>!;xH{xPN_nK2a<cgrF403gg4sHz?<b<+vs=&3hyCf(N1V!S-NVsUlA&^7$i?eBVv5dbOdsIGP^$Q7R@QoqSO&VE|1DF68lnF-KVlwCN@m#x(ogA2jX%yWIBOIWvYD!jEn`!hgD?B!6yi8+;l)I<5U+r27V#uIQAQycBNQQ3zYsWrOzX~Ij4if5adl8l+z>eJ>*^V7g5ItfsqgV&j~c`(vOL?DZ0C}qv-f&(Hzz96BqOK(PfjXsE9{lo{^IYk1R!RKv3+nH=CEh0uJU$+yP(8fN<KEYh8sjhearE7Q5afGB-fI0M)o8ya%sPjmL)f$Wh#WqlNX#<rC9vqQWEjL$E2t5}0y%bXA?Al#Uiwpu966H4mwmciPLy+X^NQ>@BFWI%3v`SVXLJ;Br_`+xq3@9K}=V4XnnlX8JG}l+bp#W0lQS_RSV!`s#A$LSi*g8sUs$CA&dA!y#h_>EVT@UYDH0*BH|UuTWV`JqU74&_BT#9cYnc<!Y>?-L*lV-Ueb!x$+;66wle|Nbm#W(QoBSk!aDvNsW>#*zLb{aQ`{5HrHHLVvwM@(AR7IPW@mj5<h-g&BZ2?zDf4TDh3s~&GCRMj?OZlgC-=X+Z1lrAv0?g0!npm2P;i%SHSqQ-5kRCpu`nzs|SK?^L6Oq<~^DeVK5S$*R1hEBMtV-tL>B~PWhPFwz~(rK{BdvL-wcJr_<o2EYK>eUp<RXcQNOK>4S$tpOW`F=0MQRS%xDg`u(#(`8)x_TG#BBa(}J+L3^j*gqPO$Bqko1j#m>~XLC{#UQfsHTr1wmimugB`j<&3&+Vi60BJHkALgYVx=LwkhfI^~hN<E|Qe4g@4_UhHCfyuN5rR?XHP_bPBD&g#s}C+?6>U~RkwsliV2w&Cnsg)3g!wjmDPM@;1$YJ1LEi4yQ(-Az{sk3ok)gJSfW$lOSv^4kebSBj3i|#T4iV+aguNVNN9{TIHMY76lOFiJDN^TiiSTTDa8~MsE5e%2aWLMtB6|BFM0?dcJR67ZxCOBV9bu5=OTjgQwPKbU16*ASPuBUVpU-%N6?#+pe!r(H5BRST?TZL$WoMlEu`%-+%Nba#4&YN1i2pYZc|XQ7S6jjFU;?{9J?oudV!FeJDx#=gi9n-F#}$x})tpvxvm8U*bw-HQe=B%qx+KnuST%xqVeEwD*0s<t2kJ7vLiW+77C)@bbpFU~h5rW?2z|K|6~w(?f`s?xI~|@Rs78dlbO5}?neemOiL_+66wZD(bW<-abX_UjPC}z=@<OO^eqHI4ZYZ>{f-tC>=}-pX<Os@}(*I=1^8{rFh54v)#YHtlaJQV<)^fzHVo77=zIX)YKW6E3Appt|ns`t8Gs>JMai;t9KV+tm8mVfH=nAY}bfz2wj(Y*GE@C(n*7dM29wX3p1Z{OmKhUN4IHbD~&RtMo$C_DIAS|kZDOLf~HcIzK!3c2z8cVXbkF;o6aq-4?@3A$o*#A)o{B~qT#g*jKP?8-~;`KYW85_+AkQ3QS4plb%LoSF0wsvfM2f7oQ1pN-v4;m;z&aGAA^!z^{+|?gKJD#!0Lf4pBl)*NvnX?4uhUNp|L@p^lyQ0Hk27O$9*aX0;PPA|1+x<?HiAPqk4IuCLbYU}>k3G3wdx>v;7=_J(t!>Na06l%B7|18_P(AKg#;TAaluP`mgUE?H$)orYIjif<)x}1wHryu|G^BgjTpgmZ6<hrzCMFX8h9r1j@+zPwwX8-+<rtr~5h?ydNK6E6Nh4QYX_<XFKh?na9Z7cURwmoTKs-psnv4l5tf^I&d%?=aW$RQv{N{w2Q`-X#(lNGAkCXk9bb1be%Z|rxNY1`Pm7f&OmM<GxCGso0vQt$SoPZ*A)I)7Go9pCP!3>GB=}$w*>;~o&?%*R;d&T_X3#^D{duG98S)K|L()mF*npp@nWT`-%k5==k&a;HUoks-DZ(R?$@%kQ84?v=CXH0i`WY=Y@jzN3#@qz%pyQQ65L<D(S5`BxWyAEh<2K>+99GUPbh)uOY=O>g#Gh{tMl)mcPNRNF9oiht0y3cMb{Ob1tZ_Q`nrm#26pz$c4-*fMkawsi{hDb&y=E+)nmc=Ev-P!(6dp*<lD9g?G`UEKX>Pmb2uG))_8AfAhIE^i<qZSmP2!{u7VeD?;zYE&rPLv)6ehx%}{xm*o#=WAO{O<%5B1mPhsK;R!7kgq9eU}}f4vocU{a~c=qbV~#$#)@X_-wD&8#ry)^YOu=RvM(USz|`?u2|oi2`Z83j%DXVg0AEr#Bj9M17hxmucdwv1DYQx2?Z{<Mey5OiQ?3hU^yV&y)5;-#o3sHo!lXFIdm{OCwak}R(+z|00n;P85*5+cqsva04B*H&Rn@2g?t_v-%)3SUvx^u?MM%hG9cXX_=zU^aQXJQ;rU5Ge89~PDx4x1W$*6_oxIA!RGi)?m>^ykYz?H-u<$b;!f~U8Csyj;exo|u+g3oJO?-Kg6*)cF#5)!vc7Jnv&8%Uwcqm-Rnm?;B>nMB}4ztwVgy~+Kk=&G`J{~*C%W|!-pW%asFB``nC7?Kc#HdjC@n0Rtln)<uIWKG-=*)T*S!GjShw=VeGUAT02bkR1>+=Ws^|hX!V<0GlgQmW9p|WGgYN}d^KxqlTE1v*yf-f<?)iaUg`uc8@94W4&9AD>UCjGmmoJBYtP@(j}%J!P75Q237JqKJTAVuio;r>OTKMVv>u+TIHJbU9n+s`6N#QiGtX?xhW7z1AXot}+%i*~a6nk*!FH#2Uqy!woMskX5Nqpdef-r<M9rh5IDKmQYks8^;wLg?V+Wr=T`>8{{@mzcay*XJzCAec~NB^+y@>dY~bx-{$LsScX%p^=?QaR0^n-2TY(z`4;r%POw3FXTaVsp4|jW~%#3Y^W`DzIe(HJp!5R`LZ7An~^WUxb)l#2SF(M&A|WX&O=lgPd<Z-l=BwM@^*WcHA0>%uOqg=)IGOF3E$p0B{%451tTIHASAK>8IaLI1QSS!u{e=zi+}{TxQ`ZD8w|6SE{oq8d{+I6gFZ|clU%fSwBxeRMbMeb{yP~l;7w_y^`+>x@BRQ=-9UF4O{R|U6;X4o2=+(H0E;)o5u=^C2SiU9%g}F4J;6e%_xy4g_A&)}h>gy-8SH=fHXgI!l0u%@%nOD$ozFz_j^LKkb6;GN_TM&~d7n1eVM0M`h%R-7BMXxa6z@xxEwn@pX$CaMu}6?i2f$#B!Tc!a$-hL*w1D2R|M8<W?Yh>A=ZEvhP522-0p)HmD!RxXVWnVRLIl}GjeVDR!?URmkAKUbB%Y~!gIY@@iKsVW362j`WAxBgqzwZy<*{Frja81P5q5?-fT?+liN4|K?-+1!vEKt3@!AL}Iu-SYo>B|27~a~;;qN&tJTx*gYKH}GtHp88(at~Y-A>*VNy{f1lU)z*(`aUKqCxOZU%`X*Jh3`vm58mt>JknCqFXgb8%~97va`CkcKBAH2%ry)d$P&C!5&GcbTFbY_n~lOvT9JnplJYN6vau_Q+;DRZG=(ioY&ViqOFhE^!wf8H0ft4A{)%mQ4c(<N+iRlQ`H8hg<-D-#H{pP`%umX;eRUoCAdn2JPN&9mq0^Jt3J@#daOlNj7U92pYCtrFdQQ_d=s@M$L>VMWrl8*RA4(VE~c>Q7!JjuxqPb@z7wbMmaT|pz%Jx%t-yVtP-ygkrtRHo5|H;Z7Qi!QZoUZQWnf8jBQegj7D?NmRnEcVMoA|okzsTUvgs1JM1*8b7%p}#q@A*{>%3?ss$lXRtDXl5;a@ViuH<0${rwWaGSf_9M~B8w_ZMPHkdCl(Lf#C)U49dZ8h@t4DM_q~ZxT9Mk?SA^L@w9`*t0CIL4P|X(nGT4=iauJLb|ivJ9}axyG*!K^~!J3NpC_oO}-$Un9Ewolc2WC<HIsbFR-d1Lm`Z%2W-E}^Tk=DH1o4P^0akG$Lzm2-+$$)%mD&<G3~)_gXEKkb)UxYE|A?rP0{+^h4$Ge#GSjMkL~D0*J-qh)3yxpH;FX7AI4wj8kxmv{{&$o<0|HKU+#+M!#nxl$QNlwI$SE_yRP+z0y&Q_hDCg6zE@T%Z>5DWAtkGRUB5naJT4F8$E<KRzb%)=KqR4*pkz8I4kMr=*;SR7|8D%qehhK(n&hwLXP*tz***hIxmeuByzw;<;6wQS{?fy)T9XPzz$Hi+1?2k09G1@(cKor_^+g()L?aRatzzy#<0^Q2OKDn;{e3u4SsB3%upa2$n=*39)x}7cENy<Bf5!VU5^3fb7bk7~i8Byfqosa*+tpaN3T@6&ILf(e$XtRQP5c)-FxL^kz_DRE41JgLC%lzv3ODytxC2PErZ28RFeB7gg9n4xs<A4_KczOPv}lFRf_jJr_Ot&jwA^BH{CN5(1Cjqec?wN6Ud~_Wj1=L=J{7Ald}K1<(g&D>N*ZZW*{~~^X@k|LK_^VJioWqsh6+<tffBohngq3AErTKSCXzkUUXbLJ9!5jNnK@8xTuU=(fUw@(vpY`AIxnw~5q(OrZm91H5Dq2uSiE-=0E`6YAlrpob4as6%wWB{k?swmeR?4<q9ZAw68t7(lkD`H@!^?j@KUyE2w>wMnBZLTlcHG4xB7+2$x;Y%7yNXjZ+1~XnYQU_${ZBeR!MY*MfU&+h1T4$J95wxd}Zf2;1TUNihcf24Dz>_7gh#jiF$NR1wY1lX#~JJ%*-%*NzUu}&ueH%r)qCMi9<`D6w-?b3dUzDfV`24FFH$lhSZN6JbdvO!N$Np$OxU(5Sg;|V_pgJx?&T>LazaaOS&Ni@TQf=-qO~br!YMTzHUZwQ3N!wf_nps%4)c4$uy6fZaNQ40b*a}&B2glS*00e_bz^?&1t`FAEz#7yeX^gEX+b$YoRfheV{U&4-E#WMG<B8_>t~C9S@@^>40JV)<TGm=G<@CAZ2l}W`An`3(!Qg7KDC78`AU#H`-iJIY{;y)jdSf21EtXH_V773tgQpMd+uLj;a}H_1qZK%p}~z*g!AVA(1}of;K_m1;yDY6U$+k*bt0fnSmIMQPPFb_A{uw9PgsRVASBlBc8P)U`{Q0>|1#kStIDPLRRj3_S;X1!&Mbba1GxXQS|I^Wu)Xmjp-OiFC0!hd*p2G5{O;?Afbb#$!Q*hE;O-0X#FYm=zDj^OCn-k)6JID*IHGj`uegrV!^VX&rC`vH26C+oS?_;a5L37`+!zs5FD=FP<Gk$cuNV$P+7jSKF*1(#E`Cl+9);7EU@s#&t=XBFnNv$|6uHKHvpd`ULL&M;KT_4K#1@uQTb48T_Eu12M}yWjO|KB_jLTD4@+yVnlY7!V#wrVV>H_O)VjxDGJVXRt3LZEK|l0T1C_3R#CTt_Sur&?6Kf}r6SFJX(jEvRMYZ39q%1lw`eT{;2)(Hzv+*i$a+y5?r+z%!Jqs{F(}pIG9c<<j<QvxL_<!hXyJXK->Ep9v=RG7$3vh1ukcAA=2B%~hG;R@xt9LRMBU2ySp80^9FMn(Fu}_(iImTf=*7fE9n_2f6)8W@dJl8sw^6_e#)DLilW?ESXpI_G@B^e%IHCWlV({<}785IE_N+UO5t%@B>ZPS=sz;X_j*NaBS`aZPv;<77^JA2Nb4Z^SO(5}PevHa8E9_(No!A46TI^e+g^A2goGu?*|!L|9sgN;kF@CN2zqnA)C9~B>AjUr=5ho;;Z^?+59P;`y!y)-<NznFMI'
        IIllll = IIllll ^ ((IIIlIIllIIlIIIl[5] >> 6 & 1) << 3) + ((IIIlIIllIIlIIIl[9] >> 3 & 1) << 0) + 882324
        continue
    elif IIllll + (((IIIlIIllIIlIIIl[18] | IIIlIIllIIlIIIl[4]) - (IIIlIIllIIlIIIl[18] & IIIlIIllIIlIIIl[4])) * 43791 + -10761522) == IIIlIIllIIlIIIl[12] << 11 ^ IIIlIIllIIlIIIl[10] ^ 3594457:
        IlllIllIl = IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'?\xd4:\xd2\x9d\xa1y\xf2\x94\xcd', b'\xca\xb1\xb4\x18')](IlllIIlll()['IIlIlllI'](b'\xe1\xf0\xe9~\x01<', b'\x90\x82\xbf\xce'))
        IIllll = IIllll ^ ((IIIlIIllIIlIIIl[22] ^ IIIlIIllIIlIIIl[12]) + (IIIlIIllIIlIIIl[22] & IIIlIIllIIlIIIl[12]) * 2) * 1150 + 11655462
        continue
    elif IIllll + (IIIlIIllIIlIIIl[10] ** 2 * 3375 + IIIlIIllIIlIIIl[10] * 37248 + -122301609) == ((IIIlIIllIIlIIIl[27] | IIIlIIllIIlIIIl[5]) - (IIIlIIllIIlIIIl[27] & IIIlIIllIIlIIIl[5])) * 11992 + 1808496:
        lIIIlII = IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xb0{\xe5-\xbe\xff\x12', b'+\x13\x16/')](IIllIlIlIIl, IlllIIlll()['lIlllIllIIIlIl'](b'\xda\x11\xb7\xefTU', b'\x82\xdbQ\xc4'))(IlllIIlll()['IIlIlllI'](b'\xc6\xf9\xc8\xa3\xa0', b'\x1a\xe4V\xce'))
        IIllll = IIllll ^ (IIIlIIllIIlIIIl[18] << 6 ^ IIIlIIllIIlIIIl[15] ^ 7799325)
        continue
    elif IIllll + (IIIlIIllIIlIIIl[5] * 863146 + -19753712 if IIIlIIllIIlIIIl[5] & 1 == 1 else IIIlIIllIIlIIIl[14] * 888057 + 30994) == IIIlIIllIIlIIIl[11] ** 2 * 72 + IIIlIIllIIlIIIl[11] * 30265 + 1488913:
        IIllll = IIllll ^ (IIIlIIllIIlIIIl[7] * 604177 + -39022408 if IIIlIIllIIlIIIl[7] & 1 == 1 else IIIlIIllIIlIIIl[28] * 801628 + 176961)
        continue
    elif IIllll + (IIIlIIllIIlIIIl[9] << 11 ^ IIIlIIllIIlIIIl[10] ^ 340463) == IIIlIIllIIlIIIl[28] * 11361 - IIIlIIllIIlIIIl[21] * 25262 + -477198:
        llllIlI = IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xec# q\x1c\x96\xe5', b'\xa0X\x1e\xce')](IlllIllIllIlII, IlllIIlll()['IIlIlllI'](b'\x17\xf7}\xf0\n\xce\t', b']V\x9en'))(IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'&\x8c\x84\x19d/\x91', b'\xfe\x8b\xf5\xb3')](lIIIlII, IlllIIlll()['lIlIIll'](b'\xc2TkS=\xb7', b'd\xa6\x11~'))(IlllIIlll()['IIlIlllI'](b'F(oR-', b'RH\x051')), IlllIIlll()['lIlllIllIIIlIl'](b'\xe9\x1aL\xe6[', b'\x0f\xb7\xfe\xc3'), IlllIIlll()['lIlIIll'](b'\x82\xe2\xd6\xb3', b'_(8\xd0'), IIIlIIllIIlIIIl[22] + IIIlIIllIIlIIIl[11] + -225, IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xeb\t\xbea', b'm\x14\xae\xf8')](IIIlIIllIIlIIIl[13] ** 2 * 3976 + IIIlIIllIIlIIIl[13] * 5562 + -169871307))
        IIllll = IIllll ^ IIIlIIllIIlIIIl[1] * 55734 + IIIlIIllIIlIIIl[1] * 15557 + -9401089
        continue
    elif IIllll + (IIIlIIllIIlIIIl[1] * 50750 - IIIlIIllIIlIIIl[2] * 60766 + 608054) == IIIlIIllIIlIIIl[7] * 11570 + IIIlIIllIIlIIIl[15] * 7579 + 1006598:
        IIllll = IIllll ^ ((IIIlIIllIIlIIIl[20] ^ IIIlIIllIIlIIIl[3]) + (IIIlIIllIIlIIIl[20] & IIIlIIllIIlIIIl[3]) * 2) * 54485 + -10953399
        continue
    elif IIllll + (IIIlIIllIIlIIIl[15] * 51212 + IIIlIIllIIlIIIl[2] * 31664 + -17912426) == ((IIIlIIllIIlIIIl[27] ^ IIIlIIllIIlIIIl[9]) + (IIIlIIllIIlIIIl[27] & IIIlIIllIIlIIIl[9]) * 2) * 1166 + 1558552:
        lIIIlII = lIIIlII if IIIIIllIIlllIIl[IlllIIlll()['IlllIll'](b'\x0f\xfa\xf1\x044n\xf4', b'?\x9d.@\xd4\xfd`D\x104\x0e\xf4\xab\xb4\xe1\xfe', b';\xa9\xf2\x18\xa2-\x90\x9c')](IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\x91\x9c/hD\x9c>', b'\x9d\xc9p\x96')](IlIllIIIlIIIIII, IlllIIlll()['IIlIlllI'](b'nSNt\\\x18', b'\x08\xcc?\xc4'))(lIIIlII), IlllIIlll()['IIlIlllI'](b'\xec\x01\xc5\xaf\x05=', b'-rg\\'))() == IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'\xd0\x1anf\x00>\x04', b'%\x9d\xb7<')](IlllIIlll()['lIlIIll'](b'\n\xafh\xc3\xa1;G:5\xfcR)u\x02sd\xf6\x1d"\xe5\xd4\x90[\x1e\xfcn\xe3\xed\xe6}6\xba\x83\xea0\xfe\xf1\xa1\xdb\xba\x9c\x04\xa1\xb9j', b'sq\xc8\xe9'), IlllIIlll()['lIlllIllIIIlIl'](b'2\xf6\xd2\x8fF\xeb', b'\xea\xe7en'))(IlllIIlll()['IIlIlllI'](b'T+\x9f?\xc5S', b'\x12H\xaf:')) else lIIIlII + IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xf1\xc9\x86KI', b'\xa4b>\xce')]([IIIlIIllIIlIIIl[13] * 475892 + -98033749 if IIIlIIllIIlIIIl[13] & 1 == 0 else IIIlIIllIIlIIIl[16] * 816643 + 824563, IIIlIIllIIlIIIl[5] ** 2 * 330 + IIIlIIllIIlIIIl[5] * 37624 + -1039798, IIIlIIllIIlIIIl[26] + IIIlIIllIIlIIIl[6] + -221, (IIIlIIllIIlIIIl[9] ^ IIIlIIllIIlIIIl[1]) * 216050 + -21388828, ((IIIlIIllIIlIIIl[19] >> 5 & 1) << 24) + ((IIIlIIllIIlIIIl[11] >> 1 & 1) << 20) + -17825725])
        IIllll = IIllll ^ ((IIIlIIllIIlIIIl[15] ^ IIIlIIllIIlIIIl[24]) + (IIIlIIllIIlIIIl[15] & IIIlIIllIIlIIIl[24]) * 2) * 19434 + 1597375
        continue
    elif IIllll + (((IIIlIIllIIlIIIl[21] ^ IIIlIIllIIlIIIl[17]) + (IIIlIIllIIlIIIl[21] & IIIlIIllIIlIIIl[17]) * 2 ^ IIIlIIllIIlIIIl[14]) * 43127 + -6197896) == (IIIlIIllIIlIIIl[5] * 613624 + -5117498 if IIIlIIllIIlIIIl[5] & 1 == 1 else IIIlIIllIIlIIIl[25] * 370978 + 324568):
        llIllllI = IlllIIlll()['lIlIIll'](b'\x0f\x08\xc5\x11\xe2\xb6\xf0*\x04\x8b]8\xb73\xd6\xa27v\xb0\x06\xce\x944}:\xe0S\x19\x07\xb1\x9f\xe4', b'aI\xc7\xe8')
        IIllll = IIllll ^ (IIIlIIllIIlIIIl[21] << 16 ^ IIIlIIllIIlIIIl[16] ^ 12909244)
        continue
    elif IIllll + (IIIlIIllIIlIIIl[17] * 77886 + -14699694) == ((IIIlIIllIIlIIIl[7] ^ IIIlIIllIIlIIIl[26]) + (IIIlIIllIIlIIIl[7] & IIIlIIllIIlIIIl[26]) * 2 ^ IIIlIIllIIlIIIl[6]) * 5431 + 7291815:
        IlIllIIIlIIIIII = IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x8a}\xa6\xee\xcd\x7f-\x9a\x96\xdb', b'\x96\x93P\xbc')](IlllIIlll()['IIlIlllI'](b'\xbeV\xc1\xe0\xe8\x0b\xb4', b'\xe6Z\xa9\xd0'))
        IIllll = IIllll ^ IIIlIIllIIlIIIl[1] * 218590 + -38188706
        continue
    elif IIllll + (IIIlIIllIIlIIIl[2] << 9 ^ IIIlIIllIIlIIIl[26] ^ 11137) == ((IIIlIIllIIlIIIl[2] ^ IIIlIIllIIlIIIl[7]) + (IIIlIIllIIlIIIl[2] & IIIlIIllIIlIIIl[7]) * 2 ^ IIIlIIllIIlIIIl[25]) * 4474 + 3364278:
        llIIlIl = IIIIIllIIlllIIl[IlllIIlll()['IlllIll'](b'-\x03&SL\xa0a', b'\x10\xf8\xf7\\\x03\x12\x04\xf5\xcaI\x885\xb8VV\x90', b';\xa9\xf2\x18\xa2-\x90\x9e')](IIIIIllIIlllIIl[IlllIIlll()['IlllIll'](b';~2i\x08\xb3F', b'\xd4\xb3?\x01\xf1\xf3l\xadgc\xd6\x93\x98)=\xe2', b';\xa9\xf2\x18\xa2-\x90\x9f')](IlIllIIIlIIIIII, IlllIIlll()['lIlIIll'](b'#m\x08\x86\xe0\x04', b'\xc0|\x17\x03'))(IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\xde\xd5\x18S\xab+\xa4', b'\xe0\xbc\xd8(')](__obfuscated_by__ + IlllIIlll()['lIlllIllIIIlIl'](b'\x8f', b'\x8a\xf6\x8f\xc1') + llIllllI, IlllIIlll()['IIlIlllI'](b'\x05HH\x1b\xdc\xa8', b'\xa4 \xfb8'))(IlllIIlll()['lIlIIll'](b'\x02\x1d\x8c\xef\x19', b'b\xc9\xc6\x10'))), IlllIIlll()['lIlIIll'](b'\x80\xca/k\xac\xd4\x890t', b'\x147\xdf*'))()
        IIllll = IIllll ^ (IIIlIIllIIlIIIl[24] * 516231 + -19017762 if IIIlIIllIIlIIIl[24] & 1 == 1 else IIIlIIllIIlIIIl[11] * 199578 + 891010)
        continue
    elif IIllll + (IIIlIIllIIlIIIl[7] * 30970 - IIIlIIllIIlIIIl[19] * 57081 + 6475276) == IIIlIIllIIlIIIl[4] ** 2 * 1938 + IIIlIIllIIlIIIl[4] * 29618 + -41628173:
        lIIllllI = IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x1d\x87\n0`\x17\x90', b'k2\x9c\x8f')](IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'.S\xa7f\xa1^\xb6', b'\x1e\x8d&\xae')](IlIllIIIlIIIIII, IlllIIlll()['lIlIIll'](b'\x16\x1e\x8c5m\x01', b'J\x060]'))(IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\xed-\x99?\x95 W', b'C=~J')](IIllIlIlIIl, IlllIIlll()['lIlllIllIIIlIl'](b'\xee\x80\xac\x85\t\xf0', b'K\xdd\xf8W'))(IlllIIlll()['IIlIlllI'](b'\xc1\\H\xd8[', b'\xcc\xbd\xb7\xd5'))), IlllIIlll()['lIlIIll'](b'Z2\xefa\xc6=', b'\xbe\xc62\x8a'))() != IIlllIllIIllIIll
        IIllll = IIllll ^ IIIlIIllIIlIIIl[13] * 56949 - IIIlIIllIIlIIIl[0] * 63695 + 1943446
        continue
    elif IIllll + (((IIIlIIllIIlIIIl[9] ^ IIIlIIllIIlIIIl[8]) + (IIIlIIllIIlIIIl[9] & IIIlIIllIIlIIIl[8]) * 2) * 33376 + -9947530) == IIIlIIllIIlIIIl[31] * 8563 + IIIlIIllIIlIIIl[8] * 21140 + 2186805:
        del lIIIlII, llIllIlIIllI, IIIlllIIIlIIII, IIllIlllIIIll, IIllIlIlIIl, IIlllIllIIllIIll, lIIllllI, llIIlIl, llIllllI, lIlIIlIll, IlIllIIIlIIIIII, IlllIllIl, lIIlIllllIlI, lIIIIIIIII
        IIllll = IIllll ^ IIIlIIllIIlIIIl[30] * 150760 + -15690744
        continue
    elif IIllll + (IIIlIIllIIlIIIl[15] + IIIlIIllIIlIIIl[16] + 98246) == IIIlIIllIIlIIIl[28] * 26993 - IIIlIIllIIlIIIl[22] * 62544 + 2462341:
        for lIlIIlIll in IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\x89l;\xc6\x80', b'#\xac\x99\x9d')](IIIlIIllIIlIIIl[9] * 125248 + -18787199 - (IIIlIIllIIlIIIl[25] ** 2 * 1637 + IIIlIIllIIlIIIl[25] * 40047 + -21116141), -(IIIlIIllIIlIIIl[15] * 40648 - IIIlIIllIIlIIIl[14] * 18892 + -7223387), -(IIIlIIllIIlIIIl[20] * 42469 + IIIlIIllIIlIIIl[13] * 8446 + -4288015)):
            IIIllllIIll = ((IIIlIIllIIlIIIl[1] ^ IIIlIIllIIlIIIl[22]) + (IIIlIIllIIlIIIl[1] & IIIlIIllIIlIIIl[22]) * 2) * 41020 + -3760610
            while IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'\\\xe00\x10', b'T\xb7mo')](IIIlIIllIIlIIIl[7] * 32602 + IIIlIIllIIlIIIl[11] * 58988 + -13637393):
                if IIIllllIIll + (IIIlIIllIIlIIIl[3] * 34055 - IIIlIIllIIlIIIl[4] * 53873 + 2520885) == IIIlIIllIIlIIIl[30] * 53529 + IIIlIIllIIlIIIl[12] * 57106 + -7164053:
                    IIIllllIIll = IIIllllIIll ^ IIIlIIllIIlIIIl[0] ** 2 * 2878 + IIIlIIllIIlIIIl[0] * 10046 + -34025144
                    continue
                elif IIIllllIIll + (((IIIlIIllIIlIIIl[2] ^ IIIlIIllIIlIIIl[5]) + (IIIlIIllIIlIIIl[2] & IIIlIIllIIlIIIl[5]) * 2 ^ IIIlIIllIIlIIIl[17]) * 29089 + -2286652) == ((IIIlIIllIIlIIIl[17] >> 7 & 1) << 1) + ((IIIlIIllIIlIIIl[14] >> 5 & 1) << 17) + 8151794:
                    IIllIlllIIIll = IIIIIllIIlllIIl[IlllIIlll()['IlllIll'](b'\xf5\xdc\xf4\x97\xa7\xbb\xe9', b'\x92W\xe38\xf5\xaa\x04\xd2J\x16?e\xe3g\xddz', b';\xa9\xf2\x18\xa2-\x90\x98')](IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'c\t\x7fF_\xde\xf2', b'\xc12\xd0`')](IlIllIIIlIIIIII, IlllIIlll()['lIlllIllIIIlIl'](b'\xfb\xd0\xaf3\xe0W', b':^9\x06'))(IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'lH\xb1\xe9c\xc2\xcf', b'\n\x0fW\xa3')](llIIlIl + IlllIIlll()['lIlIIll'](b'\xa4', b'\xf8p\x11\x05') + IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xc5\xf4k', b'$D\x9c\x1d')](lIlIIlIll), IlllIIlll()['IlllIll'](b'\xe6\xaa\x8f\xbb}1', b'\x83\xc1)W>\xe8\xa1\xbe\x1e\xd3b\x0f\x0c%\x8e~', b';\xa9\xf2\x18\xa2-\x90\x99'))(IlllIIlll()['IIlIlllI'](b'\\\xd5\xf29\x0e', b'\xfa\xd2g['))), IlllIIlll()['IIlIlllI'](b'\t8\xa4\xaeDL', b'\x7f\xbb\x86\xe5'))()
                    IIIllllIIll = IIIllllIIll ^ ((IIIlIIllIIlIIIl[30] ^ IIIlIIllIIlIIIl[11]) + (IIIlIIllIIlIIIl[30] & IIIlIIllIIlIIIl[11]) * 2 ^ IIIlIIllIIlIIIl[26]) * 60595 + -21972938
                    continue
                elif IIIllllIIll + (IIIlIIllIIlIIIl[19] + IIIlIIllIIlIIIl[10] + 98301) == IIIlIIllIIlIIIl[9] * 14274 + IIIlIIllIIlIIIl[18] * 18131 + -416103:
                    lIIIlII = IIIIIllIIlllIIl[IlllIIlll()['lIlllIllIIIlIl'](b'{c\xc7Q\xe6v\xf2', b'\xa3\x01\xba\xd5')](lIIIIIIIII, IlllIIlll()['lIlIIll'](b'\xeb:\xde%\xa1zUB\xa5\xce', b'\xae\x95\xfa7'))(llIllIlIIllI)
                    break
                elif IIIllllIIll + (IIIlIIllIIlIIIl[27] * 586529 + -24535572) == ((IIIlIIllIIlIIIl[5] ^ IIIlIIllIIlIIIl[29]) + (IIIlIIllIIlIIIl[5] & IIIlIIllIIlIIIl[29]) * 2 ^ IIIlIIllIIlIIIl[4]) * 64833 + 2612522:
                    if lIIllllI:
                        IIllIlllIIIll = IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b'\xf1\x15\x9b\xdfK', b'\xc7\x8fa\x16')](((IIIlIIllIIlIIIl[7] >> 7 & 1) << 0) + ((IIIlIIllIIlIIIl[14] >> 1 & 1) << 14) + -16352)
                    IIIllllIIll = IIIllllIIll ^ (IIIlIIllIIlIIIl[25] * 997962 + -95990898 if IIIlIIllIIlIIIl[25] & 1 == 0 else IIIlIIllIIlIIIl[1] * 935580 + 769982)
                    continue
                elif IIIllllIIll + (IIIlIIllIIlIIIl[3] * 176997 + -28751865 if IIIlIIllIIlIIIl[3] & 1 == 1 else IIIlIIllIIlIIIl[27] * 930703 + 884889) == (IIIlIIllIIlIIIl[27] * 824414 + -31048448 if IIIlIIllIIlIIIl[27] & 1 == 0 else IIIlIIllIIlIIIl[13] * 729313 + -1018670):
                    IIIlllIIIlIIII = IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'00k\xff\x9aJ\x17', b'\t\n\x84\xb4')](IlllIllIl, IlllIIlll()['lIlIIll'](b'mpFg\x0bL\x80\x15\x8a', b'\xc7ym\x92'))(lIIIlII)
                    IIIllllIIll = IIIllllIIll ^ ((IIIlIIllIIlIIIl[1] ^ IIIlIIllIIlIIIl[23]) + (IIIlIIllIIlIIIl[1] & IIIlIIllIIlIIIl[23]) * 2) * 64333 + -5701280
                    continue
                elif IIIllllIIll + (IIIlIIllIIlIIIl[17] * 50608 - IIIlIIllIIlIIIl[1] * 11120 + -6792474) == IIIlIIllIIlIIIl[2] ** 2 * 4048 + IIIlIIllIIlIIIl[2] * 9598 + -176166003:
                    llIllIlIIllI = IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'6\x1d\xb9\x94\xa1', b'&\xb7\x03\xfa')]((lIIIIIllIIIlIl - llIIIlIIlI & ((IIIlIIllIIlIIIl[29] | IIIlIIllIIlIIIl[30]) - (IIIlIIllIIlIIIl[29] & IIIlIIllIIlIIIl[30])) * 31936 + -2810113 for lIIIIIllIIIlIl, llIIIlIIlI in IIIIIllIIlllIIl[IlllIIlll()['IIlIlllI'](b't\x0c\x85', b'\xcdm_\xcb')](IIIlllIIIlIIII, lIIlIllllIlI(IIIIIllIIlllIIl[IlllIIlll()['lIlIIll'](b'\x84|#', b'\xb7\x8b\xd9\xc3')](IIIlllIIIlIIII), IIllIlllIIIll))))
                    IIIllllIIll = IIIllllIIll ^ (IIIlIIllIIlIIIl[21] * 1035112 + 754486 if IIIlIIllIIlIIIl[21] & 1 == 1 else IIIlIIllIIlIIIl[16] * 186889 + -1026778)
                    continue
        IIllll = IIllll ^ ((IIIlIIllIIlIIIl[18] | IIIlIIllIIlIIIl[10]) - (IIIlIIllIIlIIIl[18] & IIIlIIllIIlIIIl[10])) * 26614 + -694173
        continue