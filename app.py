from flask import Flask, request, jsonify
import hmac
import hashlib
import requests
import string
import random
from Crypto.Cipher import AES
import json
from protobuf_decoder.protobuf_decoder import Parser
import time
import urllib3
import concurrent.futures
import threading
import os

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)

# ---------------- CONFIG ---------------- #
hex_key = "3265653434383139653962343539383834353134313036376232383136323138373464306435643761663964386637653030633165353437313562353764316533"
key = bytes.fromhex(hex_key)

# Render এ Environment Variable: FF_LOGIN_IP
LOGIN_IP = os.getenv("FF_LOGIN_IP", "59.152.5.188")

MAIN_KEY = b'Yg&tc%DEuh6%Zc^8'
MAIN_IV  = b'6oyZDr22E3ychjM%'

REGION_LANG = {
    "ME": "ar", "IND": "hi", "ID": "id", "VN": "vi", "TH": "th",
    "BD": "bn", "PK": "ur", "TW": "zh", "EU": "en", "RU": "ru",
    "NA": "en", "SAC": "es", "BR": "pt"
}
REGION_URLS = {
    "IND": "https://client.ind.freefiremobile.com/",
    "ID": "https://clientbp.ggblueshark.com/",
    "BR": "https://client.us.freefiremobile.com/",
    "ME": "https://clientbp.common.ggbluefox.com/",
    "VN": "https://clientbp.ggblueshark.com/",
    "TH": "https://clientbp.common.ggbluefox.com/",
    "RU": "https://clientbp.ggblueshark.com/",
    "BD": "https://clientbp.ggblueshark.com/",
    "PK": "https://clientbp.ggblueshark.com/",
    "SG": "https://clientbp.ggblueshark.com/",
    "NA": "https://client.us.freefiremobile.com/",
    "SAC": "https://client.us.freefiremobile.com/",
    "EU": "https://clientbp.ggblueshark.com/",
    "TW": "https://clientbp.ggblueshark.com/"
}

def get_region_url(region_code):
    return REGION_URLS.get(region_code)

thread_local = threading.local()

def get_session():
    if not hasattr(thread_local, "session"):
        thread_local.session = requests.Session()
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        retry_strategy = Retry(total=2, backoff_factor=0.5,
                               status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry_strategy,
                              pool_connections=100, pool_maxsize=100)
        thread_local.session.mount("http://", adapter)
        thread_local.session.mount("https://", adapter)
    return thread_local.session

# ---------------- PROTOBUF ---------------- #
def EnC_Vr(N):
    H = []
    while True:
        b = N & 0x7F
        N >>= 7
        if N: b |= 0x80
        H.append(b)
        if not N: break
    return bytes(H)

def pb_encode(fields):
    p = bytearray()
    for f, v in fields.items():
        if isinstance(v, bool):
            p.extend(EnC_Vr((f << 3) | 0)); p.extend(EnC_Vr(1 if v else 0))
        elif isinstance(v, int):
            p.extend(EnC_Vr((f << 3) | 0)); p.extend(EnC_Vr(v))
        elif isinstance(v, str):
            d = v.encode(); p.extend(EnC_Vr((f << 3) | 2)); p.extend(EnC_Vr(len(d))); p.extend(d)
        elif isinstance(v, (bytes, bytearray)):
            d = bytes(v); p.extend(EnC_Vr((f << 3) | 2)); p.extend(EnC_Vr(len(d))); p.extend(d)
    return bytes(p)

# ---------------- AES ---------------- #
def aes_encrypt(k, iv, plain):
    pl = 16 - (len(plain) % 16)
    return AES.new(k, AES.MODE_CBC, iv).encrypt(plain + bytes([pl] * pl))

def aes_decrypt(k, iv, cipher):
    d = AES.new(k, AES.MODE_CBC, iv).decrypt(cipher)
    pl = d[-1]
    if 1 <= pl <= 16:
        d = d[:-pl]
    return d

def encrypt_api(plain_hex):
    return aes_encrypt(MAIN_KEY, MAIN_IV, bytes.fromhex(plain_hex)).hex()

# ---------------- MAJOR LOGIN ---------------- #
def build_major_login_payload(access_token, open_id):
    P = {}
    P[3]  = time.strftime("%Y-%m-%d %H:%M:%S")
    P[4]  = "free fire"
    P[5]  = 1
    P[7]  = "1.132.9"
    P[8]  = "Android OS 14 / API-34 (UP1A.231005.007/V816.0.15.0.UNQMIXM)"
    P[9]  = "Handheld"
    P[10] = "Grameenphone"
    P[11] = "CarrierDataNetwork"
    P[12] = 1666
    P[13] = 750
    P[14] = "352"
    P[15] = "ARM64 FP ASIMD AES | 2400 | 8"
    P[16] = 5563
    P[17] = "Mali-G57 MC2"
    P[18] = "OpenGL ES 3.2 v1.r32p1-01eac0.0a0b917d9265b4c01be9925306306139"
    P[19] = "Google|9cc73f7a-91f6-40f6-87ec-5b67e597eb8c"
    P[20] = LOGIN_IP
    P[21] = "en"
    P[22] = open_id
    P[23] = "8"
    P[24] = "Handheld"
    P[25] = "Xiaomi 2312DRAABI"
    P[26] = "BD"
    P[29] = access_token
    P[30] = 1
    P[41] = "Grameenphone"
    P[42] = "Cellular"
    P[57] = "7428b253defc164018c604a1ebbfebdf"
    P[60] = 109685
    P[61] = 58294
    P[62] = 797
    P[63] = 18000
    P[64] = 58818
    P[65] = 109685
    P[66] = 58818
    P[67] = 109685
    P[73] = 2
    P[74] = "/data/app/~~cqQgpdMykLQEM3odipXatw==/com.dts.freefireth-G6e5yOt1dtuXG5Ambhj18g==/lib/arm64"
    P[76] = 1
    P[77] = "b8e0cd5e295eee42f5860d3c86e483dd|/data/app/~~cqQgpdMykLQEM3odipXatw==/com.dts.freefireth-G6e5yOt1dtuXG5Ambhj18g==/base.apk"
    P[78] = 3
    P[79] = 2
    P[81] = "64"
    P[83] = "2019121229"
    P[85] = 3
    P[86] = "OpenGLES2"
    P[87] = 4095
    P[88] = 8
    P[89] = b"FwQVTgUPX1UaUllDDwcWCRBpWAUOUgsvA1snWlBaO1kFYg=="
    P[90] = "Dhaka"
    P[91] = "C"
    P[92] = 8043
    P[93] = "android"
    P[94] = "KqsHT4XbSZhqerDNUhjbS3DxG/4+I62zQU2tZFJN91kBUICAlZ5yujshLKvjlk/KiShfKfis8EeB1PMhFHIodWPncZC4fCHYF3TcTwNj95aWY/S3"
    P[95] = 111207
    P[96] = '{"cur_rate":[60,90,120],"support_etc2":false}'
    P[97] = 1
    P[98] = 1
    P[99] = "4"
    P[100] = "4"
    P[102] = "GQ]        e"
    P[103] = 1
    P[104] = 45174
    P[105] = 1
    P[106] = "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|a4332cb1c1a84e51dd77441e4856ed5a"
    P[107] = "1.9393e7b8e53e8aeb"
    return aes_encrypt(MAIN_KEY, MAIN_IV, pb_encode(P))

def major_login(payload):
    url = "https://loginbp.ppmainecoonghj.com/MajorLogin"
    headers = {
        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "X-GA-SV": str(int(time.time())),
        "Authorization": "Bearer ",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB55",
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2018.4.12f1",
    }
    try:
        r = requests.post(url, headers=headers, data=payload, verify=False, timeout=20)
    except Exception as e:
        print(f"[major_login] {e}")
        return None
    if r.status_code not in (200, 201) or not r.content:
        print(f"[major_login] HTTP {r.status_code}")
        return None
    return r.content

def strip_prefix(data):
    return data[64:] if len(data) > 64 else data

def extract_login_data(ml_response):
    strategies = []
    try:
        strategies.append(("raw", Parser().parse(ml_response.hex())))
    except Exception:
        pass
    try:
        strategies.append(("strip", Parser().parse(strip_prefix(ml_response).hex())))
    except Exception:
        pass
    for skip in (0, 16, 32, 64):
        try:
            body = ml_response[skip:]
            if len(body) % 16 != 0:
                continue
            dec = aes_decrypt(MAIN_KEY, MAIN_IV, body)
            strategies.append((f"aes_{skip}", Parser().parse(dec.hex())))
        except Exception:
            pass
    for method, parsed in strategies:
        if not parsed:
            continue
        try:
            for item in parsed:
                if item.field == 8 and item.wire_type == "string":
                    s = item.data
                    if isinstance(s, str) and s.count(".") == 2 and len(s) > 50:
                        url_raw = None
                        for it2 in parsed:
                            if it2.field == 10 and it2.wire_type == "string":
                                url_raw = it2.data
                                break
                        print(f"[extract] JWT found via {method}")
                        return {"jwt": s, "url": url_raw, "method": method}
        except Exception:
            continue
    return None

# ---------------- ACCOUNT CREATE ---------------- #
def generate_random_name(prefix):
    chars = string.ascii_letters + string.digits
    return prefix + ''.join(random.choice(chars) for _ in range(6)).upper()

def generate_password():
    chars = string.ascii_letters + string.digits
    return f"NAJMI-{''.join(random.choice(chars) for _ in range(9)).upper()}-CORE"

def create_single_account(args):
    prefix, region = args
    for _ in range(3):
        try:
            r = create_acc(region, prefix)
            if r and r.get("status") == "full_login":
                return r
            time.sleep(1)
        except Exception as e:
            print(f"[create_single] {e}")
            time.sleep(1)
    return None

def create_acc(region, prefix):
    password = generate_password()
    session = get_session()

    # 1) Guest register
    data = f"password={password}&client_type=2&source=2&app_id=100067"
    sig = hmac.new(key, data.encode(), hashlib.sha256).hexdigest()
    url = "https://100067.connect.garena.com/oauth/guest/register"
    headers = {
        "User-Agent": "GarenaMSDK/4.0.19P8(ASUS_Z01QD ;Android 12;en;US;)",
        "Authorization": "Signature " + sig,
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept-Encoding": "gzip",
        "Connection": "Keep-Alive",
    }
    try:
        r = session.post(url, headers=headers, data=data, timeout=30)
        uid = r.json().get("uid")
        if not uid:
            print("[register] no uid")
            return None
    except Exception as e:
        print(f"[register] {e}")
        return None

    # 2) Token grant
    url2 = "https://100067.connect.garena.com/oauth/guest/token/grant"
    headers2 = {
        "Accept-Encoding": "gzip",
        "Connection": "Keep-Alive",
        "Content-Type": "application/x-www-form-urlencoded",
        "Host": "100067.connect.garena.com",
        "User-Agent": "GarenaMSDK/4.0.19P8(ASUS_Z01QD ;Android 12;en;US;)",
    }
    body = {"uid": uid, "password": password, "response_type": "token",
            "client_type": "2", "client_secret": key, "client_id": "100067"}
    try:
        r2 = session.post(url2, headers=headers2, data=body, timeout=30)
        j2 = r2.json()
        open_id = j2.get("open_id")
        access_token = j2.get("access_token")
        if not open_id or not access_token:
            print("[token] missing open_id/token")
            return None
    except Exception as e:
        print(f"[token] {e}")
        return None

    # 3) MajorLogin
    try:
        payload = build_major_login_payload(access_token, open_id)
        ml = major_login(payload)
        if not ml:
            print("[majorlogin] empty response")
            return None
        login_data = extract_login_data(ml)
        if not login_data:
            print("[extract] JWT not found")
            return None

        # 4) GetLoginData (verify)
        jwt = login_data["jwt"]
        server = login_data["url"] or get_region_url(region) or "https://clientbp.ggblueshark.com"
        if not server.startswith("http"):
            server = "https://" + server
        gld_url = f"{server.rstrip('/')}/GetLoginData"
        gld_headers = {
            "Authorization": f"Bearer {jwt}",
            "X-Unity-Version": "2018.4.12f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB55",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "UnityPlayer/2018.4.12f1",
        }
        gld_payload = aes_encrypt(MAIN_KEY, MAIN_IV, pb_encode({1: 1}))
        try:
            session.post(gld_url, headers=gld_headers, data=gld_payload, verify=False, timeout=20)
        except Exception as e:
            print(f"[getlogindata] {e}")

        return {
            "uid": str(uid),
            "password": password,
            "name": generate_random_name(prefix),
            "region": region,
            "status": "full_login",
        }
    except Exception as e:
        print(f"[create_acc] {e}")
        return None

# ---------------- ROUTES ---------------- #
@app.route("/gen", methods=["GET"])
def generate_accounts():
    name = request.args.get("name", "HUSTLER")
    count = request.args.get("count", "1")
    region = request.args.get("region", "IND").upper()
    try:
        count = max(1, min(int(count), 15))
    except ValueError:
        count = 1
    if region not in REGION_LANG:
        region = "IND"

    results = []
    attempts = 0
    max_attempts = count * 10

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        while len(results) < count and attempts < max_attempts:
            batch = min(count - len(results), 5)
            futures = [ex.submit(create_single_account, (name, region)) for _ in range(batch)]
            for f in concurrent.futures.as_completed(futures):
                attempts += 1
                r = f.result()
                if r and r.get("status") == "full_login":
                    results.append(r)
                if len(results) >= count:
                    break
            if len(results) < count:
                time.sleep(2)

    return jsonify({
        "success": True,
        "total_requested": count,
        "total_created": len(results),
        "accounts": results,
        "attempts_made": attempts,
        "login_ip": LOGIN_IP,
    })

@app.route("/")
def home():
    return jsonify({
        "message": "FreeFire Account Generator API",
        "endpoint": "/gen?name=NAME&count=COUNT&region=REGION",
        "max_count": 15,
        "regions": list(REGION_LANG.keys()),
        "login_ip_env": "FF_LOGIN_IP",
    })

@app.route("/health")
def health():
    return jsonify({"status": "healthy"})

# ---------------- RUN ---------------- #
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    app.run(host="0.0.0.0", port=port, debug=False)