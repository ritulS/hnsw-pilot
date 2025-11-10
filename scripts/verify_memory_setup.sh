#!/bin/bash

# Memory Tiering and CXL Configuration Verification Script
# Run with: sudo bash verify_memory_setup.sh

echo "=========================================="
echo "Memory Tiering Configuration Verification"
echo "=========================================="
echo ""

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

check_status() {
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}[OK]${NC}"
    else
        echo -e "${RED}[FAIL]${NC}"
    fi
}

# 1. Check NUMA nodes
echo "1. NUMA Topology"
echo "----------------"
numactl --hardware
echo ""

# 2. Check memory nodes and tiers
echo "2. Memory Tiers"
echo "---------------"
if [ -d /sys/devices/system/node ]; then
    for node in /sys/devices/system/node/node*; do
        if [ -d "$node" ]; then
            node_num=$(basename $node | sed 's/node//')
            echo "Node $node_num:"
            
            # Memory info
            if [ -f "$node/meminfo" ]; then
                grep -E "MemTotal|MemFree" "$node/meminfo" | sed 's/^/  /'
            fi
            
            # Memory tier
            if [ -f "$node/memory_tier/tier_id" ]; then
                tier_id=$(cat "$node/memory_tier/tier_id")
                echo "  Tier ID: $tier_id"
            else
                echo "  Tier ID: Not available"
            fi
            
            # Distance to other nodes
            if [ -f "$node/distance" ]; then
                echo "  Distance: $(cat $node/distance)"
            fi
            echo ""
        fi
    done
else
    echo -e "${RED}NUMA nodes not found${NC}"
fi

# 3. Check if memory tiering is enabled
echo "3. Memory Tiering Status"
echo "------------------------"
if [ -d /sys/kernel/mm/numa ]; then
    if [ -f /sys/kernel/mm/numa/demotion_enabled ]; then
        demotion=$(cat /sys/kernel/mm/numa/demotion_enabled)
        echo -n "Demotion enabled: $demotion "
        [ "$demotion" = "true" ] && check_status || echo -e "${RED}[DISABLED]${NC}"
    else
        echo "Demotion control not available (older kernel)"
    fi
else
    echo -e "${YELLOW}NUMA memory tiering interface not found${NC}"
fi
echo ""

# 4. Check transparent huge pages
echo "4. Transparent Huge Pages (THP)"
echo "-------------------------------"
if [ -f /sys/kernel/mm/transparent_hugepage/enabled ]; then
    thp_enabled=$(cat /sys/kernel/mm/transparent_hugepage/enabled)
    echo "THP enabled: $thp_enabled"
else
    echo "THP status not available"
fi
echo ""

# 5. Check zone reclaim mode
echo "5. Zone Reclaim Mode"
echo "--------------------"
if [ -f /proc/sys/vm/zone_reclaim_mode ]; then
    zone_reclaim=$(cat /proc/sys/vm/zone_reclaim_mode)
    echo -n "zone_reclaim_mode: $zone_reclaim "
    [ "$zone_reclaim" = "0" ] && check_status || echo -e "${YELLOW}[WARNING: Should be 0 for tiering]${NC}"
else
    echo "zone_reclaim_mode not available"
fi
echo ""

# 6. Check NUMA balancing
echo "6. NUMA Balancing"
echo "-----------------"
if [ -f /proc/sys/kernel/numa_balancing ]; then
    numa_bal=$(cat /proc/sys/kernel/numa_balancing)
    echo -n "NUMA balancing: $numa_bal "
    [ "$numa_bal" = "1" ] && check_status || echo -e "${YELLOW}[DISABLED]${NC}"
else
    echo "NUMA balancing not available"
fi
echo ""

# 7. Check demotion path
echo "7. Demotion Paths"
echo "-----------------"
if [ -d /sys/devices/system/node ]; then
    for node in /sys/devices/system/node/node*; do
        if [ -f "$node/demotion_targets" ]; then
            node_num=$(basename $node | sed 's/node//')
            targets=$(cat "$node/demotion_targets")
            echo "Node $node_num -> $targets"
        fi
    done
    echo ""
else
    echo "Demotion paths not available"
    echo ""
fi

# 8. Check memory allocation policy
echo "8. Default Memory Policy"
echo "------------------------"
numactl --show
echo ""

# 9. Check for CXL devices
echo "9. CXL Devices"
echo "--------------"
if command -v lspci &> /dev/null; then
    cxl_devices=$(lspci | grep -i cxl)
    if [ -n "$cxl_devices" ]; then
        echo "$cxl_devices"
    else
        echo "No CXL devices found via lspci"
    fi
else
    echo "lspci not available"
fi

if [ -d /sys/bus/cxl ]; then
    echo "CXL sysfs interface found"
    ls -la /sys/bus/cxl/devices/ 2>/dev/null | tail -n +4
else
    echo "CXL sysfs interface not found"
fi
echo ""

# 10. Check kernel command line for relevant parameters
echo "10. Kernel Command Line Parameters"
echo "-----------------------------------"
if [ -f /proc/cmdline ]; then
    cmdline=$(cat /proc/cmdline)
    echo "$cmdline" | tr ' ' '\n' | grep -E 'numa|memory|cxl' | sed 's/^/  /'
    echo ""
fi

# 11. Check memory controller info
echo "11. Memory Information"
echo "----------------------"
free -h
echo ""
cat /proc/meminfo | grep -E "MemTotal|MemFree|MemAvailable" | sed 's/^/  /'
echo ""

# 12. Check if dmesg shows memory tiering initialization
echo "12. Recent Kernel Messages (memory tiering)"
echo "--------------------------------------------"
if command -v dmesg &> /dev/null; then
    dmesg | grep -i -E "memory.*tier|demotion|cxl.*memory" | tail -20
else
    echo "dmesg not available (may need sudo)"
fi
echo ""

# 13. Test memory allocation on different nodes
echo "13. Memory Allocation Test"
echo "--------------------------"
numa_nodes=$(numactl --hardware | grep available | awk '{print $2}')
echo "Available NUMA nodes: $numa_nodes"
echo ""

for node in $(seq 0 $((numa_nodes - 1))); do
    echo -n "Testing allocation on node $node: "
    numactl --membind=$node --preferred=$node -- echo "OK" > /dev/null 2>&1
    check_status
done
echo ""

# 14. Summary
echo "=========================================="
echo "Summary"
echo "=========================================="
echo ""
echo "Expected configuration for TPP:"
echo "  - At least 2 NUMA nodes (DRAM + CXL/slow memory)"
echo "  - Memory tiering enabled (demotion_enabled=true)"
echo "  - zone_reclaim_mode = 0"
echo "  - Demotion path configured (fast -> slow nodes)"
echo "  - Different tier_id for different memory types"
echo ""
echo "Your results show:"
echo "  - Throughput drop to ~74% (expected for tiered memory)"
echo "  - Latency increase of 1.34-1.37x (within expected range)"
echo "  - CXL and TPP performing similarly (good - indicates proper tiering)"
echo ""
echo "If all checks pass above, your TPP setup is likely correct!"
echo ""

# 15. Generate quick reference
echo "Quick Reference Commands:"
echo "-------------------------"
echo "# View NUMA topology:"
echo "  numactl --hardware"
echo ""
echo "# Run workload with memory binding:"
echo "  numactl --membind=0 --cpunodebind=0 <your_command>  # DRAM only"
echo "  numactl --preferred=0 <your_command>                # TPP mode"
echo ""
echo "# Monitor memory usage per node:"
echo "  numastat -m"
echo ""
echo "# Check page migration stats:"
echo "  cat /proc/vmstat | grep -E 'numa_pages_migrated|pgmigrate'"
echo ""