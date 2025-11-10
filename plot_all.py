#!/usr/bin/env python3
"""
HNSW Benchmark Plotter: DRAM vs CXL vs TPP
Automatically loads results from ./build/results/ and generates plots
"""

import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
import sys

# Hardcoded file paths
DRAM_CSV = "./build/results/pure_dram_results.csv"
CXL_CSV = "./build/results/pure_cxl_results.csv"
TPP_CSV = "./build/results/tpp_results.csv"
OUTPUT_DIR = "./build/results/"

# Darker color scheme
COLORS = {
    'dram': '#27ae60',  # Darker green
    'cxl': '#c0392b',   # Darker red
    'tpp': '#2980b9'    # Darker blue
}


def load_data(csv_path):
    """Load latency data from CSV"""
    try:
        df = pd.read_csv(csv_path)
        if 'latency_us' not in df.columns:
            print(f"Error: 'latency_us' column not found in {csv_path}")
            sys.exit(1)
        print(f"✓ Loaded {len(df)} queries from {csv_path}")
        return df['latency_us'].values
    except Exception as e:
        print(f"Error loading {csv_path}: {e}")
        sys.exit(1)


def plot_cdf(dram_data, cxl_data, tpp_data, output_path):
    """Plot CDF comparison"""
    plt.figure(figsize=(10, 6))
    
    # Sort data for CDF
    for data, label, color in [
        (dram_data, 'DRAM', COLORS['dram']),
        (cxl_data, 'CXL', COLORS['cxl']),
        (tpp_data, 'TPP', COLORS['tpp'])
    ]:
        sorted_data = np.sort(data)
        cdf = np.arange(1, len(sorted_data) + 1) / len(sorted_data)
        plt.plot(sorted_data, cdf, label=label, linewidth=3, color=color)
    
    # Add percentile lines
    for p, label in [(0.5, 'P50'), (0.95, 'P95'), (0.99, 'P99')]:
        plt.axhline(p, color='gray', linestyle='--', alpha=0.3, linewidth=1)
        plt.text(plt.xlim()[1] * 0.02, p + 0.01, label, fontsize=10, color='gray')
    
    plt.xlabel('Query Latency (μs)', fontsize=14, fontweight='bold')
    plt.ylabel('Cumulative Probability', fontsize=14, fontweight='bold')
    plt.title('Latency CDF: DRAM vs CXL vs TPP', fontsize=16, fontweight='bold')
    plt.legend(fontsize=13)
    plt.tick_params(axis='both', which='major', labelsize=12)
    plt.grid(True, alpha=0.3)
    plt.xlim(left=0)
    plt.ylim([0, 1])
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def plot_percentiles(dram_data, cxl_data, tpp_data, output_path):
    """Plot percentile comparison"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    
    # Calculate percentiles
    percentiles = [50, 95, 99]
    labels = ['P50', 'P95', 'P99']
    
    dram_vals = [np.percentile(dram_data, p) for p in percentiles]
    cxl_vals = [np.percentile(cxl_data, p) for p in percentiles]
    tpp_vals = [np.percentile(tpp_data, p) for p in percentiles]
    
    # Left plot: Absolute latencies
    x = np.arange(len(labels))
    width = 0.25
    
    bars1 = ax1.bar(x - width, dram_vals, width, label='DRAM', 
                    color=COLORS['dram'], alpha=0.85)
    bars2 = ax1.bar(x, cxl_vals, width, label='CXL', 
                    color=COLORS['cxl'], alpha=0.85)
    bars3 = ax1.bar(x + width, tpp_vals, width, label='TPP', 
                    color=COLORS['tpp'], alpha=0.85)
    
    ax1.set_ylabel('Latency (μs)', fontsize=14, fontweight='bold')
    ax1.set_title('Query Latency Percentiles', fontsize=16, fontweight='bold')
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.tick_params(axis='both', which='major', labelsize=12)
    ax1.legend(fontsize=12)
    ax1.grid(True, alpha=0.3, axis='y')
    
    # Add value labels
    for bars in [bars1, bars2, bars3]:
        for bar in bars:
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}', ha='center', va='bottom', fontsize=9)
    
    # Right plot: Slowdown factors
    cxl_slowdowns = [c/d for c, d in zip(cxl_vals, dram_vals)]
    tpp_slowdowns = [t/d for t, d in zip(tpp_vals, dram_vals)]
    
    x2 = np.arange(len(labels))
    width2 = 0.35
    
    bars4 = ax2.bar(x2 - width2/2, cxl_slowdowns, width2, 
                    label='CXL', color=COLORS['cxl'], alpha=0.85)
    bars5 = ax2.bar(x2 + width2/2, tpp_slowdowns, width2,
                    label='TPP', color=COLORS['tpp'], alpha=0.85)
    
    ax2.axhline(1.0, color='black', linestyle='--', linewidth=1.5, label='No slowdown')
    ax2.set_ylabel('Slowdown Factor vs DRAM', fontsize=14, fontweight='bold')
    ax2.set_title('Relative Performance Impact', fontsize=16, fontweight='bold')
    ax2.set_xticks(x2)
    ax2.set_xticklabels(labels)
    ax2.tick_params(axis='both', which='major', labelsize=12)
    ax2.legend(fontsize=12)
    ax2.grid(True, alpha=0.3, axis='y')
    
    # Add value labels
    for bars in [bars4, bars5]:
        for bar in bars:
            height = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.2f}x', ha='center', va='bottom', 
                    fontsize=10, fontweight='bold')
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()

def plot_throughput(dram_data, cxl_data, tpp_data, output_path):
    """Plot throughput comparison"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    
    # Calculate throughput (QPS = 1 / mean_latency_seconds)
    dram_qps = 1e6 / np.mean(dram_data)
    cxl_qps = 1e6 / np.mean(cxl_data)
    tpp_qps = 1e6 / np.mean(tpp_data)
    
    configs = ['DRAM', 'CXL', 'TPP']
    qps_vals = [dram_qps, cxl_qps, tpp_qps]
    colors = [COLORS['dram'], COLORS['cxl'], COLORS['tpp']]
    
    # Left: Absolute throughput
    bars1 = ax1.bar(configs, qps_vals, color=colors, alpha=0.85, width=0.6)
    ax1.set_ylabel('Queries Per Second (QPS)', fontsize=14, fontweight='bold')
    ax1.set_title('Throughput Comparison', fontsize=16, fontweight='bold')
    ax1.tick_params(axis='both', which='major', labelsize=12)
    ax1.grid(True, alpha=0.3, axis='y')
    
    for bar, qps in zip(bars1, qps_vals):
        height = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2., height,
                f'{qps:.0f}\nQPS',
                ha='center', va='bottom', fontsize=11, fontweight='bold')
    
    # Add legend for left plot - positioned lower to avoid blocking text
    legend_elements = [plt.Rectangle((0,0),1,1, fc=colors[i], alpha=0.85, label=configs[i]) 
                      for i in range(len(configs))]
    ax1.legend(handles=legend_elements, fontsize=11, loc='lower right', framealpha=0.95)
    
    ax1.axhline(dram_qps, color='gray', linestyle='--', alpha=0.5, linewidth=1)
    
    # Right: Normalized throughput
    relative_qps = [qps / dram_qps for qps in qps_vals]
    
    bars2 = ax2.bar(configs, relative_qps, color=colors, alpha=0.85, width=0.6)
    ax2.axhline(1.0, color='black', linestyle='--', linewidth=1.5, label='DRAM baseline')
    ax2.set_ylabel('Relative Throughput (DRAM = 1.0)', fontsize=14, fontweight='bold')
    ax2.set_title('Normalized Throughput', fontsize=16, fontweight='bold')
    ax2.tick_params(axis='both', which='major', labelsize=12)
    ax2.grid(True, alpha=0.3, axis='y')
    
    for bar, rel in zip(bars2, relative_qps):
        height = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width()/2., height,
                f'{rel:.2f}x',
                ha='center', va='bottom', fontsize=11, fontweight='bold')
    
    # Add legend for right plot - positioned lower to avoid blocking text
    legend_elements2 = [plt.Rectangle((0,0),1,1, fc=colors[i], alpha=0.85, label=configs[i]) 
                       for i in range(len(configs))]
    legend_elements2.append(plt.Line2D([0], [0], color='black', linestyle='--', 
                                       linewidth=1.5, label='DRAM baseline'))
    ax2.legend(handles=legend_elements2, fontsize=11, loc='lower right', framealpha=0.95)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()

def plot_scatter(dram_data, cxl_data, tpp_data, output_path):
    """Plot per-query scatter"""
    n = min(len(dram_data), len(cxl_data), len(tpp_data))
    qids = np.arange(n)
    
    dram_subset = dram_data[:n]
    cxl_subset = cxl_data[:n]
    tpp_subset = tpp_data[:n]
    
    cxl_delta = cxl_subset - dram_subset
    tpp_delta = tpp_subset - dram_subset
    
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(14, 12), sharex=True)
    
    # Top: Absolute latencies
    ax1.scatter(qids, dram_subset, alpha=0.4, s=15, label='DRAM', color=COLORS['dram'])
    ax1.scatter(qids, cxl_subset, alpha=0.4, s=15, label='CXL', color=COLORS['cxl'])
    ax1.scatter(qids, tpp_subset, alpha=0.4, s=15, label='TPP', color=COLORS['tpp'])
    ax1.set_ylabel('Latency (μs)', fontsize=14, fontweight='bold')
    ax1.set_title('Per-Query Latency: DRAM vs CXL vs TPP', fontsize=16, fontweight='bold')
    ax1.tick_params(axis='both', which='major', labelsize=12)
    ax1.legend(fontsize=12, markerscale=2)
    ax1.grid(True, alpha=0.3)
    
    # Middle: CXL overhead
    ax2.scatter(qids, cxl_delta, alpha=0.5, s=15, color=COLORS['cxl'])
    ax2.axhline(0, color='black', linestyle='--', linewidth=1)
    ax2.axhline(np.median(cxl_delta), color='orange', linestyle='-',
                linewidth=2, label=f'Median = {np.median(cxl_delta):.1f} μs')
    ax2.set_ylabel('CXL Overhead (μs)', fontsize=14, fontweight='bold')
    ax2.set_title('CXL Slowdown (CXL - DRAM)', fontsize=15, fontweight='bold')
    ax2.tick_params(axis='both', which='major', labelsize=12)
    ax2.legend(fontsize=11)
    ax2.grid(True, alpha=0.3)
    
    # Bottom: TPP overhead
    ax3.scatter(qids, tpp_delta, alpha=0.5, s=15, color=COLORS['tpp'])
    ax3.axhline(0, color='black', linestyle='--', linewidth=1)
    ax3.axhline(np.median(tpp_delta), color='purple', linestyle='-',
                linewidth=2, label=f'Median = {np.median(tpp_delta):.1f} μs')
    ax3.set_xlabel('Query ID', fontsize=14, fontweight='bold')
    ax3.set_ylabel('TPP Overhead (μs)', fontsize=14, fontweight='bold')
    ax3.set_title('TPP Slowdown (TPP - DRAM)', fontsize=15, fontweight='bold')
    ax3.tick_params(axis='both', which='major', labelsize=12)
    ax3.legend(fontsize=11)
    ax3.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()

def plot_build_time(dram_csv, cxl_csv, hybrid_csv, output_path):
    """Plot index build time comparison"""
    import pandas as pd
    
    # Read build times from CSV files (assuming BUILD_s is in the metadata/header)
    def extract_build_time(csv_path):
        try:
            # Try reading as a regular CSV first
            df = pd.read_csv(csv_path)
            if 'BUILD_s' in df.columns:
                return df['BUILD_s'].iloc[0]
        except:
            pass
        
        # If not in dataframe, look in the file directly
        with open(csv_path, 'r') as f:
            for line in f:
                if 'BUILD_s' in line:
                    # Extract the value (format might be "BUILD_s,123.45")
                    parts = line.strip().split(',')
                    if len(parts) >= 2:
                        return float(parts[1])
        
        return None
    
    dram_time = extract_build_time(dram_csv)
    cxl_time = extract_build_time(cxl_csv)
    hybrid_time = extract_build_time(hybrid_csv)
    
    if None in [dram_time, cxl_time, hybrid_time]:
        print("⚠️  Could not extract build times from CSV files")
        print(f"   DRAM: {dram_time}, CXL: {cxl_time}, Hybrid: {hybrid_time}")
        return
    
    # Create figure
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    
    configs = ['DRAM', 'CXL', 'Hybrid']
    build_times = [dram_time, cxl_time, hybrid_time]
    colors = [COLORS['dram'], COLORS['cxl'], COLORS['tpp']]
    
    # Left: Absolute build time
    bars1 = ax1.bar(configs, build_times, color=colors, alpha=0.85, width=0.6)
    ax1.set_ylabel('Build Time (seconds)', fontsize=14, fontweight='bold')
    ax1.set_title('Index Build Time Comparison', fontsize=16, fontweight='bold')
    ax1.tick_params(axis='both', which='major', labelsize=12)
    ax1.grid(True, alpha=0.3, axis='y')
    
    for bar, time in zip(bars1, build_times):
        height = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2., height,
                f'{time:.1f}s',
                ha='center', va='bottom', fontsize=11, fontweight='bold')
    
    # Add legend
    legend_elements = [plt.Rectangle((0,0),1,1, fc=colors[i], alpha=0.85, label=configs[i]) 
                      for i in range(len(configs))]
    ax1.legend(handles=legend_elements, fontsize=11, loc='upper left', framealpha=0.95)
    
    # Right: Normalized build time (slowdown factor)
    relative_times = [time / dram_time for time in build_times]
    
    bars2 = ax2.bar(configs, relative_times, color=colors, alpha=0.85, width=0.6)
    ax2.axhline(1.0, color='black', linestyle='--', linewidth=1.5, label='DRAM baseline')
    ax2.set_ylabel('Relative Build Time (DRAM = 1.0)', fontsize=14, fontweight='bold')
    ax2.set_title('Normalized Build Time', fontsize=16, fontweight='bold')
    ax2.tick_params(axis='both', which='major', labelsize=12)
    ax2.grid(True, alpha=0.3, axis='y')
    
    for bar, rel in zip(bars2, relative_times):
        height = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width()/2., height,
                f'{rel:.2f}x',
                ha='center', va='bottom', fontsize=11, fontweight='bold')
    
    # Add legend
    legend_elements2 = [plt.Rectangle((0,0),1,1, fc=colors[i], alpha=0.85, label=configs[i]) 
                       for i in range(len(configs))]
    legend_elements2.append(plt.Line2D([0], [0], color='black', linestyle='--', 
                                       linewidth=1.5, label='DRAM baseline'))
    ax2.legend(handles=legend_elements2, fontsize=11, loc='upper left', framealpha=0.95)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def print_summary(dram_data, cxl_data, tpp_data):
    """Print summary statistics"""
    print("\n" + "="*95)
    print("BENCHMARK SUMMARY: DRAM vs CXL vs TPP")
    print("="*95)
    
    metrics = [
        ('P50 Latency (μs)', 50),
        ('P95 Latency (μs)', 95),
        ('P99 Latency (μs)', 99),
        ('Mean Latency (μs)', 'mean'),
        ('Std Dev (μs)', 'std'),
    ]
    
    print(f"{'Metric':<25} {'DRAM':>12} {'CXL':>12} {'TPP':>12} "
          f"{'CXL/DRAM':>12} {'TPP/DRAM':>12}")
    print("-"*95)
    
    for label, stat in metrics:
        if stat == 'mean':
            dram_val = np.mean(dram_data)
            cxl_val = np.mean(cxl_data)
            tpp_val = np.mean(tpp_data)
        elif stat == 'std':
            dram_val = np.std(dram_data)
            cxl_val = np.std(cxl_data)
            tpp_val = np.std(tpp_data)
        else:
            dram_val = np.percentile(dram_data, stat)
            cxl_val = np.percentile(cxl_data, stat)
            tpp_val = np.percentile(tpp_data, stat)
        
        cxl_ratio = cxl_val / dram_val if dram_val > 0 else 0
        tpp_ratio = tpp_val / dram_val if dram_val > 0 else 0
        
        print(f"{label:<25} {dram_val:>12.2f} {cxl_val:>12.2f} {tpp_val:>12.2f} "
              f"{cxl_ratio:>11.2f}x {tpp_ratio:>11.2f}x")
    
    print("-"*95)
    
    # Throughput
    dram_qps = 1e6 / np.mean(dram_data)
    cxl_qps = 1e6 / np.mean(cxl_data)
    tpp_qps = 1e6 / np.mean(tpp_data)
    
    print(f"{'Throughput (QPS)':<25} {dram_qps:>12.0f} {cxl_qps:>12.0f} {tpp_qps:>12.0f} "
          f"{cxl_qps/dram_qps:>11.2f}x {tpp_qps/dram_qps:>11.2f}x")
    print("-"*95)
    print(f"{'Total Queries':<25} {len(dram_data):>12} {len(cxl_data):>12} {len(tpp_data):>12}")
    print("="*95 + "\n")


def main():
    print("="*70)
    print("HNSW Benchmark Plotter: DRAM vs CXL vs TPP")
    print("="*70)
    print(f"\nLoading results from {OUTPUT_DIR}...")
    
    # Create output directory if it doesn't exist
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    
    # Load data
    dram_data = load_data(DRAM_CSV)
    cxl_data = load_data(CXL_CSV)
    tpp_data = load_data(TPP_CSV)
    
    # Print summary
    print_summary(dram_data, cxl_data, tpp_data)
    
    # Generate plots
    print("Generating plots...")
    plot_cdf(dram_data, cxl_data, tpp_data, f'{OUTPUT_DIR}/plot_cdf.png')
    plot_percentiles(dram_data, cxl_data, tpp_data, f'{OUTPUT_DIR}/plot_percentiles.png')
    plot_throughput(dram_data, cxl_data, tpp_data, f'{OUTPUT_DIR}/plot_throughput.png')
    plot_scatter(dram_data, cxl_data, tpp_data, f'{OUTPUT_DIR}/plot_scatter.png')
    # plot_build_time(DRAM_CSV, CXL_CSV, TPP_CSV, f'{OUTPUT_DIR}/plot_build_time.png') 
    
    print("\n" + "="*70)
    print("✓ All plots generated successfully!")
    print(f"  Output location: {Path(OUTPUT_DIR).absolute()}")
    print("="*70)


if __name__ == '__main__':
    main()