#!/usr/bin/env python3
"""
Production MyFCD Scraper - Scrapes ALL food items from the database

This script is the main entry point for scraping the entire MyFCD (Malaysian Food 
Composition Database) website. It uses Selenium WebDriver to automate browser 
interactions and extract nutritional data for all available food items.

The scraper will:
1. Navigate to the MyFCD website
2. Find and click through all food items
3. Extract detailed nutritional information for each food
4. Save the data as individual JSON files in the datasets_myfcd_current/ directory
"""

import sys  # Provides access to system parameters, including sys.path (module search locations)
import os   # Provides operating system interface, including file path operations

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from myfcd_current_scraper import ProductionSeleniumScraper


def main():
    """Main function to scrape ALL food data"""
    print("=== Production MyFCD Food Composition Database Scraper ===")
    print("Target: https://myfcd.moh.gov.my/myfcdcurrent/")
    print("Output: datasets_myfcd_current/")
    print("Expected: ~233 food items")
    print("Estimated time: ~8-12 minutes")
    print("=" * 70)  # Create a visual separator line (70 equal signs) to separate header from main content
    
    try:
        print("Starting full scraping process...")
        print("This will scrape ALL food items. Press Ctrl+Z/Ctrl+C to interrupt if needed.")
        print()
        
        # This initializes the Selenium WebDriver and sets up browser automation
        scraper = ProductionSeleniumScraper()
        
        # Remove the max_items limit to scrape everything
        scraper.scrape_all_foods(max_items=None)
        
        print("\n" + "=" * 70)
        print("Full scraping completed successfully!")
        print("Check the output directory for all JSON files")
        
    except KeyboardInterrupt:
        # Handle user interruption (Ctril+Z/Ctrl+C)
        print("\n  Scraping interrupted by user")
        print(" Partial results may be available in the output directory")
        return 1  # Return error code 1 to indicate interruption
    except Exception as e:
        # This catches all other types of errors (network issues, parsing errors, etc.)
        print(f"\n Error: {e}")
        return 1  # Return error code 1 to indicate failure
    
    return 0  # Return 0 to indicate successful completion


if __name__ == "__main__":
    exit(main())
