import os
import re
import json
import subprocess

# ==========================================
# ⚙️ ตั้งค่าโฟลเดอร์และฟอนต์
# ==========================================
INPUT_DIR = "./downloads/Shangri-La Frontier (2023)/Season 02"       # โฟลเดอร์สำหรับใส่ไฟล์ MKV ต้นฉบับที่ต้องการแก้
OUTPUT_DIR = "./downloads/Shangri-La Frontier (2023)/fixed_movies/Season 02"    # โฟลเดอร์สำหรับเก็บไฟล์ MKV ที่แก้เสร็จแล้ว
NEW_FONT_NAME = "Noto Sans Thai" # ชื่อฟอนต์ที่ต้องการบังคับใช้

# ==========================================
# 1. ฟังก์ชัน Overwrite ซับไตเติล (เหมือนเดิม)
# ==========================================
def clean_and_overwrite_ass(input_ass, output_ass):
    if not os.path.exists(input_ass):
        return False

    char_cleanup_map = {
        '～': '~', '「': '"', '」': '"', '『': '"', '』': '"',
        '【': '[', '】': ']', '…': '...', '♪': '(ดนตรี)', '♥': '<3', '♡': '<3'
    }

    with open(input_ass, 'r', encoding='utf-8-sig') as f:
        lines = f.readlines()

    modified_lines = []
    for line in lines:
        if line.startswith("Style:"):
            parts = line.split(',')
            if len(parts) > 1:
                parts[1] = NEW_FONT_NAME
                line = ','.join(parts)

        if re.search(r'\\fn([^}\\]+)', line):
            line = re.sub(r'\\fn([^}\\]+)', rf'\\fn{NEW_FONT_NAME}', line)

        if line.startswith("Dialogue:"):
            for bad_char, good_char in char_cleanup_map.items():
                line = line.replace(bad_char, good_char)

        modified_lines.append(line)

    with open(output_ass, 'w', encoding='utf-8-sig') as f:
        f.writelines(modified_lines)
    
    return True

# ==========================================
# 2. ฟังก์ชันหลัก: สแกนและรวมร่างแบบรักษาสภาพ (Smart Muxing)
# ==========================================
def fix_mkv_file(input_mkv, output_mkv):
    print(f"\n[*] กำลังตรวจสอบโครงสร้างไฟล์: {os.path.basename(input_mkv)}")
    
    # 2.1 ใช้ ffprobe อ่านโครงสร้างไฟล์ทั้งหมดให้ออกมาเป็น JSON
    probe_cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", input_mkv]
    try:
        result = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
        probe_data = json.loads(result.stdout)
    except Exception as e:
        print(f"[-] ไม่สามารถอ่านข้อมูลไฟล์ด้วย ffprobe ได้: {e}")
        return

    # ค้นหาว่ามีแทร็กไหนบ้างที่เป็น Subtitle
    sub_streams = [s for s in probe_data.get('streams', []) if s.get('codec_type') == 'subtitle']
    
    if not sub_streams:
        print(f"[-] ข้ามไฟล์นี้: ไม่พบซับไตเติลใดๆ")
        return

    # เริ่มจัดเตรียมคำสั่ง FFmpeg
    ffmpeg_cmd = ["ffmpeg", "-y", "-i", input_mkv]
    map_args = ["-map", "0:v", "-map", "0:a"] # Map ภาพและเสียงทั้งหมดจากไฟล์เดิม
    meta_args = []
    
    fixed_files = []
    temp_files = []
    tha_extracted = False
    
    # 2.2 วนลูปเช็กซับไตเติลทีละแทร็กตามลำดับเดิม
    for i, stream in enumerate(sub_streams):
        tags = stream.get('tags', {})
        lang = tags.get('language', '').lower()
        title = tags.get('title', '')
        
        # ถ้าเจอภาษาไทย (tha หรือ th) ให้ดึงมาแก้
        if lang == 'tha' or lang == 'th':
            tha_extracted = True
            print(f"    -> พบซับไทยที่แทร็ก {i} (Title: '{title}') | กำลังดึงออกมาแก้ไข...")
            
            temp_ass = f"temp_tha_{i}.ass"
            fixed_ass = f"fixed_tha_{i}.ass"
            
            # ดึงเฉพาะแทร็กนี้ออกมา
            extract_cmd = ["ffmpeg", "-y", "-i", input_mkv, "-map", f"0:s:{i}", "-c", "copy", temp_ass]
            subprocess.run(extract_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # แก้ไขและล้างไฟล์
            clean_and_overwrite_ass(temp_ass, fixed_ass)
            temp_files.append(temp_ass)
            fixed_files.append(fixed_ass)
            
            # ยัดไฟล์ซับที่แก้แล้วเข้าไปเป็น Input ใหม่ของ FFmpeg (Index เริ่มที่ 1, 2, ...)
            input_idx = len(fixed_files)
            ffmpeg_cmd.extend(["-i", fixed_ass])
            
            # Map ซับตัวใหม่นี้เข้าไปตามลำดับเดิม
            map_args.extend(["-map", f"{input_idx}:s:0"])
            
            # โคลน Metadata (ภาษา, ชื่อเดิม) กลับเข้าไป
            meta_args.extend([f"-metadata:s:s:{i}", f"language={lang}"])
            if title:
                meta_args.extend([f"-metadata:s:s:{i}", f"title={title}"])
                
            # โคลนสถานะ Default / Forced เดิมกลับเข้าไป
            disposition = stream.get('disposition', {})
            disp_flags = []
            if disposition.get('default') == 1: disp_flags.append('default')
            if disposition.get('forced') == 1:  disp_flags.append('forced')
            
            if disp_flags:
                meta_args.extend([f"-disposition:s:s:{i}", "+".join(disp_flags)])
            else:
                meta_args.extend([f"-disposition:s:s:{i}", "0"])
                
        else:
            # ถ้าเป็นซับภาษาอื่น (เช่น Eng) ให้ Map ก๊อปปี้จากไฟล์ต้นฉบับมาวางตรงๆ เลย
            map_args.extend(["-map", f"0:s:{i}"])

    if not tha_extracted:
        print("    -> ข้ามไฟล์นี้: ไม่พบซับไตเติลภาษาไทย (tha) ในไฟล์")
        return
        
    # Map ไฟล์แนบทั้งหมด (เช่น ฟอนต์เดิม) มาด้วย
    map_args.extend(["-map", "0:t?"]) 
    
    # 2.3 ประกอบคำสั่งและสั่งรัน
    ffmpeg_cmd.extend(map_args)
    ffmpeg_cmd.extend(["-c", "copy"]) # คำสั่งศักดิ์สิทธิ์: รักษาสภาพ 100%
    ffmpeg_cmd.extend(meta_args)
    ffmpeg_cmd.append(output_mkv)
    
    try:
        subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"    -> [SUCCESS] รวมร่างเสร็จสมบูรณ์! คงสภาพวิดีโอ เสียง และซับภาษาอื่นๆ 100%")
    except subprocess.CalledProcessError as e:
        print(f"[-] เกิดข้อผิดพลาดในการรวมร่างไฟล์: {e}")
        
    # 2.4 ทำความสะอาดไฟล์ขยะ
    for f in temp_files + fixed_files:
        if os.path.exists(f):
            os.remove(f)

# ==========================================
# 3. Main Loop
# ==========================================
def main():
    if not os.path.exists(INPUT_DIR):
        os.makedirs(INPUT_DIR)
        print(f"สร้างโฟลเดอร์ {INPUT_DIR} แล้ว กรุณานำไฟล์ MKV ไปใส่แล้วรันโปรแกรมใหม่อีกครั้ง")
        return

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    mkv_files = [f for f in os.listdir(INPUT_DIR) if f.endswith(".mkv")]
    
    if not mkv_files:
        print(f"ไม่พบไฟล์ .mkv ในโฟลเดอร์ {INPUT_DIR}")
        return

    print(f"พบไฟล์ที่ต้องการแก้ไขทั้งหมด {len(mkv_files)} ไฟล์\n{'-'*50}")

    for filename in mkv_files:
        input_path = os.path.join(INPUT_DIR, filename)
        output_path = os.path.join(OUTPUT_DIR, filename)
        fix_mkv_file(input_path, output_path)
        
    print(f"\n{'-'*50}\n[+] ดำเนินการเสร็จสิ้นทุกไฟล์! ตรวจสอบไฟล์ใหม่ได้ที่โฟลเดอร์: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()