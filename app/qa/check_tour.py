"""D10: validate the encoded tour, not its filename or requested duration."""
import json
from pathlib import Path
import subprocess
import sys

path = Path(sys.argv[1])
assert path.stat().st_size > 10000
result = subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)])
data = json.loads(result)
assert 'mp4' in data['format']['format_name']
assert len(data['streams']) == 1 and data['streams'][0]['codec_type'] == 'video'
v = data['streams'][0]
assert (v['width'],v['height'],v['r_frame_rate']) == (1280,720,'30/1'), v
assert float(data['format']['duration']) >= 20 and int(v['nb_frames']) >= 600
p = subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-vf','fps=1/4,scale=160:90','-f','framemd5','-'])
assert len(set(line.split(b',')[-1] for line in p.splitlines() if line and not line.startswith(b'#'))) >= 5
print(f"PASS D10: {data['format']['duration']} s, 1280×720 at 30 fps, {v['nb_frames']} frames, no audio")
