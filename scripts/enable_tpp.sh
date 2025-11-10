#!/bin/bash
echo "Enabling Transparent Page Placement (TPP)..."

# Enable memory tiering mode explicitly
echo 2 | sudo tee /proc/sys/kernel/numa_balancing > /dev/null

# Set demotion threshold if available
if [ -f /proc/sys/vm/demote_scale_factor ]; then
    echo 200 | sudo tee /proc/sys/vm/demote_scale_factor > /dev/null
fi

# Disable zone reclaim to avoid conflicts with TPP
echo 0 | sudo tee /proc/sys/vm/zone_reclaim_mode > /dev/null

# Print status
echo "TPP Status:"
echo "  numa_balancing (should be 2): $(cat /proc/sys/kernel/numa_balancing)"
echo "  zone_reclaim_mode (should be 0): $(cat /proc/sys/vm/zone_reclaim_mode)"
if [ -f /proc/sys/vm/demote_scale_factor ]; then
    echo "  demote_scale_factor: $(cat /proc/sys/vm/demote_scale_factor)"
else
    echo "  demote_scale_factor: not available (using kernel defaults)"
fi
echo "TPP Enabled ✓"