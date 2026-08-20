import os
import re
import glob
import json
import base64
# import requests
import subprocess
from curl_cffi import requests

try:
    from pywidevine.cdm import Cdm
    from pywidevine.device import Device
    from pywidevine.pssh import PSSH
except ImportError:
    pass

# =======================================================================
# CONFIGURATION (ตั้งค่าสำหรับโหลดเสียงภาษาใหม่)
# =======================================================================
LICENSE_URL = "https://www.crunchyroll.com/license/v1/license/widevine?specconform=true"

# 🛑 ใส่ข้อมูลเฉพาะของ "เสียงภาษาใหม่" ที่จะโหลด
NEW_AUDIO_LANG = "th-TH" # เช่น 'th-TH', 'de-DE', 'en-US', 'ja-JP', 'ko-KR', 'zh-CN', 'zh-TW', 'es-ES', 'fr-FR'
MPD_URL = "https://www.crunchyroll.com/playback/v2/manifest/GE00362277THTH/static/e00362277a00362278thth/0/th-TH/dash/manifest.mpd?playbackGuid=05-c09dad50-f54c-43b9-a29e-d729cd24548c&accountid=72459385-8f41-5255-831e-189c0c6e54c6&audioSelection=primary"
TOKEN = "..."
COOKIE = "..."

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Origin": "https://www.crunchyroll.com",
    "Referer": "https://www.crunchyroll.com/",
    "Authorization": f"Bearer {TOKEN.replace('Bearer ', '')}",
    "Cookie": COOKIE
}

FILE_NAME = "The Warrior Princess and the Barbaric King (2026) S01E12"
FLODER_NAME = "The Warrior Princess and the Barbaric King (2026) [imdb-tt36593277]/Season 01"
OUTPUT_DIR = f"./downloads/{FLODER_NAME}"
MKV_TARGET = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv") # เป้าหมายที่เราจะยัดเสียงใส่

RE_PATH = "./N_m3u8DL-RE"
DECRYPTER_PATH = "./mp4decrypt"

# =====================================================================
# AUDIO INJECTOR SYSTEM
# =====================================================================
def map_language_code(lang_code):
    """ฟังก์ชันแปลงรหัสภาษาให้เป็นมาตรฐาน 3 หลัก (ISO 639-2) สำหรับ MKV"""
    mapping = {
        "th": "tha", "tha": "tha", "th-th": "tha",
        "ja": "jpn", "jpn": "jpn", "ja-jp": "jpn",
        "en": "eng", "eng": "eng", "en-us": "eng",
        "ko": "kor", "kor": "kor", "ko-kr": "kor",
        "zh": "chi", "chi": "chi", "zh-cn": "chi", "zh-tw": "chi",
        "de": "ger", "ger": "ger", "de-de": "ger",
        "es": "spa", "spa": "spa", "es-es": "spa", "es-la": "spa",
        "fr": "fre", "fre": "fre", "fr-fr": "fre"
    }
    return mapping.get(lang_code.lower(), "und")

def get_audio_track_count(filepath):
    """ 🎯 ฟังก์ชันใหม่: แอบนับจำนวนแทร็กเสียงเดิมในไฟล์ MKV """
    try:
        res = subprocess.run([
            "ffprobe", "-v", "error", "-select_streams", "a", 
            "-show_entries", "stream=index", "-of", "csv=p=0", filepath
        ], capture_output=True, text=True)
        # นับบรรทัดของผลลัพธ์ว่ามีกี่แทร็ก
        return len([x for x in res.stdout.strip().split('\n') if x])
    except Exception:
        return 1 # ถ้าหาไม่ได้ ให้เดาว่ามี 1 เสียงเป็นค่าพื้นฐาน

def main():
    if not os.path.exists(MKV_TARGET):
        print(f"[-] ไม่พบไฟล์ต้นฉบับ: {MKV_TARGET}")
        print("    กรุณารัน File 1 เพื่อสร้าง MKV ตัวหลักให้เสร็จก่อนครับ")
        return

    # 🎯 แปลงรหัสภาษาให้สวยงามก่อนเริ่มงาน
    std_lang = map_language_code(NEW_AUDIO_LANG)
    
    # 1. โหลดเฉพาะไฟล์เสียง (ดรอปวิดีโอและซับทิ้ง)
    print(f"\n[*] 1. กำลังดาวน์โหลดเสียงภาษา {NEW_AUDIO_LANG} (มาตรฐาน: {std_lang.upper()}) ...")
    enc_audio_name_prefix = f"encrypted_audio_extra_{std_lang}"
    
    download_audio_cmd = [
        RE_PATH, MPD_URL,
        "-sa", "best", "-dv", ".*", "-ds", ".*",  # สั่งดึงเสียงที่ดีที่สุด และเตะภาพ/ซับทิ้ง
        "--save-name", enc_audio_name_prefix,
        "--save-dir", OUTPUT_DIR,
        "--tmp-dir", OUTPUT_DIR,
        "--skip-merge", "false",
        "--thread-count", "8"
    ]
    
    header_args = []
    for k, v in HEADERS.items(): header_args.extend(["-H", f"{k}: {v}"])
    subprocess.run(download_audio_cmd + header_args)

    # 🎯 แก้ไข: ใช้ glob ค้นหาไฟล์ที่ N_m3u8DL-RE สร้างขึ้นจริงๆ (เผื่อมันแถม .de-DE.m4a มาให้)
    enc_audio_path = None
    if os.path.exists(OUTPUT_DIR):
        for file in os.listdir(OUTPUT_DIR):
            if file.startswith(enc_audio_name_prefix) and file.endswith((".m4a", ".mp4", ".ts")):
                enc_audio_path = os.path.join(OUTPUT_DIR, file)
                break

    if not enc_audio_path or not os.path.exists(enc_audio_path):
        print(f"[-] ดาวน์โหลดเสียงไม่สำเร็จ ไม่พบไฟล์ที่ขึ้นต้นด้วย {enc_audio_name_prefix}")
        return

    print(f"    [+] พบไฟล์ที่ดาวน์โหลดมาแล้ว: {os.path.basename(enc_audio_path)}")

    # 2. ควานหาค่า PSSH จากไฟล์ล็อกล่าสุด
    print("\n[*] 2. ค้นหาล็อกเพื่อสกัดค่า PSSH สำหรับถอดรหัสเสียง...")
    extracted_pssh = None
    log_dir = "./Logs"
    if os.path.exists(log_dir):
        log_files = glob.glob(os.path.join(log_dir, "*.log"))
        if log_files:
            latest_log = max(log_files, key=os.path.getmtime)
            with open(latest_log, 'r', encoding='utf-8') as f:
                match = re.search(r"PSSH\(WV\):\s*([A-Za-z0-9+/=]+)", f.read())
                if match:
                    extracted_pssh = match.group(1).strip()
                    print(f"[+] สกัด PSSH สำเร็จ")

    if not extracted_pssh:
        print("[-] ไม่พบค่า PSSH กรุณาเช็คความถูกต้องของการดาวน์โหลด")
        return

    # 3. ขอกุญแจถอดรหัส (DRM Keys)
    print("\n[*] 3. ส่ง PSSH ไปขอ Key ถอดรหัสเสียง...")
    keys_list = []
    try:
        device = Device.load("./device.wvd") 
        cdm = Cdm.from_device(device)
        session_id = cdm.open()
        
        challenge = cdm.get_license_challenge(session_id, PSSH(extracted_pssh))
        video_token = re.search(r'playbackGuid=([a-zA-Z0-9\-]+)', MPD_URL).group(1) if re.search(r'playbackGuid=([a-zA-Z0-9\-]+)', MPD_URL) else ""
        content_id = re.search(r'manifest/([a-zA-Z0-9]+)/', MPD_URL).group(1) if re.search(r'manifest/([a-zA-Z0-9]+)/', MPD_URL) else ""
        
        license_headers = HEADERS.copy()
        license_headers.update({
            "Content-Type": "application/octet-stream",
            "x-cr-content-id": content_id,
            "x-cr-video-token": video_token
        })

        response = requests.post(LICENSE_URL, data=challenge, headers=license_headers, impersonate="edge101")
        if response.status_code == 200:
            cdm.parse_license(session_id, base64.b64decode(response.text.strip()))
            for key in cdm.get_keys(session_id):
                if hasattr(key, 'type') and str(key.type) != 'CONTENT': continue
                try:
                    kid_hex = key.kid.hex() if isinstance(key.kid, bytes) else key.kid.hex
                    keys_list.append((kid_hex, key.key.hex()))
                    print(f"[+] KEY: {kid_hex}:{key.key.hex()}")
                except: pass
        else: print(f"[-] License Error: {response.status_code}")
    finally: cdm.close(session_id)

    if not keys_list: return

    # 4. ถอดรหัสเสียงออฟไลน์
    print(f"\n[*] 4. ถอดรหัสเสียงด้วย mp4decrypt...")
    decrypt_args = []
    for kid, key in keys_list: decrypt_args.extend(["--key", f"{kid}:{key}"])

    dec_audio_path = os.path.join(OUTPUT_DIR, f"decrypted_audio_extra_{std_lang}.m4a")
    subprocess.run([DECRYPTER_PATH] + decrypt_args + [enc_audio_path, dec_audio_path], check=True)

    # 5. FFmpeg: แทรกเสียงใหม่เข้าไปใน MKV ต้นฉบับ
    print(f"\n[*] 5. แทรกเสียงใหม่ลงใน {FILE_NAME}.mkv (ไม่ลดคุณภาพภาพและซับ)...")

    # 🎯 ใช้ฟังก์ชันนับจำนวนเสียง เพื่อหาตำแหน่ง Index ที่ถูกต้อง
    audio_count = get_audio_track_count(MKV_TARGET)
    new_audio_idx = audio_count # ถ้าเดิมมี 1 แทรกใหม่จะเป็น index 1 / ถ้ามี 2 แทรกใหม่จะเป็น index 2
    
    temp_mkv = os.path.join(OUTPUT_DIR, f"{FILE_NAME}_temp.mkv")
    
    mux_cmd = [
        "ffmpeg", "-y", 
        "-i", MKV_TARGET,       
        "-i", dec_audio_path,   
        "-map", "0",            
        "-map", "1:a:0",        
        f"-metadata:s:a:{new_audio_idx}", f"language={std_lang}",                     
        f"-metadata:s:a:{new_audio_idx}", f"title={std_lang.upper()} Audio",           
        "-c", "copy",           
        temp_mkv
    ]
    
    try:
        subprocess.run(mux_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        # 6. ลบ MKV เก่าทิ้ง แล้วเปลี่ยนชื่อ MKV ใหม่ที่สมบูรณ์ให้เป็นชื่อเดิม
        os.remove(MKV_TARGET)
        os.rename(temp_mkv, MKV_TARGET)
        
        # คลีนไฟล์ขยะ
        os.remove(enc_audio_path)
        os.remove(dec_audio_path)
        
        print(f"\n[+] 🎉 สำเร็จ! แทรกเสียงภาษา {std_lang.upper()} (Audio Track: {new_audio_idx}) เข้าไปในไฟล์หลักเรียบร้อยแล้วครับ")
    except Exception as e:
        print(f"\n[-] ข้อผิดพลาดตอน Muxing: {e}")
        if os.path.exists(temp_mkv): os.remove(temp_mkv)

if __name__ == "__main__":
    main()