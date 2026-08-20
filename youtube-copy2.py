import os
import sys
import shutil
import subprocess
import logging
import coloredlogs
import argparse

# ==========================================
# 0. CONFIGURATION
# ==========================================
# 🎯 1. ใส่ Raw Cookie ก้อนยาวๆ จาก F12 ตรงนี้ได้เลย
RAW_COOKIE = ""

COOKIE_FILE = "youtube_cookies.txt"
YTDLP_EXEC_PATH = "yt-dlp"

# ==========================================
# 1. Setup
# ==========================================
current_dir = os.path.dirname(os.path.abspath(__file__))
downloads_path = os.path.join(current_dir, "downloads/Test")
os.makedirs(downloads_path, exist_ok=True)
os.chdir(current_dir)

LOG_FORMAT = "{asctime} [{levelname[0]}] {name} : {message}"
coloredlogs.install(level="INFO", fmt=LOG_FORMAT, datefmt="%H:%M:%S", style="{")
logger = logging.getLogger("YouTube-DL")

# ==========================================
# 2. Download Process
# ==========================================
def download_youtube(url):
    logger.info(f"Preparing to download from: {url}")
    
    # 🔍 ระบบค้นหา yt-dlp อัตโนมัติ
    ytdlp_path = os.path.join(current_dir, YTDLP_EXEC_PATH)
    if not os.path.exists(ytdlp_path) and shutil.which(YTDLP_EXEC_PATH):
        ytdlp_path = YTDLP_EXEC_PATH
    elif not os.path.exists(ytdlp_path):
        ytdlp_path = "./yt-dlp"

    # 🛠️ แปลง Raw Cookie เป็น Netscape Format
    cookie_path = os.path.join(current_dir, COOKIE_FILE)
    if RAW_COOKIE and RAW_COOKIE != "ใส่_COOKIE_ยาวๆ_ที่ก๊อปมา_ตรงนี้":
        with open(cookie_path, "w", encoding="utf-8") as f:
            f.write("# Netscape HTTP Cookie File\n")
            f.write("# https://curl.haxx.se/rfc/cookie_spec.html\n\n")
            for item in RAW_COOKIE.split(';'):
                if '=' in item:
                    k, v = item.strip().split('=', 1)
                    f.write(f".youtube.com\tTRUE\t/\tTRUE\t2147483647\t{k}\t{v}\n")
        logger.info("Successfully generated Netscape cookie file.")
        cookie_args = ["--cookies", cookie_path]
    else:
        logger.warning("RAW_COOKIE is empty. Will download as Free User.")
        cookie_args = []

    # ตั้งค่า yt-dlp แบบปล่อยให้มันใช้ Node.js แก้สมการเอง
    ytdlp_cmd = [
        ytdlp_path,
        "--cookies", "youtube_cookies.txt",
        
        # 🚀 ต้องแนบ User Agent ของเบราว์เซอร์ต้นทางไปด้วย YouTube ถึงจะยอม
        "--user-agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36",

        "-f", "bestvideo+bestaudio/best",

        "--sleep-requests", "3", 
        "--min-sleep-interval", "1",
        "--max-sleep-interval", "5",
        
        "--merge-output-format", "mkv",
        "--embed-subs",
        "--write-auto-subs", 
        "--sub-langs", "en,th",
        "--embed-thumbnail",
        "--embed-metadata",
        "-N", "10",
        "-o", f"{downloads_path}/%(title)s [%(resolution)s].%(ext)s",
        url
    ]
    
    # แทรก Cookie ลงไปในคำสั่ง
    ytdlp_cmd[1:1] = cookie_args

    try:
        logger.info("Starting yt-dlp...")
        subprocess.run(ytdlp_cmd, check=True)
        logger.info("-" * 40)
        logger.info("🎉 Download and Muxing completed successfully!")
    except subprocess.CalledProcessError as e:
        logger.error("Failed to download video. YouTube Anti-Bot is strong, check your cookie again.")
        
    if os.path.exists(cookie_path):
        os.remove(cookie_path)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YouTube Downloader using yt-dlp")
    parser.add_argument("url", nargs="?", help="URL of the YouTube video or playlist")
    args = parser.parse_args()

    if args.url:
        download_youtube(args.url)
    else:
        logger.error("Please provide a YouTube URL. Usage: python youtube.py 'URL'")