import random
import subprocess

input_file = "Botez.mp3"
output_file = "fragment_test_mixt.mp3"
total_duration_sec = 2 * 60 * 60  # 120 minutes
num_fragments = 6
fragment_duration_sec = 60

start_points = sorted([random.randint(0, total_duration_sec - fragment_duration_sec) for _ in range(num_fragments)])

filter_str = ""
inputs_str = ""

for i, start in enumerate(start_points):
    inputs_str += f"-ss {start} -t {fragment_duration_sec} -i {input_file} "
    filter_str += f"[{i}:a]"

filter_str += f"concat=n={num_fragments}:v=0:a=1[outa]"

command = f"ffmpeg {inputs_str} -filter_complex \"{filter_str}\" -map \"[outa]\" {output_file}"

print(f"Extracting {num_fragments} fragments from seconds: {start_points}")
subprocess.run(command, shell=True)
print(f"Done! File '{output_file}' has been created.")