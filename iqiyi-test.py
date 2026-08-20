import logging
import coloredlogs
import json
import requests
from bs4 import BeautifulSoup
import os
import subprocess
import shutil
from hashlib import md5
from time import time
from urllib.parse import urlencode, unquote
import re
import execjs

# ==========================================
# 0. CONFIGURATION (ตั้งค่าการใช้งานหลัก)
# ==========================================

# 🎯 1. ใส่ลิงก์วิดีโอที่ต้องการดาวน์โหลด (ไม่ต้องไปใส่ -i ใน Terminal แล้ว)
VIDEO_URL = "https://www.iq.com/play/that-time-i-got-reincarnated-as-a-slime-the-movie-scarlet-bond-2023-1v3ugjt7rcs?lang=th_th"

# 🎯 2. นำ Cookie ดิบจาก F12 มาวางในเครื่องหมายคำพูดด้านล่างนี้
RAW_COOKIE = "..."

PATH_FOLDER = "That Time I Got Reincarnated as a Slime the Movie Scarlet Bond (2023) [imdbid-tt15467380]"

# 🎯 3. ภาษาสำรอง (กรณีสคริปต์ตรวจไม่พบภาษาใดๆ ในระบบ)
FALLBACK_AUDIO_LANG = "Thai"  # <--- ปรับเป็นชื่อภาษาที่คุณต้องการได้เลย (เช่น "Original", "Japanese", "Thai")

# 🎯 4. พาธของโปรแกรม yt-dlp 
# - ถ้าใช้ Linux และติดตั้งผ่าน pip (วิธีที่ 2) ให้ใส่ "yt-dlp"
# - ถ้าใช้ Linux โหลดไฟล์มาวางในโฟลเดอร์เดียวกับสคริปต์ (วิธีที่ 1) ให้ใส่ "./yt-dlp"
# - ถ้าใช้ Windows ให้ใส่ "yt-dlp.exe"
YTDLP_EXEC_PATH = "yt-dlp"

# ==========================================
# 1. Define paths and directories
# ==========================================
current_dir = os.path.dirname(os.path.abspath(__file__))
temp_path = os.path.join(current_dir, "temp")

downloads_path = os.path.join(current_dir, f"downloads/{PATH_FOLDER}")
subtitles_path = os.path.join(current_dir, "subtitles")

os.makedirs(subtitles_path, exist_ok=True)
os.makedirs(temp_path, exist_ok=True)
os.makedirs(downloads_path, exist_ok=True)
os.chdir(current_dir)

# ==========================================
# 2. Configure logging
# ==========================================
LOG_FORMAT = "{asctime} [{levelname[0]}] {name} : {message}"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_STYLE = "{"

logger = logging.getLogger("iQ")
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
    exit(1)

if not VIDEO_URL:
    logger.error("VIDEO_URL ว่างเปล่า กรุณาใส่ลิงก์วิดีโอในส่วน CONFIGURATION")
    exit(1)

# สร้างไฟล์ Netscape Cookie ส่งให้ yt-dlp ใช้อัตโนมัติ
cookie_file_path = os.path.join(temp_path, "iq_yt_cookies.txt")
with open(cookie_file_path, "w", encoding="utf-8") as f:
    f.write("# Netscape HTTP Cookie File\n")
    for k, v in cookie_dict.items():
        f.write(f".iq.com\tTRUE\t/\tFALSE\t2147483647\t{k}\t{v}\n")

# Extract UID
uid = '0'
if 'I00002' in cookie_dict:
    try:
        i00002_decoded = unquote(cookie_dict['I00002'])
        i00002_json = json.loads(i00002_decoded)
        uid = str(i00002_json.get('data', {}).get('uid', '0'))
        logger.info(f"Loaded VIP Profile (Intl): UID={uid}")
    except Exception as e:
        logger.warning(f"Could not parse I00002 cookie: {e}")

if 'I00001' in cookie_dict and 'P00001' not in cookie_dict:
    session.cookies.set('P00001', cookie_dict['I00001'], domain='.iq.com', path='/')
    cookie_dict['P00001'] = cookie_dict['I00001']

headers = {
    'origin': 'https://www.iq.com',
    'referer': 'https://www.iq.com/',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# ==========================================
# 4. Extract Video Info (tvId, vid) & Detect Audio Language 🔍
# ==========================================
clean_url = VIDEO_URL.split('?')[0]
logger.info(f"Fetching video info for: {clean_url}")
response = session.get(clean_url, headers=headers)
soup = BeautifulSoup(response.text, 'html.parser')

script_tag = soup.find('script', id='__NEXT_DATA__')
next_data = json.loads(script_tag.string) if script_tag else {}

album_id = None
tv_id = None
vid = None
audio_lang_name = "Unknown"

if next_data:
    initial_state = next_data.get('props', {}).get('store', {}).get('initialState', {})
    album_data = initial_state.get('album', {}).get('albumMsg', {})
    if not album_data: album_data = initial_state.get('detail', {}).get('albumMsg', {})
    album_id = album_data.get('albumId')
    
    play_info = initial_state.get('play', {})
    cur_video_info = play_info.get('curVideoInfo', {})
    if not cur_video_info:
        cur_video_info = next_data.get('props', {}).get('store', {}).get('initialState', {}).get('play', {}).get('curVideoInfo', {})

    tv_id = cur_video_info.get('tvId')
    vid = cur_video_info.get('vid')
    
    # 🎯 อัลกอริทึมดึงข้อมูลภาษาของเสียงหลัก
    if cur_video_info:
        audio_info = cur_video_info.get('audioInfoList', [])
        if audio_info and len(audio_info) > 0:
            audio_lang_name = audio_info[0].get('name', 'Unknown')
        else:
            cat_map = cur_video_info.get('categoryTagMap', {})
            lang_tags = cat_map.get('Language', [])
            if lang_tags and len(lang_tags) > 0:
                audio_lang_name = lang_tags[0].get('name', 'Unknown')

# 🎯 Fallback เผื่อหาใน JSON ไม่เจอ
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
}

audio_lang_code = lang_code_map.get(audio_lang_name.lower(), "und")
logger.info(f"🎯 ตรวจพบเสียงภาษาหลัก: '{audio_lang_name}' (ISO Code: {audio_lang_code})")

# 🎯 แก้ไขบั๊ก albumId = 0 ให้เช็คแบบ Is None
if album_id is None or tv_id is None or not vid:
    album_id_match = re.search(r'"albumId":\s*"?(\d+)"?', response.text)
    album_id = album_id_match.group(1) if album_id_match else album_id
    
    tv_id_match = re.search(r'"tvId":\s*"?(\d+)"?', response.text)
    tv_id = tv_id_match.group(1) if tv_id_match else tv_id
    
    vid_match = re.search(r'"vid":\s*"([a-fA-F0-9]+)"', response.text)
    vid = vid_match.group(1) if vid_match else vid

if album_id is None or tv_id is None or not vid:
    logger.error("Could not extract albumId, tvId, or vid from page")
    exit(1)

logger.info(f"Found: albumId={album_id}, tvId={tv_id}, vid={vid}")
playLocSuffix_clean = re.sub(r'[\\/:*?"<>|]', '_', clean_url.split('/')[-1])
title_episode_uwu = playLocSuffix_clean.replace(" ", ".")

# ==========================================
# 5. Fetch Dash API (เฉพาะเพื่อดึง Subtitles)
# ==========================================
text = f"d41d8cd98f00b204e9800998ecf8427e{int(time() * 1000)}{tv_id}"
md = md5()
md.update(text.encode())
auth_key = md.hexdigest()
dfp_value = cookie_dict.get('__dfp', '')

params_avc = {
    "tvid": tv_id, "bid": "500", "vid": vid, "src": "01011021010010000000",
    "vt": "0", "rs": "1", "uid": uid, "ori": "pcw", "ps": "0",
    "k_uid": cookie_dict.get('QC005', ''), "pt": "0", "d": "0", "s": "", "lid": "", "slid": "0",
    "cf": "", "ct": "", "authKey": auth_key, "k_tag": "1", "ost": "0", "ppt": "0",
    "dfp": dfp_value, "locale": "th_th", "k_err_retries": "0", "qd_v": "2",
    "tm": int(time() * 1000), 'prio': '{"ff":"m3u8","code":2}', 'su': '2', 'sver': '2',
    'bop': f'{{"version":"10.0","dfp":"{dfp_value}","b_ft1":0}}', "ut": "1",
}

try:
    cmd5js = execjs.compile(open("cmd5x.js").read())
except FileNotFoundError:
    logger.error("cmd5x.js not found. It is required for subtitles extraction.")
    exit(1)

url_avc = "/dash?" + urlencode(params_avc)
vf_avc = cmd5js.call("parse_vf", url_avc)
dash_url_avc = f"https://intl-api.iq.com/3f4/cache-video.iq.com{url_avc}&vf={vf_avc}"

logger.info("Requesting Subtitles Metadata...")
response_episode = session.get(dash_url_avc, headers=headers)
data_avc = response_episode.json()

# ==========================================
# 6. Download Subtitles
# ==========================================
subtitles = data_avc.get('data', {}).get('program', {}).get('stl', [])
subtitles_dict = {sub.get('_name', 'unknown'): sub.get('srt') for sub in subtitles if 'srt' in sub}

srt_files_metadata = []
logger.info("Downloading Subtitles:")

for language, srt_url in subtitles_dict.items():
    logger.info(f"├ SUB | [SRT] | {language}")
    if not srt_url.startswith('http'):
        srt_url = f'https://meta.video.iqiyi.com{srt_url}'

    response_subtitle = session.get(srt_url, headers=headers)
    if response_subtitle.status_code == 200:
        language_clean = re.sub(r'[\\/:*?"<>|]', '_', language)
        filename = os.path.join(subtitles_path, f'{title_episode_uwu}_{language_clean}.srt')
        with open(filename, 'wb') as subtitle_file:
            subtitle_file.write(response_subtitle.content)
        srt_files_metadata.append((language_clean, filename))

# ==========================================
# 7. Download Video (1080p) via yt-dlp
# ==========================================
ytdlp_path = os.path.join(current_dir, YTDLP_EXEC_PATH)
if not os.path.exists(ytdlp_path) and shutil.which(YTDLP_EXEC_PATH):
    # กรณีเรียกจาก System Path (เช่น pip install yt-dlp)
    ytdlp_path = YTDLP_EXEC_PATH
elif not os.path.exists(ytdlp_path):
    logger.warning(f"ไม่พบ {YTDLP_EXEC_PATH} ในโฟลเดอร์ปัจจุบัน จะพยายามดึงจาก System Path แทน")
    ytdlp_path = YTDLP_EXEC_PATH

logger.info("Starting Video Download (Best Quality) using yt-dlp...")
output_video_template = os.path.join(temp_path, f"{title_episode_uwu}_RAW.%(ext)s")

ytdlp_cmd = [
    ytdlp_path,
    "--cookies", cookie_file_path,
    "-f", "bestvideo+bestaudio/best",
    "--merge-output-format", "mp4",
    "-N", "16",  # <--- 🚀 บังคับให้ yt-dlp โหลดพร้อมกัน 16 ท่อ (Threads)
    "-o", output_video_template,
    "--no-playlist",
    VIDEO_URL
]

# สำเนา Environment Variables ของระบบมา แล้วยัดโฟลเดอร์ปัจจุบันเข้าไปใน PATH
my_env = os.environ.copy()
my_env["PATH"] = current_dir + os.pathsep + my_env.get("PATH", "")

# 🎯 แก้บั๊ก OpenSSL ของ PhantomJS บน Linux รุ่นใหม่
my_env["OPENSSL_CONF"] = "/dev/null"

try:
    subprocess.run(ytdlp_cmd, check=True, env=my_env)
    logger.info("yt-dlp Download concluded!")
except subprocess.CalledProcessError:
    logger.error("yt-dlp failed to download the video. Please check your URL, cookies, and yt-dlp path.")
    exit(1)

# ==========================================
# 8. Muxing Process
# ==========================================
def mux_video(input_video_path, output_mkv_path, subtitles_list, audio_name, audio_code):
    if not os.path.exists(input_video_path):
        logger.warning("Source video not found. Skipping Muxing.")
        return

    ffmpeg_cmd = ["ffmpeg", "-y", "-i", input_video_path]
    for _, srt_path in subtitles_list:
        ffmpeg_cmd.extend(["-i", srt_path])

    ffmpeg_cmd.append("-map")
    ffmpeg_cmd.append("0:v")
    ffmpeg_cmd.append("-map")
    ffmpeg_cmd.append("0:a?")

    # 🎯 ฝังป้ายชื่อภาษาและรหัส ISO ให้กับ Track เสียงหลัก (แทนที่คำว่า Track 1)
    ffmpeg_cmd.extend([
        "-metadata:s:a:0", f"language={audio_code}",
        "-metadata:s:a:0", f"title={audio_name}"
    ])

    for i, (lang, _) in enumerate(subtitles_list):
        ffmpeg_cmd.append("-map")
        ffmpeg_cmd.append(f"{i+1}:s")
        ffmpeg_cmd.append(f"-metadata:s:s:{i}")
        ffmpeg_cmd.append(f"language={lang}")
        ffmpeg_cmd.append(f"-metadata:s:s:{i}")
        ffmpeg_cmd.append(f"title={lang}")

    ffmpeg_cmd.extend(["-c:v", "copy", "-c:a", "copy", "-c:s", "srt", output_mkv_path])
    
    try:
        logger.info(f"Muxing Final Video with Audio tag '{audio_name}' and {len(subtitles_list)} subtitles...")
        subprocess.run(ffmpeg_cmd, check=True, capture_output=True)
        logger.info(f"Muxed successfully into: {output_mkv_path}")
        os.remove(input_video_path)
    except subprocess.CalledProcessError as e:
        logger.warning(f"Subtitle muxing failed: {e.stderr.decode() if e.stderr else e}")

# หาไฟล์ที่ yt-dlp โหลดมา
input_video = None
for ext in ['.mp4', '.mkv', '.webm']:
    temp_vid = os.path.join(temp_path, f"{title_episode_uwu}_RAW{ext}")
    if os.path.exists(temp_vid):
        input_video = temp_vid
        break

if input_video:
    output_mkv = os.path.join(downloads_path, f"{title_episode_uwu}.1080p.WEB-DL.mkv")
    # 🎯 ส่งตัวแปร audio_lang_name และ audio_lang_code เข้าไปในฟังก์ชัน Muxing ด้วย
    mux_video(input_video, output_mkv, srt_files_metadata, audio_lang_name, audio_lang_code)

try:
    if os.path.exists(cookie_file_path): os.remove(cookie_file_path)
    if os.path.exists(subtitles_path): shutil.rmtree(subtitles_path)
except Exception as e:
    logger.debug(f"Cleanup error: {e}")

logger.info("All processes completed.")