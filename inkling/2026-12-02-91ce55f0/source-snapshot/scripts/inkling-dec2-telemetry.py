import json, os, time
from pathlib import Path
O=Path(os.environ['INKLING_OUT'])
with (O/'hardware-telemetry.jsonl').open('a') as f:
 while not (O/'telemetry-stop').exists():
  row={'time':time.time()}
  for device in Path('/sys/class/drm').glob('card[0-9]/device'):
   paths=[device/'gpu_busy_percent',device/'mem_info_gtt_used']
   paths+=list(device.glob('hwmon/hwmon*/temp*_input'))+list(device.glob('hwmon/hwmon*/power*_average'))+list(device.glob('hwmon/hwmon*/freq*_input'))
   for p in paths:
    try:row[str(p)]=int(p.read_text().strip())
    except (OSError,ValueError):pass
  for line in Path('/proc/meminfo').read_text().splitlines():
   if line.startswith('MemAvailable:'):row['available_bytes']=int(line.split()[1])*1024
  f.write(json.dumps(row)+'\n');f.flush();time.sleep(2)
