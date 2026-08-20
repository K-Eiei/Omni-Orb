import os
import re
import glob
import json
import time
import base64
import shutil
# import requests
import subprocess
from bs4 import BeautifulSoup
from curl_cffi import requests
from pywidevine.cdm import Cdm
from pywidevine.device import Device
from pywidevine.pssh import PSSH

"""
=======================================================================
  PRIME VIDEO CONFIGURATION (ตั้งค่า)
=======================================================================
"""
# 1. MPD URL (ก๊อปปี้ลิงก์ที่ลงท้ายด้วย _corrected.mpd)
MPD_URL = "https://absibmyac6jaaaayahtgnqlzacrpi.ta.mid-pop-vod-dash.main.amazon.pv-cdn.net/dm/3$0CiEIAhoFdGhfVEggbDABUgaAwAKB8AN6A4C4F4IBAQGIAQQYAQ/ww_nrt/b814/292f/737a/42d9-9430-2e5256a8c86f/65b36dcb-aa0e-4ab0-a797-7bc1a054c410_corrected.mpd?amznDtid=AOAGZA014O5RE&amznPN=xp&amznPV=ATVWebPlayerSDK-1.0.241548.0&encoding=segmentBase"

# 2. LICENSE API URL (ลิงก์ GetWidevineLicense ที่มีพารามิเตอร์ยาวๆ)
LICENSE_URL = "https://atv-ps-fe.primevideo.com/playback/drm-vod/GetWidevineLicense?deviceID=24284f22-bb25-4704-ad09-653f61b87c28&deviceTypeID=AOAGZA014O5RE&gascEnabled=true&marketplaceID=A15PK738MTQHSO&uxLocale=th_TH&firmware=1&titleId=amzn1.dv.gti.030bd4c8-654d-4727-a49b-e910b6a8095f&nerid=Z%2F9%2FctuOoPCAlbHWEY71nl00"

# 3. 🎯 ขโมย PAYLOAD มาใส่ตรงนี้ (ก๊อปจาก Request Payload ใน F12)
PLAYBACK_ENVELOPE = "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"
SESSION_HANDOFF_TOKEN = "eyJ0eXAiOiJzaG9mZitqd2UiLCJjdHkiOiJzaG9mZitqd3QiLCJhbGciOiJBMjU2S1ciLCJlbmMiOiJBMjU2Q0JDLUhTNTEyIiwia2lkIjoiYTJ6K3BwX2VuYytzaG9mZl9wTUltNTRnIn0.dasyua1u81B46RMQnFtFafYlCBz5MloV8M6pJVloZ1pMbJtGzT4Tu0b5XpAbFT-NmJCW5QNEYIa2ldkdvV5GN7kPXUXD_yUD.q1Dr8lJ3falnQlzfFmQ2fQ.v7jsVI3wcdOUUkXgiyy-CgNwilVKHajCaLItcyfffOdijrVXfufoyfam6R_9dRiFiblCOsGws33V5-NfhfxhCxjXSjGsKEhUgi7uCjz2z1ZafgcnxfzdQPgFSr92dXIJDbMqyQ5af55q_X6dxBLaoauNy6FrNbVHzmwLHZYhxCIePdsE7YSd8F7kfPCCQq6SrmUt30BmB_5_uEjvWE9uKofQhTp_N56ZvIdg2-uea8eG-tFmwCPTQ3St9QbrTdzrM5q8RzW_JL7QOpws5YqfW5y-SC51_xcm_ERMs4IQ-76G2aZIQ0NRWxBiooaG4wkiGKbeWqLIsbApjOK3o5UmMQ.ty90EgiltFM4UlrJkU9PR7SJKD8deOKigQJkUb-zEcI"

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

# 🎯 เลือกภาษาซับไทเทิลที่ต้องการ (โหลดอัตโนมัติจาก prime-sub-prime-sub-api.json)
PREFERRED_SUBS = ["th-TH", "en-US"]

# 5. OUTPUT SETTINGS
FILE_NAME = "Road House (2024)"
OUTPUT_DIR = f"./downloads/Road House (2024) [imdbid-tt3359350]"

RE_PATH = "./N_m3u8DL-RE"
DECRYPTER_PATH = "./mp4decrypt"

# =====================================================================
# SYSTEM FUNCTIONS
# =====================================================================

def ensure_output_dir():
    """ 🎯 สร้างโฟลเดอร์ไว้รอตั้งแต่เริ่ม เพื่อไม่ให้ Error ตอนโหลดซับ """
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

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

def format_srt_time(ttml_time):
    """ แปลงเวลา TTML (00:00:05.120) เป็น SRT (00:00:05,120) """
    ttml_time = ttml_time.replace(',', '.')
    parts = ttml_time.split(':')
    if len(parts) >= 3:
        h = int(parts[0])
        m = int(parts[1])
        s_ms = parts[2].split('.')
        s = int(s_ms[0])
        ms = 0
        if len(s_ms) > 1:
            ms_str = s_ms[1][:3] # เอา 3 หลักสำหรับมิลลิวินาที
            ms = int(ms_str.ljust(3, '0'))
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    return "00:00:00,000"

def convert_ttml_to_srt(ttml_path, srt_path):
    """ 🎯 แปลง TTML เป็น SRT ด้วย BeautifulSoup (เสถียรสุดๆ ไร้บัค 183) """
    try:
        with open(ttml_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        soup = BeautifulSoup(content, 'xml')
        matches = []
        
        for p in soup.find_all('p'):
            begin = p.get('begin')
            end = p.get('end')
            
            if not begin or not end:
                continue
                
            # แปลงแท็ก <br> เป็นการขึ้นบรรทัดใหม่ (\n)
            for br in p.find_all('br'):
                br.replace_with('\n')
                
            # ดึงข้อความบริสุทธิ์ออกมา ลบแท็กขยะออก
            text = p.get_text().strip()
            
            # เคลียร์ช่องว่างขยะที่อาจติดมาระหว่างบรรทัด
            text = text.replace('\n ', '\n').replace(' \n', '\n')
            
            if text:
                matches.append((begin, end, text))

        if not matches:
            print(f"        [-] ไม่พบข้อมูลซับไทเทิลในไฟล์ TTML")
            return False

        # เขียนลงไฟล์ .srt
        with open(srt_path, 'w', encoding='utf-8') as srt_file:
            for idx, match in enumerate(matches):
                begin_time = format_srt_time(match[0])
                end_time = format_srt_time(match[1])
                text = match[2]
                
                srt_file.write(f"{idx + 1}\n")
                srt_file.write(f"{begin_time} --> {end_time}\n")
                srt_file.write(f"{text}\n\n")
                
        return True
    except Exception as e:
        print(f"        [-] เกิดข้อผิดพลาดในการแปลง TTML (BS4): {e}")
        return False

def get_video_color_metadata(video_path):
    """ 🎯 สแกนหา Color Profile ของไฟล์วิดีโอแบบอัตโนมัติด้วย ffprobe เพื่อไม่ให้สีดรอป """
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_entries", "stream=color_space,color_transfer,color_primaries",
        "-select_streams", "v:0", video_path
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        info = json.loads(result.stdout)
        if "streams" in info and len(info["streams"]) > 0:
            stream = info["streams"][0]
            return {
                "color_space": stream.get("color_space"),
                "color_transfer": stream.get("color_transfer"),
                "color_primaries": stream.get("color_primaries")
            }
    except Exception as e:
        print(f"    [-] ดึงข้อมูลสีอัตโนมัติล้มเหลว (ข้ามขั้นตอนการฝังสี): {e}")
    return None

def fetch_subtitles():
    downloaded_subs = []
    
    if not os.path.exists("prime-sub-api.json"):
        print("[!] ไม่พบไฟล์ prime-sub-api.json จะข้ามขั้นตอนการโหลดซับไทเทิล")
        return downloaded_subs
        
    try:
        with open("prime-sub-api.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            
        print("\n[*] 0.5 ตรวจพบไฟล์ 'prime-sub-api.json' กำลังค้นหาซับไทเทิล...")
        
        if "timedTextUrls" in data and "result" in data["timedTextUrls"] and "subtitleUrls" in data["timedTextUrls"]["result"]:
            sub_list = data["timedTextUrls"]["result"]["subtitleUrls"]
            
            for sub_info in sub_list:
                lang_code = sub_info.get("languageCode", "").lower()
                
                for pref_lang in PREFERRED_SUBS:
                    if pref_lang.lower() == lang_code:
                        sub_url = sub_info.get("url")
                        standard_lang = map_language_code(lang_code)
                        
                        # 🚀 เตรียมไฟล์ชั่วคราวและไฟล์ปลายทาง .srt
                        temp_ttml = os.path.join(OUTPUT_DIR, f"temp_raw_{standard_lang}.ttml")
                        final_srt = os.path.join(OUTPUT_DIR, f"temp_sub_{standard_lang}.srt")
                        
                        try:
                            print(f"        -> กำลังโหลดซับไทเทิล ({standard_lang})...")
                            fake_headers = {
                                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                            }
                            
                            # 🚀 ท่าไม้ตาย: เพิ่ม impersonate="chrome120" เพื่อลบล้างลายนิ้วมือ Python!
                            r = requests.get(sub_url, headers=fake_headers, impersonate="chrome120", timeout=30)
                            r.raise_for_status()

                            # # ใช้กับ Lib -> "import requests"
                            # r = requests.get(sub_url)
                            # r.raise_for_status()

                            with open(temp_ttml, 'wb') as f_sub:
                                f_sub.write(r.content)
                                
                            # 🚀 โยนให้ BeautifulSoup แปลงเป็น SRT เป๊ะๆ
                            if convert_ttml_to_srt(temp_ttml, final_srt):
                                print(f"        -> แปลงซับไทเทิล ({standard_lang}) เป็น SRT สำเร็จ")
                                downloaded_subs.append({"file": final_srt, "lang": standard_lang})
                            else:
                                print(f"        -> [Error] แปลงซับไทเทิล ({standard_lang}) ล้มเหลว")
                                
                            if os.path.exists(temp_ttml):
                                os.remove(temp_ttml)

                            # 🚀 2. จุดสำคัญ: หน่วงเวลา 2 วินาทีก่อนวนลูปไปโหลดภาษาต่อไป
                            # เป็นการหลอกระบบ Anti-Bot ว่าเราคือคนกำลังคลิก ไม่ใช่สคริปต์ยิงสแปม
                            time.sleep(2)
                                
                        except Exception as e:
                            print(f"        -> [Error] โหลดซับไทเทิล ({standard_lang}) ล้มเหลว: {e}")
                            
        else:
            print("    [-] ไม่พบข้อมูล 'subtitleUrls' ใน JSON ของ Prime Video")
            
    except Exception as e:
        print(f"    [-] อ่านไฟล์ prime-sub-api.json พลาด: {e}")
        
    return downloaded_subs

def download_and_extract_pssh():
    print("\n[*] 1. ส่งข้อมูลให้ N_m3u8DL-RE เพื่อดาวน์โหลดวิดีโอและดึง PSSH...")
    # if not os.path.exists(OUTPUT_DIR):
    #     os.makedirs(OUTPUT_DIR)
        
    subprocess.run("rm -rf Logs/*", shell=True, stderr=subprocess.DEVNULL)
    
    download_cmd = [
        RE_PATH, MPD_URL,
        "--save-name", FILE_NAME,
        "--save-dir", OUTPUT_DIR,
        "--tmp-dir", OUTPUT_DIR,
        "--skip-merge", "false",
        "--thread-count", "16",
    ]
    # 🚀 3. ท่าไม้ตาย! สั่งปิด IPv6 เฉพาะโปรแกรมนี้ เพื่อแก้บัคยืนหลับบน Linux
    my_env = os.environ.copy()
    my_env["DOTNET_SYSTEM_NET_DISABLEIPV6"] = "1"

    # รันคำสั่งพร้อมแนบ Environment Variable ตัวใหม่เข้าไป
    try:
        subprocess.run(download_cmd, env=my_env, check=True)
    except Exception as e:
        print(f"[-] เกิดข้อผิดพลาดในการรัน N_m3u8DL-RE: {e}")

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

def decrypt_prime_video(extracted_pssh, downloaded_subs):
    if not extracted_pssh:
        print("[-] ไม่พบค่า PSSH กรุณาเช็คล็อกไฟล์")
        return
        
    print(f"[+] สกัด PSSH สำเร็จ: {extracted_pssh[:20]}...")
    print("[*] 2. กำลังสร้าง License Challenge ด้วย device_for_prime.wvd...")
    
    device = Device.load("./device_for_prime.wvd") 
    cdm = Cdm.from_device(device)
    session_id = cdm.open()
    keys_list = []
    
    try:
        challenge = cdm.get_license_challenge(session_id, PSSH(extracted_pssh))
        challenge_b64 = base64.b64encode(challenge).decode('utf-8')
        
        payload = {
            "includeHdcpTestKey": True,
            "playbackEnvelope": PLAYBACK_ENVELOPE,
            "sessionHandoffToken": SESSION_HANDOFF_TOKEN,
            "licenseChallenge": challenge_b64 
        }
        
        print("[*] 3. กำลังส่ง Payload ไปขอ License จาก Prime Video...")
        response = requests.post(LICENSE_URL, json=payload, headers=HEADERS)
        
        if response.status_code == 200:
            res_data = response.json()
            license_b64 = res_data['widevineLicense']['license']
            actual_license = base64.b64decode(license_b64)
            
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
                process_offline_decryption(keys_list, downloaded_subs)
            else:
                print("[-] ไม่พบคีย์ในระบบ (Device CDM อาจถูกแบนหรือ Payload หมดอายุ)")
        else:
            print(f"[-] License API Error: {response.status_code} | {response.text}")
    finally:
        cdm.close(session_id)

def process_offline_decryption(keys, sub_list):
    print("\n[*] 4. กำลังส่งไฟล์เข้ากระบวนการปลดล็อกออฟไลน์ด้วย mp4decrypt...")
    
    raw_videos = []
    raw_audios = []
    
    for file in os.listdir(OUTPUT_DIR):
        full_path = os.path.join(OUTPUT_DIR, file)
        if FILE_NAME in file and not "decrypted" in file and not ".mkv" in file:
            if file == f"{FILE_NAME}.mp4" or file == f"{FILE_NAME}.ts":
                raw_videos.append(full_path)
            elif file.endswith(".m4a") or re.search(r'\.([a-zA-Z]{2,3}(-[a-zA-Z]{2,4})?)\.(mp4|ts)$', file):
                if full_path not in raw_videos:
                    raw_audios.append(full_path)

    decrypt_args = []
    for kid, key in keys:
        decrypt_args.extend(["--key", f"{kid}:{key}"])

    video_src = None
    video_out = ""
    audio_list = []

    if raw_videos:
        video_src = raw_videos[0]
        video_out = os.path.join(OUTPUT_DIR, f"{FILE_NAME}_decrypted_video.mp4")
        subprocess.run([DECRYPTER_PATH] + decrypt_args + [video_src, video_out], check=True)
        print("[+] ปลดล็อกวิดีโอสำเร็จ")

    if raw_audios:
        for idx, audio_src in enumerate(raw_audios):
            lang = "und"
            match = re.search(r'\.([a-zA-Z]{2,3}(-[a-zA-Z]{2,4})?)\.(m4a|mp4|ts)$', audio_src)
            if match:
                raw_lang = match.group(1) 
                lang = map_language_code(raw_lang) 
            
            audio_out = os.path.join(OUTPUT_DIR, f"{FILE_NAME}_decrypted_audio_{lang}_{idx}.m4a")
            subprocess.run([DECRYPTER_PATH] + decrypt_args + [audio_src, audio_out], check=True)
            print(f"[+] ปลดล็อกเสียง ({lang.upper()}) สำเร็จ")
            
            audio_list.append({"file": audio_out, "lang": lang, "tmp": audio_src})
            
    if video_out and audio_list:
        print(f"\n[*] 5. กำลังมัดรวมร่าง (ภาพ + {len(audio_list)} เสียง + {len(sub_list)} ซับ) ด้วย ffmpeg...")
        
        color_meta = get_video_color_metadata(video_out)
        
        final_output_path = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv")
        
        mux_cmd = ["ffmpeg", "-y", "-i", video_out]
        
        for a in audio_list:
            mux_cmd.extend(["-i", a["file"]])
            
        # 🎯 นำเข้าไฟล์ซับไทเทิล
        for s in sub_list:
            mux_cmd.extend(["-i", s["file"]])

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
            
        # 🎯 ตั้งค่า Metadata ให้ Subtitle
        for idx, s in enumerate(sub_list):
            input_idx = 1 + len(audio_list) + idx
            mux_cmd.extend([
                "-map", f"{input_idx}:s:0",
                f"-metadata:s:s:{idx}", f"language={s['lang']}",
                f"-metadata:s:s:{idx}", f"title={s['lang'].upper()} Subtitle",
                f"-metadata:s:s:{idx}", f"handler_name={s['lang'].upper()} Subtitle",
                f"-disposition:s:{idx}", "default" if idx == 0 else "0"
            ])

        if color_meta:
            if color_meta.get('color_primaries') and color_meta['color_primaries'] != "unknown":
                mux_cmd.extend(["-color_primaries", color_meta['color_primaries']])
            if color_meta.get('color_transfer') and color_meta['color_transfer'] != "unknown":
                mux_cmd.extend(["-color_trc", color_meta['color_transfer']])
            if color_meta.get('color_space') and color_meta['color_space'] != "unknown":
                mux_cmd.extend(["-colorspace", color_meta['color_space']])

        # 🚀 เปลี่ยนจากการ Copy ทุกอย่าง เป็น: Copy ภาพ(v), Copy เสียง(a), แต่แปลงซับ(s) เป็น SRT อัตโนมัติ
        # mux_cmd.extend(["-map_metadata", "0", "-c", "copy", final_output_path])
        mux_cmd.extend([
            "-map_metadata", "0", 
            "-c:v", "copy", 
            "-c:a", "copy", 
            "-c:s", "srt", 
            final_output_path
        ])

        try:
            subprocess.run(mux_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("-" * 50)
            print(f"[+] ยินดีด้วยครับ! งานเสร็จสมบูรณ์ 100%")
            print(f"[+] ไฟล์ตัวเต็มอยู่ที่: {final_output_path}")
            
            cleanup_files = [video_src, video_out] + [a["file"] for a in audio_list] + [a["tmp"] for a in audio_list] + [s["file"] for s in sub_list]
            for tmp in set(cleanup_files):
                if tmp and os.path.exists(tmp) and ".mkv" not in tmp: 
                    os.remove(tmp)
                    
            junk_folder = os.path.join(OUTPUT_DIR, FILE_NAME)
            if os.path.exists(junk_folder) and os.path.isdir(junk_folder):
                shutil.rmtree(junk_folder)

        except Exception as e:
            print(f"[-] ffmpeg รวมไฟล์ล้มเหลว: {e}")
    else:
        print("\n[+] กระบวนการเจาะระบบ Prime Video เสร็จสมบูรณ์! แต่ไม่มีการทำ Mux เนื่องจากหาไฟล์วิดีโอหรือเสียงไม่ครบ")

if __name__ == "__main__":
    ensure_output_dir()
    downloaded_subs_from_api = fetch_subtitles()
    pssh_str = download_and_extract_pssh()
    if pssh_str:
        decrypt_prime_video(pssh_str, downloaded_subs_from_api)