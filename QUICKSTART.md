# AmeeraTel Scraper - Quick Start Guide

## Option 1: Run the Executable (Recommended)

1. Double-click `AmeeraTelScraper.exe` to launch the application
2. No installation or setup required

## Option 2: Run from Python Script

1. Install required dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Run the script:
   ```
   python AmeeraTelScraper.py
   ```

## Basic Usage

1. Enter your search criteria:
   - **Keywords**: (Optional) Specific terms to match in business listings
   - **Services**: (Required) Types of businesses to search for (e.g., "Machine Shops", "CNC Manufacturing")
   - **Locations**: (Required) Cities/areas to search (e.g., "Seattle, WA", "Portland, OR")

2. Click "Run Scraper" to begin the process

3. Monitor progress in the console area of the application

4. Data will be saved in the `data` folder, organized by state

5. To stop the scraper before completion, click "Stop Scraper" (data collected up to that point will be merged and saved)

## Tips

- Enable headless mode to run without showing the browser window
- Use the "Data Tools" button to access additional data processing features
- Dark mode can be enabled for better visibility in low-light environments 