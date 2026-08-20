import os
import re
import glob
import json
import base64
import subprocess
import requests
from pywidevine.cdm import Cdm
from pywidevine.device import Device
from pywidevine.pssh import PSSH

"""
=======================================================================
  PRIME VIDEO CONFIGURATION (ตั้งค่า)
=======================================================================
"""
# 1. MPD URL (ก๊อปปี้ลิงก์ที่ลงท้ายด้วย _corrected.mpd)
MPD_URL = "https://a122vod-dash-pv-ta-amazon.akamaized.net/3$0CiEIAhoFdGhfVEggbDABUgaAwAKB8AN6A4C4F4IBAQGIAQQYAQ/ww_nrt/05b1/6710/960c/4a79-830d-92126a53a5f8/2ca51a9d-9a49-458a-81c4-c8334cd731b0_corrected.mpd?amznDtid=AOAGZA014O5RE&amznPN=xp&amznPV=ATVWebPlayerSDK-1.0.240931.0&encoding=segmentBase"

# 2. LICENSE API URL (ลิงก์ GetWidevineLicense ที่มีพารามิเตอร์ยาวๆ)
LICENSE_URL = "https://atv-ps-fe.primevideo.com/playback/drm-vod/GetWidevineLicense?deviceID=24284f22-bb25-4704-ad09-653f61b87c28&deviceTypeID=AOAGZA014O5RE&gascEnabled=true&marketplaceID=A15PK738MTQHSO&uxLocale=th_TH&firmware=1&titleId=amzn1.dv.gti.414eb1af-ee27-476c-bc46-bedd48595f59&nerid=Z%2FXl1%2FJMnwlM%2FEKoSvnJp%2B00"

# 3. 🎯 ขโมย PAYLOAD มาใส่ตรงนี้ (ก๊อปจาก Request Payload ใน F12)
PLAYBACK_ENVELOPE = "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"
SESSION_HANDOFF_TOKEN = "eyJ0eXAiOiJzaG9mZitqd2UiLCJjdHkiOiJzaG9mZitqd3QiLCJhbGciOiJBMjU2S1ciLCJlbmMiOiJBMjU2Q0JDLUhTNTEyIiwia2lkIjoiYTJ6K3BwX2VuYytzaG9mZl9wNlR5LUlRIn0.UbhGAAK1KlnHpmqLrnt3MW9-HXBzEfvdURVqc_3t2a8Y3nO4EfTOGF3W-a6xPYKM7bnC2AO3vj7xobU7ATSWBluaO_j9v6Dg.D6tbojHci-e26PeXmKXpsA.lY-iChEDtqfmOdQaLUDj87BeM2Dj-7LYSAquJQGSbDKpRjuf3ybwo4U9FMxVpO1AZdvl8LJ7Dp-UuIP3CqjEzSVRbqUpRh06A7IdUB4C4GS8KdrMeONJ2cFSQNRb_ct74ZSWt5tjwbHwWrBZWrciv3dCyMSGsSdNa7DekxL3E6SfkoSMc6w4OAuztKi11OonmBnny42cTWB-W87aj1SPXUeN7OzUhXwh76zZXYMgw7maj47AXJHlQGkcnLPAGaaG6CTHZGxjo_dE6WaUl4HXMiCgkHnBlZhQA09hEv1DEcbuNCPE212OzyIPX6EwQYjjtsfHg-IARgL0gR8vA-Z7zg.AsqMXkJHbU5Rxa8sFsITbBe4YmSfR4aYFsnDzrK_Xn4"

# 4. COOKIE (ก๊อป Cookie ล่าสุดมาใส่ตรงนี้)
COOKIE = '...'

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Origin": "https://www.primevideo.com",
    "Referer": "https://www.primevideo.com/",
    "Cookie": COOKIE,
    "Accept": "application/json",
    "Content-Type": "application/json"
}

# 5. OUTPUT SETTINGS
FILE_NAME = "Prime_Video_Test"
OUTPUT_DIR = f"./downloads/Prime_Video"
RE_PATH = "./N_m3u8DL-RE"
DECRYPTER_PATH = "./mp4decrypt"

# =====================================================================
# SYSTEM FUNCTIONS
# =====================================================================

def map_language_code(lang_code):
    # Mapping รหัสย่อต่างๆ เป็นโค้ดมาตรฐาน 3 ตัวอักษร เพื่อใช้ใน Metadata
    mapping = {
        "th": "tha", "th-th": "tha", "tha": "tha",
        "ja": "jpn", "ja-jp": "jpn", "jpn": "jpn",
        "en": "eng", "en-us": "eng", "eng": "eng",
        "ko": "kor", "ko-kr": "kor", "kor": "kor",
        "hi": "hin", "hi-in": "hin", "hin": "hin", # Hindi
        "ta": "tam", "ta-in": "tam", "tam": "tam", # Tamil
        "te": "tel", "te-in": "tel", "tel": "tel", # Telugu
        "kn": "kan", "kn-in": "kan", "kan": "kan", # Kannada
        "ml": "mal", "ml-in": "mal", "mal": "mal", # Malayalam
        "es": "spa", "es-es": "spa", "es-419": "spa",
        "pt": "por", "pt-br": "por",
        "de": "ger", "de-de": "ger",
        "fr": "fre", "fr-fr": "fre", "fr-ca": "fre",
        "it": "ita", "it-it": "ita",
        "tr": "tur", "tr-tr": "tur",
        "ru": "rus", "ru-ru": "rus",
        "pl": "pol", "pl-pl": "pol",
        "cs": "cze", "cs-cz": "cze",
        "hu": "hun", "hu-hu": "hun",
        "ar": "ara", "ar-ae": "ara",
    }
    return mapping.get(lang_code.lower(), "und")

def download_and_extract_pssh():
    print("\n[*] 1. ส่งข้อมูลให้ N_m3u8DL-RE เพื่อดาวน์โหลดวิดีโอและดึง PSSH...")
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        
    subprocess.run("rm -rf Logs/*", shell=True, stderr=subprocess.DEVNULL)
    
    # ดาวน์โหลดเฉพาะไฟล์และรอเอา PSSH จากล็อก
    download_cmd = [
        RE_PATH, MPD_URL,
        "--save-name", FILE_NAME,
        "--save-dir", OUTPUT_DIR,
        "--tmp-dir", OUTPUT_DIR,
        # "--select-video", "worst",
        # "--select-video", "best",
        # "--select-audio", "best",
        "--skip-merge", "false",
        "--thread-count", "24"
    ]
    subprocess.run(download_cmd)

    # ค้นหา PSSH จากไฟล์ Log ของ N_m3u8DL-RE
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
    return extracted_pssh

def decrypt_prime_video(extracted_pssh):
    if not extracted_pssh:
        print("[-] ไม่พบค่า PSSH กรุณาเช็คล็อกไฟล์")
        return
        
    print(f"[+] สกัด PSSH สำเร็จ: {extracted_pssh[:20]}...")
    print("[*] 2. กำลังสร้าง License Challenge ด้วย device.wvd...")
    
    device = Device.load("./device.wvd") 
    cdm = Cdm.from_device(device)
    session_id = cdm.open()
    keys_list = []
    
    try:
        # สร้าง Challenge ด้วย CDM ของเราเอง
        challenge = cdm.get_license_challenge(session_id, PSSH(extracted_pssh))
        challenge_b64 = base64.b64encode(challenge).decode('utf-8')
        
        # ประกอบร่าง Payload ส่งให้ Amazon
        payload = {
            "includeHdcpTestKey": True,
            "playbackEnvelope": PLAYBACK_ENVELOPE,
            "sessionHandoffToken": SESSION_HANDOFF_TOKEN,
            "licenseChallenge": challenge_b64  # หัวใจสำคัญอยู่ตรงนี้!
        }
        
        print("[*] 3. กำลังส่ง Payload ไปขโมย License จาก Prime Video...")
        response = requests.post(LICENSE_URL, json=payload, headers=HEADERS)
        
        if response.status_code == 200:
            res_data = response.json()
            # ดึง License ก้อนยักษ์มา
            license_b64 = res_data['widevineLicense']['license']
            actual_license = base64.b64decode(license_b64)
            
            # ให้ CDM ของเราไขรหัส License ก้อนยักษ์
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
                process_offline_decryption(keys_list)
            else:
                print("[-] ไม่พบคีย์ในระบบ (Device CDM อาจถูกแบนหรือ Payload หมดอายุ)")
        else:
            print(f"[-] License API Error: {response.status_code} | {response.text}")
    finally:
        cdm.close(session_id)

def process_offline_decryption(keys):
    print("\n[*] 4. กำลังส่งไฟล์เข้ากระบวนการปลดล็อกออฟไลน์ด้วย mp4decrypt...")
    
    raw_videos = []
    raw_audios = []
    
    for file in os.listdir(OUTPUT_DIR):
        full_path = os.path.join(OUTPUT_DIR, file)
        if FILE_NAME in file:
            if file.endswith((".mp4", ".ts")) and "audio" not in file.lower() and "decrypted" not in file:
                raw_videos.append(full_path)
            elif file.endswith((".m4a", ".mp4", ".ts")) and ("audio" in file.lower() or "ta" in file.lower()) and "decrypted" not in file:
                raw_audios.append(full_path)

    decrypt_args = []
    for kid, key in keys:
        decrypt_args.extend(["--key", f"{kid}:{key}"])

    if raw_videos:
        video_src = raw_videos[0]
        video_out = os.path.join(OUTPUT_DIR, f"{FILE_NAME}_decrypted_video.mp4")
        subprocess.run([DECRYPTER_PATH] + decrypt_args + [video_src, video_out], check=True)
        print("[+] ปลดล็อกวิดีโอสำเร็จ")
        os.remove(video_src)

    if raw_audios:
        audio_src = raw_audios[0]
        audio_out = os.path.join(OUTPUT_DIR, f"{FILE_NAME}_decrypted_audio.m4a")
        subprocess.run([DECRYPTER_PATH] + decrypt_args + [audio_src, audio_out], check=True)
        print("[+] ปลดล็อกเสียงสำเร็จ")
        os.remove(audio_src)
        
    print("\n[+] กระบวนการเจาะระบบ Prime Video เสร็จสมบูรณ์! ตอนนี้คุณสามารถเอาไฟล์ Video/Audio ไป Mux ต่อได้เลยครับ")

if __name__ == "__main__":
    pssh_str = download_and_extract_pssh()
    if pssh_str:
        decrypt_prime_video(pssh_str)