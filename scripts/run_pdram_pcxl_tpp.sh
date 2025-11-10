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
echo "Running HNSW Experiments (GIST-1M)"
echo "========================================"

# 1. Pure DRAM
echo "[1/3] Running Pure DRAM experiment..."
bash "$SCRIPT_DIR/disable_tpp.sh"
echo "[DRAM] 100% DRAM (baseline)"
sudo systemd-run --scope \
  -p "MemorySwapMax=0" \
  numactl --cpunodebind=0 --membind=0 \
    "$BUILD_DIR/hnsw_bench" \
    --base "$DATA_DIR/gist_base.fbin" \
    --query "$DATA_DIR/gist_query.fbin" \
    --out_csv "$BUILD_DIR/pure_dram_results.csv"
echo "✓ DRAM complete"
echo ""

# 2. Pure CXL
echo "[2/3] Running Pure CXL experiment..."
bash "$SCRIPT_DIR/disable_tpp.sh"
echo "[CXL] 100% CXL (baseline)"
sudo systemd-run --scope \
  -p "MemorySwapMax=0" \
  numactl --cpunodebind=0 --membind=1 \
    "$BUILD_DIR/hnsw_bench" \
    --base "$DATA_DIR/gist_base.fbin" \
    --query "$DATA_DIR/gist_query.fbin" \
    --out_csv "$BUILD_DIR/pure_cxl_results.csv"
echo "✓ CXL complete"
echo ""

# 3. Hybrid DRAM+CXL (Interleaved)
echo "[3/3] Running Hybrid DRAM+CXL experiment..."
bash "$SCRIPT_DIR/disable_tpp.sh"
echo "[HYBRID] 50% DRAM + 50% CXL (interleaved)"
sudo systemd-run --scope \
  -p "MemorySwapMax=0" \
  numactl --cpunodebind=0 --interleave=0,1 \
    "$BUILD_DIR/hnsw_bench" \
    --base "$DATA_DIR/gist_base.fbin" \
    --query "$DATA_DIR/gist_query.fbin" \
    --out_csv "$BUILD_DIR/hybrid_results.csv" &

BENCH_PID=$!
sleep 5

# Monitor to VERIFY 50/50 split
echo ""
echo "=============================================="
echo "  MONITORING MEMORY PLACEMENT"
echo "  Expected: ~50% DRAM, ~50% CXL"
echo "=============================================="

for i in {1..5}; do
    HNSW_PID=$(pgrep -f "hnsw_bench.*gist_base" | tail -1)
    if [ -n "$HNSW_PID" ]; then
        echo ""
        echo "┌─────────────────────────────────────────┐"
        echo "│  Sample $i/5 @ $(date +%H:%M:%S)                    │"
        echo "└─────────────────────────────────────────┘"
        
        NODE0=$(sudo numastat -p $HNSW_PID 2>/dev/null | grep "Private" | awk '{print $2}')
        NODE1=$(sudo numastat -p $HNSW_PID 2>/dev/null | grep "Private" | awk '{print $3}')
        TOTAL=$(sudo numastat -p $HNSW_PID 2>/dev/null | grep "Private" | awk '{print $4}')
        
        if [ -n "$NODE0" ] && [ -n "$NODE1" ]; then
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
            
            if [ $PCT1 -ge 40 ] && [ $PCT1 -le 60 ]; then
                echo "  ✅ Status: Perfect 50/50 split working!"
            elif [ $PCT1 -ge 30 ]; then
                echo "  ✅ Status: Good distribution (close to 50/50)"
            else
                echo "  ⚠️  Status: Unexpected distribution"
            fi
        else
            echo "  ⏳ Waiting for memory allocation..."
        fi
    fi
    sleep 10
done

echo ""
echo "=============================================="
wait $BENCH_PID
echo "✓ Hybrid complete"

bash "$SCRIPT_DIR/disable_tpp.sh"

echo ""
echo "========================================"
echo "All experiments complete!"
echo "Results:"
echo "  - $BUILD_DIR/pure_dram_results.csv    (100% DRAM)"
echo "  - $BUILD_DIR/pure_cxl_results.csv     (100% CXL)"
echo "  - $BUILD_DIR/hybrid_results.csv       (50% DRAM + 50% CXL)"
echo ""
echo "Expected performance order:"
echo "  DRAM < Hybrid < CXL"
echo "========================================"