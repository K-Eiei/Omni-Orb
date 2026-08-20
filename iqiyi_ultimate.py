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
import sys

# ==========================================
# 0. CONFIGURATION (ตั้งค่าการใช้งานหลัก)
# ==========================================

# 🎯 1. ใส่ลิงก์วิดีโอที่ต้องการดาวน์โหลด (ใส่ลิงก์ตอนไหนของซีรีส์ก็ได้ หรือลิงก์หนังเดี่ยวก็ได้)
VIDEO_URL = "https://www.iq.com/play/ฮันเตอร์-×-ฮันเตอร์-พากย์ไทย-ep-1-29ilajudfhw?lang=th_th?lang=th_th%3Flang%3Dth_th%3Flang%3Dth_th%3Flang%3Dth_th%3Flang%3Dth_th%3Flang%3Dth_th%3Flang%3Dth_th%3Flang%3Dth_th%3Flang%"

# 🎯 2. ต้องการโหลดทุกตอนในซีรีส์นี้หรือไม่? (True = โหลดหมดทุกตอน, False = โหลดแค่ตอนที่ใส่ลิงก์)
DOWNLOAD_ALL_EPISODES = True

# 🎯 3. นำ Cookie ดิบจาก F12 มาวางในเครื่องหมายคำพูดด้านล่างนี้
RAW_COOKIE = "..."

# 🎯 4. พาธของโปรแกรม yt-dlp (ใช้ "yt-dlp" ได้เลยถ้าลงผ่าน pip บน Linux)
YTDLP_EXEC_PATH = "yt-dlp"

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
    logger.error("VIDEO_URL ว่างเปล่า กรุณาใส่ลิงก์วิดีโอ")
    sys.exit(1)

cookie_file_path = os.path.join(temp_path, "iq_yt_cookies.txt")
with open(cookie_file_path, "w", encoding="utf-8") as f:
    f.write("# Netscape HTTP Cookie File\n")
    for k, v in cookie_dict.items():
        f.write(f".iq.com\tTRUE\t/\tFALSE\t2147483647\t{k}\t{v}\n")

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
# 4. ฟังก์ชันหลักสำหรับประมวลผล 1 ตอน
# ==========================================
def process_episode(ep_url, episode_index=1, total_episodes=1):
    clean_url = ep_url.split('?')[0]
    logger.info("-" * 50)
    logger.info(f"เริ่มประมวลผล [{episode_index}/{total_episodes}]: {clean_url}")
    
    response = session.get(clean_url, headers=headers)
    soup = BeautifulSoup(response.text, 'html.parser')
    
    script_tag = soup.find('script', id='__NEXT_DATA__')
    next_data = json.loads(script_tag.string) if script_tag else {}

    album_id, tv_id, vid = None, None, None

    if next_data:
        initial_state = next_data.get('props', {}).get('store', {}).get('initialState', {})
        album_data = initial_state.get('album', {}).get('albumMsg', {})
        if not album_data: album_data = initial_state.get('detail', {}).get('albumMsg', {})
        album_id = album_data.get('albumId')
        
        play_info = initial_state.get('play', {})
        cur_video_info = play_info.get('curVideoInfo', {})
        if not cur_video_info:
            cur_video_info = initial_state.get('play', {}).get('curVideoInfo', {})

        tv_id = cur_video_info.get('tvId')
        vid = cur_video_info.get('vid')

    # 🎯 แก้ไขบั๊ก albumId = 0 ด้วย is None
    if album_id is None or tv_id is None or not vid:
        album_id_match = re.search(r'"albumId":\s*"?(\d+)"?', response.text)
        album_id = album_id_match.group(1) if album_id_match else album_id
        
        tv_id_match = re.search(r'"tvId":\s*"?(\d+)"?', response.text)
        tv_id = tv_id_match.group(1) if tv_id_match else tv_id
        
        vid_match = re.search(r'"vid":\s*"([a-fA-F0-9]+)"', response.text)
        vid = vid_match.group(1) if vid_match else vid

    if album_id is None or tv_id is None or not vid:
        logger.error("Could not extract albumId, tvId, or vid from page. ข้ามตอนนี้...")
        return False

    logger.info(f"Found: albumId={album_id}, tvId={tv_id}, vid={vid}")
    playLocSuffix_clean = re.sub(r'[\\/:*?"<>|]', '_', clean_url.split('/')[-1])
    title_episode_uwu = playLocSuffix_clean.replace(" ", ".")

    # ---- ดึง Subtitles ----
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
        url_avc = "/dash?" + urlencode(params_avc)
        vf_avc = cmd5js.call("parse_vf", url_avc)
        dash_url_avc = f"https://intl-api.iq.com/3f4/cache-video.iq.com{url_avc}&vf={vf_avc}"
        
        response_episode = session.get(dash_url_avc, headers=headers)
        data_avc = response_episode.json()
        subtitles = data_avc.get('data', {}).get('program', {}).get('stl', [])
        subtitles_dict = {sub.get('_name', 'unknown'): sub.get('srt') for sub in subtitles if 'srt' in sub}

        srt_files_metadata = []
        if subtitles_dict:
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
    except Exception as e:
        logger.error(f"Error fetching subtitles: {e}")
        srt_files_metadata = []

    # ---- yt-dlp Video Download ----
    ytdlp_path = os.path.join(current_dir, YTDLP_EXEC_PATH)
    if not os.path.exists(ytdlp_path) and shutil.which(YTDLP_EXEC_PATH):
        ytdlp_path = YTDLP_EXEC_PATH

    logger.info("Starting 1080p Video Download using yt-dlp (Multi-threading)...")
    output_video_template = os.path.join(temp_path, f"{title_episode_uwu}_RAW.%(ext)s")

    ytdlp_cmd = [
        ytdlp_path,
        "--cookies", cookie_file_path,
        "-f", "bestvideo+bestaudio/best",
        "--merge-output-format", "mp4",
        "-N", "10", # 🚀 โหลดพร้อมกัน 10 ท่อ เร็วทะลุหลอด!
        "-o", output_video_template,
        "--no-playlist",
        ep_url
    ]

    # 🎯 ฝัง Environment Variables เพื่อแก้ปัญหา PhantomJS + OpenSSL บน Linux
    my_env = os.environ.copy()
    my_env["PATH"] = current_dir + os.pathsep + my_env.get("PATH", "")
    my_env["OPENSSL_CONF"] = "/dev/null"

    try:
        subprocess.run(ytdlp_cmd, check=True, env=my_env)
        logger.info("yt-dlp Download concluded!")
    except subprocess.CalledProcessError:
        logger.error("yt-dlp failed to download the video. Please check cookies and phantomjs.")
        return False

    # ---- Muxing (รวมไฟล์) ----
    input_video = None
    for ext in ['.mp4', '.mkv', '.webm']:
        temp_vid = os.path.join(temp_path, f"{title_episode_uwu}_RAW{ext}")
        if os.path.exists(temp_vid):
            input_video = temp_vid
            break

    if input_video:
        output_mkv = os.path.join(downloads_path, f"{title_episode_uwu}.1080p.WEB-DL.mkv")
        ffmpeg_cmd = ["ffmpeg", "-y", "-i", input_video]
        for _, srt_path in srt_files_metadata:
            ffmpeg_cmd.extend(["-i", srt_path])

        ffmpeg_cmd.extend(["-map", "0:v", "-map", "0:a?"])
        for i, (lang, _) in enumerate(srt_files_metadata):
            ffmpeg_cmd.extend([
                "-map", f"{i+1}:s",
                f"-metadata:s:s:{i}", f"language={lang}",
                f"-metadata:s:s:{i}", f"title={lang}"
            ])

        ffmpeg_cmd.extend(["-c:v", "copy", "-c:a", "copy", "-c:s", "srt", output_mkv])
        
        try:
            logger.info(f"Muxing Final Video with {len(srt_files_metadata)} subtitles...")
            subprocess.run(ffmpeg_cmd, check=True, capture_output=True)
            logger.info(f"Muxed successfully into: {output_mkv}")
            os.remove(input_video)
        except subprocess.CalledProcessError as e:
            logger.warning(f"Subtitle muxing failed: {e.stderr.decode() if e.stderr else e}")

    # ทำความสะอาดโฟลเดอร์ซับไตเติลสำหรับตอนต่อไป
    for item in os.listdir(subtitles_path):
        os.remove(os.path.join(subtitles_path, item))
        
    return True

# ==========================================
# 5. ฟังก์ชันสกัด Playlist ซีรีส์
# ==========================================
# ==========================================
# 5. ฟังก์ชันสกัด Playlist ซีรีส์ (อัปเกรด ทะลวงทุกโครงสร้าง)
# ==========================================
def extract_playlist(url):
    logger.info("ตรวจสอบว่าลิงก์นี้เป็น ซีรีส์ หรือ ภาพยนตร์เดี่ยว...")
    response = session.get(url.split('?')[0], headers=headers)
    soup = BeautifulSoup(response.text, 'html.parser')
    
    script_tag = soup.find('script', id='__NEXT_DATA__')
    if not script_tag: return [url]

    try:
        next_data = json.loads(script_tag.string)
        initial_state = next_data.get('props', {}).get('store', {}).get('initialState', {})
        
        video_list = []
        
        # 1. ดึงแบบซีรีส์ทั่วไป
        album_vl = initial_state.get('album', {}).get('videoList', [])
        if album_vl: 
            video_list.extend(album_vl)
            
        # 2. ดึงแบบอนิเมะตอนเยอะๆ (แบ่งเป็นแท็บ 1-50, 51-100)
        album_vg = initial_state.get('album', {}).get('videoGroup', []) or initial_state.get('album', {}).get('videoGroups', [])
        if album_vg:
            for group in album_vg:
                # เจาะเข้าไปในแต่ละแท็บเพื่อโกยรายชื่อตอนออกมา
                group_vl = group.get('videoList', []) or group.get('episodes', [])
                if group_vl: 
                    video_list.extend(group_vl)
                    
        # 3. ดึงแบบหน้า Play ตรงๆ (เผื่อโครงสร้างเปลี่ยน)
        play_vl = initial_state.get('play', {}).get('videoList', [])
        if play_vl and not video_list: 
            video_list.extend(play_vl)
        
        # 4. ดึงแบบหน้า UI เก่า
        epg_list = initial_state.get('epgList', [])
        if epg_list and not video_list: 
            video_list.extend(epg_list)

        # นำรายชื่อตอนที่โกยมาได้ทั้งหมดมาคัดแยก URL และลบข้อมูลซ้ำ
        episode_urls = []
        seen = set()
        for video in video_list:
            play_url = video.get('playUrl') or video.get('url')
            if play_url:
                if play_url.startswith('//'): play_url = 'https:' + play_url
                elif play_url.startswith('/'): play_url = 'https://www.iq.com' + play_url
                
                clean_url = play_url.split('?')[0]
                if clean_url not in seen:
                    seen.add(clean_url)
                    episode_urls.append(clean_url)
                    
        if len(episode_urls) > 1:
            return episode_urls
            
    except Exception as e:
        logger.warning(f"ไม่สามารถสกัด Playlist ได้: {e}")

    return [url] # ถ้าสกัดไม่ได้ ให้คืนค่าลิงก์เดิมที่ใส่มา

# ==========================================
# 6. Main Execution (จุดเริ่มต้นการทำงาน)
# ==========================================
if __name__ == "__main__":
    episodes_to_download = []
    
    if DOWNLOAD_ALL_EPISODES:
        episodes_to_download = extract_playlist(VIDEO_URL)
        if len(episodes_to_download) > 1:
            logger.info(f"ค้นพบรายชื่อซีรีส์ทั้งหมด {len(episodes_to_download)} ตอน! เข้าสู่โหมด Batch Download...")
        else:
            logger.info("ไม่พบตอนย่อย (คาดว่าเป็นภาพยนตร์) เข้าสู่โหมด Single Download...")
    else:
        episodes_to_download = [VIDEO_URL]
        logger.info("DOWNLOAD_ALL_EPISODES ถูกปิดอยู่: จะโหลดแค่ลิงก์เดียวที่กำหนดไว้")

    # เริ่มวนลูปโหลด
    total = len(episodes_to_download)
    for idx, ep_url in enumerate(episodes_to_download, 1):
        success = process_episode(ep_url, idx, total)
        if not success:
            logger.warning(f"ข้ามการดาวน์โหลดตอนที่ {idx} เนื่องจากพบข้อผิดพลาด")
            
    # Cleanup ขั้นสุดท้าย
    try:
        if os.path.exists(cookie_file_path): os.remove(cookie_file_path)
    except Exception:
        pass
        
    logger.info("🎉 โหลดสำเร็จ! ทุกกระบวนการเสร็จสิ้น")