import logging
import coloredlogs
import json
import requests
from bs4 import BeautifulSoup
import os
import subprocess
import shutil
from urllib.parse import unquote
import re
import sys

# ==========================================
# 0. CONFIGURATION (ตั้งค่าการใช้งานหลัก)
# ==========================================

# 🎯 1. ใส่ลิงก์วิดีโอที่ต้องการดาวน์โหลดเฉพาะเสียง
VIDEO_URL = "https://www.iq.com/play/เกิดใหม่ทั้งทีก็เป็นสไลม์ไปซะแล้ว-เดอะมูฟวี่-ภาคสายสัมพันธ์เพลิงสีชาด-2023-n4faqb6kt4?lang=th_th"

# 🎯 2. ระบุพาธไฟล์วิดีโอหลักที่คุณต้องการเอาเสียงไปยัดใส่ (เช่น ไฟล์ซับไทยที่คุณโหลดมาแล้ว)
# ถ้าไม่ต้องการรวมร่าง (แค่อยากได้ไฟล์เสียง .mka เฉยๆ) ให้ปล่อยว่างไว้เป็น ""
TARGET_VIDEO_FILE = r"that-time-i-got-reincarnated-as-a-slime-the-movie-scarlet-bond-2023-1v3ugjt7rcs.1080p.WEB-DL.mkv"

# 🎯 3. นำ Cookie ดิบจาก F12 มาวางในเครื่องหมายคำพูดด้านล่างนี้
RAW_COOKIE = "..."

# 🎯 4. พาธของโปรแกรม yt-dlp 
YTDLP_EXEC_PATH = "yt-dlp"

# 🎯 2. ภาษาสำรอง (กรณีสคริปต์ตรวจไม่พบภาษาใดๆ ในระบบ)
FALLBACK_AUDIO_LANG = "Japanese"  # <--- ปรับเป็นชื่อภาษาที่คุณต้องการได้เลย (เช่น "Original", "Japanese", "Thai")

# ==========================================
# 1. Define paths and directories
# ==========================================
current_dir = os.path.dirname(os.path.abspath(__file__))
temp_path = os.path.join(current_dir, "temp")
downloads_path = os.path.join(current_dir, "downloads")

os.makedirs(temp_path, exist_ok=True)
os.makedirs(downloads_path, exist_ok=True)
os.chdir(current_dir)

# ==========================================
# 2. Configure logging
# ==========================================
LOG_FORMAT = "{asctime} [{levelname[0]}] {name} : {message}"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_STYLE = "{"
logger = logging.getLogger("iQ-AudioMux")
coloredlogs.install(level="INFO", fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT, style=LOG_STYLE)

# ==========================================
# 3. Configure session & Generate Cookie File
# ==========================================
session = requests.Session()
cookie_dict = {}

if RAW_COOKIE and RAW_COOKIE != "ใส่_COOKIE_ของคุณตรงนี้":
    for item in RAW_COOKIE.split(';'):
        if '=' in item:
            k, v = item.strip().split('=', 1)
            cookie_dict[k.strip()] = v.strip()
            session.cookies.set(k.strip(), v.strip(), domain='.iq.com', path='/')
else:
    logger.error("RAW_COOKIE ว่างเปล่า กรุณาตรวจสอบ")
    sys.exit(1)

if not VIDEO_URL:
    logger.error("VIDEO_URL ว่างเปล่า กรุณาใส่ลิงก์วิดีโอในส่วน CONFIGURATION")
    sys.exit(1)

cookie_file_path = os.path.join(temp_path, "iq_yt_cookies_audio.txt")
with open(cookie_file_path, "w", encoding="utf-8") as f:
    f.write("# Netscape HTTP Cookie File\n")
    for k, v in cookie_dict.items():
        f.write(f".iq.com\tTRUE\t/\tFALSE\t2147483647\t{k}\t{v}\n")

headers = {
    'origin': 'https://www.iq.com',
    'referer': 'https://www.iq.com/',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# ==========================================
# 4. Extract Video Info & Detect Language 🔍
# ==========================================
clean_url = VIDEO_URL.split('?')[0]
logger.info(f"ดึงข้อมูลวิดีโอจาก: {clean_url}")
response = session.get(clean_url, headers=headers)
soup = BeautifulSoup(response.text, 'html.parser')

script_tag = soup.find('script', id='__NEXT_DATA__')
next_data = json.loads(script_tag.string) if script_tag else {}

audio_lang_name = "Unknown"
cur_video_info = {}

if next_data:
    initial_state = next_data.get('props', {}).get('store', {}).get('initialState', {})
    play_info = initial_state.get('play', {})
    cur_video_info = play_info.get('curVideoInfo', {})
    if not cur_video_info:
        cur_video_info = initial_state.get('play', {}).get('curVideoInfo', {})

if cur_video_info:
    audio_info = cur_video_info.get('audioInfoList', [])
    if audio_info and len(audio_info) > 0:
        audio_lang_name = audio_info[0].get('name', 'Unknown')
    else:
        cat_map = cur_video_info.get('categoryTagMap', {})
        lang_tags = cat_map.get('Language', [])
        if lang_tags and len(lang_tags) > 0:
            audio_lang_name = lang_tags[0].get('name', 'Unknown')

if audio_lang_name == "Unknown" or audio_lang_name == "":
    if "พากย์ไทย" in unquote(VIDEO_URL) or "thai" in unquote(VIDEO_URL).lower():
        audio_lang_name = "Thai"
    else:
        audio_lang_name = FALLBACK_AUDIO_LANG

lang_code_map = {
    "thai": "tha", "ไทย": "tha", "พากย์ไทย": "tha",
    "korean": "kor", "เกาหลี": "kor",
    "japanese": "jpn", "ญี่ปุ่น": "jpn",
    "english": "eng", "อังกฤษ": "eng",
    "chinese": "chi", "mandarin": "chi", "จีน": "chi",
    "vietnamese": "vie", "เวียดนาม": "vie",
    "indonesian": "ind", "อินโดนีเซีย": "ind",
    "malay": "may", "มาเลย์": "may",
    "original": "und"
}
audio_lang_code = lang_code_map.get(audio_lang_name.lower(), "und")

logger.info(f"🎯 ตรวจพบเสียงภาษา: '{audio_lang_name}' (ISO Code: {audio_lang_code})")

playLocSuffix_clean = re.sub(r'[\\/:*?"<>|]', '_', clean_url.split('/')[-1])
title_episode_uwu = playLocSuffix_clean.replace(" ", ".")

# ==========================================
# 5. Download Audio via yt-dlp (โหมดประหยัดเน็ต)
# ==========================================
ytdlp_path = os.path.join(current_dir, YTDLP_EXEC_PATH)
if not os.path.exists(ytdlp_path) and shutil.which(YTDLP_EXEC_PATH):
    ytdlp_path = YTDLP_EXEC_PATH
elif not os.path.exists(ytdlp_path):
    logger.warning(f"ไม่พบ {YTDLP_EXEC_PATH} จะพยายามดึงจาก System Path แทน")
    ytdlp_path = YTDLP_EXEC_PATH

logger.info(f"เริ่มการดาวน์โหลดเฉพาะ Audio (ดึงจากไฟล์ความละเอียดสูงสุด 1080p เพื่อคุณภาพเสียงที่ดีที่สุด)...")
output_audio_template = os.path.join(temp_path, f"{title_episode_uwu}_RAW.m4a")

ytdlp_cmd = [
    ytdlp_path,
    "--cookies", cookie_file_path,
    # 🎯 บังคับให้โหลดไฟล์คุณภาพสูงสุด (1080p) มาสกัดเสียง เพื่อให้ได้เนื้อเสียงที่ดีที่สุดตามที่คุณต้องการ
    "-f", "bestvideo+bestaudio/best", 
    "--extract-audio",
    "--audio-format", "m4a",
    "-N", "16",
    "-o", output_audio_template,
    "--no-playlist",
    VIDEO_URL
]

my_env = os.environ.copy()
my_env["PATH"] = current_dir + os.pathsep + my_env.get("PATH", "")
my_env["OPENSSL_CONF"] = "/dev/null"

try:
    subprocess.run(ytdlp_cmd, check=True, env=my_env)
    logger.info("ดาวน์โหลดไฟล์เสียงสำเร็จ!")
except subprocess.CalledProcessError:
    logger.error("yt-dlp failed to download the audio.")
    sys.exit(1)

# ==========================================
# 6. Target Muxing / Metadata Tagging / Auto-Replace 🔄
# ==========================================
input_audio = os.path.join(temp_path, f"{title_episode_uwu}_RAW.m4a")

if os.path.exists(input_audio):
    actual_target_path = ""
    
    # 🔍 ระบบค้นหาไฟล์ Target อัตโนมัติ
    if TARGET_VIDEO_FILE:
        if os.path.exists(TARGET_VIDEO_FILE):
            actual_target_path = TARGET_VIDEO_FILE
        else:
            logger.info(f"ค้นหาไฟล์เป้าหมาย: '{TARGET_VIDEO_FILE}' ในระบบ...")
            for root, dirs, files in os.walk(downloads_path):
                if TARGET_VIDEO_FILE in files:
                    actual_target_path = os.path.join(root, TARGET_VIDEO_FILE)
                    logger.info(f"เจอไฟล์เป้าหมายแล้วที่: {actual_target_path}")
                    break

    # กรณี: เจอไฟล์ Target ให้ทำการยัดเสียงลงวิดีโอหลัก
    if actual_target_path:
        logger.info(f"เริ่มกระบวนการฝังเสียงลงในวิดีโอหลัก...")
        
        target_dir = os.path.dirname(actual_target_path)
        target_name, target_ext = os.path.splitext(os.path.basename(actual_target_path))
        output_muxed = os.path.join(target_dir, f"{target_name}_Muxed{target_ext}")
        
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-i", actual_target_path, # วิดีโอหลัก (Index 0)
            "-i", input_audio,        # เสียงที่จะเพิ่ม (Index 1)
            "-map", "0",              # เอาทุกอย่างของวิดีโอหลักมาหมด
            "-map", "1:a",            # เอาเฉพาะเสียงจากไฟล์ที่เพิ่งโหลด
            "-c", "copy",             # ห้ามลดคุณภาพ!
            f"-metadata:s:a:1", f"language={audio_lang_code}",
            f"-metadata:s:a:1", f"title={audio_lang_name}",
            output_muxed
        ]
        
        try:
            # รัน FFmpeg เพื่อสร้างไฟล์ _Muxed
            subprocess.run(ffmpeg_cmd, check=True, capture_output=True)
            
            # เมื่อทำสำเร็จ ให้ลบไฟล์เสียงดิบ (.m4a) ทิ้ง
            os.remove(input_audio)
            
            # 🪄 เวทมนตร์สับเปลี่ยนไฟล์ (Auto-Replace)
            logger.info("รวมร่างสำเร็จ! กำลังสับเปลี่ยนชื่อไฟล์ให้แนบเนียน...")
            if os.path.exists(output_muxed):
                os.remove(actual_target_path)               # ลบไฟล์เป้าหมายดั้งเดิมทิ้ง
                os.rename(output_muxed, actual_target_path) # เปลี่ยนชื่อไฟล์ใหม่ให้เหมือนไฟล์ดั้งเดิมเป๊ะ
                
            logger.info(f"🎉 เสร็จสมบูรณ์! ไฟล์วิดีโอของคุณได้รับการอัปเกรดเสียงแล้วอยู่ที่:")
            logger.info(f"👉 {actual_target_path}")
            
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg muxing failed: {e.stderr.decode() if e.stderr else e}")
        except Exception as e:
            logger.error(f"เกิดข้อผิดพลาดในการสับเปลี่ยนไฟล์: {e}")
            logger.info(f"ไฟล์ที่รวมร่างแล้วถูกบันทึกไว้ชั่วคราวที่: {output_muxed}")

    # กรณี: ไม่มียูสเซอร์ระบุไฟล์ Target หรือหาไฟล์ไม่เจอ จะสร้างเฉพาะไฟล์เสียง .mka ให้
    else:
        if TARGET_VIDEO_FILE:
            logger.warning(f"หาไฟล์ '{TARGET_VIDEO_FILE}' ไม่เจอ! จะทำการสร้างเฉพาะไฟล์เสียงแยกให้แทน")
            
        output_audio = os.path.join(downloads_path, f"{title_episode_uwu}.{audio_lang_name}.mka")
        logger.info(f"กำลังสร้างไฟล์เสียงแยกพร้อมฝัง Metadata ({audio_lang_name})...")
        
        ffmpeg_cmd = [
            "ffmpeg", "-y", "-i", input_audio,
            "-c:a", "copy",
            "-metadata:s:a:0", f"language={audio_lang_code}",
            "-metadata:s:a:0", f"title={audio_lang_name}",
            output_audio
        ]
        
        try:
            subprocess.run(ffmpeg_cmd, check=True, capture_output=True)
            logger.info(f"เสร็จสมบูรณ์! ไฟล์ Audio แยกพร้อมนำไปรวมร่างอยู่ที่:")
            logger.info(f"👉 {output_audio}")
            os.remove(input_audio)
        except subprocess.CalledProcessError as e:
            logger.warning(f"FFmpeg tagging failed: {e.stderr.decode() if e.stderr else e}")

else:
    logger.error("ไม่พบไฟล์เสียง RAW ที่ดาวน์โหลดมา")

# ทำความสะอาด
try:
    if os.path.exists(cookie_file_path): os.remove(cookie_file_path)
except Exception:
    pass

logger.info("All processes completed.")