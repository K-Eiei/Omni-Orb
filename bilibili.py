import os
import re
import json
# import requests
import threading
import subprocess
from curl_cffi import requests
from concurrent.futures import ThreadPoolExecutor

"""
=======================================================================
  CONFIGURATION
=======================================================================
"""

"""
=====================================================================
🛠️ คู่มือการหาค่า Configuration ผ่าน Developer Tools (F12)
=====================================================================
1. เปิดหน้าเว็บวิดีโอที่ต้องการบนเบราว์เซอร์ (Chrome / Edge / Firefox)
2. กดปุ่ม F12 บนคีย์บอร์ด หรือ คลิกขวาเลือก "ตรวจสอบ" (Inspect)
3. ไปที่แท็บ "Network" (เครือข่าย)
4. กดปุ่ม F5 เพื่อรีเฟรชหน้าเว็บ 1 รอบ แล้วกดเล่นวิดีโอ
"""

# -------------------------------------------------------------------
# 🍪 COOKIE
# -------------------------------------------------------------------
# วิธีหา:
# - พิมพ์ "web?" ในช่อง Filter (หรือค้นหาชื่อเว็บ) แล้วคลิกไฟล์แรกๆ ที่เด้งขึ้นมา
# - ดูฝั่งขวาที่แท็บ 'Headers' -> เลื่อนลงมาหมวด 'Request Headers' 
# - ก๊อปปี้ข้อความหลังคำว่า 'Cookie:' ทั้งหมดมาใส่
COOKIE = "_ga=...; _ga_X4BG3JXFB1=...; buvid4=...; _ga_RFQM4DCRV2=...; buvid3=...; _fbp=...; bstar-web-lang=...; SESSDATA=...; bili_jct=...; joy_jct=...; DedeUserID=...; DedeUserID__ckMd5=...; mid=...; buvid_fp=..."

# -------------------------------------------------------------------
# 🎬 VIDEO URL (ไฟล์ภาพวิดีโอ)
# -------------------------------------------------------------------
# วิธีหา: 
# - พิมพ์ "playurl" หรือ ".m4s" ในช่อง Filter
# - สังเกตคอลัมน์ "Size" (ขนาด) ไฟล์วิดีโอจะมีขนาดใหญ่ที่สุด (หลักหลายสิบ/ร้อย MB)
# - คลิกขวาที่ไฟล์นั้น -> Copy -> Copy link address
VIDEO_URL = "https://upos-bstar1-mirrorakam.akamaized.net/iupxcodeboss/25/4u/n260702er1v5e26g5n2esd348tk24u25-1-261210110000.m4s?e=ig8euxZM2rNcNbdlhoNvNC8BqJIzNbfqXBvEqxTEto8BTrNvN0GvT90W5JZMkX_YN0MvXg8gNEV4NC8xNEV4N03eN0B5tZlqNxTEto8BTrNvNeZVuJ10Kj_g2UB02J0mN0B5tZlqNCNEto8BTrNvNC7MTX502C8f2jmMQJ6mqF2fka1mqx6gqj0eN0B599M=&oi=3088461437&nbs=1&deadline=1787233711&gen=playurlv3&os=akam&uipk=5&trid=083b311c65dc41f58a6b231f3e53e049i&mid=1482566522&platform=pc&upsig=f220ae35c3ccb599c2fff3a3e61c8eac&uparams=e,oi,nbs,deadline,gen,os,uipk,trid,mid,platform&hdnts=exp=1787233711~hmac=69da6278bbbf6746571f43fd1ce5babe2143f7f39fbae3fc7b95154917fd87ff&bvc=vod&orderid=0,2&logo=00000000&f=i_0_0"

# -------------------------------------------------------------------
# 🎧 AUDIO URLS (ไฟล์เสียง), ใส่ URL เสียงแยกตามภาษา (ถ้ามีแค่เสียงเดียว ก็ลบบรรทัด 'tha' ออกได้)
# -------------------------------------------------------------------
# วิธีหา:
# - ค้นหา "playurl" หรือ ".m4s" เหมือนด้านบน แต่ไฟล์เสียงจะมีขนาดเล็กกว่าวิดีโอมาก (มักจะเป็นหลักร้อย kB หรือไม่กี่ MB)
# - ลองสังเกตุชื่อใน 'Path' มักจะเป็น "2c1301000023.m4s" -> "...1301000023.m4s"
# - ถ้าวิดีโอมีหลายภาษา ให้ลองเปลี่ยนภาษาเสียงในเว็บ แล้วจับลิงก์ที่โหลดขึ้นมาใหม่
# - คลิกขวา -> Copy -> Copy link address
AUDIO_URLS = {
    "jpn": "https://upos-bstar1-mirrorakam.akamaized.net/iupxcodeboss/25/4u/n260702er1v5e26g5n2esd348tk24u25-1-2d1301000023.m4s?e=ig8euxZM2rNcNbdlhoNvNC8BqJIzNbfqXBvEqxTEto8BTrNvN0GvT90W5JZMkX_YN0MvXg8gNEV4NC8xNEV4N03eN0B5tZlqNxTEto8BTrNvNeZVuJ10Kj_g2UB02J0mN0B5tZlqNCNEto8BTrNvNC7MTX502C8f2jmMQJ6mqF2fka1mqx6gqj0eN0B599M=&os=akam&oi=3088461437&trid=083b311c65dc41f58a6b231f3e53e049i&platform=pc&uipk=5&nbs=1&mid=1482566522&deadline=1787233711&gen=playurlv3&upsig=e99975451b853ca4d62bd86e3070aaf8&uparams=e,os,oi,trid,platform,uipk,nbs,mid,deadline,gen&hdnts=exp=1787233711~hmac=ab08315e6a51aa612046bea481a3708ee73aaeb5cf4006ca92ef5df95d88f79d&bvc=vod&orderid=0,2&logo=00000000&f=i_0_0",
    # "tha": "https://upos-bstar1-mirrorakam.akamaized.net/iupxcodeboss/uf/q7/...m4s?..."  # ลิงก์เสียงพากย์ไทย (ถ้ามี)
}

# -------------------------------------------------------------------
# 💬 SUBTITLE URLS (ไฟล์ซับไทเทิล)
# -------------------------------------------------------------------
# วิธีหา: 
# - พิมพ์ ".ass" หรือ "subtitle" (หรือบางเว็บอาจเป็น .json / .vtt) ในช่อง Filter
# - *ข้อควรระวัง: ต้องกดเปิดซับไทเทิลในตัวเล่นวิดีโอก่อน ไฟล์ถึงจะแสดงขึ้นมา
# - คลิกขวา -> Copy -> Copy link address
SUBTITLE_URLS = {
    "tha": "https://s.bstarstatic.com/ogv/subtitle/5c2e30836faf8dddf928cbf0411c1ab8.ass?auth_key=1787399311-0-0-298a14d5937c57ec3de75e9d5cf8e719",
    # "eng": "https://s.bstarstatic.com/ogv/subtitle/129864d3230b8f523a0b552697944109e3e57ab9.json?auth_key=1785519927-0-0-09066c3ba441b24922aaa879fea9adb8"
}

FILE_NAME = "Test"
OUTPUT_DIR = "./downloads/Test"

# 🔤 ฟอนต์สำหรับการฝัง (ตั้งค่าดึง Noto Sans Thai จาก Google)
FONT_NAME = "NotoSansThai-Regular.ttf"
FONT_DOWNLOAD_URL = "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSansThai/NotoSansThai-Regular.ttf"

# =====================================================================

def download_file(url, dest_path, session, max_threads=16):
    """เวอร์ชัน Optimize: โหลดแบบ Multi-threading รีดความเร็วเน็ตเต็มสปีด (เหมือน IDM)"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36 Edg/151.0.0.0",
        "Origin": "https://www.bilibili.tv",
        "Referer": "https://www.bilibili.tv/",
        "Cookie": COOKIE
    }
    
    # # 1. ยิงไปถามเซิร์ฟเวอร์ก่อนว่าไฟล์นี้ขนาดเท่าไหร่
    # with session.get(url, headers=headers, stream=True) as r:
    #     r.raise_for_status()
    #     total_length = int(r.headers.get('content-length', 0))
    # ใช้กับ "Library" -> "curl_cffi"
    r = session.get(url, headers=headers, stream=True)
    r.raise_for_status()
    total_length = int(r.headers.get('content-length', 0))
        
    if total_length == 0:
        print("[-] ไม่สามารถอ่านขนาดไฟล์ได้ (Fall back to Single Thread)")
        # ถ้าหาขนาดไม่เจอ ให้กลับไปใช้การโหลดท่อเดียวแบบเดิม
        # ... (โค้ดเก่า)
        return

    print(f"[*] ขนาดไฟล์: {total_length / (1024*1024):.1f} MB | ใช้พลังงาน: {max_threads} Threads")

    # 2. จองพื้นที่ฮาร์ดดิสก์ล่วงหน้า (Pre-allocate) แบบรวดเร็ว
    with open(dest_path, 'wb') as f:
        f.truncate(total_length)

    # 3. คำนวณการหั่นไฟล์ (แบ่งก้อนให้แต่ละ Thread ไปรับผิดชอบ)
    chunk_size = total_length // max_threads
    ranges = []
    for i in range(max_threads):
        start = i * chunk_size
        # ก้อนสุดท้ายให้เก็บเศษที่เหลือให้หมด
        end = start + chunk_size - 1 if i < max_threads - 1 else total_length - 1
        ranges.append((start, end))

    # 4. ตัวแปรเก็บความคืบหน้า (Progress bar แบบ Thread-Safe)
    progress = {'downloaded': 0}
    lock = threading.Lock()

    def download_chunk(start, end):
        """ฟังก์ชันสำหรับ Worker (1 Thread รับผิดชอบ 1 ก้อน)"""
        chunk_headers = headers.copy()
        # พระเอกอยู่ตรงนี้: สั่งให้เซิร์ฟเวอร์ส่งไฟล์มาแค่ช่วง Byte ที่กำหนด
        chunk_headers['Range'] = f'bytes={start}-{end}'
        
        # ใช้ requests เปล่าๆ แยกกันไปเลย เพื่อไม่ให้คอขวดที่ session
        req = requests.get(url, headers=chunk_headers, stream=True, impersonate="edge101")
        req.raise_for_status()
        
        with open(dest_path, 'r+b') as f:
            f.seek(start) # วิ่งไปเขียนข้อมูลตรงจุดที่ได้รับมอบหมาย
            for chunk in req.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
                    with lock:
                        progress['downloaded'] += len(chunk)
                        dl = progress['downloaded']
                        done = int(50 * dl / total_length)
                        print(f"\r[{'=' * done}{' ' * (50-done)}] {dl/(1024*1024):.1f}MB / {total_length/(1024*1024):.1f}MB", end='', flush=True)

    # 5. ปล่อยฝูง Thread ออกไปรุมโหลดพร้อมกัน!
    with ThreadPoolExecutor(max_workers=max_threads) as executor:
        futures = [executor.submit(download_chunk, start, end) for start, end in ranges]
        for future in futures:
            future.result() # รอให้ทุก Thread ทำงานเสร็จ
            
    print() # ขึ้นบรรทัดใหม่เมื่อเสร็จ 1 ไฟล์

def ensure_font_exists(session):
    """เช็คว่ามีไฟล์ฟอนต์ในโฟลเดอร์ไหม ถ้าไม่มีให้โหลดให้เลย (ส่ง session เข้ามาด้วย)"""
    if not os.path.exists(FONT_NAME):
        print(f"[*] กำลังดาวน์โหลดฟอนต์ {FONT_NAME} เพื่อเตรียมฝังในวิดีโอ...")
        try:
            download_file(FONT_DOWNLOAD_URL, FONT_NAME, session)
            print(f"[+] ดาวน์โหลดฟอนต์สำเร็จ")
        except Exception as e:
            print(f"[-] ไม่สามารถโหลดฟอนต์ได้: {e}")
            return False
    return True

def convert_bili_json_to_srt(json_path, srt_path):
    """เวอร์ชันซ่อมแซม Bilibili Malformed JSON อัตโนมัติ"""
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            raw_content = f.read()

        # 1. เช็คก่อนว่าใช่ Error จาก Server ไหม (เช่น หมดอายุ)
        if "<?xml" in raw_content or "403 Forbidden" in raw_content or not raw_content.strip():
            print("[-] ลิงก์ซับไทเทิลหมดอายุ หรือถูกปฏิเสธการเข้าถึง (403 Forbidden)")
            return False

        # 2. งัดท่าไม้ตาย: ใช้ Regex กวาดหาข้อมูลซับไทเทิลทั้งหมดออกมาดื้อๆ
        # แพทเทิร์นนี้จะดึงก้อน {"from":..., "to":..., "content":"..."} ออกมาทั้งหมด
        pattern = r'\{"from":\s*([\d.]+)\s*,\s*"to":\s*([\d.]+)\s*,.*?,"content":\s*"([^"]+)"\}'
        matches = re.findall(pattern, raw_content)

        if not matches:
            # ลองหาอีกแพทเทิร์นเผื่อ Bilibili เปลี่ยนโครงสร้าง
            pattern_fallback = r'\{"from":\s*([\d.]+)\s*,\s*"to":\s*([\d.]+)\s*,\s*"location":\d+,\s*"content":\s*"(.*?)"\}'
            matches = re.findall(pattern_fallback, raw_content)
            
        if not matches:
             print("[-] ไม่พบข้อมูลซับไทเทิลในไฟล์ (รูปแบบอาจถูกเปลี่ยน)")
             return False

        print(f"    -> สกัดข้อความซับไทเทิลสำเร็จ ({len(matches)} บรรทัด)")

        # 3. นำข้อมูลที่สกัดมาได้ มาเขียนเป็น SRT
        with open(srt_path, 'w', encoding='utf-8') as f:
            for idx, (start_time, end_time, content) in enumerate(matches):
                # แปลงเวลาจาก string กลับเป็น float
                start = float(start_time)
                end = float(end_time)
                
                # แปลงรหัสขึ้นบรรทัดใหม่ของ JSON (\n) ให้เป็นขึ้นบรรทัดใหม่จริงๆ
                clean_content = content.replace('\\n', '\n')

                def format_time(s):
                    return f"{int(s//3600):02}:{int((s%3600)//60):02}:{int(s%60):02},{int(round((s-int(s))*1000)):03}"
                
                f.write(f"{idx + 1}\n")
                f.write(f"{format_time(start)} --> {format_time(end)}\n")
                f.write(f"{clean_content}\n\n")
                
        return True
    except Exception as e: 
        print(f"[-] ข้อผิดพลาดร้ายแรงในการแปลงซับ: {e}")
        return False

def main():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    video_tmp = os.path.join(OUTPUT_DIR, "tmp_video.m4s")
    audio_tmp = os.path.join(OUTPUT_DIR, "tmp_audio.m4s")
    
    # [สำคัญ] เปลี่ยนนามสกุลเป็น .mkv เพื่อให้ฝังซับ .ass ได้สมบูรณ์
    final_output = os.path.join(OUTPUT_DIR, f"{FILE_NAME}.mkv") 

    session = requests.Session( impersonate="edge101")

    # 0. เตรียมฟอนต์ก่อน
    has_font = ensure_font_exists(session)
    
    # 1. โหลดวิดีโอและเสียง
    print("[*] 1. กำลังดาวน์โหลดเส้นภาพ (Video)...")
    download_file(VIDEO_URL, video_tmp, session)
    
    print("\n[*] 2. กำลังดาวน์โหลดเส้นเสียง (Audio)...")
    downloaded_audios = []
    for lang_code, audio_url in AUDIO_URLS.items():
        print(f"    -> โหลดเสียงภาษา: {lang_code}")
        audio_tmp = os.path.join(OUTPUT_DIR, f"tmp_audio_{lang_code}.m4s")
        download_file(audio_url, audio_tmp, session)
        downloaded_audios.append((lang_code, audio_tmp))

    # 2. โหลดซับไทเทิล .ass
    print("\n[*] 3. กำลังดาวน์โหลดซับไทเทิล (.ass)...")
    downloaded_subs = []
    
    for lang_code, sub_url in SUBTITLE_URLS.items():
        print(f"    -> โหลดซับภาษา: {lang_code}")

        is_json = ".json" in sub_url.lower()
        sub_tmp_raw = os.path.join(OUTPUT_DIR, f"tmp_sub_{lang_code}.{'json' if is_json else 'ass'}")
        
        try:
            download_file(sub_url, sub_tmp_raw, session)
            
            if is_json:
                print("    -> ตรวจพบรูปแบบ JSON: กำลังแปลงเป็น .srt")
                sub_tmp_srt = os.path.join(OUTPUT_DIR, f"tmp_sub_{lang_code}.srt")
                if convert_bili_json_to_srt(sub_tmp_raw, sub_tmp_srt):
                    downloaded_subs.append((lang_code, sub_tmp_srt))
                    os.remove(sub_tmp_raw) 
            else:
                print("    -> ตรวจพบรูปแบบ ASS: เตรียมฝังลงวิดีโอโดยตรง")
                downloaded_subs.append((lang_code, sub_tmp_raw))
        except Exception as e:
            print(f"[-] โหลดซับภาษา {lang_code} ล้มเหลว: {e}")

    # 3. Mux รวบยอดด้วย FFmpeg
    print(f"\n[*] 4. กำลังใช้ FFmpeg ฝังภาพ, {len(downloaded_audios)} เสียง, และ {len(downloaded_subs)} ซับไทเทิล, และฟอนต์ ({FONT_NAME})...")
    
    mux_cmd = ["ffmpeg", "-y", "-i", video_tmp]

    # โยน input เสียงเข้าไป
    for _, audio_path in downloaded_audios:
        mux_cmd.extend(["-i", audio_path])

    # โยน input ซับไทเทิลเข้าไป
    for _, ass_path in downloaded_subs:
        mux_cmd.extend(["-i", ass_path])
        
    # Map ภาพเสมอ
    mux_cmd.extend(["-map", "0:v:0"])

    # Map เสียงและระบุ Metadata ภาษา
    for idx, (lang_code, _) in enumerate(downloaded_audios):
        input_idx = idx + 1 # input เสียงเริ่มที่ index 1
        mux_cmd.extend([
            "-map", f"{input_idx}:a:0",
            f"-metadata:s:a:{idx}", f"language={lang_code}",
            f"-metadata:s:a:{idx}", f"title={lang_code.upper()} Audio" # ฝังชื่อ Track (เช่น JPN Audio)
        ])
    
    # Map ซับไทเทิลและฝัง metadata (เช่น บอก VLC ว่านี่คือซับไทย)
    for idx, (lang_code, _) in enumerate(downloaded_subs):
        input_idx = 1 + len(downloaded_audios) + idx # input ซับเริ่มถัดจากเสียงทั้งหมด
        mux_cmd.extend([
            "-map", f"{input_idx}:s:0",
            f"-metadata:s:s:{idx}", f"language={lang_code}",
            f"-metadata:s:s:{idx}", f"title={lang_code.upper()} Subtitle" # ฝังชื่อ Track (เช่น THA Subtitle)
        ])

    # 🌟 ฝังฟอนต์ Noto Sans Thai เข้าไปใน MKV
    if has_font and os.path.exists(FONT_NAME):
        mux_cmd.extend([
            "-attach", FONT_NAME,
            "-metadata:s:t:0", "mimetype=application/x-truetype-font"
        ])
    
    mux_cmd.extend(["-c", "copy", final_output])

    try:
        subprocess.run(mux_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("-" * 50)
        print(f"[+] ยินดีด้วยครับ! รวมไฟล์สำเร็จแล้ว 100%")
        print(f"[+] ไฟล์วิดีโออยู่ที่: {final_output}")
        
        # ทำความสะอาดไฟล์ tmp_
        os.remove(video_tmp)
        for _, audio_path in downloaded_audios:
            os.remove(audio_path)
        for _, ass_path in downloaded_subs:
            os.remove(ass_path)
            
    except Exception as e:
        print(f"[-] FFmpeg รวมไฟล์ผิดพลาด: {e}")

if __name__ == "__main__":
    main()