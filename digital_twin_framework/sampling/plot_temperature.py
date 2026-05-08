"""
Plot temperature samples from CSV file.
Displays sample number on x-axis and temperature on y-axis.
"""

import csv
import matplotlib.pyplot as plt
from pathlib import Path
from datetime import datetime
import statistics


def plot_latest_temperature_file():
    """
    Find and plot the latest temperature samples CSV file.
    """
    # Find the latest temperature CSV file
    data_dir = Path(__file__).parent / "data"
    temp_files = sorted(data_dir.glob("temperature_samples_*.csv"))
    
    if not temp_files:
        print("No temperature sample files found!")
        return
    
    latest_file = temp_files[-1]
    print(f"Plotting: {latest_file.name}")
    
    # Read CSV data
    samples = []
    temperatures = []
    
    with open(latest_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                sample_num = int(row['Sample Number'])
                temp = float(row['Temperature (°C)'])
                samples.append(sample_num)
                temperatures.append(temp)
            except (ValueError, KeyError) as e:
                print(f"Error parsing row: {e}")
                continue
    
    if not samples:
        print("No valid data to plot!")
        return
    
    # Create figure with better size
    fig, ax = plt.subplots(figsize=(14, 6))
    
    # Plot data
    ax.plot(samples, temperatures, marker='o', linestyle='-', linewidth=1.5, 
            markersize=4, color='#2E86AB', alpha=0.8)
    
    # Set labels and title
    ax.set_xlabel('Sample Number', fontsize=12, fontweight='bold')
    ax.set_ylabel('Temperature (°C)', fontsize=12, fontweight='bold')
    ax.set_title(f'Temperature Samples\n(30min interval, 5 seconds)', 
                 fontsize=14, fontweight='bold')
    
    # Set x-axis to show every 20th sample to avoid cramping
    num_samples = len(samples)
    if num_samples > 50:
        step = max(1, num_samples // 20)  # Show approximately 20 labels
        ax.set_xticks(samples[::step])
    
    # Add grid for better readability
    ax.grid(True, alpha=0.3, linestyle='--')
    
    # Tight layout to prevent label cutoff
    plt.tight_layout()
    
    # Save figure
    output_file = data_dir / f"temperature_plot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Plot saved to: {output_file}")
    
    # Display statistics
    print(f"\nStatistics:")
    print(f"  Total samples: {len(samples)}")
    print(f"  Min temperature: {min(temperatures):.2f}°C (Sample {samples[temperatures.index(min(temperatures))]})")
    print(f"  Max temperature: {max(temperatures):.2f}°C (Sample {samples[temperatures.index(max(temperatures))]})")
    avg_temp = sum(temperatures) / len(temperatures)
    print(f"  Average temperature: {avg_temp:.2f}°C")
    std_dev = statistics.stdev(temperatures) if len(temperatures) > 1 else 0
    print(f"  Standard deviation: {std_dev:.2f}°C")
    
    # Show plot
    plt.show()


if __name__ == "__main__":
    plot_latest_temperature_file()
