#!/bin/bash
echo "Disabling Transparent Page Placement (TPP)..."

# Disable NUMA balancing (turns off TPP)
echo 0 | sudo tee /proc/sys/kernel/numa_balancing > /dev/null

# Keep zone reclaim disabled
echo 0 | sudo tee /proc/sys/vm/zone_reclaim_mode > /dev/null

# Optional: Reset demote_scale_factor if it exists
if [ -f /proc/sys/vm/demote_scale_factor ]; then
    echo 200 | sudo tee /proc/sys/vm/demote_scale_factor > /dev/null
fi

# Print status
echo "TPP Status:"
echo "  numa_balancing (should be 0): $(cat /proc/sys/kernel/numa_balancing)"
echo "  zone_reclaim_mode (should be 0): $(cat /proc/sys/vm/zone_reclaim_mode)"
if [ -f /proc/sys/vm/demote_scale_factor ]; then
    echo "  demote_scale_factor: $(cat /proc/sys/vm/demote_scale_factor)"
fi
echo "TPP Disabled ✓"