#!/usr/bin/env python3
"""
Production MyFCD 1997 Scraper - Scrapes ALL food items from the database

This script is the main entry point for scraping the entire MyFCD (Malaysian Food 
Composition Database) 1997 website. It uses Selenium WebDriver to automate browser 
interactions and extract nutritional data for all available food items.

The scraper will:
1. Navigate to the MyFCD 1997 website
2. Find and click through all food items
3. Extract detailed nutritional information for each food
4. Save the data as individual JSON files in the datasets_myfcd_1997/ directory
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from myfcd_1997_scraper import ProductionSelenium1997Scraper


def main():
    """Main function to scrape ALL food data"""
    print("=== Production MyFCD97 Food Composition Database Scraper ===")
    print("Target: https://myfcd.moh.gov.my/myfcd97/")
    print("Output: datasets_myfcd_1997/")
    print("Note: No images, source, or published dates extracted")
    print("Expected: ~1033 food items")
    print("Estimated time: ~40-50 minutes")
    print("=" * 70)
    
    try:
        print("Starting full scraping process for 1997 database...")
        print("This will scrape ALL food items. Press Ctrl+Z/Ctrl+C to interrupt if needed.")
        print()
        
        scraper = ProductionSelenium1997Scraper()
        
        scraper.scrape_all_foods(max_items=None)
        
        print("\n" + "=" * 70)
        print("Full scraping completed successfully!")
        print("Check the output directory for all JSON files")
        
    except KeyboardInterrupt:
        print("\n  Scraping interrupted by user")
        print(" Partial results may be available in the output directory")
        return 1
    except Exception as e:
        print(f"\n Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
