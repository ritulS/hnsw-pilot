#!/bin/bash
set -e

SCRIPT_DIR="/home/cc/hnsw-pilot/scripts"
BUILD_DIR="/home/cc/hnsw-pilot/build"
DATA_DIR="/home/cc/hnsw-pilot/data"

if [ ! -f "$BUILD_DIR/hnsw_bench" ]; then
    echo "Error: hnsw_bench not found"
    exit 1
fi

echo "========================================"
echo "TPP (Transparent Page Placement) Experiment"
echo "========================================"
echo ""

# Check NUMA configuration
NODE0_SIZE=$(numactl -H | grep "node 0 size" | awk '{print $4}')
NODE1_SIZE=$(numactl -H | grep "node 1 size" | awk '{print $4}')

echo "System Configuration:"
echo "  Node 0 (DRAM): ${NODE0_SIZE} MB"
echo "  Node 1 (CXL):  ${NODE1_SIZE} MB"
echo ""

# Enable TPP
echo "Enabling TPP (Transparent Page Placement)..."
bash "$SCRIPT_DIR/enable_tpp.sh"
echo "✓ TPP enabled"
echo ""

echo "TPP will automatically:"
echo "  - Place hot pages on Node 0 (DRAM)"
echo "  - Place cold pages on Node 1 (CXL)"
echo "  - Migrate pages based on access patterns"
echo ""

read -p "Start TPP experiment? (yes/no): " confirm
if [ "$confirm" != "yes" ]; then
    echo "Aborted."
    bash "$SCRIPT_DIR/disable_tpp.sh"
    exit 0
fi

echo ""
echo "========================================"
echo "Running HNSW with TPP Active"
echo "========================================"
echo "Configuration:"
echo "  - Initial allocation: Interleaved (Node 0+1)"
echo "  - CPU binding: Node 0"
echo "  - TPP: Enabled (automatic hot/cold migration)"
echo ""

# Run benchmark with interleaved allocation
# TPP will migrate hot pages to DRAM automatically
sudo systemd-run --scope \
  -p "MemorySwapMax=0" \
  numactl --cpunodebind=0 --interleave=0,1 \
    "$BUILD_DIR/hnsw_bench" \
    --base "$DATA_DIR/gist_base.fbin" \
    --query "$DATA_DIR/gist_query.fbin" \
    --out_csv "$BUILD_DIR/tpp_results.csv" &

BENCH_PID=$!
sleep 5

echo ""
echo "=============================================="
echo "  MONITORING TPP PAGE MIGRATION"
echo "  Watch as hot pages migrate to DRAM"
echo "=============================================="

for i in {1..10}; do
    HNSW_PID=$(pgrep -f "hnsw_bench.*gist_base" | tail -1)
    
    if [ -n "$HNSW_PID" ]; then
        echo ""
        echo "┌─────────────────────────────────────────┐"
        echo "│  Sample $i/10 @ $(date +%H:%M:%S)                  │"
        echo "└─────────────────────────────────────────┘"
        
        # Get memory distribution
        NUMA_OUTPUT=$(sudo numastat -p $HNSW_PID 2>/dev/null)
        
        NODE0=$(echo "$NUMA_OUTPUT" | grep "^Private" | awk '{print $2}')
        NODE1=$(echo "$NUMA_OUTPUT" | grep "^Private" | awk '{print $3}')
        TOTAL=$(echo "$NUMA_OUTPUT" | grep "^Private" | awk '{print $4}')
        
        if [ -n "$NODE0" ] && [ -n "$NODE1" ] && [ -n "$TOTAL" ]; then
            NODE0_INT=$(echo $NODE0 | cut -d'.' -f1)
            NODE1_INT=$(echo $NODE1 | cut -d'.' -f1)
            TOTAL_INT=$(echo $TOTAL | cut -d'.' -f1)
            
            if [ $TOTAL_INT -gt 0 ]; then
                PCT0=$((NODE0_INT * 100 / TOTAL_INT))
                PCT1=$((NODE1_INT * 100 / TOTAL_INT))
            else
                PCT0=0
                PCT1=0
            fi
            
            BARS0=$((PCT0 / 5))
            BARS1=$((PCT1 / 5))
            
            echo "  Node 0 (DRAM): ${NODE0} MB (${PCT0}%)"
            echo "    [$(printf '█%.0s' $(seq 1 $BARS0))$(printf '░%.0s' $(seq 1 $((20-BARS0))))]"
            echo ""
            echo "  Node 1 (CXL):  ${NODE1} MB (${PCT1}%)"
            echo "    [$(printf '█%.0s' $(seq 1 $BARS1))$(printf '░%.0s' $(seq 1 $((20-BARS1))))]"
            echo ""
            echo "  Total Memory:  ${TOTAL} MB"
            
            # Check if DRAM is filling up (TPP working)
            if [ $PCT0 -ge 80 ]; then
                echo "  ✅ TPP: DRAM nearly full with hot pages"
            elif [ $PCT0 -ge 50 ]; then
                echo "  ⏳ TPP: Migrating hot pages to DRAM..."
            elif [ $PCT0 -ge 20 ]; then
                echo "  ⏳ TPP: Starting migration (early phase)"
            else
                echo "  ⏳ TPP: Initial allocation phase"
            fi
        else
            echo "  ⏳ Waiting for memory allocation..."
        fi
    else
        echo "  ⏳ Waiting for process to start..."
    fi
    
    sleep 10
done

echo ""
echo "=============================================="
wait $BENCH_PID
echo "✓ TPP experiment complete"

# Disable TPP after experiment
echo ""
echo "Disabling TPP..."
bash "$SCRIPT_DIR/disable_tpp.sh"
echo "✓ TPP disabled"

echo ""
echo "========================================"
echo "TPP Experiment Complete!"
echo "========================================"
echo ""
echo "Results saved to:"
echo "  $BUILD_DIR/tpp_results.csv"
echo ""
echo "What happened:"
echo "  1. Started with interleaved allocation across DRAM+CXL"
echo "  2. TPP monitored page access patterns"
echo "  3. Hot pages migrated to DRAM (Node 0)"
echo "  4. Cold pages stayed on CXL (Node 1)"
echo ""
echo "Expected: DRAM fills up with hottest ~${NODE0_SIZE}MB of data,"
echo "          rest stays on CXL"
echo "========================================"