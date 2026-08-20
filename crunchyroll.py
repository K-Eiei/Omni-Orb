import os
import re
import glob
import json
import base64
# import requests
import subprocess
from curl_cffi import requests

# ป้องกัน Error หากคนที่รันเจอระบบแบบ AES-128 แล้วไม่ได้ติดตั้ง pywidevine ไว้
try:
    from pywidevine.cdm import Cdm
    from pywidevine.device import Device
    from pywidevine.pssh import PSSH
except ImportError:
    pass

"""
================================================================================================
  CRUNCHYROLL DOWNLOADER V2 (THE BULLETPROOF EDITION)
  --------------------------------------------------------------------------------------------
  ระบบดาวน์โหลดสตรีมมิ่งพร้อมทะลวง Cloudflare และปลดล็อก Widevine DRM แบบอัตโนมัติ
================================================================================================

[ 🛠️ หลักการทำงาน (The Core Logic) ]
ทำไมเราถึงใช้ "api.json" แทนที่จะให้ Python ยิง Request ตรงๆ?
    - ปัญหา: เซิร์ฟเวอร์ของ Crunchyroll มีระบบ Cloudflare WAF (Web Application Firewall) คอยจับผิด
      ถ้าเราใช้ Python (`requests`) ยิงไปขอข้อมูล (API_PLAY_URL) ตรงๆ Cloudflare จะรู้ทันทีว่านี่คือ "บอท" 
      และจะบล็อกด้วย Error 403 (Forbidden) หรือ 420 (Too Many Requests) ทันที
    - ทางออก (Social Engineering): เราใช้ "Google Chrome" ซึ่งเป็นเบราว์เซอร์จริงของมนุษย์ เดินผ่าน
      ด่าน Cloudflare เข้าไปดึงข้อมูล (Response JSON) แล้วเราก๊อปปี้ข้อมูลนั้นมาเซฟเป็น `api.json` 
      จากนั้นให้สคริปต์ Python "อ่านจากไฟล์ในเครื่อง" แทนการวิ่งไปคุยกับเซิร์ฟเวอร์
    - ผลลัพธ์: Python ได้ข้อมูลครบถ้วนโดยไม่ต้องเสี่ยงโดนบล็อก (Bypass Rate Limit 100%)

[ 🔍 วิธีหาข้อมูลต่างๆ เพื่อป้อนให้สคริปต์ ]
1. การเตรียมไฟล์ `api.json` (หัวใจหลักของสคริปต์)
    - เปิด Google Chrome ไปที่หน้าวิดีโอ (EP) ที่ต้องการดาวน์โหลด
    - กด F12 -> แถบ Network -> ช่อง Filter พิมพ์คำว่า `play`
    - มองหา Request ชื่อยาวๆ (ที่ลงท้ายด้วยการระบุข้อมูลวิดีโอ)
    - คลิกไปที่แถบ "Response" -> ก๊อปปี้ข้อความ (JSON) ทั้งหมด 
    - นำมาวางในไฟล์ที่ชื่อ `api.json` (วางไว้โฟลเดอร์เดียวกับสคริปต์)

2. MPD_URL (ไม่ต้องหาเองแล้ว!)
    - หน้าที่: ไฟล์ XML (.mpd) คือ "แผนที่" ที่บอก CDN ว่าไฟล์วิดีโอและเสียงถูกซอยย่อยเก็บไว้ที่ไหนบ้าง
    - สคริปต์จะทำการ "สกัด" ลิงก์ MPD ออกมาจาก `api.json` ให้อัตโนมัติ โดยมีลอจิกในการวิ่งเข้าไปหา
      หมวดหมู่ `hardSubs -> none` เพื่อดึงวิดีโอแบบ "Clean (ไม่มีซับฝัง)" มาให้ใช้งานโดยไม่ต้องตั้งค่าในเว็บ

3. LICENSE_URL
    - หน้าที่: เซิร์ฟเวอร์สำหรับแจก "กุญแจ (Key)" ปลดล็อกวิดีโอที่ถูกเข้ารหัสแบบ Widevine DRM
    - ค่าคงที่: ของ Crunchyroll จะใช้ลิงก์ `https://www.crunchyroll.com/license/v1/license/widevine?specconform=true` เสมอ

4. AUTHORIZATION TOKEN & COOKIE (จำเป็นมากสำหรับการขอ License!)
    - แม้เราจะไม่ใช้ยิง API แล้ว แต่เราต้องแนบ "บัตรผ่าน" นี้ไปให้ `LICENSE_URL` เพื่อยืนยันตัวตน
      ไม่งั้นเซิร์ฟเวอร์จะไม่ยอมแจกกุญแจปลดล็อก (PSSH) ให้เรา
    - กด F12 -> แถบ Network -> ดูที่ไฟล์ `play` (หรือไฟล์อะไรก็ได้)
    - แถบ "Headers" เลื่อนลงมาที่ Request Headers 
    - ก๊อปปี้ค่า `Authorization` (Bearer ...) และ `Cookie` มาอัปเดตในโค้ดเสมอ (ถ้าของเก่าหมดอายุ)

[ ⚙️ Flow การทำงานของสคริปต์ ]
1. อ่านไฟล์ `api.json` -> แกะลิงก์ Clean MPD และลิงก์ซับไทเทิลทุกภาษา
2. ดาวน์โหลดซับไทเทิล (Ass) บันทึกลงเครื่อง
3. โยน MPD_URL ให้โปรแกรม `N_m3u8DL-RE` ไปดูดไฟล์ภาพและเสียงแบบ 100% Quality 
   (ใช้พารามิเตอร์ `--select-video best` และ `--select-audio best` ป้องกันบัคไฟล์หาย)
4. สกัดค่า `PSSH` จากล็อกการดาวน์โหลด แล้ววิ่งไปขอคีย์ที่ `LICENSE_URL`
5. โยนคีย์ให้ `mp4decrypt` ถอดรหัสไฟล์วิดีโอ/เสียงที่ถูกล็อก
6. ส่งให้ `ffmpeg` มัดรวมร่าง (Mux) ภาพ + เสียง + ซับไทเทิล ออกมาเป็นไฟล์ `.mkv` ที่สมบูรณ์แบบ
================================================================================================
"""

"""
=======================================================================
  CONFIGURATION (ตั้งค่าก่อนรันสคริปต์)
=======================================================================
"""
# 1. LICENSE URL
LICENSE_URL = "https://www.crunchyroll.com/license/v1/license/widevine?specconform=true"

# 2. MPD URL (สามารถใส่ลิงก์อะไรก็ได้ เพราะเดี๋ยวสคริปต์จะไปดึงลิงก์ Clean จาก API มาแทนที่ให้เอง)
MPD_URL = ""

# 3. API PLAY URL
API_PLAY_URL = ""

# 🎯 เลือกภาษาซับไทเทิลที่ต้องการ (โหลดอัตโนมัติ)
PREFERRED_SUBS = ["th-TH", "en-US"]

# 4. HEADERS & TOKEN
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Origin": "https://www.crunchyroll.com",
    "Referer": "https://www.crunchyroll.com/",
    
    # ใส่ Token และ Cookie ของคุณให้ครบถ้วน
    "Authorization": "...",
    "Cookie": "...",

    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "cross-site",
    "Accept": "*/*",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-US,en;q=0.9,th;q=0.8"
}

# 5. OUTPUT SETTINGS
FILE_NAME = "The Warrior Princess and the Barbaric King (2026) S01E12"
FLODER_NAME = "The Warrior Princess and the Barbaric King (2026) [imdb-tt36593277]/Season 01"
OUTPUT_DIR = f"./downloads/{FLODER_NAME}"

RE_PATH = "./N_m3u8DL-RE"
DECRYPTER_PATH = "./mp4decrypt"
FONT_NAME = "NotoSansThai-Regular.ttf"
FONT_DOWNLOAD_URL = "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSansThai/NotoSansThai-Regular.ttf"

# =====================================================================
# MAIN PROCESS SYSTEM
# =====================================================================

def ensure_font_exists():
    if not os.path.exists(FONT_NAME):
        print(f"[*] กำลังดาวน์โหลดฟอนต์ {FONT_NAME} เพื่อเตรียมฝังแก้สระลอย/Tofu...")
        try:
            r = requests.get(FONT_DOWNLOAD_URL, impersonate="edge101")
            r.raise_for_status()
            with open(FONT_NAME, 'wb') as f:
                f.write(r.content)
            print(f"    [+] ดาวน์โหลดฟอนต์สำเร็จ")
            return True
        except Exception as e:
            print(f"    [-] ไม่สามารถโหลดฟอนต์ได้: {e}")
            return False
    return True

def map_language_code(lang_code):
    mapping = {
        "th": "tha", "tha": "tha", "th-th": "tha",
        "ja": "jpn", "jpn": "jpn", "ja-jp": "jpn",
        "en": "eng", "eng": "eng", "en-us": "eng",
        "ko": "kor", "kor": "kor", "ko-kr": "kor",
        "zh": "chi", "chi": "chi", "zh-cn": "chi", "zh-tw": "chi"
    }
    return mapping.get(lang_code.lower(), "und")

def fetch_api_data():
    """ 🎯 ฟังก์ชันดึงข้อมูล (สกัด Clean MPD จากไฟล์ JSON โดยตรง) """
    global MPD_URL
    downloaded_subs = []
    master_lang = "jpn"
    data = None

    # 🚀 THE BULLETPROOF METHOD: ใช้ api.json ทะลวง 420
    if os.path.exists("api.json"):
        print("\n[*] 0.5 ตรวจพบไฟล์ 'api.json' จะดึงซับไทเทิลจากไฟล์นี้ (ทะลวง 420 ได้ 100%)")
        try:
            with open("api.json", "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            print(f"    [-] อ่านไฟล์ api.json พลาด: {e}")
            
    # 🌐 ถ้าไม่มีไฟล์ ค่อยยิง API แบบเดิม
    elif API_PLAY_URL:
        print(f"\n[*] 0.5 กำลังยิง API เพื่อดึงซับไทเทิล...")
        try:
            api_headers = HEADERS.copy()
            api_headers["Accept-Encoding"] = "gzip, deflate"
            
            response = requests.get(API_PLAY_URL, headers=api_headers)
            
            if response.status_code == 420:
                print("    [!!!] โดนบล็อก 420: ยิง Request ซ้ำเร็วเกินไป (Double Request)")
                print("    [!!!] วิธีแก้ 1: รอ 1 นาทีก่อนรันสคริปต์")
                print("    [!!!] วิธีแก้ 2: ก๊อปปี้ Response จากเบราว์เซอร์ เซฟชื่อ api.json วางไว้คู่กับสคริปต์")
                return MPD_URL, [], "jpn"
                
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            print(f"    [-] เกิดข้อผิดพลาดยิง API PLAY: {e}")

    if not data:
        return MPD_URL, [], "jpn"

    # ==========================================
    # 🚀 1. ค้นหาลิงก์ Clean MPD แบบตรงจุด 100% (ไร้ Hardsub)
    # ==========================================
    try:
        if "hardSubs" in data and "none" in data["hardSubs"] and "url" in data["hardSubs"]["none"]:
            MPD_URL = data["hardSubs"]["none"]["url"]
            print("        [+] ค้นพบลิงก์ Clean MPD จาก hardSubs['none'] สำเร็จ!")
        elif "url" in data and data["url"]:
            MPD_URL = data["url"]
            print("        [+] ค้นพบลิงก์ Clean MPD จาก root 'url' สำเร็จ!")
        elif "streams" in data:
            dash_streams = data["streams"].get("adaptive_dash", {})
            if "" in dash_streams and "url" in dash_streams[""]:
                MPD_URL = dash_streams[""]["url"]
            elif "none" in dash_streams and "url" in dash_streams["none"]:
                MPD_URL = dash_streams["none"]["url"]
            elif dash_streams:
                first_key = list(dash_streams.keys())[0]
                MPD_URL = dash_streams[first_key]["url"]
            print("        [+] ค้นพบลิงก์ Clean MPD จาก streams สำเร็จ!")
    except Exception as e:
        print(f"        [-] เกิดข้อผิดพลาดในการสกัด MPD: {e}")

    # ==========================================
    # 📝 2. ดำเนินการแกะซับไทเทิลจากข้อมูล JSON ต่อไป
    # ==========================================
    raw_master_lang = data.get("audioLocale", "ja-JP")
    master_lang = map_language_code(raw_master_lang)

    if "subtitles" in data:
        subs_data = data["subtitles"]
        for lang_key in PREFERRED_SUBS:
            found_key = next((k for k in subs_data.keys() if k.lower() == lang_key.lower()), None)
            
            if found_key and "url" in subs_data[found_key]:
                sub_url = subs_data[found_key]["url"]
                standard_lang = map_language_code(found_key)
                sub_dest = os.path.join(OUTPUT_DIR, f"encrypted_temp_sub_{standard_lang}.ass")
                
                try:
                    r = requests.get(sub_url, headers={"User-Agent": HEADERS["User-Agent"]})
                    r.raise_for_status()
                    with open(sub_dest, 'w', encoding='utf-8') as f:
                        f.write(r.text)
                    print(f"        -> โหลดซับไทเทิล ({standard_lang}) สำเร็จ")
                    downloaded_subs.append({"file": sub_dest, "lang": standard_lang})
                except Exception as e:
                    print(f"        -> [Error] โหลดซับไทเทิล ({standard_lang}) ล้มเหลว: {e}")
            else:
                print(f"        -> [-] ระบบไม่มีซับไทเทิลภาษา {lang_key} ให้บริการ")
    else:
         print("    [-] ไม่พบข้อมูล 'subtitles' ใน JSON ที่ได้รับมา")
         
    return MPD_URL, downloaded_subs, master_lang

def main():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    has_font = ensure_font_exists()

    final_output_path = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv")
    dec_video_path = os.path.join(OUTPUT_DIR, "decrypted_video.mp4")
    for f in [final_output_path, dec_video_path]:
        if os.path.exists(f):
            try: os.remove(f)
            except: pass
            
    subprocess.run("rm -rf encrypted_temp* Logs/* decrypted_audio*", shell=True, stderr=subprocess.DEVNULL)
    for f in glob.glob(os.path.join(OUTPUT_DIR, "encrypted_temp*")):
        try: os.remove(f)
        except: pass

    clean_mpd_url, downloaded_subs_from_api, master_audio_lang = fetch_api_data()

    # 🛑 THE SAFETY CHECK (ป้องกันการรันลิงก์ว่างเปล่า)
    if not clean_mpd_url or clean_mpd_url.strip() == "":
        print("\n[-] Error ร้ายแรง: ไม่พบลิงก์ MPD จาก API และคุณไม่ได้ใส่ MPD_URL สำรองเอาไว้!")
        print("    กรุณาตรวจสอบการตั้งค่า URL ของคุณอีกครั้งครับ")
        return

    is_widevine = True
    if "drm=aes" in clean_mpd_url.lower() or ".m3u8" in clean_mpd_url.lower()[:clean_mpd_url.lower().find("?")]:
        is_widevine = False
        print("[*] ระบบตรวจพบ: สตรีมเป็นแบบ AES-128 (จะข้ามขั้นตอน DRM)")
    else:
        print("[*] ระบบตรวจพบ: สตรีมเป็นแบบ Widevine DRM")

    print("\n[*] 1. เปิดหน้าจอ Interactive Menu ให้เลือกสตรีม (ใช้ลูกศรเลื่อน / กด Spacebar เลือก / Enter เพื่อโหลด)...")
    
    # 🎯 เพิ่ม --save-dir เพื่อบังคับไฟล์ให้ลงไปอยู่ในโฟลเดอร์ให้เป็นระเบียบ
    download_cmd = [
        RE_PATH, clean_mpd_url,
        "--save-name", "encrypted_temp",
        "--save-dir", OUTPUT_DIR,
        "--tmp-dir", OUTPUT_DIR,
        "-ds", ".*",
        "--skip-merge", "false",
        "--thread-count", "16"
    ]

    for k, v in HEADERS.items():
        download_cmd.extend(["-H", f"{k}: {v}"])
    
    subprocess.run(download_cmd)

    # =================================================================
    # กระบวนการถอดรหัส DRM
    # =================================================================
    if is_widevine:
        print("\n[*] 2. ดาวน์โหลดเสร็จสิ้น กำลังควานหาล็อกเพื่อสกัดค่า PSSH...")
        
        extracted_pssh = None
        log_dir = "./Logs"
        
        if os.path.exists(log_dir):
            log_files = glob.glob(os.path.join(log_dir, "*.log"))
            if log_files:
                latest_log = max(log_files, key=os.path.getmtime)
                with open(latest_log, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                    match = re.search(r"PSSH\(WV\):\s*([A-Za-z0-9+/=]+)", log_content)
                    if match:
                        extracted_pssh = match.group(1).strip()
                        print(f"[+] สกัด PSSH สำเร็จ")

        if not extracted_pssh:
            print("[-] ข้อผิดพลาด: ไม่พบค่า PSSH ในระบบประวัติไฟล์ล็อก")
            return

        print("[*] 3. กำลังส่ง PSSH ไปขอรับคีย์ถอดรหัสจากเซิร์ฟเวอร์...")
        try:
            device = Device.load("./device.wvd") 
            cdm = Cdm.from_device(device)
            session_id = cdm.open()
            keys_list = []
            
            try:
                challenge = cdm.get_license_challenge(session_id, PSSH(extracted_pssh))
                
                video_token = ""
                content_id = ""
                
                match_token = re.search(r'playbackGuid=([a-zA-Z0-9\-]+)', clean_mpd_url)
                if match_token: video_token = match_token.group(1)
                
                match_cid = re.search(r'manifest/([a-zA-Z0-9]+)/', clean_mpd_url)
                if match_cid: content_id = match_cid.group(1)
                    
                license_headers = {
                    "User-Agent": HEADERS["User-Agent"],
                    "Origin": "https://www.crunchyroll.com",
                    "Referer": "https://www.crunchyroll.com/",
                    "Authorization": HEADERS["Authorization"],
                    "Cookie": HEADERS["Cookie"],
                    "Content-Type": "application/octet-stream",
                    "Accept": "*/*",
                    "x-cr-content-id": content_id,
                    "x-cr-video-token": video_token
                }
                
                response = requests.post(LICENSE_URL, data=challenge, headers=license_headers)
                
                if response.status_code == 200:
                    try:
                        actual_license = base64.b64decode(response.text.strip())
                        cdm.parse_license(session_id, actual_license)
                        
                        for key in cdm.get_keys(session_id):
                            if hasattr(key, 'type') and str(key.type) != 'CONTENT':
                                continue
                            try:
                                kid_hex = key.kid.hex() if isinstance(key.kid, bytes) else key.kid.hex
                                key_hex = key.key.hex()
                                print(f"[+] KEY FOUND: {kid_hex}:{key_hex}")
                                keys_list.append((kid_hex, key_hex))
                            except: continue
                        
                        if keys_list:
                            execute_media_processing(keys_list, has_font, downloaded_subs_from_api, master_audio_lang)
                        else:
                            print("[-] ไม่พบคีย์ในระบบ (CDM ของคุณอาจถูกเพิกถอนสิทธิ์/Revoked)")
                            
                    except Exception as parse_err:
                        print(f"[-] เกิดข้อผิดพลาดในการแกะ License: {parse_err}")
                else:
                    print(f"[-] License Error: {response.status_code} | {response.text}")
            finally:
                cdm.close(session_id)
        except Exception as e:
            print(f"[-] Error ร้ายแรง: {str(e)}")
    else:
        execute_media_processing(keys=None, has_font=has_font, api_subs=downloaded_subs_from_api, master_lang=master_audio_lang)

def execute_media_processing(keys, has_font, api_subs, master_lang):
    raw_videos = []
    raw_audios = []
    sub_list = []
    
    if api_subs:
        sub_list.extend(api_subs)

    # 🎯 แก้ไข: สแกนหาไฟล์ดิบใน OUTPUT_DIR (เพราะเราสั่งโหลดลงไปในนั้นแล้ว)
    for file in os.listdir(OUTPUT_DIR):
        full_path = os.path.join(OUTPUT_DIR, file)
        if "encrypted_temp" in file:
            if file.endswith((".mp4", ".ts")) and "audio" not in file.lower():
                raw_videos.append(full_path)
            elif file.endswith(".m4a") or (file.endswith((".mp4", ".ts")) and "audio" in file.lower()):
                raw_audios.append(full_path)
                
    video_src = raw_videos[0] if raw_videos else None
    if not video_src:
        print("[-] ไม่พบไฟล์วิดีโอดิบในโฟลเดอร์สำหรับนำไปประมวลผลต่อ")
        return

    video_out = ""
    audio_list = []

    if keys:
        print(f"\n[*] 4. กำลังส่งไฟล์เข้ากระบวนการปลดล็อกออฟไลน์ด้วย mp4decrypt...")
        decrypt_args = []
        for kid, key in keys:
            decrypt_args.extend(["--key", f"{kid}:{key}"])

        video_out = os.path.join(OUTPUT_DIR, "decrypted_video.mp4")

        try:
            subprocess.run([DECRYPTER_PATH] + decrypt_args + [video_src, video_out], check=True)
            
            for idx, a_src in enumerate(raw_audios):
                lang = "und"
                match = re.search(r'\.([a-zA-Z]{2,5})\.(m4a|mp4)$', a_src.lower())
                if match:
                    lang = map_language_code(match.group(1))
                else:
                    lang = master_lang
                
                a_out = os.path.join(OUTPUT_DIR, f"decrypted_audio_{lang}_{idx}.m4a")
                subprocess.run([DECRYPTER_PATH] + decrypt_args + [a_src, a_out], check=True)
                audio_list.append({"file": a_out, "lang": lang, "tmp": a_src})

        except Exception as e:
            print(f"[-] mp4decrypt ทำงานผิดพลาด: {e}")
            return
    else:
        video_out = video_src
        for idx, a_src in enumerate(raw_audios):
            lang = "und"
            match = re.search(r'\.([a-zA-Z]{2,5})\.(m4a|mp4|ts)$', a_src.lower())
            if match:
                lang = map_language_code(match.group(1))
            else:
                lang = master_lang
            audio_list.append({"file": a_src, "lang": lang, "tmp": a_src})

    print(f"\n[*] 5. กำลังมัดรวมร่าง (ภาพ + {len(audio_list)} เสียง + {len(sub_list)} ซับ) ด้วย ffmpeg...")
    final_output_path = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv")
    
    if os.path.exists(video_out):
        mux_cmd = ["ffmpeg", "-y", "-i", video_out]
        
        for a in audio_list:
            mux_cmd.extend(["-i", a["file"]])
        for s in sub_list:
            mux_cmd.extend(["-i", s["file"]])

        mux_cmd.extend(["-map", "0:v:0"])
        
        for idx, a in enumerate(audio_list):
            input_idx = idx + 1
            
            # 🚀 หัวใจสำคัญในการแก้บัคชื่อ Track Audio อยู่ตรงนี้
            mux_cmd.extend([
                "-map", f"{input_idx}:a:0",
                f"-metadata:s:a:{idx}", f"language={a['lang']}",
                f"-metadata:s:a:{idx}", f"title={a['lang'].upper()} Audio",
                f"-metadata:s:a:{idx}", f"handler_name={a['lang'].upper()} Audio", # บังคับเขียนทับชื่อดั้งเดิมที่ฝังมา
                f"-disposition:a:{idx}", "default" if idx == 0 else "0"           # ตั้งค่าให้เสียงแรกเล่นออโต้
            ])
            
        for idx, s in enumerate(sub_list):
            input_idx = 1 + len(audio_list) + idx
            mux_cmd.extend([
                "-map", f"{input_idx}:s:0",
                f"-metadata:s:s:{idx}", f"language={s['lang']}",
                f"-metadata:s:s:{idx}", f"title={s['lang'].upper()} Subtitle",
                f"-metadata:s:s:{idx}", f"handler_name={s['lang'].upper()} Subtitle",
                f"-disposition:s:{idx}", "default" if idx == 0 else "0"
            ])
            
        if has_font and os.path.exists(FONT_NAME):
            mux_cmd.extend([
                "-attach", FONT_NAME,
                "-metadata:s:t:0", "mimetype=application/x-truetype-font"
            ])
            
        mux_cmd.extend(["-c", "copy", final_output_path])

        try:
            subprocess.run(mux_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("-" * 50)
            print(f"[+] ยินดีด้วยครับ! งานเสร็จสมบูรณ์ 100%")
            print(f"[+] ไฟล์วิดีโอตัวเต็มอยู่ที่: {final_output_path}")
            
            cleanup_files = [video_src, video_out] + [a["file"] for a in audio_list] + [a["tmp"] for a in audio_list] + [s["file"] for s in sub_list]
            for tmp in set(cleanup_files):
                if os.path.exists(tmp) and ".mkv" not in tmp: 
                    os.remove(tmp)
        except Exception as e:
            print(f"[-] ffmpeg รวมไฟล์ล้มเหลว: {e}")

if __name__ == "__main__":
    main()