import logging
import coloredlogs
import json
import requests
from bs4 import BeautifulSoup
import http.cookiejar
import os
import subprocess
import shutil
from hashlib import md5
from time import time
from urllib.parse import urlencode, unquote
import re
import argparse
import execjs

parser = argparse.ArgumentParser(description="Fetch video information from a given URL")
parser.add_argument("-i", "--url", required=True, help="URL of the video episode")
args = parser.parse_args()

# ==========================================
# 1. Define paths and directories
# ==========================================
current_dir = os.path.dirname(os.path.abspath(__file__))
temp_path = os.path.join(current_dir, "temp")
downloads_path = os.path.join(current_dir, "downloads")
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
# 3. Configure session, cookies and UID
# ==========================================
session = requests.Session()
cookie_jar = http.cookiejar.MozillaCookieJar()
try:
    cookie_jar.load("iq_cookies.txt")
except FileNotFoundError:
    logger.error("Cookie file 'iq_cookies.txt' not found. Make sure it exists in the current directory.")
    exit(1)
    
# อัปเดต Cookie จากไฟล์เข้า Session
session.cookies.update(cookie_jar)
cookie_dict = requests.utils.dict_from_cookiejar(session.cookies)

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
elif 'P00003' in cookie_dict:
    uid = cookie_dict['P00003']
    logger.info(f"Loaded VIP Profile (CN): UID={uid}")
else:
    logger.warning("No VIP User ID found in cookies. Requests will be treated as a Free User.")

# จำลอง P00001 จาก I00001
if 'I00001' in cookie_dict and 'P00001' not in cookie_dict:
    session.cookies.set('P00001', cookie_dict['I00001'], domain='.iq.com', path='/')
    cookie_dict['P00001'] = cookie_dict['I00001']
    logger.info("Mapped I00001 to P00001 for VIP authentication")

headers = {
    'origin': 'https://www.iq.com',
    'referer': 'https://www.iq.com/',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# ==========================================
# 4. Extract Video Info (tvId, vid)
# ==========================================
# ลบพารามิเตอร์ขยะที่อาจติดมากับ URL
clean_url = args.url.split('?')[0]
logger.info(f"Fetching video info for: {clean_url}")
response = session.get(clean_url, headers=headers)
soup = BeautifulSoup(response.text, 'html.parser')

script_tag = soup.find('script', id='__NEXT_DATA__')
next_data = json.loads(script_tag.string) if script_tag else {}

album_id = None
tv_id = None
vid = None

if next_data:
    initial_state = next_data.get('props', {}).get('store', {}).get('initialState', {})
    album_data = initial_state.get('album', {}).get('albumMsg', {})
    if not album_data:
        album_data = initial_state.get('detail', {}).get('albumMsg', {})

    album_id = album_data.get('albumId')
    
    play_info = initial_state.get('play', {})
    cur_video_info = play_info.get('curVideoInfo', {})
    if not cur_video_info:
        cur_video_info = next_data.get('props', {}).get('store', {}).get('initialState', {}).get('play', {}).get('curVideoInfo', {})

    tv_id = cur_video_info.get('tvId')
    vid = cur_video_info.get('vid')

if not album_id or not tv_id or not vid:
    # Fallback RegEx
    album_id_match = re.search(r'"albumId":(\d+)', response.text)
    album_id = album_id_match.group(1) if album_id_match else album_id
    
    tv_id_match = re.search(r'"tvId":(\d+)', response.text)
    tv_id = tv_id_match.group(1) if tv_id_match else tv_id
    
    vid_match = re.search(r'"vid":"([a-f0-9]+)"', response.text)
    vid = vid_match.group(1) if vid_match else vid

if not album_id or not tv_id or not vid:
    logger.error("Could not extract albumId, tvId, or vid from page")
    exit(1)

logger.info(f"Found: albumId={album_id}, tvId={tv_id}, vid={vid}")

# ==========================================
# 5. Build API Parameters
# ==========================================
text = f"d41d8cd98f00b204e9800998ecf8427e{int(time() * 1000)}{tv_id}"
md = md5()
md.update(text.encode())
auth_key = md.hexdigest()

dfp_value = cookie_dict.get('__dfp', '')

# บังคับใช้ bid 600 (1080p) สำหรับ Standard VIP
params_hevc = {
    "tvid": tv_id, "bid": "600", "vid": vid, "src": "01011021010010000000",
    "vt": "0", "rs": "1", "uid": uid, "ori": "pcw", "ps": "0",
    "k_uid": cookie_dict.get('QC005', ''), "pt": "0", "d": "0", "s": "", "lid": "", "slid": "0",
    "cf": "", "ct": "", "authKey": auth_key, "k_tag": "1", "ost": "0", "ppt": "0",
    "dfp": dfp_value, "locale": "th_th", "k_err_retries": "0", "qd_v": "2",
    "tm": int(time() * 1000), "qdy": "a", "qds": "0", "prio": '{"ff":"","code":2}', 
    "k_ft2": "8191", "k_ft1": "143486267424900", "k_ft4": "1581060", "k_ft7": "4", "k_ft5": "1",
    'bop': f'{{"version":"10.0","dfp":"{dfp_value}","b_ft1":0}}', "ut": "1",
}

params_avc = {
    "tvid": tv_id, "bid": "600", "vid": vid, "src": "01011021010010000000",
    "vt": "0", "rs": "1", "uid": uid, "ori": "pcw", "ps": "0",
    "k_uid": cookie_dict.get('QC005', ''), "pt": "0", "d": "0", "s": "", "lid": "", "slid": "0",
    "cf": "", "ct": "", "authKey": auth_key, "k_tag": "1", "ost": "0", "ppt": "0",
    "dfp": dfp_value, "locale": "th_th", "k_err_retries": "0", "qd_v": "2",
    "tm": int(time() * 1000), 'prio': '{"ff":"f4v","code":2}', 'su': '2', 'sver': '2',
    'X-USER-MODE': 'id', 'k_ft1': '141287244169348', 'k_ft4': '34359738372', 'k_ft7': '0', 'k_ft5': '16777217',
    'bop': f'{{"version":"10.0","dfp":"{dfp_value}","b_ft1":0}}', "ut": "1",
}

# ==========================================
# 6. Fetch Dashboard Information (Dash API)
# ==========================================
try:
    cmd5js = execjs.compile(open("cmd5x.js").read())
except FileNotFoundError:
    logger.error("cmd5x.js not found. It is required to generate the vf token.")
    exit(1)

# AVC Request
url_avc = "/dash?" + urlencode(params_avc)
vf_avc = cmd5js.call("parse_vf", url_avc)
dash_url_avc = f"https://intl-api.iq.com/3f4/cache-video.iq.com{url_avc}&vf={vf_avc}"

logger.info("Requesting AVC Dash data...")
response_episode = session.get(dash_url_avc, headers=headers)
if response_episode.status_code != 200:
    logger.error(f"Failed to get AVC dash: HTTP {response_episode.status_code}")
    exit(1)

data_avc = response_episode.json()
print(json.dumps(data_avc.get('data', {}).get('program', {}).get('video', []), indent=2))

# ตรวจสอบ Error จากฝั่งเซิร์ฟเวอร์
if 'data' not in data_avc or not data_avc.get('data', {}).get('program'):
    error_code = data_avc.get('code', 'Unknown')
    boss_ts = data_avc.get('boss_ts', {})
    boss_msg = boss_ts.get('msg', 'No message')
    logger.error(f"Server Error Code: {error_code}")
    logger.error(f"Server Message: {boss_msg}")
    if error_code == "A00000" and boss_ts.get('code') == "Q00503":
        logger.error("=> สาเหตุ: บัญชีของคุณไม่มีสิทธิ์รับชมคอนเทนต์นี้ (อาจติด Fast Track หรือระดับ VIP ไม่ถึง)")
    exit(1)

try:
    video_list_avc = data_avc.get('data', {}).get('program', {}).get('video', [])
    m3u8_info_avc = next((v for v in video_list_avc if 'm3u8' in v), None)
    if not m3u8_info_avc:
        logger.error("No M3U8 found in AVC response. It might be blocked or VIP only.")
        exit(1)
    
    scrsz_avc = m3u8_info_avc.get('scrsz', 'Unknown')
    m3u8_uwu_avc = m3u8_info_avc.get('m3u8', '')
except (KeyError, TypeError) as e:
    logger.error(f"Failed to parse AVC JSON structure: {e}")
    exit(1)

# HEVC Request
url_hevc = "/dash?" + urlencode(params_hevc)
vf_hevc = cmd5js.call("parse_vf", url_hevc)
dash_url_hevc = f"https://intl-api.iq.com/3f4/cache-video.iq.com{url_hevc}&vf={vf_hevc}"

logger.info("Requesting HEVC Dash data...")
response_episode_hevc = session.get(dash_url_hevc, headers=headers)

scrsz_hevc = "Unknown"
m3u8_uwu_hevc = ""
if response_episode_hevc.status_code == 200:
    data_hevc = response_episode_hevc.json()
    try:
        video_list_hevc = data_hevc.get('data', {}).get('program', {}).get('video', [])
        m3u8_info_hevc = next((v for v in video_list_hevc if 'm3u8' in v), None)
        if m3u8_info_hevc:
            scrsz_hevc = m3u8_info_hevc.get('scrsz', 'Unknown')
            m3u8_uwu_hevc = m3u8_info_hevc.get('m3u8', '')
        else:
             logger.warning("No HEVC stream found.")
    except (KeyError, TypeError):
         pass

# ==========================================
# 7. Extract Subtitles & Setup File Names
# ==========================================
subtitles = data_avc.get('data', {}).get('program', {}).get('stl', [])
subtitles_dict = {sub.get('_name', 'unknown'): sub.get('srt') for sub in subtitles if 'srt' in sub}

playLocSuffix_clean = re.sub(r'[\\/:*?"<>|]', '_', clean_url.split('/')[-1])

try:
    resolution = int(scrsz_avc.split('x')[1])
except IndexError:
    resolution = 1080

title_episode = playLocSuffix_clean
title_episode_uwu = title_episode.replace(" ", ".")
title_video = f'Title: {title_episode}'
info_video = f"Getting tracks for {title_episode} [{tv_id}]"

logger.info(title_video)
logger.info(info_video)

filename_audio = f'├ AUD | [AAC] | 2.0'
filename_video_avc = f'{title_episode_uwu}.iQ.{resolution}p.WEB-DL.AAC2.0.H.264'
filename_info_avc = f'├ VID | [H.264, SDR] | {scrsz_avc}'
filename_video_hevc = f'{title_episode_uwu}.iQ.{resolution}p.WEB-DL.AAC2.0.H.265'
filename_info_hevc = f'├ VID | [H.265, SDR] | {scrsz_hevc}'

m3u8_file_avc = os.path.join(temp_path, f'{title_episode_uwu}.iQ.avc.m3u8')
m3u8_file_hevc = os.path.join(temp_path, f'{title_episode_uwu}.iQ.hevc.m3u8')

with open(m3u8_file_avc, 'w', encoding='utf-8') as file:
    file.write(m3u8_uwu_avc)

if m3u8_uwu_hevc:
    with open(m3u8_file_hevc, 'w', encoding='utf-8') as file:
        file.write(m3u8_uwu_hevc)

logger.info("Video Tracks:")
logger.info(filename_info_avc)
if m3u8_uwu_hevc:
     logger.info(filename_info_hevc)
logger.info("Audio Tracks:")
logger.info(filename_audio)

# Subtitle Processing
logger.info("Subtitle Tracks:")
srt_files_metadata = []

for language, srt_url in subtitles_dict.items():
    filename_subtitle = f'├ SUB | [SRT] | {language}'
    logger.info(filename_subtitle)
    
    if not srt_url.startswith('http'):
        srt_url = f'https://meta.video.iqiyi.com{srt_url}'

    response_subtitle = session.get(srt_url, headers=headers)
    if response_subtitle.status_code == 200:
        language_clean = re.sub(r'[\\/:*?"<>|]', '_', language)
        filename = os.path.join(subtitles_path, f'{title_episode_uwu}_{language_clean}.srt')
        with open(filename, 'wb') as subtitle_file:
            subtitle_file.write(response_subtitle.content)
        srt_files_metadata.append((language_clean, filename))
    else:
        logger.error(f"Failed to download subtitle for language {language} (HTTP {response_subtitle.status_code})")

# ==========================================
# 8. Download with N_m3u8DL-RE
# ==========================================
m3u8dl_path = os.path.join(current_dir, "N_m3u8DL-RE")
if os.name == 'nt': 
    m3u8dl_path += ".exe"

if not os.path.exists(m3u8dl_path):
    logger.error(f"Cannot find N_m3u8DL-RE at {m3u8dl_path}")
    exit(1)

logger.info("Starting AVC Download...")
subprocess.run([
    m3u8dl_path, m3u8_file_avc,
    "--save-name", filename_video_avc,
    "--save-dir", downloads_path,
    "--tmp-dir", temp_path,
    "--download-retry-count", "5",
    "--check-segments-count", "false",
    "--no-date-info", "--no-log",
])
logger.info("AVC Download concluded!")

if m3u8_uwu_hevc:
    logger.info("Starting HEVC Download...")
    subprocess.run([
        m3u8dl_path, m3u8_file_hevc,
        "--save-name", filename_video_hevc,
        "--save-dir", downloads_path,
        "--tmp-dir", temp_path,
        "--download-retry-count", "5",
        "--check-segments-count", "false",
        "--no-date-info", "--no-log",
    ])
    logger.info("HEVC Download concluded!")

# ==========================================
# 9. Muxing Process
# ==========================================
def mux_video(input_video_path, output_mkv_path, subtitles_list, codec_name):
    if not os.path.exists(input_video_path):
        logger.warning(f"Source video {input_video_path} not found. Skipping Muxing.")
        return

    ffmpeg_cmd = ["ffmpeg", "-y", "-i", input_video_path]
    for _, srt_path in subtitles_list:
        ffmpeg_cmd.extend(["-i", srt_path])

    ffmpeg_cmd.append("-map")
    ffmpeg_cmd.append("0:v")
    ffmpeg_cmd.append("-map")
    ffmpeg_cmd.append("0:a?")

    for i, (lang, _) in enumerate(subtitles_list):
        ffmpeg_cmd.append("-map")
        ffmpeg_cmd.append(f"{i+1}:s")
        ffmpeg_cmd.append(f"-metadata:s:s:{i}")
        ffmpeg_cmd.append(f"language={lang}")
        ffmpeg_cmd.append(f"-metadata:s:s:{i}")
        ffmpeg_cmd.append(f"title={lang}")

    ffmpeg_cmd.extend(["-c:v", "copy", "-c:a", "copy", "-c:s", "srt", output_mkv_path])
    
    try:
        logger.info(f"Muxing {codec_name} video with {len(subtitles_list)} subtitles...")
        subprocess.run(ffmpeg_cmd, check=True, capture_output=True)
        logger.info(f"Muxed successfully into {output_mkv_path}")
        if os.path.exists(input_video_path):
            os.remove(input_video_path)
    except subprocess.CalledProcessError as e:
        logger.warning(f"Subtitle muxing failed for {codec_name}: {e.stderr.decode() if e.stderr else e}")

possible_extensions = ['.mp4', '.mkv', '.ts']

input_avc = None
for ext in possible_extensions:
    temp_path_video = os.path.join(downloads_path, f"{filename_video_avc}{ext}")
    if os.path.exists(temp_path_video):
        input_avc = temp_path_video
        break

if input_avc:
    output_avc_mkv = os.path.join(downloads_path, f"{filename_video_avc}_muxed.mkv")
    mux_video(input_avc, output_avc_mkv, srt_files_metadata, "AVC")

if m3u8_uwu_hevc:
    input_hevc = None
    for ext in possible_extensions:
        temp_path_video = os.path.join(downloads_path, f"{filename_video_hevc}{ext}")
        if os.path.exists(temp_path_video):
            input_hevc = temp_path_video
            break
            
    if input_hevc:
        output_hevc_mkv = os.path.join(downloads_path, f"{filename_video_hevc}_muxed.mkv")
        mux_video(input_hevc, output_hevc_mkv, srt_files_metadata, "HEVC")

try:
    if os.path.exists(m3u8_file_avc): os.remove(m3u8_file_avc)
    if os.path.exists(m3u8_file_hevc): os.remove(m3u8_file_hevc)
    if os.path.exists(subtitles_path): shutil.rmtree(subtitles_path)
except Exception as e:
    logger.debug(f"Error cleaning up files: {e}")

logger.info("All processes completed.")