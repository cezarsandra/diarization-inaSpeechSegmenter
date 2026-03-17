import os
import subprocess
from inaSpeechSegmenter import Segmenter

# === CONFIG ===
INPUT_FILE = "./test-fragment.mp3"
TEMP_FILE = "normalized.mp3"
OUTPUT_DIR = "segments"
MIN_DURATION = 5.0
MIN_PAUSE = 3.0   # merge same-type segments if the gap between them is below this (seconds)
ENERGY_THR = 0.01

if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

def format_time(seconds):
    minutes = int(seconds // 60)
    seconds = int(seconds % 60)
    return f"{minutes:02d}:{seconds:02d}"

def prepare_audio(inp, outp):
    print("--- Step 1: Audio normalization ---")
    cmd = f'ffmpeg -y -i "{inp}" -af loudnorm "{outp}" -loglevel error'
    subprocess.run(cmd, shell=True)
    print("Normalization done.\n")

def cut_segment(start, stop, label, index):
    duration = stop - start
    time_str = format_time(start).replace(':', '-')
    out_name = os.path.join(OUTPUT_DIR, f"segment_{index:03d}_{label}_{time_str}.mp3")
    cmd = f'ffmpeg -y -ss {start} -i "{TEMP_FILE}" -t {duration} -acodec copy "{out_name}" -loglevel error'
    subprocess.run(cmd, shell=True)

def process_and_clean(audio_path):
    print("--- Step 2: AI analysis ---")
    seg = Segmenter(energy_ratio=ENERGY_THR)
    raw_segments = seg(audio_path)

    if not raw_segments:
        return []

    # --- Step 3: Merge logic ---
    # Drop no-energy frames, process only segments with content
    clean_raw = [s for s in raw_segments if s[0] != 'noEnergy']

    if not clean_raw:
        return []

    merged = []
    curr_l, curr_s, curr_e = clean_raw[0]

    for i in range(1, len(clean_raw)):
        next_l, next_s, next_e = clean_raw[i]

        gap = next_s - curr_e

        # Merge if:
        # 1. Same type AND gap is below MIN_PAUSE
        # 2. OR the next segment is too short (below MIN_DURATION)
        if (next_l == curr_l and gap < MIN_PAUSE) or (next_e - next_s < MIN_DURATION):
            curr_e = next_e
        else:
            merged.append((curr_l, curr_s, curr_e))
            curr_l, curr_s, curr_e = next_l, next_s, next_e

    merged.append((curr_l, curr_s, curr_e))

    print("\n--- FINAL RESULT (MERGED) ---\n")
    print(f"{'TYPE':<10} | {'START':<8} | {'END':<8} | {'DURATION':<8}")
    print("-" * 45)

    for idx, (label, start, stop) in enumerate(merged):
        duration_sec = stop - start
        print(f"{label:<10} | {format_time(start):<8} | {format_time(stop):<8} | {duration_sec:>6.2f}s")
        cut_segment(start, stop, label, idx + 1)

    return merged

if __name__ == "__main__":
    if os.path.exists(INPUT_FILE):
        prepare_audio(INPUT_FILE, TEMP_FILE)
        process_and_clean(TEMP_FILE)
        if os.path.exists(TEMP_FILE):
            os.remove(TEMP_FILE)
        print(f"\n--- Done! Check folder: {OUTPUT_DIR} ---")
    else:
        print(f"Error: file {INPUT_FILE} not found.")
