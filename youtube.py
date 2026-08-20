import os
import shutil
import subprocess
import logging
import coloredlogs
import argparse

# ==========================================
# 0. CONFIGURATION
# ==========================================
# พาธของโปรแกรม yt-dlp (สคริปต์จะหาให้เองอัตโนมัติ)
YTDLP_EXEC_PATH = "yt-dlp"

# ==========================================
# 1. Setup
# ==========================================
current_dir = os.path.dirname(os.path.abspath(__file__))
# ตั้งค่าโฟลเดอร์สำหรับเก็บไฟล์ที่โหลดเสร็จ
downloads_path = os.path.join(current_dir, "downloads")
os.makedirs(downloads_path, exist_ok=True)
os.chdir(current_dir)

# ตั้งค่ารูปแบบการแสดงผล Log (สีสันสวยงาม)
LOG_FORMAT = "{asctime} [{levelname[0]}] {name} : {message}"
coloredlogs.install(level="INFO", fmt=LOG_FORMAT, datefmt="%H:%M:%S", style="{")
logger = logging.getLogger("YouTube-DL")

# ==========================================
# 2. Download Process
# ==========================================
def download_youtube(url):
    logger.info(f"Preparing to download from: {url}")
    
    # 🔍 ระบบค้นหา yt-dlp อัตโนมัติในเครื่อง Linux
    ytdlp_path = os.path.join(current_dir, YTDLP_EXEC_PATH)
    if not os.path.exists(ytdlp_path) and shutil.which(YTDLP_EXEC_PATH):
        ytdlp_path = YTDLP_EXEC_PATH
    elif not os.path.exists(ytdlp_path):
        ytdlp_path = "./yt-dlp"

    # 🚀 ตั้งค่า yt-dlp (เวอร์ชันคลีน ไร้ Cookie)
    ytdlp_cmd = [
        ytdlp_path,
        "-f", "bestvideo+bestaudio/best",       # ดึงภาพและเสียงคุณภาพสูงสุด (4K/8K ถ้ามี)
        "--merge-output-format", "mkv",         # รวมร่างเป็นไฟล์ MKV
        "--ignore-errors",                       # เวลามันหาซับไม่เจอ มันจะได้แค่แจ้งเตือนสีเหลือง แล้วข้ามไป
        "--embed-subs",                         # ฝังซับไทเทิล
        "--write-auto-subs",                    # โหลดซับแปลอัตโนมัติด้วย
        "--sub-langs", "en,th",                 # เลือกเฉพาะซับ อังกฤษ และ ไทย
        "--embed-thumbnail",                    # ฝังรูปหน้าปกคลิป
        "--embed-metadata",                     # ฝัง Metadata (ชื่อช่อง, วันที่, แท็ก)
        "-N", "10",                             # โหลด 10 ท่อพร้อมกัน (ทะลวง Speed)
        "-o", f"{downloads_path}/%(title)s [%(resolution)s].%(ext)s", # ตั้งชื่อไฟล์สวยๆ
        url
    ]

    try:
        logger.info("Starting yt-dlp (Public Access Mode)...")
        subprocess.run(ytdlp_cmd, check=True)
        logger.info("-" * 40)
        logger.info("🎉 Download and Muxing completed successfully!")
    except subprocess.CalledProcessError as e:
        logger.error("Failed to download video. (If it's age-restricted or members-only, cookies are required).")

if __name__ == "__main__":
    # รองรับการรับ URL ผ่านการพิมพ์ใน Terminal
    parser = argparse.ArgumentParser(description="YouTube Clean Downloader using yt-dlp")
    parser.add_argument("url", nargs="?", help="URL of the YouTube video or playlist")
    args = parser.parse_args()

    if args.url:
        download_youtube(args.url)
    else:
        logger.error("Please provide a YouTube URL. Usage: python youtube.py 'https://youtube.com/...'")