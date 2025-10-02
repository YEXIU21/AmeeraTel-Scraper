# AmeeraTel Scraper

A powerful business data extraction tool designed to scrape information from online directories such as Citysearch. The tool extracts business names, addresses, phone numbers, websites, and other details based on specified services and locations.

## Package Contents

This distribution package includes:

- `AmeeraTelScraper.exe` - Standalone executable (Windows)
- `AmeeraTelScraper.py` - Source code (Python)
- `requirements.txt` - Dependencies for running from source
- `QUICKSTART.md` - Quick start instructions
- `README.md` - This file

## Key Features

- Extract detailed business information automatically
- Filter by service types and locations
- Real-time progress logging in the GUI
- Export data to Excel files organized by state
- Data processing tools for cleaning and organizing data
- Dark mode interface

## Installation Options

### Option 1: Using the Executable (Windows)

Simply double-click `AmeeraTelScraper.exe` to run the application. No installation required.

### Option 2: Running the Python Script

1. Install Python 3.8 or higher
2. Install dependencies: `pip install -r requirements.txt`
3. Run: `python AmeeraTelScraper.py`

## Quick Start

See `QUICKSTART.md` for step-by-step instructions on using the application.

## Data Collection

The scraper collects the following information:
- Business names
- Addresses (street, city, state, zip)
- Phone numbers
- Websites
- Email addresses (when available)
- Additional business details

All data is saved to a `data` directory organized by state.

## Important Notes

- The headless mode option runs the scraper without showing the browser window
- Real-time progress logging shows extraction details in the console area
- Use the "Stop Scraper" button to safely stop the process and merge collected data
- The "Data Tools" button provides access to additional data processing features

For detailed help, consult the in-app console log which provides real-time feedback on all operations. 