#!/bin/bash
# Fills DRAM node 0 with dummy data to force spill
FILL_GB=${1:-2}  # Default 2GB

echo "Allocating ${FILL_GB}GB on DRAM node 0 to simulate limited capacity..."

numactl --membind=0 python3 -c "
import mmap
import time
import sys

size = ${FILL_GB} * 1024 * 1024 * 1024
print(f'Allocating {size/(1024**3):.1f}GB on node 0...')

try:
    m = mmap.mmap(-1, size, mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS | mmap.MAP_POPULATE)
    # Touch pages to ensure allocation
    for i in range(0, size, 4096):
        m[i] = 1
    
    print(f'Holding {size/(1024**3):.1f}GB in DRAM. Press Ctrl+C to release.')
    print(f'PID: {sys.argv[0]} - keep this running during TPP experiment')
    
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print('\\nReleasing memory...')
except Exception as e:
    print(f'Error: {e}')
" &

FILLER_PID=$!
echo "Memory filler running as PID $FILLER_PID"
echo $FILLER_PID > /tmp/dram_filler.pid