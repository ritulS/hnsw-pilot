#!/usr/bin/env python3
"""
Simplified HNSW DRAM vs CXL plotting - CSV only version
Only requires the per-query latency CSV files
"""

import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
import argparse


def plot_latency_cdf(dram_csv, cxl_csv, output_path='plot_cdf.png'):
    """CDF of query latencies"""
    df_dram = pd.read_csv(dram_csv)
    df_cxl = pd.read_csv(cxl_csv)
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    dram_sorted = np.sort(df_dram['latency_us'].values)
    cxl_sorted = np.sort(df_cxl['latency_us'].values)
    
    dram_cdf = np.arange(1, len(dram_sorted) + 1) / len(dram_sorted)
    cxl_cdf = np.arange(1, len(cxl_sorted) + 1) / len(cxl_sorted)
    
    ax.plot(dram_sorted, dram_cdf, label='DRAM', linewidth=2, alpha=0.8)
    ax.plot(cxl_sorted, cxl_cdf, label='CXL', linewidth=2, alpha=0.8)
    
    for p, label in [(0.5, 'P50'), (0.95, 'P95'), (0.99, 'P99')]:
        ax.axhline(p, color='gray', linestyle='--', alpha=0.3, linewidth=1)
        ax.text(ax.get_xlim()[1] * 0.02, p + 0.01, label, fontsize=9, color='gray')
    
    ax.set_xlabel('Query Latency (μs)', fontsize=12)
    ax.set_ylabel('Cumulative Probability', fontsize=12)
    ax.set_title('Latency CDF: DRAM vs CXL', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    ax.set_xlim(left=0)
    ax.set_ylim([0, 1])
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def plot_percentile_comparison(dram_csv, cxl_csv, output_path='plot_percentiles.png'):
    """Side-by-side percentile comparison"""
    df_dram = pd.read_csv(dram_csv)
    df_cxl = pd.read_csv(cxl_csv)
    
    # Compute percentiles from CSV
    dram_vals = [
        df_dram['latency_us'].quantile(0.50),
        df_dram['latency_us'].quantile(0.95),
        df_dram['latency_us'].quantile(0.99)
    ]
    cxl_vals = [
        df_cxl['latency_us'].quantile(0.50),
        df_cxl['latency_us'].quantile(0.95),
        df_cxl['latency_us'].quantile(0.99)
    ]
    
    labels = ['P50', 'P95', 'P99']
    slowdowns = [cxl/dram for cxl, dram in zip(cxl_vals, dram_vals)]
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    
    # Left: Absolute latencies
    x = np.arange(len(labels))
    width = 0.35
    
    bars1 = ax1.bar(x - width/2, dram_vals, width, label='DRAM', color='#2ecc71', alpha=0.8)
    bars2 = ax1.bar(x + width/2, cxl_vals, width, label='CXL', color='#e74c3c', alpha=0.8)
    
    ax1.set_ylabel('Latency (μs)', fontsize=12)
    ax1.set_title('Query Latency Percentiles', fontsize=14, fontweight='bold')
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.legend(fontsize=11)
    ax1.grid(True, alpha=0.3, axis='y')
    
    for bars in [bars1, bars2]:
        for bar in bars:
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}',
                    ha='center', va='bottom', fontsize=9)
    
    # Right: Slowdown factors
    bars3 = ax2.bar(labels, slowdowns, color='#3498db', alpha=0.8)
    ax2.axhline(1.0, color='black', linestyle='--', linewidth=1, label='No slowdown')
    ax2.set_ylabel('CXL / DRAM Slowdown Factor', fontsize=12)
    ax2.set_title('Relative Performance Impact', fontsize=14, fontweight='bold')
    ax2.legend(fontsize=10)
    ax2.grid(True, alpha=0.3, axis='y')
    
    for bar in bars3:
        height = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width()/2., height,
                f'{height:.2f}x',
                ha='center', va='bottom', fontsize=10, fontweight='bold')
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def plot_per_query_scatter(dram_csv, cxl_csv, output_path='plot_scatter.png'):
    """Per-query latency scatter with delta analysis"""
    df_dram = pd.read_csv(dram_csv)
    df_cxl = pd.read_csv(cxl_csv)
    
    n = min(len(df_dram), len(df_cxl))
    df_dram = df_dram.iloc[:n]
    df_cxl = df_cxl.iloc[:n]
    
    delta = df_cxl['latency_us'].values - df_dram['latency_us'].values
    
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
    
    # Top: Absolute latencies
    ax1.scatter(df_dram['qid'], df_dram['latency_us'], 
               alpha=0.4, s=20, label='DRAM', color='#2ecc71')
    ax1.scatter(df_cxl['qid'], df_cxl['latency_us'], 
               alpha=0.4, s=20, label='CXL', color='#e74c3c')
    
    ax1.set_ylabel('Latency (μs)', fontsize=12)
    ax1.set_title('Per-Query Latency: DRAM vs CXL', fontsize=14, fontweight='bold')
    ax1.legend(fontsize=11, markerscale=2)
    ax1.grid(True, alpha=0.3)
    
    # Bottom: Delta
    ax2.scatter(df_dram['qid'], delta, alpha=0.5, s=20, color='#9b59b6')
    ax2.axhline(0, color='black', linestyle='--', linewidth=1, label='Zero overhead')
    ax2.axhline(np.median(delta), color='orange', linestyle='-', 
                linewidth=2, label=f'Median Δ = {np.median(delta):.1f} μs')
    
    ax2.set_xlabel('Query ID', fontsize=12)
    ax2.set_ylabel('CXL Overhead (μs)', fontsize=12)
    ax2.set_title('Per-Query CXL Slowdown (CXL - DRAM)', fontsize=14, fontweight='bold')
    ax2.legend(fontsize=11)
    ax2.grid(True, alpha=0.3)
    
    stats_text = (f'Mean Δ: {np.mean(delta):.2f} μs\n'
                 f'Std Dev: {np.std(delta):.2f} μs\n'
                 f'Max Δ: {np.max(delta):.2f} μs')
    ax2.text(0.98, 0.97, stats_text, transform=ax2.transAxes,
            fontsize=10, verticalalignment='top', horizontalalignment='right',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def print_summary_table(dram_csv, cxl_csv):
    """Print summary table computed from CSV"""
    df_dram = pd.read_csv(dram_csv)
    df_cxl = pd.read_csv(cxl_csv)
    
    print("\n" + "="*70)
    print("BENCHMARK SUMMARY: DRAM vs CXL")
    print("="*70)
    
    metrics = [
        ('P50 Latency (μs)', 0.50),
        ('P95 Latency (μs)', 0.95),
        ('P99 Latency (μs)', 0.99),
        ('Mean Latency (μs)', 'mean'),
        ('Std Dev (μs)', 'std'),
    ]
    
    print(f"{'Metric':<25} {'DRAM':>12} {'CXL':>12} {'CXL/DRAM':>12}")
    print("-"*70)
    
    for label, stat in metrics:
        if stat == 'mean':
            dram_val = df_dram['latency_us'].mean()
            cxl_val = df_cxl['latency_us'].mean()
        elif stat == 'std':
            dram_val = df_dram['latency_us'].std()
            cxl_val = df_cxl['latency_us'].std()
        else:  # percentile
            dram_val = df_dram['latency_us'].quantile(stat)
            cxl_val = df_cxl['latency_us'].quantile(stat)
        
        ratio = cxl_val / dram_val if dram_val > 0 else 0
        print(f"{label:<25} {dram_val:>12.2f} {cxl_val:>12.2f} {ratio:>11.2f}x")
    
    print("-"*70)
    print(f"{'Total Queries':<25} {len(df_dram):>12} {len(df_cxl):>12}")
    print("="*70 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description='Generate DRAM vs CXL comparison plots (CSV-only version)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage
  %(prog)s --dram-csv results/dram_latency.csv --cxl-csv results/cxl_latency.csv

  # Custom output directory
  %(prog)s -d results/dram.csv -c results/cxl.csv -o plots/
        """
    )
    
    parser.add_argument('-d', '--dram-csv', required=True,
                       help='Path to DRAM per-query latency CSV')
    parser.add_argument('-c', '--cxl-csv', required=True,
                       help='Path to CXL per-query latency CSV')
    parser.add_argument('-o', '--output-dir', default='.',
                       help='Output directory for plots (default: current dir)')
    
    args = parser.parse_args()
    
    # Create output directory if needed
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    print("Loading benchmark results...")
    
    # Print summary table
    print_summary_table(args.dram_csv, args.cxl_csv)
    
    # Generate plots
    print("Generating plots...")
    plot_latency_cdf(args.dram_csv, args.cxl_csv, 
                     out_dir / 'plot_cdf.png')
    plot_percentile_comparison(args.dram_csv, args.cxl_csv,
                              out_dir / 'plot_percentiles.png')
    plot_per_query_scatter(args.dram_csv, args.cxl_csv,
                          out_dir / 'plot_scatter.png')
    
    print("\n✓ All plots generated successfully!")
    print(f"  Output location: {out_dir.absolute()}")


if __name__ == '__main__':
    main()