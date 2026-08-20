import os
import re
import glob
import json
import base64
import subprocess
# import requests
from curl_cffi import requests
from playwright.sync_api import sync_playwright

# ป้องกัน Error หากไม่ได้ติดตั้ง pywidevine
try:
    from pywidevine.cdm import Cdm
    from pywidevine.device import Device
    from pywidevine.pssh import PSSH
except ImportError:
    pass

"""
================================================================================================
  CRUNCHYROLL DOWNLOADER V4 (THE PLAYWRIGHT ULTIMATE EDITION)
  --------------------------------------------------------------------------------------------
  ระบบเปิดเบราว์เซอร์จำลอง ดักฟัง Network ทะลวง Cloudflare และ 420 อย่างสมบูรณ์แบบ
================================================================================================
"""

# =====================================================================
# CONFIGURATION (ตั้งค่าแค่ลิงก์หนัง จบปิ๊ง!)
# =====================================================================
# 🎯 1. ใส่ลิงก์หน้าดูวิดีโอ (Episode URL) จากเว็บ Crunchyroll โดยตรง
EPISODE_URL = "https://www.crunchyroll.com/th/watch/GE00362277JAJP/the-crimson-warrior-of-glory"

# 🎯 2. ชื่อโฟลเดอร์และไฟล์ที่ต้องการเซฟ
FILE_NAME = "The Warrior Princess and the Barbaric King (2026) S01E12"
FLODER_NAME = "The Warrior Princess and the Barbaric King (2026) [imdb-tt36593277]/Season 01"
OUTPUT_DIR = f"./downloads/{FLODER_NAME}"

# 🎯 3. ตั้งค่าภาษาที่ต้องการโหลด
PREFERRED_SUBS = ["th-TH", "en-US"]

HEADERS = {
    "Cookie": "..."
}

# ค่าคงที่ระบบ (ไม่ต้องแก้)
LICENSE_URL = "https://www.crunchyroll.com/license/v1/license/widevine?specconform=true"
RE_PATH = "./N_m3u8DL-RE"
DECRYPTER_PATH = "./mp4decrypt"
FONT_NAME = "NotoSansThai-Regular.ttf"
FONT_DOWNLOAD_URL = "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSansThai/NotoSansThai-Regular.ttf"

CAPTURED_DATA = {
    "json": None,
    "auth": None,
    "cookie": None,
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# ตัวแปรเก็บซับที่โหลดเสร็จแล้ว
DOWNLOADED_SUBS = []

# =====================================================================
# MODULE 1: PLAYWRIGHT NETWORK INTERCEPTOR & SUBTITLE DOWNLOADER
# =====================================================================
def intercept_crunchyroll():
    print(f"\n[*] 0. กำลังเปิดระบบ Playwright สวมรอยเป็นเบราว์เซอร์มนุษย์ (Headless Mode)...")
    
    profile_dir = os.path.join(os.getcwd(), "playwright_profile")
    if not os.path.exists(OUTPUT_DIR): os.makedirs(OUTPUT_DIR)
    
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=False, # หรือจะลองเปลี่ยนเป็น True ถ้าไม่มี Cloudflare รบกวน
            args=["--mute-audio", "--disable-blink-features=AutomationControlled"]
        )
        page = browser.new_page()

        if HEADERS.get("Cookie") and HEADERS["Cookie"] != "ใส่_COOKIE_ของคุณตรงนี้":
            cookie_list = []
            for item in HEADERS["Cookie"].split(';'):
                if '=' in item:
                    k, v = item.strip().split('=', 1)
                    cookie_list.append({"name": k, "value": v, "domain": ".crunchyroll.com", "path": "/"})
            browser.add_cookies(cookie_list)
            print("    [+] ฉีด Cookie เข้าสู่เบราว์เซอร์จำลองเรียบร้อย")

        def handle_response(response):
            if "/playback/" in response.url and "/play" in response.url and response.request.method == "GET":
                try:
                    CAPTURED_DATA["json"] = response.json()
                    headers = response.request.headers
                    CAPTURED_DATA["auth"] = headers.get("authorization", "")
                    CAPTURED_DATA["cookie"] = headers.get("cookie", "")
                    CAPTURED_DATA["user_agent"] = headers.get("user-agent", CAPTURED_DATA["user_agent"])
                    print(f"\n    [+] ดักจับ API วิดีโอสำเร็จจาก: {response.url}")
                except: pass

        page.on("response", handle_response)
        
        try:
            page.goto(EPISODE_URL, wait_until="domcontentloaded")
            print("    [รอข้อมูล] กำลังให้เบราว์เซอร์วิ่งผ่าน Cloudflare และรอรับ JSON...")
            for i in range(1, 31): 
                if CAPTURED_DATA["json"]: break
                page.wait_for_timeout(1000)
                
            if CAPTURED_DATA["json"]:
                # 🚀 จุดเปลี่ยนสำคัญ: ใช้ Playwright โหลดซับไตเติ้ลในขณะที่เบราว์เซอร์ยังเปิดอยู่!
                print("    [*] กำลังใช้ Playwright โหลดซับไตเติ้ลจากภายในเบราว์เซอร์...")
                subs_data = CAPTURED_DATA["json"].get("subtitles", {})
                for lang_key in PREFERRED_SUBS:
                    found_key = next((k for k in subs_data.keys() if k.lower() == lang_key.lower()), None)
                    if found_key:
                        sub_url = subs_data[found_key]["url"]
                        standard_lang = map_language_code(found_key)
                        sub_dest = os.path.join(OUTPUT_DIR, f"encrypted_temp_sub_{standard_lang}.ass")

                        try:
                            # 🎯 สั่งเบราว์เซอร์ยิง Request (ผ่าน Cloudflare แน่นอน 100%)
                            sub_response = page.context.request.get(sub_url)
                            with open(sub_dest, 'wb') as f:
                                f.write(sub_response.body())
                            print(f"        -> โหลดซับไทเทิล ({standard_lang}) สำเร็จ!")
                            DOWNLOADED_SUBS.append({"file": sub_dest, "lang": standard_lang})
                        except Exception as e:
                            print(f"        -> [Error] โหลดซับล้มเหลว: {e}")
            else:
                print("    [-] หมดเวลาดักจับข้อมูล (Timeout)")
                
        except Exception as e:
            print(f"    [-] เกิดข้อผิดพลาดในเบราว์เซอร์: {e}")
        finally:
            browser.close()

# =====================================================================
# MODULE 2: DATA EXTRACTION
# =====================================================================
def ensure_font_exists():
    if not os.path.exists(FONT_NAME):
        try:
            r = requests.get(FONT_DOWNLOAD_URL, impersonate="chrome120", timeout=15)
            # r = requests.get(FONT_DOWNLOAD_URL, timeout=15)
            with open(FONT_NAME, 'wb') as f: f.write(r.content)
            return True
        except: return False
    return True

def map_language_code(lang_code):
    mapping = {
        "th": "tha", "tha": "tha", "th-th": "tha",
        "ja": "jpn", "jpn": "jpn", "ja-jp": "jpn",
        "en": "eng", "eng": "eng", "en-us": "eng",
    }
    return mapping.get(lang_code.lower(), "und")

def extract_mpd():
    data = CAPTURED_DATA["json"]
    mpd_url = ""
    if not data: return "", "jpn"

    try:
        if "hardSubs" in data and "none" in data["hardSubs"] and "url" in data["hardSubs"]["none"]:
            mpd_url = data["hardSubs"]["none"]["url"]
        elif "url" in data and data["url"]:
            mpd_url = data["url"]
        elif "streams" in data:
            dash_streams = data["streams"].get("adaptive_dash", {})
            first_key = list(dash_streams.keys())[0]
            mpd_url = dash_streams.get("none", dash_streams.get("", dash_streams[first_key]))["url"]
            
        if mpd_url: print("    [+] ค้นพบลิงก์ Clean MPD สำเร็จ!")
        else: print("    [-] ข้อผิดพลาด: ไม่พบลิงก์ MPD ในข้อมูล JSON")
    except: pass

    master_lang = map_language_code(data.get("audioLocale", "ja-JP"))
    return mpd_url, master_lang

# =====================================================================
# MODULE 3: MEDIA PROCESSING (DRM & MUXING)
# =====================================================================
def main():
    has_font = ensure_font_exists()
    
    for f in glob.glob(os.path.join(OUTPUT_DIR, "encrypted_temp*")):
        try: os.remove(f)
        except: pass
    subprocess.run("rm -rf Logs/* decrypted_audio*", shell=True, stderr=subprocess.DEVNULL)

    # 🚀 เริ่มการดักฟังและโหลดซับผ่าน Playwright
    intercept_crunchyroll()
    
    if not CAPTURED_DATA["json"]:
        print("[-] โปรแกรมหยุดทำงาน เนื่องจากดักข้อมูลไม่สำเร็จ")
        return

    clean_mpd_url, master_audio_lang = extract_mpd()

    print("\n[*] 1. ส่งข้อมูลให้ N_m3u8DL-RE ดาวน์โหลด...")
    download_cmd = [
        RE_PATH, clean_mpd_url,
        "--save-name", "encrypted_temp",
        "--save-dir", OUTPUT_DIR,
        "--tmp-dir", OUTPUT_DIR,
        
        "-ds", ".*",
        "--skip-merge", "false",
        "--thread-count", "16",

        # ใส่ Headers ให้ครบถ้วน ป้องกัน CDN Tarpit
        "-H", f"User-Agent: {CAPTURED_DATA['user_agent']}",
        "-H", "Origin: https://www.crunchyroll.com",
        "-H", "Referer: https://www.crunchyroll.com/",
        "-H", f"Authorization: {CAPTURED_DATA['auth']}",
        "-H", f"Cookie: {CAPTURED_DATA['cookie']}"
    ]
    my_env = os.environ.copy()
    my_env["DOTNET_SYSTEM_NET_DISABLEIPV6"] = "1"

    try:
            subprocess.run(download_cmd, env=my_env, check=True)
    except Exception as e:
        print(f"[-] เกิดข้อผิดพลาดในการรัน N_m3u8DL-RE: {e}")
    # subprocess.run(download_cmd)

    print("\n[*] 2. ควานหาล็อกเพื่อสกัดค่า PSSH...")
    extracted_pssh = None
    if os.path.exists("./Logs"):
        log_files = glob.glob(os.path.join("./Logs", "*.log"))
        if log_files:
            latest_log = max(log_files, key=os.path.getmtime)
            with open(latest_log, 'r', encoding='utf-8') as f:
                match = re.search(r"PSSH\(WV\):\s*([A-Za-z0-9+/=]+)", f.read())
                if match: 
                    extracted_pssh = match.group(1).strip()
                    print("[+] สกัด PSSH สำเร็จ")

    if not extracted_pssh:
        print("[-] ข้อผิดพลาด: ไม่พบค่า PSSH ระบบอาจจะเป็น AES-128 หรือไฟล์ล็อกหาย")
        return

    print("[*] 3. ส่ง PSSH ไปขอรับคีย์ถอดรหัส (ด้วย Token และ Cookie ที่ดักมา)...")
    try:
        device = Device.load("./device.wvd") 
        cdm = Cdm.from_device(device)
        session_id = cdm.open()
        keys_list = []
        
        challenge = cdm.get_license_challenge(session_id, PSSH(extracted_pssh))
        
        video_token = ""
        content_id = ""
        match_token = re.search(r'playbackGuid=([a-zA-Z0-9\-]+)', clean_mpd_url)
        if match_token: video_token = match_token.group(1)
        match_cid = re.search(r'manifest/([a-zA-Z0-9]+)/', clean_mpd_url)
        if match_cid: content_id = match_cid.group(1)
            
        license_headers = {
            "User-Agent": CAPTURED_DATA["user_agent"],
            "Authorization": CAPTURED_DATA["auth"],
            "Cookie": CAPTURED_DATA["cookie"],
            "Content-Type": "application/octet-stream",
            "x-cr-content-id": content_id,
            "x-cr-video-token": video_token
        }
        
        # 🚀 เติม impersonate="chrome120" ตรงนี้สำคัญมาก! 
        # เพื่อหลอก Cloudflare ว่า Chrome เป็นคนขอยื่นเอาคีย์ถอดรหัส ไม่ใช่บอท Python
        response = requests.post(LICENSE_URL, data=challenge, headers=license_headers, impersonate="chrome120", timeout=15)
        # response = requests.post(LICENSE_URL, data=challenge, headers=license_headers, timeout=15)
        
        if response.status_code == 200:
            actual_license = base64.b64decode(response.text.strip())
            cdm.parse_license(session_id, actual_license)
            for key in cdm.get_keys(session_id):
                if hasattr(key, 'type') and str(key.type) != 'CONTENT': continue
                kid_hex = key.kid.hex() if isinstance(key.kid, bytes) else key.kid.hex
                key_hex = key.key.hex()
                print(f"[+] KEY FOUND: {kid_hex}:{key_hex}")
                keys_list.append((kid_hex, key_hex))
        else:
            print(f"[-] License Error: {response.status_code}")
        cdm.close(session_id)
    except Exception as e:
        print(f"[-] Error ร้ายแรงในการขอ License: {e}")
        return

    if not keys_list: return

    print("\n[*] 4. กระบวนการปลดล็อกออฟไลน์ด้วย mp4decrypt...")
    raw_videos, raw_audios = [], []
    for file in os.listdir(OUTPUT_DIR):
        full_path = os.path.join(OUTPUT_DIR, file)
        if "encrypted_temp" in file:
            if file.endswith((".mp4", ".ts")) and "audio" not in file.lower(): raw_videos.append(full_path)
            elif file.endswith(".m4a") or (file.endswith((".mp4", ".ts")) and "audio" in file.lower()): raw_audios.append(full_path)

    video_src = raw_videos[0] if raw_videos else None
    if not video_src: return

    decrypt_args = []
    for kid, key in keys_list: decrypt_args.extend(["--key", f"{kid}:{key}"])

    video_out = os.path.join(OUTPUT_DIR, "decrypted_video.mp4")
    subprocess.run([DECRYPTER_PATH] + decrypt_args + [video_src, video_out], check=True)
    
    audio_list = []
    for idx, a_src in enumerate(raw_audios):
        lang = master_audio_lang
        match = re.search(r'\.([a-zA-Z]{2,5})\.(m4a|mp4)$', a_src.lower())
        if match: lang = map_language_code(match.group(1))
        
        a_out = os.path.join(OUTPUT_DIR, f"decrypted_audio_{lang}_{idx}.m4a")
        subprocess.run([DECRYPTER_PATH] + decrypt_args + [a_src, a_out], check=True)
        audio_list.append({"file": a_out, "lang": lang, "tmp": a_src})

    print("\n[*] 5. มัดรวมร่างด้วย ffmpeg...")
    final_output_path = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv")
    
    mux_cmd = ["ffmpeg", "-y", "-i", video_out]
    for a in audio_list: mux_cmd.extend(["-i", a["file"]])
    for s in DOWNLOADED_SUBS: mux_cmd.extend(["-i", s["file"]])

    mux_cmd.extend(["-map", "0:v:0"])
    
    for idx, a in enumerate(audio_list):
        input_idx = idx + 1
        mux_cmd.extend([
            "-map", f"{input_idx}:a:0",
            f"-metadata:s:a:{idx}", f"language={a['lang']}",
            f"-metadata:s:a:{idx}", f"title={a['lang'].upper()} Audio",
            f"-metadata:s:a:{idx}", f"handler_name={a['lang'].upper()} Audio",
            f"-disposition:a:{idx}", "default" if idx == 0 else "0"          
        ])
        
    for idx, s in enumerate(DOWNLOADED_SUBS):
        input_idx = 1 + len(audio_list) + idx
        mux_cmd.extend([
            "-map", f"{input_idx}:s:0",
            f"-metadata:s:s:{idx}", f"language={s['lang']}",
            f"-metadata:s:s:{idx}", f"title={s['lang'].upper()} Subtitle",
            f"-metadata:s:s:{idx}", f"handler_name={s['lang'].upper()} Subtitle",
            f"-disposition:s:{idx}", "default" if idx == 0 else "0"
        ])
        
    if has_font and os.path.exists(FONT_NAME):
        mux_cmd.extend(["-attach", FONT_NAME, "-metadata:s:t:0", "mimetype=application/x-truetype-font"])
        
    mux_cmd.extend(["-c", "copy", final_output_path])

    try:
        subprocess.run(mux_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("-" * 50)
        print(f"[+] ยินดีด้วยครับ! ไฟล์วิดีโอตัวเต็มอยู่ที่: {final_output_path}")
        
        cleanup = [video_src, video_out] + [a["file"] for a in audio_list] + [a["tmp"] for a in audio_list] + [s["file"] for s in DOWNLOADED_SUBS]
        for tmp in set(cleanup):
            if os.path.exists(tmp): os.remove(tmp)
    except: pass

if __name__ == "__main__":
    main()