import os
import re
import glob
import subprocess
import requests

# ป้องกัน Error หากคนที่รันเป็น AES-128 แล้วไม่ได้ติดตั้ง pywidevine ไว้
try:
    from pywidevine.cdm import Cdm
    from pywidevine.device import Device
    from pywidevine.pssh import PSSH
except ImportError:
    pass

# =====================================================================
# CONFIGURATION (อัปเดตค่าคู่ล่าสุดจาก Incognito ก่อนรัน)
# =====================================================================
## ใส่ "[URL]" เพื่อโหลดแบบ AES-128 | หรือ เป็น Widevine DRM
## Search -> "widevine" or "kdc"
LICENSE_URL = "https://kdcid.stm.trueid.net/vod/widevine?appid=trueid.th&type=avod&visitor=web&drm=wv3&uid=210317536&did=RVd0Qm9ycVRzYjZQN2hULXQ4YzVsZHJtbk82dko1VjQ&sid=214fa4d87b&rt=1785313856&ds=86400&duration=86400&tk=N35IGMHHGy1VzEabFeI2TwREsqJo6Xr346GNLjRM8XM&mpass=_NJ4DNzP4u5TNyFAIX52B66uPfmd_DtYjdq1Q1GQRtxs77e7ARo1rcN6ROyqvaLNdj9RWxvP0bhRhmIb2-QOMw2mgrRxWnnOVbUCVPvHAcs40Ra88ke3IXemlkjywuUfICBLW8R91dYh5Eg8JU2r5Nnv"
## Search -> "index.mpd" or "mpd"
MPD_URL = "https://cn2-cdn253.stm.trueid.net/avod/th_gn/wv/ASS202603004660/index.mpd?appid=trueid.th&type=avod&visitor=web&drm=wv3&uid=210317536&did=RVd0Qm9ycVRzYjZQN2hULXQ4YzVsZHJtbk82dko1VjQ&sid=81f90b4441&rt=1785313856&maxrate=20000000&mxr=20000000&ds=86400&duration=86400&tk=3OE5tVP9BOgW1Rq2Rqikhp9JrKX2bX919OBS3AUpCyE"

# 📂 กำหนดไดเรกทอรีสำหรับเก็บไฟล์เอาต์พุต (เปลี่ยนชื่อโฟลเดอร์ได้ตามใจชอบ)
FILE_NAME = "Wistoria Wand and Sword S02E12"
FLODER_NAME = "Wistoria Wand and Sword (2024)/Season 02"
OUTPUT_DIR = f"./downloads/{FLODER_NAME}"

RE_PATH = "./N_m3u8DL-RE"
DECRYPTER_PATH = "./mp4decrypt"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Origin": "https://movie.trueid.net",
    "Referer": "https://movie.trueid.net/",
}

# =====================================================================
# MAIN PROCESS SYSTEM
# =====================================================================
def main():
    # =================================================================
    # 🌟 AUTO-DETECT LOGIC (วิเคราะห์ระบบจาก URL สตรีม)
    # =================================================================
    is_widevine = True
    if "drm=aes" in MPD_URL.lower() or ".m3u8" in MPD_URL.lower()[:MPD_URL.lower().find("?")]:
        is_widevine = False
        print("[*] ระบบตรวจพบ: สตรีมเป็นแบบ AES-128 (จะข้ามขั้นตอน DRM)")
    else:
        print("[*] ระบบตรวจพบ: สตรีมเป็นแบบ Widevine DRM (จะทำการขอ Key)")

    # บังคับสร้างไดเรกทอรีเอาต์พุตหากยังไม่มีในระบบ
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    # 0. ล้างประวัติไฟล์เก่าในโฟลเดอร์ปลายทางเพื่อความสะอาด
    # final_output_path = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mp4")
    final_output_path = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv")
    dec_video_path = os.path.join(OUTPUT_DIR, "decrypted_video.mp4")
    dec_audio_path = os.path.join(OUTPUT_DIR, "decrypted_audio.m4a")
    
    for f in [final_output_path, dec_video_path, dec_audio_path]:
        if os.path.exists(f):
            try: os.remove(f)
            except: pass
            
    # # ล้างโฟลเดอร์และล็อกเก่าชั่วคราว
    # subprocess.run(["rm", "-rf", "encrypted_temp*", "Logs/*"])
    subprocess.run("rm -rf encrypted_temp* Logs/* decrypted_audio*", shell=True)

    # ล้างไฟล์ดิบที่อาจค้างอยู่ในโฟลเดอร์เอาต์พุต
    for f in glob.glob(os.path.join(OUTPUT_DIR, "encrypted_temp*")):
        try: os.remove(f)
        except: pass

    print("[*] 1. เปิดหน้าจอ Interactive Menu ให้เลือกสตรีม (กด Spacebar เลือก / Enter เพื่อโหลด)...")
    
    # กำหนดพารามิเตอร์ให้ N_m3u8DL-RE เซฟไฟล์ดิบย่อยลงในโฟลเดอร์ชั่วคราวข้างนอกก่อน เพื่อความง่ายในการแงะล็อก
    download_cmd = [
        RE_PATH, MPD_URL,
        "--save-name", "encrypted_temp",
        "--skip-merge", "false",
        "--thread-count", "16"
    ]

    # [สำคัญ] สำหรับโหมด AES-128 ต้องแนบ Header ตอนโหลดด้วยเพื่อให้ขอคีย์อัตโนมัติสำเร็จ
    for k, v in HEADERS.items():
        download_cmd.extend(["-H", f"{k}: {v}"])
    
    # รันโปรแกรมหลักแบบคุยตรงหน้าจอเทอร์มินัลเพื่อให้เลือกสตรีมได้ปกติ
    subprocess.run(download_cmd)

    # แยก Logic การทำงานหลังดาวน์โหลดเสร็จสิ้น
    if is_widevine:
        print("\n[*] 2. ดาวน์โหลดเสร็จสิ้น กำลังควานหาล็อกเพื่อสกัดค่า PSSH ของไฟล์ที่เลือก...")
        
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
                        print(f"[+] Python แงะดึง PSSH ประจำสตรีมที่คุณเลือกสำเร็จ: {extracted_pssh}")

        if not extracted_pssh:
            print("[-] ข้อผิดพลาด: ไม่พบค่า PSSH ในระบบประวัติไฟล์ล็อก กรุณาลองใหม่อีกครั้ง")
            return

        # 3. นำ PSSH ไปแลกคีย์จาก TrueID
        print("[*] 3. กำลังส่ง PSSH ไปขอรับคีย์ถอดรหัสจากเซิร์ฟเวอร์...")
        try:
            device = Device.load("./device.wvd") 
            cdm = Cdm.from_device(device)
            session_id = cdm.open()
            keys_list = []
            
            try:
                challenge = cdm.get_license_challenge(session_id, PSSH(extracted_pssh))
                response = requests.post(LICENSE_URL, data=challenge, headers=HEADERS)
                
                if response.status_code == 200:
                    print("[+] แลกเปลี่ยนสิทธิ์กุญแจสำเร็จ! (200 OK)")
                    cdm.parse_license(session_id, response.content)
                    
                    print("\n================= KEY RESULTS =================")
                    for key in cdm.get_keys(session_id):
                        if hasattr(key, 'type') and str(key.type) != 'CONTENT':
                            continue
                        try:
                            kid_hex = key.kid.hex() if isinstance(key.kid, bytes) else key.kid.hex
                            key_hex = key.key.hex()
                            print(f"[+] KEY FOUND: {kid_hex}:{key_hex}")
                            keys_list.append((kid_hex, key_hex))
                        except: continue
                    print("===============================================\n")
                    
                    if keys_list:
                        execute_media_processing(keys_list)
                    else:
                        print("[-] ไม่พบคีย์ในระบบ")
                else:
                    print(f"[-] License Error: {response.status_code}")
            finally:
                cdm.close(session_id)
        except Exception as e:
            print(f"[-] Error: {str(e)}")

    else:
        # โหมด AES-128
        print("\n[*] 2-3. ตรวจพบว่าเป็นไฟล์ AES-128 ข้ามขั้นตอนการหา PSSH และถอดรหัส DRM...")
        execute_media_processing(keys=None)

def execute_media_processing(keys=None):
    # ควานหาไฟล์ภาพ เสียง และซับดิบที่โหลดมาได้ย้ายเข้าไปประมวลผลต่อ
    raw_videos = []
    raw_audios = []
    raw_subs = []
    
    for file in os.listdir("."):
        if "encrypted_temp" in file:
            if file.endswith((".mp4", ".ts")) and "audio" not in file.lower():
                raw_videos.append(file)
            elif file.endswith(".m4a") or (file.endswith((".mp4", ".ts")) and "audio" in file.lower()):
                raw_audios.append(file)
            elif file.endswith((".srt", ".vtt")):
                raw_subs.append(file)

    video_src = raw_videos[0] if raw_videos else None

    if not video_src:
        print("[-] ไม่พบไฟล์ดิบในโฟลเดอร์สำหรับนำไปถอดรหัส/รวมร่าง")
        return

    # กำหนดปลายทางตัวแปรที่จะใช้สำหรับรวมร่าง (FFMPEG)
    video_out = ""
    audio_list = []
    sub_list = []

    # =================================================================
    # LOGIC แยก: ถอดรหัส (Widevine) VS ไม่ถอดรหัส (AES)
    # =================================================================
    if keys:
        print(f"[*] 4. กำลังส่งไฟล์เข้ากระบวนการปลดล็อกออฟไลน์ด้วย mp4decrypt ไปยัง dir: {OUTPUT_DIR}")
        decrypt_args = []
        for kid, key in keys:
            decrypt_args.extend(["--key", f"{kid}:{key}"])

        # กำหนดปลายทางไฟล์ถอดรหัสให้อยู่ใน OUTPUT_DIR ทั้งหมด
        video_out = os.path.join(OUTPUT_DIR, "decrypted_video.mp4")

        try:
            # ถอดรหัสวิดีโอ
            subprocess.run([DECRYPTER_PATH] + decrypt_args + [video_src, video_out], check=True)
            
            # ถอดรหัสเสียงทุกไฟล์ที่หาเจอ พร้อมแงะชื่อภาษา
            for idx, a_src in enumerate(raw_audios):
                lang = "und"
                # ดึงคำว่า th, ja ออกจากชื่อไฟล์อย่างแม่นยำด้วย Regex
                match = re.search(r'\.([a-zA-Z]{2,3})\.(m4a|mp4)$', a_src.lower())
                if match:
                    lang = match.group(1)
                
                a_out = os.path.join(OUTPUT_DIR, f"decrypted_audio_{lang}_{idx}.m4a")
                subprocess.run([DECRYPTER_PATH] + decrypt_args + [a_src, a_out], check=True)
                audio_list.append({"file": a_out, "lang": lang, "tmp": a_src})

        except Exception as e:
            print(f"[-] mp4decrypt ทำงานผิดพลาด: {e}")
            return
    else:
        print(f"[*] 4. โหมด AES-128: ไฟล์ถูกปลดล็อกสำเร็จมาแล้ว ข้ามกระบวนการ mp4decrypt...")
        # ใช้ไฟล์ดิบที่โหลดมาเป็นตัวตั้งต้นให้ FFMPEG ได้เลย
        video_out = video_src
        
        # แงะชื่อภาษาของเสียงโดยไม่ต้องถอดรหัส
        for idx, a_src in enumerate(raw_audios):
            lang = "und"
            match = re.search(r'\.([a-zA-Z]{2,3})\.(m4a|mp4|ts)$', a_src.lower())
            if match:
                lang = match.group(1)
            audio_list.append({"file": a_src, "lang": lang, "tmp": a_src})

    # แงะชื่อภาษาของซับไทเทิล (ทำเหมือนกันทั้ง 2 โหมด เพราะซับไม่ต้องเข้า mp4decrypt)
    for s_src in raw_subs:
        lang = "und"
        match = re.search(r'\.([a-zA-Z]{2,3})\.(srt|vtt)$', s_src.lower())
        if match:
            lang = match.group(1)
        sub_list.append({"file": s_src, "lang": lang})

    # =================================================================
    # FFMPEG MUXING BLOCK
    # =================================================================
    print("[*] 5. กำลังมัดรวมร่างแทร็กที่เลือกด้วย ffmpeg...")
    final_output_path = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv") # ให้ออกมาเป็น .mkv
    
    if os.path.exists(video_out):
        mux_cmd = ["ffmpeg", "-y", "-i", video_out]
        
        # ใส่ไฟล์เสียงและซับไทเทิลเข้าไปในคำสั่ง ffmpeg
        for a in audio_list:
            mux_cmd.extend(["-i", a["file"]])
        for s in sub_list:
            mux_cmd.extend(["-i", s["file"]])

        # สั่ง Map ภาพให้ดึงมาแค่ 1 แทร็ก (ป้องกันแทร็กซ้ำซ้อน)
        mux_cmd.extend(["-map", "0:v:0"])
        
        # สั่ง Map เสียง พร้อมฝังชื่อภาษา
        for idx, a in enumerate(audio_list):
            input_idx = idx + 1 # Input ถัดจากภาพ
            mux_cmd.extend(["-map", f"{input_idx}:a:0"])
            mux_cmd.extend([f"-metadata:s:a:{idx}", f"language={a['lang']}"])
            
        # สั่ง Map ซับไทเทิล พร้อมฝังชื่อภาษา
        for idx, s in enumerate(sub_list):
            input_idx = 1 + len(audio_list) + idx # Input ถัดจากเสียง
            mux_cmd.extend(["-map", f"{input_idx}:s:0"])
            mux_cmd.extend([f"-metadata:s:s:{idx}", f"language={s['lang']}"])
            
        mux_cmd.extend(["-c", "copy", final_output_path])

        try:
            subprocess.run(mux_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("-" * 50)
            print(f"[+] ยินดีด้วยครับ! งานเสร็จสมบูรณ์ 100%")
            print(f"[+] ไฟล์วิดีโอตัวเต็มถูกบันทึกไว้ในไดเรกทอรี: {final_output_path}")
            
            # เคลียร์เศษชิ้นส่วนวิดีโอชั่วคราวทั้งหมด
            cleanup_files = [video_src, video_out] + [a["file"] for a in audio_list] + [a["tmp"] for a in audio_list] + [s["file"] for s in sub_list]
            for tmp in set(cleanup_files):
                if os.path.exists(tmp) and ".mkv" not in tmp: 
                    os.remove(tmp)
        except Exception as e:
            print(f"[-] ffmpeg รวมไฟล์ล้มเหลว: {e}")

if __name__ == "__main__":
    main()